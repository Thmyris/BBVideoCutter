"""What every BBVideoCutter GUI test shares (docs/testing_hidden_windows.md).

    import harness
    t = harness.Test("after_cut")          # first: private settings, no sound, hidden windows
    m, app = t.m, t.start_app()
    clip = t.media("clip20.mp4")

    def body():
        ...                                 # t.check(...), t.settle(), t.wait_for(...)

    t.run(body)                             # in mainloop; closes everything; exit code

Each test writes only under tests/out/<name>/ (git-ignored): its settings
(APPDATA), its working files, its pictures (shots/). Test media is made with
ffmpeg into tests/out/media/ once and reused.
"""
import json
import os
import shutil
import subprocess
import sys
import time

TESTS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(TESTS)
OUT = os.path.join(TESTS, "out")
MEDIA = os.path.join(OUT, "media")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Files a test sends to the Recycle Bin start with this, and only those are
# removed from it again (clean_recycle_bin).
TRASH_PREFIX = "bbvc_trash_probe_"


def make_media(name):
    """tests/out/media/<name>, made once with ffmpeg:
    clip20.mp4: 20 s, 640x360, 30 fps, a keyframe every second, a 440 Hz tone;
    two_named.mp4 / .mkv: 6 s, two mono tracks "Game" (eng, 440 Hz) and
    "Mic" (tur, 880 Hz), as loud as each other (MP4 keeps no track names)."""
    path = os.path.join(MEDIA, name)
    if os.path.isfile(path):
        return path
    os.makedirs(MEDIA, exist_ok=True)
    if name == "clip20.mp4":
        cmd = ["-f", "lavfi", "-i", "testsrc2=d=20:s=640x360:r=30",
               "-f", "lavfi", "-i", "sine=f=440:d=20:sample_rate=48000",
               "-c:v", "libx264", "-g", "30", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest"]
    elif name in ("two_named.mp4", "two_named.mkv"):
        cmd = ["-f", "lavfi", "-i", "testsrc2=d=6:s=320x180:r=30",
               "-f", "lavfi", "-i", "sine=f=440:d=6", "-f", "lavfi", "-i", "sine=f=880:d=6",
               "-map", "0", "-map", "1", "-map", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-shortest",
               "-metadata:s:a:0", "title=Game", "-metadata:s:a:0", "language=eng",
               "-metadata:s:a:1", "title=Mic", "-metadata:s:a:1", "language=tur"]
    else:
        raise ValueError(f"no recipe for test media {name}")
    part = path + ".part" + os.path.splitext(name)[1]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *cmd, part], check=True, creationflags=NO_WINDOW)
    os.replace(part, path)
    return path


