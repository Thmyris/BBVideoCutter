"""Linux (run in WSL or on Linux; run_all.py --linux does it): bbvc_linux's
move_to_trash, into a private Trash (XDG_DATA_HOME in a temp folder; gio
kept off PATH, so the by-hand way runs): the file leaves and lands in
Trash/files with its .trashinfo (Path escaped, DeletionDate); a second
file of the same name gets its own name; a missing file says why and
leaves no .trashinfo. Files only, no windows. The temp folder is removed.
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bbvc_linux  # noqa: E402

base = tempfile.mkdtemp(prefix="bbvc_trash_check_")
os.environ["XDG_DATA_HOME"] = os.path.join(base, "data")
os.environ["PATH"] = "/nonexistent"          # no gio: the by-hand Trash
fails = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("  " + str(detail) if detail != "" else ""), flush=True)
    if not cond:
        fails.append(name)


try:
    src = os.path.join(base, "my video.mp4")
    for i in range(2):
        with open(src, "w") as f:
            f.write(str(i))
        err = bbvc_linux.move_to_trash(src)
        check(f"file {i + 1}: moved", err is None and not os.path.exists(src), err)
    trash = os.path.join(base, "data", "Trash")
    files = sorted(os.listdir(os.path.join(trash, "files")))
    infos = sorted(os.listdir(os.path.join(trash, "info")))
    check("both in Trash/files, each its own name", files == ["my video.2.mp4", "my video.mp4"], files)
    check("a .trashinfo each", infos == ["my video.2.mp4.trashinfo", "my video.mp4.trashinfo"], infos)
    with open(os.path.join(trash, "info", "my video.mp4.trashinfo")) as f:
        info = f.read()
    check("trashinfo: Path (escaped) and DeletionDate",
          info.startswith("[Trash Info]\nPath=" + src.replace(" ", "%20") + "\nDeletionDate=20"), info)
    err = bbvc_linux.move_to_trash(os.path.join(base, "gone.mp4"))
    check("missing file: says why", isinstance(err, str) and err, err)
    check("no stray .trashinfo for it", sorted(os.listdir(os.path.join(trash, "info"))) == infos)
finally:
    shutil.rmtree(base, ignore_errors=True)
print("FAILED:" if fails else "ALL PASSED", fails)
sys.exit(1 if fails else 0)
