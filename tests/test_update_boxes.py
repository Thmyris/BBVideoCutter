"""Help > Check for updates, with GitHub's answer given directly:

- nothing newer: "You have the latest version (X)." with the latest
  release's notes under "What's new in X" (bullets, bold kept, ** gone); OK, Enter
  and Esc close it. No notes: the plain "latest version" box.
- something newer: the update box still shows its "What's new" notes.

Pictures: tests/out/update_boxes/shots/.
"""
import os

import harness

t = harness.Test("update_boxes")
m, app = t.m, t.start_app()
infos = []
m.messagebox.showinfo = lambda title, text, **k: infos.append(text)
NOTES = ("- **UI Improvements**\n- **A shorter About box.**\n"
         "- **Audio: save the enabled tracks without combining them**, each kept as its own track.")


def pic(widget, name):
    from window_pictures import grab_widget
    grab_widget(widget).save(os.path.join(t.shots, name))


def body():
    current = {"tag_name": "v" + m.APP_VERSION, "body": NOTES}

    for how in ("ok", "enter", "escape"):
        def act(d, s, how=how):
            s["texts"] = [w.cget("text") for w in t.widgets(d, m.tk.Label)]
            s["notes"] = app._latest_notes.get("1.0", "end").strip()
            s["bold"] = bool(app._latest_notes.tag_ranges("bold"))
            if how == "ok":
                pic(d, "latest_version.png")
                [b for b in t.widgets(d, m.tk.Button) if b.cget("text") == "OK"][0].invoke()
            else:
                d.event_generate("<Return>" if how == "enter" else "<Escape>")
            s["done"] = True
        seen, finish = t.watch("_latest_dialog", act)
        infos.clear()
        app._update_check_done(dict(current), None, True)
        finish()
        if how == "ok":
            t.check("latest: the heading", f"You have the latest version ({m.APP_VERSION})." in seen.get("texts", []),
                    seen.get("texts"))
            t.check("latest: What's new in this version",
                    f"What's new in {m.APP_VERSION}" in seen.get("texts", []), seen.get("texts"))
            t.check("latest: the notes, formatted", seen.get("notes", "").startswith("•  UI Improvements")
                    and "**" not in seen.get("notes", "") and "A shorter About box." in seen.get("notes", "")
                    and seen.get("bold"), seen)
            t.check("latest: no other box", infos == [], infos)
        t.check(f"latest: {how} closes it", seen.get("done") and app._latest_dialog is None)

    app._update_check_done({"tag_name": "v" + m.APP_VERSION, "body": ""}, None, True)
    t.check("latest, no notes: the plain box", infos == [f"You have the latest version ({m.APP_VERSION})."], infos)

    # automatic check, nothing newer: says nothing
    infos.clear()
    seen, finish = t.watch("_latest_dialog", lambda d, s: s.update(opened=True) or d.destroy())
    app._update_check_done(dict(current), None, False)
    finish()
    t.check("automatic check: nothing shown", not seen and infos == [], (seen, infos))

    # something newer: the update box keeps its notes
    def later(d, s):
        s["notes"] = app._update_notes.get("1.0", "end").strip()
        pic(d, "update_available.png")
        d.event_generate("<Escape>")
    seen, finish = t.watch("_update_dialog", later)
    app._update_check_done({"tag_name": "v99.0", "body": "- **Something new**", "assets": []}, None, True)
    finish()
    t.check("update box: What's new still shown", seen.get("notes") == "•  Something new", seen)


t.run(body)
