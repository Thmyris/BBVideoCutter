"""The Cut tab's refused saves (the easter eggs): the whole video ("Nice
try", one button "Oops.") and a 0.000 s scene ("Good job", one button
"Thanks.", to the ms the fields show; 0 to 0 too); no cut starts; a scene
shorter by 1 ms at either end, or 1 ms long, is saved as usual. Light and
dark pictures: tests/out/refuse_boxes/shots/.
"""
import os

import harness

t = harness.Test("refuse_boxes")
m, app = t.m, t.start_app()
app.save_to_source_var.set(True)
# The save goes no further than the output path check: caught here.
reached = []
app._check_output_path = lambda path, *a, **kw: reached.append(path)


def try_save(start, end, picture=None):
    """Clicks Save with start-end; returns what the refuse box held ({}
    when none opened)."""
    app.start_sec, app.end_sec = start, end
    app._sync_entries()
    reached.clear()

    def act(dlg, seen):
        seen["title"] = dlg.title()
        seen["labels"] = [w.cget("text") for w in t.widgets(dlg, m.tk.Label)]
        buttons = t.widgets(dlg, m.tk.Button)
        seen["buttons"] = [b.cget("text") for b in buttons]
        if picture:
            from window_pictures import grab_widget
            grab_widget(dlg).save(os.path.join(t.shots, picture))
        buttons[0].invoke()

    seen, finish = t.watch("_refuse_dialog", act, limit=3)
    app._save_scene_clicked()
    t.settle(0.1)
    finish()
    return seen


WHOLE = ["You just tried cutting the entire video out of the video, nice try."]
AIR = ["You just cut air, good job."]


def body():
    clip = t.media("clip20.mp4")
    app._load_video_for_cut(clip)
    t.wait_for(lambda: app.input_path == clip and app._cut_player_on)
    t.settle(0.3)
    d = app.duration
    for dark in (False, True):
        app.dark_mode_var.set(dark)
        app._on_dark_mode_toggled()
        t.settle(0.1)
        theme = "dark" if dark else "light"
        seen = try_save(0.0, d, f"nice_try_{theme}.png")
        t.check(f"whole video ({theme}): Nice try, its words, one Oops. button",
                seen.get("title") == "Nice try" and seen.get("labels") == WHOLE
                and seen.get("buttons") == ["Oops."], seen)
        t.check(f"whole video ({theme}): no cut started",
                reached == [] and str(app.save_btn.cget("state")) == "normal")
        seen = try_save(5.0, 5.0, f"cut_air_{theme}.png")
        t.check(f"0.000 s ({theme}): Good job, its words, one Thanks. button",
                seen.get("title") == "Good job" and seen.get("labels") == AIR
                and seen.get("buttons") == ["Thanks."], seen)
        t.check(f"0.000 s ({theme}): no cut started", reached == [])
    seen = try_save(5.0001, 5.0004)
    t.check("same ms in the fields (5.0001-5.0004): air too", seen.get("labels") == AIR and not reached, seen)
    seen = try_save(0.0, 0.0)
    t.check("0 to 0: air, not the whole video", seen.get("labels") == AIR and not reached, seen)
    seen = try_save(0.0, round(d, 3))
    t.check("whole video, end rounded to the ms: refused too", seen.get("labels") == WHOLE and not reached, seen)
    for start, end, what in ((5.0, 5.001, "1 ms scene"), (0.0, d - 1.0, "end 1 s early"),
                             (0.5, d, "start 0.5 s late"), (0.001, d, "start 1 ms late")):
        seen = try_save(start, end)
        t.check(f"{what}: no box, the save goes on", not seen and len(reached) == 1, (seen, reached))


t.run(body)
