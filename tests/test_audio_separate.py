"""Audio tab, "Save enabled tracks without combining": hidden by default,
shown / hidden by its Options switch (saved), right of "Save enabled tracks
together!", as tall. Saving keeps each enabled track as its own track at its
own volume (Game at 50%: about -6 dB, Mic as it was), with its name and
language as in the source (MP4 keeps no names); a disabled track is left
out; "together" still mixes into one track. MP4 and MKV. Pictures of the
row: tests/out/audio_separate/shots/.
"""
import json
import os
import re
import subprocess

import harness

t = harness.Test("audio_separate")
m, app = t.m, t.start_app()
boxes = []
m.messagebox.showinfo = lambda title, text, **k: boxes.append(("info", text))
m.messagebox.askyesno = lambda title, text, **k: boxes.append(("ask", text)) and False
m.messagebox.showerror = lambda title, text, **k: boxes.append(("error", text))
app.save_to_source_var.set(True)
app.warn_overwrite_var.set(False)
LABEL = 'Show "Save enabled tracks without combining" on the Audio tab'


def streams(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type:stream_tags=title,language", "-of", "json", path],
                         capture_output=True, text=True, creationflags=harness.NO_WINDOW).stdout
    return [(s["codec_type"], s.get("tags", {}).get("title"), s.get("tags", {}).get("language"))
            for s in json.loads(out)["streams"]]


def mean_db(path, a):
    err = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-map", f"0:a:{a}", "-af", "volumedetect",
                          "-f", "null", "-"], capture_output=True, text=True,
                         creationflags=harness.NO_WINDOW).stderr
    return float(re.search(r"mean_volume: (-?[\d.]+) dB", err).group(1))


def body():
    t.check("off by default", app.show_separate_tracks_var.get() is False)
    app._ensure_tab_built(4)
    app.notebook.select(4)
    t.settle(0.3)
    btn, fin = app.audio_separate_btn, app.audio_finalize_btn
    t.check("the button says: Save enabled tracks / without combining",
            btn.cget("text") == "Save enabled tracks\nwithout combining", btn.cget("text"))
    t.check("hidden by default", btn.winfo_manager() == "")
    labels = [menu.entrycget(i, "label") for _b, menu in app._menu_bar_items
              for i in range(menu.index("end") + 1) if menu.type(i) == "checkbutton"]
    t.check("Options has the switch", LABEL in labels, labels)

    for ext in (".mp4", ".mkv"):
        src = t.copy_media("two_named" + ext, "two_named" + ext)
        app._load_video_for_audio(src)
        t.wait_for(lambda: app.audio_input_path == src and app.audio_tracks
                   and app.audio_tracks[0]["volume_slider"], 15)
        t.settle(0.5)
        if ext == ".mp4":
            app.show_separate_tracks_var.set(True)
            app._on_show_separate_tracks_toggled()
            t.settle(0.2)
            t.check("switch on: shown, saved", btn.winfo_manager() == "pack"
                    and t.saved().get("show_save_tracks_separately") is True)
            t.check("right of the together button, same row, as tall",
                    btn.winfo_x() >= fin.winfo_x() + fin.winfo_width() and btn.winfo_y() == fin.winfo_y()
                    and btn.winfo_height() == fin.winfo_height(),
                    (fin.winfo_x(), fin.winfo_width(), btn.winfo_x(), btn.winfo_height(), fin.winfo_height()))
            t.check("enabled once a video is open", str(btn.cget("state")) == "normal")
            from window_pictures import grab_widget
            for dark in (False, True):
                app.dark_mode_var.set(dark)
                app._on_dark_mode_toggled()
                t.settle(0.2)
                grab_widget(btn.master).save(os.path.join(t.shots, f"row_{'dark' if dark else 'light'}.png"))

        def save(separate, volumes, enabled):
            for track, vol, on in zip(app.audio_tracks, volumes, enabled):
                track["enabled_var"].set(on)
                track["volume_slider"].set(vol)
            boxes.clear()
            app._audio_finalize_clicked(separate=separate)
            t.wait_for(lambda: boxes, 60)
            t.settle(0.2)
            return os.path.join(t.work, f"two_named.{'AUDIOTRACKS' if separate else 'AUDIOMIX'}{ext}")

        base = [mean_db(src, 0), mean_db(src, 1)]
        out = save(True, [0.5, 1.0], [True, True])
        s = streams(out)
        t.check(f"{ext} without combining: 2 audio tracks, names and languages as in the source",
                s[1:] == streams(src)[1:] and [x[2] for x in s[1:]] == ["eng", "tur"]
                and (ext == ".mp4" or [x[1] for x in s[1:]] == ["Game", "Mic"]), (s, streams(src)))
        t.check(f"{ext} without combining: the done box",
                boxes and "Video with separate tracks saved to:" in boxes[0][1]
                and ("ask", "Open the saved video in the editor?") in boxes, boxes)
        got = [mean_db(out, 0), mean_db(out, 1)]
        t.check(f"{ext} without combining: Game at 50% (about -6 dB), Mic as it was",
                abs((got[0] - base[0]) + 6.02) < 0.5 and abs(got[1] - base[1]) < 0.5, (base, got))
        t.check(f"{ext} without combining: buttons back on", str(btn.cget("state")) == "normal"
                and str(fin.cget("state")) == "normal")
        out = save(True, [1.0, 1.0], [False, True])
        s = streams(out)
        t.check(f"{ext} without combining, Game off: only Mic",
                [x for x in s if x[0] == "audio"] == streams(src)[2:], s)
        out = save(False, [1.0, 1.0], [True, True])
        s = streams(out)
        t.check(f"{ext} together: still one mixed track", len([x for x in s if x[0] == "audio"]) == 1, s)
        t.check(f"{ext} together: its box as before", boxes and "Mixed video saved to:" in boxes[0][1], boxes)

    app.show_separate_tracks_var.set(False)
    app._on_show_separate_tracks_toggled()
    t.settle(0.1)
    t.check("switch off: hidden again, saved", btn.winfo_manager() == ""
            and t.saved().get("show_save_tracks_separately") is False)


t.run(body)
