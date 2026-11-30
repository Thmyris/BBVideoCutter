# Testing with hidden windows

How to run GUI tests, probes and screenshot scripts for this app **without
the user seeing, hearing or feeling them**. The user works on this PC while
tests run. A test that flashes a window, takes the keyboard focus or plays a
sound has failed, even if every check passes.

Everything below was checked on Windows 10 with Python 3.12 and Tk 8.6 unless
it says otherwise.

## Where the tests are

**All tests live in `tests\`**, in the repository: never only in a scratch or
temp folder (one was cleaned once, and every test in it was lost).

```
python tests\run_all.py                 every Windows test, hidden and silent
python tests\run_all.py after_cut       only tests whose name has "after_cut"
python tests\run_all.py --linux         also test_linux_*.py, in WSL
```

| File | What |
|---|---|
| `quiet_windows.py`, `window_pictures.py` | The BarkBark testing kit, copied unchanged from `C:\work\barkbark suite assets\apps\testing\` (the standard for every BarkBark app; its README has the general rules). Change them there, then copy them here again. |
| `harness.py` | This app's shared setup: `harness.Test` (below), test media, `clean_recycle_bin()` |
| `run_all.py` | Runs every `test_*.py`, each in its own process; full output in `tests\out\<test>.log` |
| `test_*.py` | The tests. `test_linux_*.py` run on Linux (WSL) only |
| `out\` | Everything the tests make (git-ignored): media, settings, outputs, pictures (`out\<test>\shots\`), logs |

Run the tests that cover a change while working on it, and `run_all.py`
once before finishing. A new feature gets its test here, in the same commit.

## The rules

1. **No window on the user's screen.** Every window a test opens is fully
   transparent (alpha 0) or sits on the second monitor.
2. **No focus change.** Nothing a test starts may become the foreground
   window or take the keyboard, including windows of child processes.
3. **No sound** on the default audio output.
4. **Never touch the user's real settings, files, Recycle Bin or app
   windows.**
5. **Never use** `-topmost`, `lift()`, `focus_force()`, `grab_set_global`, or
   `geometry("...+0+0")` in a test.
6. **Kill only your own processes**: list them, prove they're yours by
   command line or parent, then kill by PID. Never kill by name and never
   use `/T`. The user's own Python apps look just like a test.
7. **End every test with a focus check** (`quiet.foreground_is_ours()` must be
   False). Treat it as a real check that can fail. `harness.Test.run` does it.

## Writing a test

```python
"""What it checks, in a few lines (the docstring is the test's description)."""
import harness

t = harness.Test("my_feature")         # FIRST: private settings, no sound, hidden windows
m, app = t.m, t.start_app()            # the BBVideoCutter module, the app
m.messagebox.showinfo = lambda title, text, **k: boxes.append(text)   # dialogs replaced, see below
boxes = []


def body():
    clip = t.media("clip20.mp4")
    app._load_video_for_cut(clip)
    t.wait_for(lambda: app.input_path == clip and app._cut_player_on)
    t.check("loaded", app.input_path == clip)


