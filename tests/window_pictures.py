"""Pictures of windows that are hidden (alpha 0, see quiet_windows), and the
few window calls a test needs around them. Part of the BarkBark desktop app
kit (barkbark suite assets, apps/testing): apps copy it into their tests/
folder unchanged. Windows only; needs Pillow.

PrintWindow(PW_RENDERFULLCONTENT) asks Windows to draw a window into a
bitmap, whatever is on the screen, so it works on a transparent window: Tk
windows, native dialogs (#32770: messageboxes, file dialogs) and a video
player drawing inside a Tk frame. A screen grab (ImageGrab, BitBlt from the
screen) would get what is behind the hidden window instead.

    from window_pictures import grab_widget, grab_window, find_window, close_window
    grab_widget(app.save_btn).save("save_button.png")      # a widget, with a margin
    grab_widget(dialog, pad=(0, 0)).save("dialog.png")     # a Toplevel's inside
    hwnd = find_window("About")                            # a native box of this process
    grab_window(hwnd)[0].save("about.png")                 # title bar included
    close_window(hwnd)                                     # WM_CLOSE

Tested facts (apps/tests/test_testing_kit.py):
- a native box opened by tkinter.messagebox blocks the call that opened it,
  but Tk's after() timers keep running, so a test can look at it and close
  it from an after() callback or from a thread;
- WM_COMMAND IDOK does NOT close Tk's showinfo box (the test then hangs);
  WM_CLOSE (close_window) does.
"""
import ctypes
import os
import time
from ctypes import wintypes

from PIL import Image

PW_RENDERFULLCONTENT = 2
WM_CLOSE = 0x0010
GA_ROOT = 2

# Private handles, so the argtypes set here don't leak into the app's own
# ctypes.windll calls.
user32 = ctypes.WinDLL("user32")
gdi32 = ctypes.WinDLL("gdi32")
dwmapi = ctypes.WinDLL("dwmapi")
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
user32.GetDC.restype = wintypes.HDC
user32.GetDC.argtypes = [wintypes.HWND]
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.GetAncestor.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wintypes.HDC]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
                            ctypes.c_void_p, ctypes.POINTER(BITMAPINFOHEADER), wintypes.UINT]


def grab_window(hwnd):
    """(picture of the whole window, title bar included, its screen (left, top))."""
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    screen = user32.GetDC(None)
    dc = gdi32.CreateCompatibleDC(screen)
    bmp = gdi32.CreateCompatibleBitmap(screen, w, h)
    old = gdi32.SelectObject(dc, bmp)
    user32.PrintWindow(hwnd, dc, PW_RENDERFULLCONTENT)
    info = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(dc, bmp, 0, h, buf, ctypes.byref(info), 0)
    gdi32.SelectObject(dc, old)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(dc)
    user32.ReleaseDC(None, screen)
    return Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1), (rect.left, rect.top)


def toplevel_hwnd(widget):
    """The Windows handle of a Tk widget's top-level window (its frame)."""
    top = widget.winfo_toplevel()
    frame = int(top.frame(), 16)
    return user32.GetAncestor(frame, GA_ROOT) or frame


def grab_window_settled(hwnd):
    """grab_window, once the picture holds still: PrintWindow hands back what
    the compositor last had, which can be a refresh or two behind what was
    just drawn, so grab until two grabs a refresh apart match."""
    img = pos = None
    for _ in range(12):
        dwmapi.DwmFlush()
        new, pos = grab_window(hwnd)
        if img is not None and new.tobytes() == img.tobytes():
            break
        img = new
        time.sleep(0.017)
    return new, pos


def grab_widget(widget, pad=(10, 6)):
    """A Tk widget (any, a Toplevel too) with pad pixels round it, as drawn in
    its hidden window."""
    top = widget.winfo_toplevel()
    top.update_idletasks()
    top.update()
    img, (left, top_y) = grab_window_settled(toplevel_hwnd(widget))
    x0 = widget.winfo_rootx() - left - pad[0]
    y0 = widget.winfo_rooty() - top_y - pad[1]
    return img.crop((x0, y0, x0 + widget.winfo_width() + 2 * pad[0],
                     y0 + widget.winfo_height() + 2 * pad[1]))


def find_window(title, class_name=None, pid=None):
    """The first top-level window with this exact title (and class, e.g.
    "#32770" for a native dialog) of process pid (default: this one), or
    None. Always by process too: the user may have a copy of the same app
    open, with the same title."""
    pid = os.getpid() if pid is None else pid
    found = []
    buf = ctypes.create_unicode_buffer(256)

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value != pid:
            return True
        user32.GetWindowTextW(hwnd, buf, 256)
        if buf.value != title:
            return True
        if class_name is not None:
            user32.GetClassNameW(hwnd, buf, 256)
            if buf.value != class_name:
                return True
        found.append(hwnd)
        return False

    user32.EnumWindows(each, 0)
    return found[0] if found else None


def wait_for_window(title, class_name=None, pid=None, limit=10.0):
    """find_window, tried every 50 ms for up to limit seconds. From a
    thread, or with Tk's queue running elsewhere: this blocks."""
    end = time.time() + limit
    while time.time() < end:
        hwnd = find_window(title, class_name, pid)
        if hwnd:
            return hwnd
        time.sleep(0.05)
    return None


def close_window(hwnd):
    """Asks the window to close (WM_CLOSE): closes Tk's messageboxes (as
    their Cancel / the X would) and Tk windows (their WM_DELETE_WINDOW)."""
    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
