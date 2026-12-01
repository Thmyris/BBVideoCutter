"""ffmpeg error boxes show only what went wrong, not ffmpeg's version and
build banner: a cut whose video has gone since it was opened says "No such
file or directory" with the path, and nothing of "ffmpeg version",
"configuration:" or the lib versions, nor "[in#0 @ ...] Error opening
input: ..." and "Error opening input file": just the path and the last
line."""
import os

import harness

t = harness.Test("ffmpeg_error")
m, app = t.m, t.start_app()
errors = []
m.messagebox.showerror = lambda title, text, **k: errors.append((title, text))
m.messagebox.showinfo = lambda *a, **k: None
app.save_to_source_var.set(True)
app.warn_overwrite_var.set(False)


def body():
    # run_ffmpeg itself: no banner, the error kept
    gone = os.path.join(t.work, "gone.mp4")
    proc = m.run_ffmpeg([m.find_exe("ffmpeg"), "-y", "-i", gone, os.path.join(t.work, "x.mp4")])
    t.check("run_ffmpeg: no banner", "ffmpeg version" not in proc.stderr
            and "configuration:" not in proc.stderr and "libavutil" not in proc.stderr, proc.stderr)
    t.check("run_ffmpeg: the error kept", "No such file or directory" in proc.stderr, proc.stderr)

    # the Cut tab: the video went away after it was opened
    path = t.copy_media("clip20.mp4", "will_go.mp4")
    app._load_video_for_cut(path)
    t.wait_for(lambda: app.input_path == path and app._cut_player_on)
    app.input_path = gone   # as if the file was moved or deleted since
    app.start_sec, app.end_sec = 2.0, 5.0
    app._sync_entries()
    app._save_scene_clicked()
    t.wait_for(lambda: errors and str(app.save_btn.cget("state")) == "normal", 60)
    title, text = errors[0]
    print(text)
    t.check("the cut's box: no banner", "ffmpeg version" not in text and "configuration:" not in text
            and "libavutil" not in text, text)
    t.check("the cut's box: file not found, with the path",
            "No such file or directory" in text and gone in text, text)
    t.check("the cut's box: only the path and the last line",
            text == "The cut failed. Details:\n\n" + gone + ".\nError opening input files: No such file or directory\n",
            repr(text))


t.run(body)