t.run(body)                            # inside mainloop; focus check; closes; exit code
```

What `harness.Test(name)` does, in this order (the order matters):

1. **Private settings:** `APPDATA` points at `tests\out\<name>\appdata`
   before the app is imported (the app reads
   `%APPDATA%\BBVideoCutter\settings.json`, on Linux too). It starts as a
   new install's (none), or `Test(name, settings={...})`.
2. **No sound from ffplay** (the Audio tab's playback): `SDL_AUDIODRIVER=dummy`,
   which child processes inherit.
3. **The hooks** (`quiet_windows.install()`) before the first `tk.Tk()` (the
   app's main window is one).
4. **No sound from mpv:** `VideoPlayer.extra_options = {"ao": "null"}`.

Then: `t.check(name, cond, detail)`, `t.settle(sec)` (runs Tk's queue),
`t.wait_for(cond, limit)` (always with a limit), `t.media(name)` and
`t.copy_media(name, as_name)` (test videos, below), `t.watch(attr, act)` (the
app's own dialogs, below), `t.widgets(root, cls)`, `t.saved()` (the settings
file as last written), `t.work` and `t.shots` (this test's folders).

### Why the test runs inside `mainloop()`
Saves, waveforms, keyframe scans and noise reduction run in threads that
hand their results back with `self.after(0, ...)`. Tkinter only allows that
while the main thread is in `mainloop()`. With a test that only pumps
`app.update()`, every such call raises `RuntimeError: main thread is not in
main loop`. The work may still finish (the file gets written), but progress,
the done box and the buttons coming back never happen, and the test fails
for no app reason. `t.run(body)` starts `body` from `mainloop()`;
`t.settle()` inside it is fine.

## What `tests/quiet_windows.py` does

`install()` must run before the first `tk.Tk()`. It returns a `Quiet` object.
Everything it hooks is **this thread only**: windows made by other threads
or other processes are not covered.

| Part | How | Covers |
|---|---|---|
| No activation | `WH_CBT` hook: `HCBT_ACTIVATE` returns 1 (refused) | Tk showing a window, `focus_force`, a click on it |
| No-activate style | Same hook, on `HCBT_CREATEWND`: `WS_EX_NOACTIVATE` added to every top-level (non-`WS_CHILD`) window | Also means no taskbar button |
| Invisible Tk windows | `tk.Tk.__init__` and `tk.Toplevel.__init__` patched: `-alpha 0.0` right after creation (Tk maps on the next idle pass, so this is in time) | Every root and Toplevel |
| Parking | Same patch: `geometry("+x+y")` 60 px inside the first non-primary monitor, worked out again per window, because the app turns DPI awareness on as it starts | Lands off the working screen |
| Invisible native dialogs | `WH_CALLWNDPROC` hook: on `WM_SHOWWINDOW` of class `#32770`, adds `WS_EX_LAYERED \| WS_EX_TRANSPARENT` and sets alpha 0 | `tkinter.messagebox`, the native file dialogs |

Why native dialogs are handled on `WM_SHOWWINDOW`: `SetWindowLongW` refuses
`WS_EX_LAYERED` while a window is still being created, so the CBT hook can't
set it. `WS_EX_NOACTIVATE` *is* accepted at creation; the hook reads the
style back to count it (`quiet.styled`).

The windows are still **mapped**: they have their real size, get
`<Configure>` events and lay out exactly as on screen. Layout checks with
`winfo_width()`, `winfo_rootx()` and so on are valid.

Counters on the `Quiet` object: `styled`, `refused` (activations turned
down), `dialogs` (native dialogs hidden). `quiet.describe()` gives a
one-line summary.

To watch a run, set `BARKBARK_SHOW_TESTS=1`. Windows then stay visible on the
second monitor, still without taking the focus, and native dialogs are not
hidden. Use this only when the user asks to watch.

On Linux `install()` does nothing (it only records that); see the Linux
section.

## What is NOT covered, and what to do

### Other processes
The hooks are per thread, so anything the app or the test starts as a
separate process is on its own:

- **ffmpeg / ffprobe**: the app passes `SUBPROCESS_KWARGS`
  (`CREATE_NO_WINDOW`) on Windows, so they're fine.
- **ffplay** (Audio tab playback, `_audio_start_ffplay`): `-nodisp`, so there
  is no window. It **does play sound**, so `SDL_AUDIODRIVER=dummy` is set
  (`harness.Test` does it).
- **The Recycle Bin** (`move_to_trash`, the delete-original option): no
  window (`FOF_SILENT`, `FOF_NOERRORUI`), and it works on a file mpv has
  open. On a drive with no Recycle Bin Windows shows its own "delete for
  good?" box: test only on the system drive (`tests\out\` is on it).
- **Update helper** (`update_helper_script`): a PowerShell WinForms progress
  window. Generate it with `visible=False` (`Opacity 0`). It is shown with
  `SW_SHOWNOACTIVATE` either way. Run it with
  `powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass ...`.
- **The browser**: `webbrowser.open`, used when an update can't be
  installed and the app offers the release page (`_update_offer_page`).
  Monkeypatch it. `m.webbrowser` doesn't exist (it's imported inside the
  function), so patch `webbrowser.open` itself before the call.
