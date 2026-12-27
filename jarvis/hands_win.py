"""Fast hands for the copilot: click, keys, type and volume inside JARVIS's own process, with no PowerShell per action.

Why: the copilot's hands ran pc.ps1 for every action. That started a new PowerShell each time, loaded UI Automation,
compiled the click ring's C# again, looked for the text in the whole tree of EVERY window, and kept the ring up 0.4 s
before clicking. Here one worker thread keeps UI Automation loaded, asks it once per window for everything it needs
(one cached query, control view, name match done by UIA itself), looks in the window in front first, and the ring
shows while it clicks instead of before.
The SendInput-in-process idea and the one-cache-request UIA read come from Freefall (MIT,
https://github.com/walidboulanouar/freefall); the code here is written for JARVIS.

click and keys need comtypes (pip install comtypes, in requirements.txt). Without it those two go to pc.ps1 as before;
type and volume need only ctypes. Settings: "copilot_fast_hands": false = every action through pc.ps1 again,
"click_ring": false = no ring. Each action prints how long finding and acting took (data/jarvis.log).
Self-test: python -m jarvis.hands_win (the pure parts anywhere; on Windows also UIA, the clipboard and the ring).
"""
from __future__ import annotations

import importlib.util
import queue
import sys
import threading
import time
from typing import Callable

from . import settings

FAST = {"click", "keys", "type", "volume"}
NEEDS_COM = {"click", "keys"}

# UIA control type ids (UIAutomationClient.h): the ones pc.ps1 put first, then the names for the answer line
ACTIONABLE = {50000, 50005, 50011, 50013, 50019, 50031}  # Button, Hyperlink, MenuItem, RadioButton, TabItem, SplitButton
TYPE_NAMES = {50000: "Button", 50001: "Calendar", 50002: "CheckBox", 50003: "ComboBox", 50004: "Edit", 50005: "Hyperlink",
              50006: "Image", 50007: "ListItem", 50008: "List", 50009: "Menu", 50010: "MenuBar", 50011: "MenuItem",
              50012: "ProgressBar", 50013: "RadioButton", 50014: "ScrollBar", 50015: "Slider", 50016: "Spinner",
              50017: "StatusBar", 50018: "Tab", 50019: "TabItem", 50020: "Text", 50021: "ToolBar", 50022: "ToolTip",
              50023: "Tree", 50024: "TreeItem", 50025: "Custom", 50026: "Group", 50027: "Thumb", 50028: "DataGrid",
              50029: "DataItem", 50030: "Document", 50031: "SplitButton", 50032: "Window", 50033: "Pane", 50034: "Header",
              50035: "HeaderItem", 50036: "Table", 50037: "TitleBar", 50038: "Separator", 50039: "SemanticZoom", 50040: "AppBar"}
RING = 68  # px, the same ring pc.ps1 draws


# ---------- pure parts (any OS) ----------

def rank(found: list[tuple[str, int]], text: str) -> int | None:
    """Which of (name, control type) to press for `text`, the way pc.ps1 picked: exact text first ("Play" must not hit
    "Play my playlist"), then starts with it, then contains it; buttons, links, tabs and menu items before the rest;
    then the shortest name. None if no name has the text."""
    t = text.strip().lower()
    best = None
    for i, (name, ctype) in enumerate(found):
        n = (name or "").lower()
        if not t or t not in n:
            continue
        key = (0 if n == t else 1 if n.startswith(t) else 2, ctype not in ACTIONABLE, len(n))
        if best is None or key < best[0]:
            best = (key, i)
    return None if best is None else best[1]


def order_windows(wins: list[tuple[int, str]], front: int, only: str = "") -> list[tuple[int, str]]:
    """Top-level windows (handle, title) to look in: titled ones only, the window in front first, and when `only` is
    given just those whose title has it (pc.ps1's optional window argument)."""
    o = only.strip().lower()
    keep = [w for w in wins if w[1] and (not o or o in w[1].lower())]
    return [w for w in keep if w[0] == front] + [w for w in keep if w[0] != front]


def available(action: str) -> bool:
    """True when this action can run here instead of through pc.ps1."""
    if sys.platform != "win32" or action not in FAST or settings.load().get("copilot_fast_hands", True) is False:
        return False
    return action not in NEEDS_COM or importlib.util.find_spec("comtypes") is not None


