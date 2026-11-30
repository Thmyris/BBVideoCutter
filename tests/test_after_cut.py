"""The two Options for after a Cut-tab cut.

- New install: both off; only the "Cut successful" box.
- "Ask to open the new video in place of the original": the open question
  follows; Yes opens the cut in the Cut tab.
- "Ask to delete the original video...": turning it on asks for the Yes
  delay. Only OK turns it on (Cancel, Esc, the window's close leave it
  off); -1, 61 and "abc" are refused; 0 and 3 taken and saved.
- After a cut, "Delete the original video?": Yes greyed out, counting down,
  usable after the delay (at once with 0); No has the focus; Enter is No;
  scenes of it waiting on the bulk list are mentioned; Yes really moves it
  to the Recycle Bin and the Cut tab opens the cut in its place.

The originals are named bbvc_trash_probe_*; they are removed from the
Recycle Bin at the end. Pictures: tests/out/after_cut/shots/.
"""
import ctypes
import os
import time

import harness

t = harness.Test("after_cut")
m, app = t.m, t.start_app()
boxes = []
open_answer = {"yes": False}


def askyesno(title, text, **k):
    boxes.append(("ask", text))
    return open_answer["yes"]


m.messagebox.showinfo = lambda title, text, **k: boxes.append(("info", text))
m.messagebox.askyesno = askyesno
m.messagebox.showerror = lambda title, text, **k: boxes.append(("error", text))
app.save_to_source_var.set(True)
app.warn_overwrite_var.set(False)


def buttons(dlg):
    return {b.cget("text").split(" (")[0]: b for b in t.widgets(dlg, m.tk.Button)}


def texts(dlg):
    return [w.cget("text") for w in t.widgets(dlg, m.tk.Label)]


def load(name):
    path = t.copy_media("clip20.mp4", name)
    app._load_video_for_cut(path)
    t.wait_for(lambda: app.input_path == path and app._cut_player_on)
    t.settle(0.3)
    return path


def cut(start, end):
    """Saves start-end (each cut its own range: the same file and range
    would give the same name); returns the new file once the cut's boxes
    are done."""
    boxes.clear()
    app.start_sec, app.end_sec = start, end
    app._sync_entries()
    before = set(os.listdir(t.work))
    app._save_scene_clicked()
    t.wait_for(lambda: boxes and str(app.save_btn.cget("state")) == "normal", 60)
    t.settle(0.2)
    new = sorted(set(os.listdir(t.work)) - before)
    return os.path.join(t.work, new[0]) if new else None


def close_delay(how, value="7"):
    """Turns the delete option on, types value in its delay dialog, then
    closes it without OK: Cancel, Esc, or WM_CLOSE (its X button)."""
    def act(d, s):
        entry = t.widgets(d, m.tk.Entry)[0]
        entry.delete(0, "end")
        entry.insert(0, value)
        if how == "cancel":
            buttons(d)["Cancel"].invoke()
        elif how == "escape":
            d.event_generate("<Escape>")
        else:
            ctypes.windll.user32.PostMessageW(int(d.frame(), 16), 0x0010, 0, 0)
        s["done"] = True
    seen, finish = t.watch("_delete_delay_dialog", act)
    app.ask_delete_after_cut_var.set(True)
    app._on_ask_delete_after_cut_toggled()
    finish()
    return seen


def set_delay(value, picture=None):
    """Turns the delete option on, types value in its delay dialog, OK;
    Cancel if it's refused. seen["error"]: the refusal's words."""
    def act(d, s):
        s["texts"] = texts(d)
        if picture:
            harness_pic(d, picture)
        entry = t.widgets(d, m.tk.Entry)[0]
        entry.delete(0, "end")
        entry.insert(0, value)
        buttons(d)["OK"].invoke()
        d.update()
        s["error"] = [x for x in texts(d) if x.startswith("Enter")] if d.winfo_exists() else []
        if d.winfo_exists():
            buttons(d)["Cancel"].invoke()
    seen, finish = t.watch("_delete_delay_dialog", act)
    app.ask_delete_after_cut_var.set(True)
    app._on_ask_delete_after_cut_toggled()
    finish()
    return seen


def harness_pic(widget, name):
    from window_pictures import grab_widget
    grab_widget(widget).save(os.path.join(t.shots, name))