- **Installers / a relaunched app**: never run the real installer in a test.
  The update test used `pythonw.exe -c "import time; time.sleep(1)"` as a
  stand-in process for the installer and for the app PID the helper waits on.

### Threads
A Tk window made from a worker thread wouldn't be hooked. The app only
touches Tk from the main thread; keep tests that way too.

### Finding windows by title
The user may have **their own copy of the app open, with the same title**.
When a test looks windows up by title, it also filters by process:
`window_pictures.find_window(title, class_name, pid)` does (default: this
process; pass the helper's `proc.pid` for a child). One test once counted the
user's open v1.0 window.

## Dialogs

### `tkinter.messagebox` and `filedialog`: replace them
Default choice. Replace them on the module the app imported them into
(`m.messagebox`, `m.filedialog`), and record the calls:

```python
boxes = []
m.messagebox.showinfo = lambda title, text, **k: boxes.append(("info", title, text))
m.messagebox.showerror = lambda title, text, **k: boxes.append(("error", title, text))
m.messagebox.askyesno = lambda title, text, **k: boxes.append(("ask", title, text)) and False
m.filedialog.asksaveasfilename = lambda **k: out_path     # "" means Cancel
```

To skip a save dialog entirely: `app.save_to_source_var.set(True)` saves next
to the source with no dialog. Two saves of the same file and range get the
same name, and the app then asks whether to replace it: give each save its
own range, or `app.warn_overwrite_var.set(False)`.

To stop a save before any work starts, replace the step that comes right
before it, e.g. `app._check_output_path = lambda path, *a, **k: reached.append(path)`
(returns None, so the save stops there).

### A real native box, when the test is about the box itself
For example, a picture of the About box's title-bar icon. `quiet_windows`
keeps it at alpha 0, and it is modal: the call blocks until it is closed.
Tested facts (the suite's `apps\tests\test_testing_kit.py` checks them):

- **Tk's `after()` timers keep running while a native box is open** (10
  ticks a second at `after(100)`). A thread works too.
- **`WM_COMMAND IDOK` does not close a Tk `showinfo` box**: the box stays
  open and the test hangs. `window_pictures.close_window(hwnd)` (WM_CLOSE)
  closes it.
- Find it with `window_pictures.wait_for_window(title, "#32770")` (from a
  thread), take its picture with `grab_window(hwnd)`.
- Always add a watchdog, so a box that never closes can't leave a hung
  process:

```python
import threading
threading.Thread(target=lambda: (time.sleep(25), print("WATCHDOG", flush=True), os._exit(3)),
                 daemon=True).start()
```

### The app's own Tk dialogs (Toplevel + `wait_window`)
They block the same way, but Tk keeps running inside `wait_window`, so
schedule the inspection before the call that opens the dialog. The app keeps
a reference to each one while it is open, marked `# for the tests`:

| Attribute | Dialog |
|---|---|
| `app._update_dialog`, `app._update_notes`, `app._update_auto_var` | Update available |
| `app._search_window_dialog` | Keyframe search window |
| `app._refuse_dialog` | A refused save (the whole video, or 0.000 s) |
| `app._delete_delay_dialog` | Options > after a cut, delete the original: the Yes delay |
| `app._delete_dialog` | After a cut: "Delete the original video?" |
| `app._cut_ranges_menu_widget` | The scene list menu |

`t.watch(attr, act)` does the waiting:

```python
def act(dlg, seen):                     # runs once the dialog is open
    seen["title"] = dlg.title()
    seen["text"] = [w.cget("text") for w in t.widgets(dlg, m.tk.Label)]
    t.widgets(dlg, m.tk.Button)[0].invoke()

seen, finish = t.watch("_refuse_dialog", act, limit=3)
app._save_scene_clicked()               # returns once the dialog is closed
t.settle(0.1)
finish()                                # this step is over
```

- **Time limit:** it stops looking after `limit` seconds, so a dialog that
  never opens (the case where no box is the right answer) doesn't loop
  forever; `seen` stays empty.
- **`finish()` when the step ends.** When a step opens no dialog, its check is
  still queued after the step returns. In the next step it would find *that*
  step's dialog, record into the old `seen` and close it, so the new step
  sees nothing and fails. This happened. `after_cancel` on the first id
  doesn't help, because each reschedule has a new id.

When you add a new dialog to the app, store it the same way
(`self._x_dialog = dlg  # for the tests`, then `None` after `wait_window`),
and add it to the table above.

## Loading a video and waiting

```python
clip = t.media("clip20.mp4")
app._load_video_for_cut(clip)
t.wait_for(lambda: app.input_path == clip and app._cut_player_on)
t.settle(0.3)
```

Other tabs load with `_load_video_for_resize(path)` (Crop/Rotate) and
`_load_video_for_audio(path)` (Audio). Tabs other than Cut are built lazily:
call `app._ensure_tab_built(i)` first, then `app.notebook.select(i)`. The
indices are the notebook's (0 Cut, 1 Combine, 2 Bulk Cut, 3 Crop/Rotate,
4 Audio), not the order of the tab buttons on screen.