class Test:
    """One test run: call before importing BBVideoCutter yourself (it does
    the import, after setting up). settings: the settings file it starts
    with (default: a new install's, none)."""

    def __init__(self, name, settings=None):
        self.name = name
        self.dir = os.path.join(OUT, name)
        shutil.rmtree(self.dir, ignore_errors=True)
        self.work = os.path.join(self.dir, "work")
        self.shots = os.path.join(self.dir, "shots")
        os.makedirs(self.work)
        os.makedirs(self.shots)
        # Private settings, before the app reads them.
        os.environ["APPDATA"] = os.path.join(self.dir, "appdata")
        self.settings_path = os.path.join(os.environ["APPDATA"], "BBVideoCutter", "settings.json")
        os.makedirs(os.path.dirname(self.settings_path))
        with open(self.settings_path, "w") as f:
            json.dump(settings or {}, f)
        # No sound: ffplay (SDL), inherited by child processes; mpv below.
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        for path in (REPO, TESTS):
            if path not in sys.path:
                sys.path.insert(0, path)
        import quiet_windows
        self.quiet = quiet_windows.install()
        import BBVideoCutter
        BBVideoCutter.VideoPlayer.extra_options = {"ao": "null"}
        self.m = BBVideoCutter
        self.app = None
        self.fails = []

    # ---- checks
    def check(self, name, cond, detail=""):
        print(("PASS " if cond else "FAIL ") + name + ("  " + str(detail) if detail != "" else ""),
              flush=True)
        if not cond:
            self.fails.append(name)
        return cond

    def saved(self):
        """The settings file as the app last wrote it."""
        with open(self.settings_path) as f:
            return json.load(f)

    # ---- the app
    def start_app(self):
        self.app = self.m.LosslessVideoApp()
        return self.app

    def settle(self, sec=0.0):
        """Runs Tk's queue; sec > 0 also waits that long for timers."""
        end = time.time() + sec
        while True:
            self.app.update()
            if time.time() >= end:
                return
            time.sleep(0.005)

    def wait_for(self, cond, limit=20.0):
        """Runs Tk's queue until cond() is true, for limit seconds at most;
        returns cond()."""
        t0 = time.time()
        while not cond() and time.time() - t0 < limit:
            self.settle(0.02)
        return cond()

    def media(self, name):
        return make_media(name)

    def copy_media(self, name, as_name):
        """A copy of test media in this test's work folder (to cut, save
        next to, delete)."""
        path = os.path.join(self.work, as_name)
        shutil.copy(make_media(name), path)
        return path

    def watch(self, attr, act, limit=8.0):
        """Runs act(dialog, seen) once app.<attr> (an app dialog kept "for
        the tests") is open, checking every 30 ms for limit seconds.
        Returns (seen, finish): call finish() when the step is over, so a
        check still queued can't take the next step's dialog."""
        seen, finished, t0 = {}, [], time.time()

        def look():
            if finished:
                return
            dlg = getattr(self.app, attr, None)
            if dlg is None:
                if time.time() - t0 < limit:
                    self.app.after(30, look)
                return
            dlg.update()
            act(dlg, seen)

        self.app.after(30, look)
        return seen, lambda: finished.append(True)

    @staticmethod
    def widgets(root, cls):
        """Every widget of class cls under root (root included)."""
        out, stack = [], [root]
        while stack:
            w = stack.pop()
            stack.extend(w.winfo_children())
            if isinstance(w, cls):
                out.append(w)
        return out

    def run(self, body):
        """Runs body() inside the app's mainloop (the app's worker threads
        hand results back with after(), which needs it), then the focus
        check, closes everything and exits: 0 when every check passed."""
        def wrapped():
            try:
                body()
                self.check("focus never ours", not self.quiet.foreground_is_ours())
            except Exception:
                import traceback
                traceback.print_exc()
                self.fails.append("exception")
            finally:
                self.app.quit()

        self.app.after(0, wrapped)
        self.app.mainloop()
        self.app._on_app_close()
        self.quiet.uninstall()
        print("FAILED:" if self.fails else "ALL PASSED", self.fails, flush=True)
        sys.exit(1 if self.fails else 0)


def clean_recycle_bin():
    """Removes from the Recycle Bin the files tests sent there (names
    starting TRASH_PREFIX), and only those: each item's data ($R...) and
    info ($I...) file. Returns the names removed."""
    script = (
        "$bin = (New-Object -ComObject Shell.Application).NameSpace(10)\n"
        "foreach ($item in @($bin.Items())) {\n"
        f"    if ($item.Name -like '{TRASH_PREFIX}*') {{\n"
        "        $data = $item.Path\n"
        "        $info = Join-Path (Split-Path $data) ('$I' + (Split-Path $data -Leaf).Substring(2))\n"
        "        Write-Output $item.Name\n"
        "        Remove-Item -LiteralPath $data -Force -Recurse\n"
        "        if (Test-Path -LiteralPath $info) { Remove-Item -LiteralPath $info -Force }\n"
        "    }\n"
        "}\n")
    import BBVideoCutter
    done = subprocess.run(BBVideoCutter.powershell_hidden(script), capture_output=True, text=True,
                          creationflags=NO_WINDOW, timeout=60)
    return done.stdout.split()