def body():
    # ---- a new install: both off, no questions after a cut
    t.check("new install: both off, delay 3 s", not app.ask_replace_after_cut_var.get()
            and not app.ask_delete_after_cut_var.get() and app.delete_yes_delay == 3.0)
    labels = [menu.entrycget(i, "label") for _b, menu in app._menu_bar_items
              for i in range(menu.index("end") + 1) if menu.type(i) == "checkbutton"]
    t.check("Options has both",
            "After a cut, ask to open the new video in place of the original" in labels
            and "After a cut, ask to delete the original video..." in labels, labels)
    orig = load(harness.TRASH_PREFIX + "a.mp4")
    seen, finish = t.watch("_delete_dialog", lambda d, s: s.update(opened=True) or d.destroy())
    new = cut(2.0, 5.0)
    finish()
    t.check("both off: only the Done box", [b[0] for b in boxes] == ["info"]
            and boxes[0][1].startswith("Cut successful.") and not seen, (boxes, seen))
    t.check("both off: original kept, cut made", os.path.isfile(orig) and new and os.path.isfile(new))

    # ---- the open question
    app.ask_replace_after_cut_var.set(True)
    app._save_option("ask_replace_after_cut", app.ask_replace_after_cut_var)
    t.check("open option saved", t.saved().get("ask_replace_after_cut") is True)
    open_answer["yes"] = True
    new = cut(6.0, 9.0)
    t.check("open option on: Done, then the open question",
            [b[0] for b in boxes] == ["info", "ask"]
            and boxes[1][1] == "Open the newly cut video in the editor?", boxes)
    t.wait_for(lambda: app.input_path == new and app._cut_player_on)
    t.check("Yes: the cut is open in the Cut tab", app.input_path == new)
    open_answer["yes"] = False
    app.ask_replace_after_cut_var.set(False)

    # ---- the delete option's delay dialog
    for how in ("cancel", "escape", "close"):
        seen = close_delay(how)
        t.check(f"delay dialog, {how}: option stays off, saved off, value not taken",
                seen.get("done") and not app.ask_delete_after_cut_var.get()
                and t.saved().get("ask_delete_after_cut") is False and app.delete_yes_delay == 3.0,
                (seen, app.ask_delete_after_cut_var.get(), t.saved().get("ask_delete_after_cut")))
    for value in ("-1", "61", "abc"):
        seen = set_delay(value, "delete_delay_dialog.png" if value == "-1" else None)
        t.check(f"delay {value}: refused, option off", seen.get("error") == ["Enter a number of seconds from 0 to 60."]
                and app.delete_yes_delay == 3.0 and not app.ask_delete_after_cut_var.get(), seen)
    t.check("delay dialog: its explanation, without \"0 = right away\"",
            "After a cut, you're asked whether to delete the original video. Its Yes button stays "
            "greyed out this long, so it isn't clicked by accident." in seen.get("texts", [])
            and not any("right away" in x for x in seen.get("texts", [])), seen.get("texts"))
    set_delay("0")
    t.check("delay 0: taken, saved, option on", app.delete_yes_delay == 0.0
            and t.saved().get("delete_yes_delay") == 0.0 and t.saved().get("ask_delete_after_cut") is True)
    set_delay("3")
    t.check("delay 3: taken", app.delete_yes_delay == 3.0 and app.ask_delete_after_cut_var.get())
    app.ask_delete_after_cut_var.set(False)
    app._on_ask_delete_after_cut_toggled()
    t.check("turned off: no dialog, saved off", getattr(app, "_delete_delay_dialog", None) is None
            and t.saved().get("ask_delete_after_cut") is False)
    app.ask_delete_after_cut_var.set(True)

    # ---- the delete question, delay 3: greyed, counting down; Enter is No
    orig = load(harness.TRASH_PREFIX + "b.mp4")

    def answer_no(d, s):
        b = buttons(d)
        s["start"] = (str(b["Yes"].cget("state")), b["Yes"].cget("text"))
        s["focus_no"] = d.focus_get() is b["No"]
        s["text"] = texts(d)
        t0 = time.monotonic()
        harness_pic(d, "delete_question_counting.png")

        def later():
            s["later"] = (str(b["Yes"].cget("state")), b["Yes"].cget("text"), time.monotonic() - t0)
            d.event_generate("<Return>")

        d.after(3200, later)

    seen, finish = t.watch("_delete_dialog", answer_no)
    cut(2.0, 5.0)
    finish()
    t.check("Yes greyed out with the count", seen.get("start") == ("disabled", "Yes (3)"), seen.get("start"))
    t.check("No has the focus", seen.get("focus_no"))
    t.check("the question names the file and the Recycle Bin",
            any(x.startswith("Delete the original video?") and orig in x
                and "It goes to the Recycle Bin." in x for x in seen.get("text", [])), seen.get("text"))
    t.check("after 3 s: Yes usable", seen.get("later", ("",))[:2] == ("normal", "Yes"), seen.get("later"))
    t.check("Enter = No: original kept, still open", os.path.isfile(orig) and app.input_path == orig)

    # ---- a scene of it on the bulk list is mentioned; Yes deletes for real
    app.start_sec, app.end_sec = 10.0, 12.0
    app._sync_entries()
    app._cut_add_range()
    t.settle(0.2)

    def answer_yes(d, s):
        s["text"] = texts(d)
        d.after(3100, lambda: buttons(d)["Yes"].invoke())

    seen, finish = t.watch("_delete_dialog", answer_yes)
    new = cut(3.0, 6.0)
    finish()
    t.check("a waiting scene is mentioned",
            any("1 scene of it on the bulk cutting list can't be cut then." in x for x in seen.get("text", [])),
            seen.get("text"))
    t.wait_for(lambda: app.input_path == new and app._cut_player_on)
    t.check("Yes: original in the Recycle Bin, the cut open in its place",
            not os.path.exists(orig) and app.input_path == new and os.path.isfile(new),
            (os.path.exists(orig), app.input_path))
    t.check("Yes: the status says where it went",
            "Original moved to the Recycle Bin" in app.status_lbl.cget("text"), app.status_lbl.cget("text"))

    # ---- delay 0: Yes usable at once (dark)
    app.dark_mode_var.set(True)
    app._on_dark_mode_toggled()
    app.delete_yes_delay = 0.0

    def look(d, s):
        b = buttons(d)
        s["start"] = (str(b["Yes"].cget("state")), b["Yes"].cget("text"))
        harness_pic(d, "delete_question_ready.png")
        b["No"].invoke()

    seen, finish = t.watch("_delete_dialog", look)
    cut(13.0, 15.0)
    finish()
    t.check("delay 0: Yes usable at once", seen.get("start") == ("normal", "Yes"), seen.get("start"))

    removed = harness.clean_recycle_bin()
    t.check("test file taken out of the Recycle Bin again",
            removed == [harness.TRASH_PREFIX + "b.mp4"], removed)


t.run(body)