Always wait with a time limit (`t.wait_for`), never `while not ready: settle()`.

Theme switch:

```python
app.dark_mode_var.set(True)
app._on_dark_mode_toggled()
t.settle(0.1)
```

## Test media

Never the user's videos: short, known contents, made by ffmpeg
(`harness.make_media`) into `tests\out\media\` once and reused:

| Name | What |
|---|---|
| `clip20.mp4` | 20 s, 640x360, 30 fps, a keyframe every second, a 440 Hz tone |
| `two_named.mp4`, `two_named.mkv` | 6 s, two mono tracks "Game" (eng, 440 Hz) and "Mic" (tur, 880 Hz), as loud as each other. MP4 keeps no track names, only languages |

Add a recipe to `make_media` for new media. A test that cuts, saves next to
or deletes a video works on its own copy: `t.copy_media(name, as_name)` puts
one in `t.work`. Never write into the folders of the user's own videos: a
cut saves next to its source by default.

### The Recycle Bin
A test that sends files to the Recycle Bin (the delete-original option)
names them `harness.TRASH_PREFIX + ...` (`bbvc_trash_probe_`) and calls
`harness.clean_recycle_bin()` at the end: it removes exactly those items
(each one's `$R...` data file and `$I...` info file) and returns their names,
so the test can check it.

## Pictures of hidden windows

`window_pictures.py` uses `PrintWindow(PW_RENDERFULLCONTENT)`, which draws a
window off screen, even at alpha 0: Tk windows, native `#32770` boxes, and
mpv's video inside the Tk frame. A screen grab (`ImageGrab`, `BitBlt` from
the screen) does **not** work: it would capture what is behind the hidden
window.

```python
from window_pictures import grab_widget, grab_window, toplevel_hwnd
grab_widget(app.save_btn).save(os.path.join(t.shots, "save.png"))      # a widget, 10x6 px margin
grab_widget(dlg, pad=(0, 0))                                          # a dialog's inside
grab_window(toplevel_hwnd(app))[0]                                    # the window, title bar included
```

`grab_widget` grabs until two grabs a display refresh apart match: the
compositor can be a frame behind what Tk just drew.

- Small details (an icon, a glyph): crop and scale up with
  `Image.NEAREST` before looking at the picture.
- Look at every picture you take before reporting the result.

## Layout gotchas