def warm() -> None:
    """Load UI Automation and the ring now (the copilot calls this when it starts with hands), so the first click
    doesn't pay for it."""
    if sys.platform == "win32" and settings.load().get("copilot_fast_hands", True) is not False:
        _worker().jobs.put(_Job(["warm"]))


def run(cmd: list[str], stopped: Callable[[], bool] = lambda: False, timeout: float = 25.0) -> str:
    """One pc.ps1-style command (["click", text, window?], ["keys", k], ["type", t], ["volume", dir, steps]) on the
    hands' own thread. Returns pc.ps1's kind of one-line answer, or "" when `stopped()` turned true first (he took
    over: nothing more is pressed once the search is done)."""
    job = _Job(cmd)
    _worker().jobs.put(job)
    t0 = time.time()
    while not job.done.wait(0.05):
        if stopped():
            job.cancel.set()
            return ""
        if time.time() - t0 > timeout:
            job.cancel.set()
            return "Failed: it took too long."
    return job.result


# ---------- Windows parts ----------

class _Job:
    def __init__(self, cmd: list[str]) -> None:
        self.cmd, self.result = cmd, ""
        self.done, self.cancel = threading.Event(), threading.Event()


_lock = threading.Lock()
_w: "_Worker | None" = None
_ring: "_Ring | None" = None


def _worker() -> "_Worker":
    global _w
    with _lock:
        if _w is None or not _w.is_alive():
            _w = _Worker()
            _w.start()
        return _w


def _dpi_aware_thread() -> None:
    """Real pixels on this thread only (UIA's rectangles, the cursor, the ring), whatever the rest of JARVIS uses."""
    import ctypes
    try:
        f = ctypes.windll.user32.SetThreadDpiAwarenessContext
        f.restype, f.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
        f(ctypes.c_void_p(-4))  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
    except Exception:  # noqa: BLE001 — older Windows: the system default
        pass


def _front() -> tuple[int, str]:
    import ctypes
    u = ctypes.windll.user32
    u.GetForegroundWindow.restype = ctypes.c_void_p
    h = u.GetForegroundWindow() or 0
    return h, _title(h)


def _title(h: int) -> str:
    import ctypes
    u = ctypes.windll.user32
    u.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    buf = ctypes.create_unicode_buffer(256)
    u.GetWindowTextW(ctypes.c_void_p(h), buf, 256)
    return buf.value


def _windows() -> list[tuple[int, str]]:
    """Visible top-level windows, front to back (EnumWindows goes in z-order)."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.IsWindowVisible.argtypes = [ctypes.c_void_p]
    out: list[tuple[int, str]] = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p)

    def each(h, _):
        if h and u.IsWindowVisible(h):
            out.append((h, _title(h)))
        return True

    u.EnumWindows.argtypes = [proc, ctypes.c_void_p]
    u.EnumWindows(proc(each), None)
    return out


def _key(vk: int, up: bool = False) -> None:
    import ctypes
    ctypes.windll.user32.keybd_event(vk, 0, 2 if up else 0, 0)


def _tap(vk: int, times: int = 1) -> None:
    for _ in range(times):
        _key(vk)
        _key(vk, up=True)


class _Clipboard:
    """Text in and out of the clipboard, as pc.ps1's Get-Clipboard / Set-Clipboard did."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes
        self.c = ctypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        u.OpenClipboard.argtypes = [ctypes.c_void_p]
        u.GetClipboardData.restype, u.GetClipboardData.argtypes = ctypes.c_void_p, [wintypes.UINT]
        u.SetClipboardData.restype, u.SetClipboardData.argtypes = ctypes.c_void_p, [wintypes.UINT, ctypes.c_void_p]
        u.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
        k.GlobalAlloc.restype, k.GlobalAlloc.argtypes = ctypes.c_void_p, [wintypes.UINT, ctypes.c_size_t]
        k.GlobalLock.restype, k.GlobalLock.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
        k.GlobalUnlock.argtypes = [ctypes.c_void_p]
        k.GlobalFree.argtypes = [ctypes.c_void_p]
        self.u, self.k = u, k

    def _open(self) -> None:
        for _ in range(25):  # another app may hold it for a moment
            if self.u.OpenClipboard(None):
                return
            time.sleep(0.02)
        raise OSError("the clipboard is busy")

    def get(self) -> str | None:
        if not self.u.IsClipboardFormatAvailable(13):  # CF_UNICODETEXT
            return None
        self._open()
        try:
            h = self.u.GetClipboardData(13)
            p = self.k.GlobalLock(h) if h else None
            if not p:
                return None
            try:
                return self.c.wstring_at(p)
            finally:
                self.k.GlobalUnlock(h)
        finally:
            self.u.CloseClipboard()

    def set(self, text: str) -> None:
        data = text.encode("utf-16-le") + b"\0\0"
        self._open()
        try:
            self.u.EmptyClipboard()
            h = self.k.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
            p = self.k.GlobalLock(h)
            self.c.memmove(p, data, len(data))
            self.k.GlobalUnlock(h)
            if not self.u.SetClipboardData(13, h):
                self.k.GlobalFree(h)
                raise OSError("could not set the clipboard")
        finally:
            self.u.CloseClipboard()