- **A withdrawn window's widgets are 1 px wide.** The app builds dialogs
  withdrawn, then measures and shows them. Anything measured before the
  first real `<Configure>` (e.g. a Text widget's wrapped line count) is
  wrong. Measure in a `<Configure>` handler that ignores `event.width < 50`,
  as `_ask_update` does.
- **DPI.** The app makes itself system-DPI-aware and scales raw pixel sizes
  with `px()`. Compare sizes to `px(n)`, not to bare numbers.
- **Smallest window.** Layout tests usually also run at the minimum size
  (`app.minsize()`), where rows are most likely to overflow.
- **Linux is wider.** Buttons and fonts are wider on Linux. A row that fits
  on Windows can overflow there; test both when the layout is tight.

## Running tests

- `python tests\run_all.py` (above); one test alone: `python -u tests\test_x.py`.
- Write tests with the Write tool, never bash heredocs: they eat backslashes
  and have corrupted files.
- `run_all.py` gives each test 10 minutes. Running one by hand from Git
  Bash, use a time limit: `timeout 300 python -u tests/test_x.py` (`-u`:
  output isn't lost if the timeout kills it).
- Add `PYTHONIOENCODING=utf-8` when the output is piped (`run_all.py` does):
  the app's text has characters like `−` and `▶`, which crash `print` with
  `UnicodeEncodeError` under the cp1252 pipe encoding. That is a test
  error, not an app failure.
- After a timeout, check nothing was left running:
  `Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like '*test_x*' }`
  and kill only those PIDs.
- A test that fails because the test itself is outdated (the UI changed on
  purpose) gets fixed, and the fix reported.

## Linux (WSL + Xvfb)

`quiet_windows` does nothing on Linux. There, the whole X server is
private:

- WSL distro `Ubuntu-24.04`, as root. Python env: `/opt/bbvc-venv/bin/python`.
  The repo is at `/mnt/c/work/BBVideoCutter`. From Git Bash, prefix `wsl`
  commands with `MSYS_NO_PATHCONV=1`, or it rewrites `/mnt/...` paths.
- Tests that need no window (`test_linux_*.py`, like the Trash check) run
  straight in WSL: `run_all.py --linux` does it.
- For a GUI test, start a private X server and point at it; no Windows
  window appears (not even through WSLg):

```
unset WAYLAND_DISPLAY
export PULSE_SERVER=unix:/nonexistent SDL_AUDIODRIVER=dummy PYTHONDONTWRITEBYTECODE=1
Xvfb :77 -screen 0 1600x1000x24 >/dev/null 2>&1 &
XPID=$!
sleep 1
export DISPLAY=:77
timeout 400 /opt/bbvc-venv/bin/python test_x.py
kill $XPID
```

- `PULSE_SERVER=unix:/nonexistent` stops anything reaching WSLg's PulseAudio
  (which plays on the Windows output). Still set `ao=null` for mpv.
- **Settings**: the app reads `$APPDATA` first, on Linux too, then
  `~/.config`. It does *not* read `XDG_CONFIG_HOME`. Set
  `os.environ["APPDATA"]` to a private folder, as on Windows.
- **Never take Linux screenshots**, not for checks, the README or anything
  else (the owner's rule). Check Linux layout with numbers (`winfo_width()`,
  `winfo_reqwidth()`, positions), not pictures.
- Driving a separately running app (for example the frozen build): Tk `send`
  works over X11. Find the interp with `winfo interps` whose `wm title .`
  contains "BarkBark", then `send` Tcl to it (press buttons, fill Tk's own
  file dialogs `*__tk_filedialog`, answer `*__tk__messagebox`).
- Shell scripts written on Windows have CRLF line endings: run
  `tr -d '\r' < script.sh > /root/script.sh` before running them in WSL.
- Kill your own Xvfb by its PID when done. One left over (`:76`) once had to
  be found and killed by hand.
- WSL sometimes fails with "Insufficient system resources". Retry later; it
  isn't the test.

## Checklist for a new test

- [ ] In `tests\`, named `test_<what>.py`, its docstring saying what it checks.
- [ ] `harness.Test(name)` first, before anything imports the app or tkinter windows.
- [ ] Every `messagebox` / `filedialog` / `webbrowser` call the path can hit is replaced, or closed on purpose.
- [ ] Child processes: no window, or a hidden one (`visible=False`), never activated.
- [ ] Every wait has a time limit; real native boxes have a watchdog.
- [ ] Window lookups by title also filter by process (`find_window`).
- [ ] Media from `t.media` / `t.copy_media`; outputs in `t.work`, pictures in `t.shots`; never the user's folders.
- [ ] Recycle Bin: only `TRASH_PREFIX` names, `clean_recycle_bin()` at the end.
- [ ] Body run by `t.run(body)` (focus check, closing, exit code).
- [ ] Passes alone and in `run_all.py`; afterwards, no process of yours left running.