class _Worker(threading.Thread):
    """The one thread that acts: COM and UI Automation stay loaded here between actions."""

    def __init__(self) -> None:
        super().__init__(daemon=True, name="hands")
        self.jobs: queue.Queue = queue.Queue()
        self.uia = self.m = self.shell = None
        self.restore: tuple[float, str] | None = None  # (when, text): the clipboard to put back after a paste

    def run(self) -> None:
        import ctypes
        ctypes.windll.ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED, this thread only
        _dpi_aware_thread()
        while True:
            try:
                job = self.jobs.get(timeout=0.05 if self.restore else None)
            except queue.Empty:
                if self.restore and time.time() >= self.restore[0]:
                    try:
                        _Clipboard().set(self.restore[1])
                    except OSError:
                        pass
                    self.restore = None
                continue
            try:
                job.result = self.do(job)
            except Exception as e:  # noqa: BLE001
                job.result = f"Failed: {type(e).__name__}: {str(e)[:120]}"
            job.done.set()

    def do(self, job: _Job) -> str:
        if job.cancel.is_set():
            return ""
        action, args = job.cmd[0], job.cmd[1:]
        if action == "warm":
            if importlib.util.find_spec("comtypes") is not None:
                self._uia()
            _start_ring()
            return "warm"
        if action == "volume":
            n = int(args[1]) if len(args) > 1 else 5
            vk = {"up": 0xAF, "down": 0xAE, "mute": 0xAD}[args[0]]
            _tap(vk, 1 if args[0] == "mute" else n)
            return f"Volume: {args[0]}" + ("" if args[0] == "mute" else f" {n * 2} %")
        if action == "keys":
            if self.shell is None:
                import comtypes.client
                self.shell = comtypes.client.CreateObject("WScript.Shell", dynamic=True)
            self.shell.SendKeys(args[0])
            return f"Sent keys: {args[0]}"
        if action == "type":
            return self.type(args[0], job)
        if action == "click":
            return self.click(args[0], args[1] if len(args) > 1 else "", job)
        return f"Unknown action: {action}."

    def type(self, text: str, job: _Job) -> str:
        """Pastes through the clipboard (keeps accents and line breaks), then puts back what was there. The app reads
        the clipboard a moment after the keys, so what was there goes back 0.4 s later, from this thread, while the
        answer is already on its way (it used to wait those 0.4 s first)."""
        clip = _Clipboard()
        if self.restore:  # a paste a moment ago hasn't put the clipboard back yet: what to put back is still that
            before, self.restore = self.restore[1], None
        else:
            before = clip.get()
        clip.set(text)
        if job.cancel.is_set():
            if before is not None:
                clip.set(before)
            return ""
        _key(0x11)  # Ctrl
        _tap(0x56)  # V
        _key(0x11, up=True)
        if before is not None:
            self.restore = (time.time() + 0.4, before)
        return f"Typed into: {_front()[1]}"

    def _uia(self):
        if self.uia is None:
            import comtypes.client
            self.m = comtypes.client.GetModule("UIAutomationCore.dll")
            self.uia = comtypes.client.CreateObject(self.m.CUIAutomation, interface=self.m.IUIAutomation)
            req = self.uia.CreateCacheRequest()
            for p in (self.m.UIA_NamePropertyId, self.m.UIA_ControlTypePropertyId,
                      self.m.UIA_BoundingRectanglePropertyId, self.m.UIA_IsOffscreenPropertyId):
                req.AddProperty(p)
            self.req = req
        return self.uia

    def _condition(self, text: str):
        uia, m = self._uia(), self.m
        try:  # UIA matches the name itself (Windows 10 1809+): ignore case | substring
            name = uia.CreatePropertyConditionEx(m.UIA_NamePropertyId, text, 3)
            return uia.CreateAndCondition(uia.ControlViewCondition, name), True
        except Exception:  # noqa: BLE001 — older Windows: every control, filtered here
            return uia.ControlViewCondition, False

    def find(self, text: str, only: str = ""):
        """(element, name, control type, (cx, cy) or None, window title) of the best match, or None."""
        uia = self._uia()
        cond, by_name = self._condition(text)
        front = _front()[0]
        for hwnd, title in order_windows(_windows(), front, only):
            try:
                win = uia.ElementFromHandle(hwnd)
                arr = win.FindAllBuildCache(4, cond, self.req)  # TreeScope_Descendants
            except Exception:  # noqa: BLE001 — a window that closed or refuses UIA
                continue
            els, found = [], []
            for i in range(arr.Length):
                e = arr.GetElement(i)
                name = e.CachedName or ""
                if e.CachedIsOffscreen or (not by_name and text.lower() not in name.lower()):
                    continue
                els.append(e)
                found.append((name, e.CachedControlType))
            if (best := rank(found, text)) is not None:
                e = els[best]
                r = e.CachedBoundingRectangle
                center = ((r.left + r.right) // 2, (r.top + r.bottom) // 2) if r.right > r.left and r.bottom > r.top else None
                return e, found[best][0], found[best][1], center, title
        return None

    def click(self, text: str, only: str, job: _Job) -> str:
        t0 = time.perf_counter()
        hit = self.find(text, only)
        t1 = time.perf_counter()
        if not hit:
            print(time.strftime("%H:%M:%S"), f"hands: no '{text[:40]}' ({(t1 - t0) * 1000:.0f} ms looking)")
            return f"Nothing that says '{text}' on screen" + (f" in '{only}'" if only else "") + ". Take a screenshot and look."
        if job.cancel.is_set():  # he took over while it looked: press nothing
            return ""
        e, name, ctype, center, title = hit
        if center and settings.load().get("click_ring", True) is not False:
            _show_ring(*center)  # shows while it clicks, never before it
        how = self._press(e, center)
        t2 = time.perf_counter()
        print(time.strftime("%H:%M:%S"), f"hands: click '{name[:40]}' found in {(t1 - t0) * 1000:.0f} ms, {how} in {(t2 - t1) * 1000:.0f} ms")
        if how == "nowhere":
            return f"Found '{name}' in '{title}' but it can't be pressed and has no place on screen."
        return f"Clicked '{name}' ({TYPE_NAMES.get(ctype, 'Custom')}) in '{title}'."

    def _press(self, e, center) -> str:
        m = self.m
        try:
            p = e.GetCurrentPattern(m.UIA_InvokePatternId)
            if p:
                p.QueryInterface(m.IUIAutomationInvokePattern).Invoke()
                return "invoked"
        except Exception:  # noqa: BLE001 — no button pattern (a web element): a real click in its middle
            pass
        if not center:
            return "nowhere"
        import ctypes
        u = ctypes.windll.user32
        u.SetCursorPos(*center)
        u.mouse_event(0x0002, 0, 0, 0, 0)  # left down
        u.mouse_event(0x0004, 0, 0, 0, 0)  # left up
        return "clicked"


def _start_ring() -> "_Ring":
    global _ring
    with _lock:
        if _ring is None or not _ring.is_alive():
            _ring = _Ring()
            _ring.start()
        return _ring


def _show_ring(x: int, y: int) -> None:
    _start_ring().spots.put((x, y))


class _Ring(threading.Thread):
    """The cyan ring where the hands press, a click-through window that never takes the focus (pc.ps1's FrjPc.Ring).
    It lives on its own thread and is only moved, so nothing is compiled or created per click."""

    def __init__(self) -> None:
        super().__init__(daemon=True, name="hands-ring")
        self.spots: queue.Queue = queue.Queue()
        self.ready = threading.Event()
        self.error = ""

    def run(self) -> None:
        try:
            self._run()
        except Exception as e:  # noqa: BLE001 — no ring is no reason to stop the hands
            self.error = f"{type(e).__name__}: {e}"
            print(time.strftime("%H:%M:%S"), "hands: no click ring:", self.error[:120])
            self.ready.set()

    def _run(self) -> None:
        import ctypes
        from ctypes import wintypes as w
        u, g, k = ctypes.windll.user32, ctypes.windll.gdi32, ctypes.windll.kernel32
        _dpi_aware_thread()
        H = ctypes.c_void_p
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, H, w.UINT, w.WPARAM, w.LPARAM)

        def sig(dll, name, res, *args):
            f = getattr(dll, name)
            f.restype, f.argtypes = res, list(args)
            return f

        class PAINTSTRUCT(ctypes.Structure):
            _fields_ = [("hdc", H), ("fErase", w.BOOL), ("rcPaint", w.RECT), ("fRestore", w.BOOL),
                        ("fIncUpdate", w.BOOL), ("rgbReserved", ctypes.c_byte * 32)]

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                        ("hInstance", H), ("hIcon", H), ("hCursor", H), ("hbrBackground", H),
                        ("lpszMenuName", w.LPCWSTR), ("lpszClassName", w.LPCWSTR)]

        defproc = sig(u, "DefWindowProcW", LRESULT, H, w.UINT, w.WPARAM, w.LPARAM)
        begin = sig(u, "BeginPaint", H, H, ctypes.POINTER(PAINTSTRUCT))
        end = sig(u, "EndPaint", w.BOOL, H, ctypes.POINTER(PAINTSTRUCT))
        fill = sig(u, "FillRect", ctypes.c_int, H, ctypes.POINTER(w.RECT), H)
        brush = sig(g, "CreateSolidBrush", H, w.DWORD)
        pen = sig(g, "CreatePen", H, ctypes.c_int, ctypes.c_int, w.DWORD)
        select = sig(g, "SelectObject", H, H, H)
        stock = sig(g, "GetStockObject", H, ctypes.c_int)
        delete = sig(g, "DeleteObject", w.BOOL, H)
        ellipse = sig(g, "Ellipse", w.BOOL, H, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int)
        key, cyan = 0xFF00FF, 0 | 200 << 8 | 255 << 16  # COLORREF: magenta = see-through, RGB(0, 200, 255) = the ring

        def proc(h, msg, wp, lp):
            if msg == 0x000F:  # WM_PAINT
                ps = PAINTSTRUCT()
                dc = begin(h, ctypes.byref(ps))
                b = brush(key)
                fill(dc, ctypes.byref(w.RECT(0, 0, RING, RING)), b)
                delete(b)
                p = pen(0, 5, cyan)
                old_p, old_b = select(dc, p), select(dc, stock(5))  # NULL_BRUSH: only the outline
                ellipse(dc, 5, 5, RING - 5, RING - 5)
                select(dc, old_p)
                select(dc, old_b)
                delete(p)
                end(h, ctypes.byref(ps))
                return 0
            return defproc(h, msg, wp, lp)

        self._proc = WNDPROC(proc)  # kept alive as long as the window
        inst = sig(k, "GetModuleHandleW", H, w.LPCWSTR)(None)
        wc = WNDCLASSW(lpfnWndProc=self._proc, hInstance=inst, lpszClassName="JarvisHandsRing")
        sig(u, "RegisterClassW", w.ATOM, ctypes.POINTER(WNDCLASSW))(ctypes.byref(wc))
        ex = 0x80000 | 0x20 | 0x8 | 0x80 | 0x08000000  # layered, click-through, topmost, no taskbar, never activated
        hwnd = sig(u, "CreateWindowExW", H, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int,
                   ctypes.c_int, ctypes.c_int, H, H, H, H)(ex, "JarvisHandsRing", "", 0x80000000, 0, 0, RING, RING, None, None, inst, None)
        if not hwnd:
            raise OSError("CreateWindowExW failed")
        sig(u, "SetLayeredWindowAttributes", w.BOOL, H, w.DWORD, ctypes.c_byte, w.DWORD)(hwnd, key, 0, 1)  # LWA_COLORKEY
        place = sig(u, "SetWindowPos", w.BOOL, H, H, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT)
        show = sig(u, "ShowWindow", w.BOOL, H, ctypes.c_int)
        redraw = sig(u, "RedrawWindow", w.BOOL, H, ctypes.c_void_p, H, w.UINT)
        peek = sig(u, "PeekMessageW", w.BOOL, ctypes.POINTER(w.MSG), H, w.UINT, w.UINT, w.UINT)
        translate = sig(u, "TranslateMessage", w.BOOL, ctypes.POINTER(w.MSG))
        dispatch = sig(u, "DispatchMessageW", LRESULT, ctypes.POINTER(w.MSG))
        self.ready.set()
        msg, hide_at = w.MSG(), 0.0
        while True:
            while peek(ctypes.byref(msg), None, 0, 0, 1):  # PM_REMOVE
                translate(ctypes.byref(msg))
                dispatch(ctypes.byref(msg))
            try:
                x, y = self.spots.get(timeout=0.02 if hide_at else 0.25)
            except queue.Empty:
                pass
            else:
                # HWND_TOPMOST, SWP_NOACTIVATE | SWP_SHOWWINDOW
                place(hwnd, H(-1), x - RING // 2, y - RING // 2, RING, RING, 0x0010 | 0x0040)
                redraw(hwnd, None, None, 0x0001 | 0x0004 | 0x0100)  # invalidate, erase, update now
                hide_at = time.time() + 0.4
            if hide_at and time.time() > hide_at:
                show(hwnd, 0)  # SW_HIDE
                hide_at = 0.0


if __name__ == "__main__":
    found = [("Play my playlist", 50000), ("Play", 50020), ("Playlists", 50019), ("Display", 50000)]
    assert rank(found, "Play") == 1, "the exact text first, even if it isn't a button"
    assert rank(found, "play") == 1, "case doesn't matter"
    assert rank([("Settings", 50020), ("Settings", 50000)], "settings") == 1, "a button before a text with the same name"
    assert rank([("Open settings now", 50000), ("Settings", 50020)], "Settings") == 1
    assert rank([("Save as", 50000), ("Save", 50011)], "Sav") == 1, "same start: the shorter name"
    assert rank(found, "Pause") is None and rank(found, "  ") is None
    wins = [(1, "Chrome"), (2, ""), (3, "Spotify Premium"), (4, "Discord")]
    assert order_windows(wins, 3) == [(3, "Spotify Premium"), (1, "Chrome"), (4, "Discord")], "the window in front first"
    assert order_windows(wins, 3, "chrome") == [(1, "Chrome")], "only the windows he named"
    assert order_windows(wins, 99) == [(1, "Chrome"), (3, "Spotify Premium"), (4, "Discord")]
    if sys.platform == "win32":
        print("fast click and keys:", available("click"), "(needs comtypes)")
        if available("click"):
            t0 = time.perf_counter()
            assert run(["click", "zz-no-such-button-zz"]).startswith("Nothing that says"), "UIA looked and found nothing"
            print(f"UIA ready and every window searched in {(time.perf_counter() - t0) * 1000:.0f} ms")
        clip = _Clipboard()
        try:
            before = clip.get()
            clip.set("JARVIS ñandú ✓\nline 2")
            assert clip.get() == "JARVIS ñandú ✓\nline 2", "the clipboard keeps accents and line breaks"
            if before is not None:
                clip.set(before)
        except OSError as e:  # a session with no clipboard (a CI service): the paste can't be tested here
            print("clipboard skipped:", e)
        _show_ring(200, 200)
        _ring.ready.wait(5)
        time.sleep(0.6)
        assert _ring.is_alive() and not _ring.error, f"the click ring failed: {_ring.error}"
        print("ring ok")
    print("ok")
