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
import re
import sys
import threading
import time
from typing import Callable

from . import settings

FAST = {"click", "closewin", "window", "tab", "controls", "at", "keys", "type", "volume"}
NEEDS_COM = {"click", "controls", "at", "keys"}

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


_LETTER = re.compile(r"^[A-Ha-h][.)]\s+")  # "B. sits": an answer's letter

_ONLY_LETTER = re.compile(r"^\s*(?:choice |option |opci[oó]n )?([A-H])[.)]?\s*$", re.I)

# what a click by position never presses, whatever Gemini thinks is there: send, delete, pay, close, log out
RISKY = re.compile(r"\b(send|enviar|submit|delete|eliminar|borrar|remove|quitar|vaciar|empty|trash|papelera|pay|pagar|buy|comprar|purchase|checkout|order now"
                   r"|transfer\w*|publish|publicar|post|tweet|close|cerrar|log ?out|sign ?out|uninstall|desinstalar|format\w*|shut ?down|apagar|restart|reiniciar)\b", re.I)


def fits(name: str, ctype: int, text: str, front: bool) -> bool:
    """Behind the window in front, only a button that starts with the text, or that exact text: "Check" once pressed "To
    learn more about these conventions, check out..." in another window."""
    n, t = name.strip().lower(), text.strip().lower()
    if front and ctype not in ACTIONABLE and len(n) > len(t) + 60:  # a paragraph that happens to say "Check"
        return False
    return front or n == t or (ctype in ACTIONABLE and (n.startswith(t) or _LETTER.sub("", n).startswith(t)))


_BROWSER = re.compile(r"(google chrome|microsoft edge|mozilla firefox|brave|opera)\b[^-–—]*$", re.I)


_TABBED = re.compile(_BROWSER.pattern + r"|\b(notepad|bloc de notas)$", re.I)  # Ctrl+W closes one tab there


def named(title: str, app: str) -> bool:
    """Is this window's title that app's? "Claude Duet" (a Chrome app), "notes.txt - Notepad", "Trello - My albums". Never a
    longer name ("Claude" is not "Claude Duet") nor a web page about it ("Discord - Google Chrome")."""
    t, a = title.replace("\u200b", "").strip().lower(), app.strip().lower()
    parts = re.split(r"\s[-–—]\s", t)
    if t == a or (len(parts) > 1 and re.search(rf"(^|\s){re.escape(a)}$", parts[-1])):
        return True
    return len(parts) > 1 and parts[0] == a and not _BROWSER.search(t)


# a key or a password in sight: the copilot sends no picture meanwhile (what it sees goes to Google)
SECRET = re.compile(r"\.(key|pem|pfx|p12|ppk|kdbx)\b|(^|[\s\\/])\.env\b|\bapi[ _-]?keys?\b|\bcontraseñas?\b|\bpasswords?\b", re.I)


def secret_open() -> str:
    """The title of an open (not minimized) window that shows a key or a password, "" if there is none."""
    import ctypes
    return next((t for h, t in _windows() if SECRET.search(t) and not ctypes.windll.user32.IsIconic(ctypes.c_void_p(h))), "")


def pick_tab(names: list[str], said: str) -> int | None:
    """Which tab he means: "ElevenLabs" -> "elevenlabs.key. Unmodified.", "plan películas" -> "plan-peliculas-navidad.md"."""
    import unicodedata

    def flat(t: str) -> str:
        return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode())
    want, tabs = flat(said), [flat(re.sub(r"\. (un)?modified\.$", "", n, flags=re.I)) for n in names]
    if len(want) < 3:
        return None
    return next((i for test in (str.__eq__, str.startswith, str.__contains__) for i, t in enumerate(tabs) if test(t, want)), None)


def away(r: tuple[int, int, int, int], x: int, y: int) -> float:
    """Pixels from a point to a rectangle (left, top, right, bottom): 0 inside it."""
    return (max(r[0] - x, 0, x - r[2]) ** 2 + max(r[1] - y, 0, y - r[3]) ** 2) ** 0.5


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
    """Visible top-level windows, front to back (EnumWindows goes in z-order). Not the desktop ("Program Manager"):
    UIA hangs 10 s on it here, so every text that wasn't on screen took 10 s to say so. Its icons open with open_app."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.IsWindowVisible.argtypes = [ctypes.c_void_p]
    u.GetShellWindow.restype = ctypes.c_void_p
    desktop = u.GetShellWindow()
    out: list[tuple[int, str]] = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p)

    def each(h, _):
        if h and h != desktop and u.IsWindowVisible(h):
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
        self.missed = (0.0, 0, 0)  # when and where a click by position found nothing to press
        self.pressable, self.listed = None, (0.0, [])  # what counts as a control; the last numbered list and when
        self.did: tuple | None = None  # the last click with its follow-ups that worked, and when
        self.seen: set = set()  # the page as he last read it
        self.last_win, self.doc = 0, None  # where the last click landed: the window and the page inside it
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
        if action == "click" and re.fullmatch(r"#\d+", args[0].strip()):
            return self.number(int(args[0].strip()[1:]), job)
        if action == "click":
            return self.clicks(args[0], args[1] if len(args) > 1 else "", args[2:], job)
        if action == "closewin":
            wins = [w for w in _windows() if named(w[1], args[0])]
            return self.close(wins, job) if wins else ""
        if action == "tab":
            return self.tab(args[0], job)
        if action == "window":
            if len(args) > 2:
                return self.close_named(args[2], job)
            return self.window(args[0], job, int(args[1]) if len(args) > 1 else 1)
        if action == "controls":
            return self.near(int(args[0]), int(args[1])) or "No named control around there: it's a picture or a canvas, use click_at."
        if action == "at":
            return self.at(int(args[0]), int(args[1]), args[2], job)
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

    def find(self, text: str, only: str = "", hwnd: int = 0):
        """(element, name, control type, (cx, cy) or None, window title) of the best match, or None. hwnd: only in that window."""
        uia = self._uia()
        cond, by_name = self._condition(text)
        front = _front()[0]
        for hwnd, title in [(hwnd, _title(hwnd))] if hwnd else order_windows(_windows(), front, only):
            try:
                win = uia.ElementFromHandle(hwnd)
                arr = win.FindAllBuildCache(4, cond, self.req)  # TreeScope_Descendants
            except Exception:  # noqa: BLE001 — a window that closed or refuses UIA
                continue
            els, found = [], []
            for i in range(arr.Length):
                e = arr.GetElement(i)
                name = e.CachedName or ""
                if e.CachedIsOffscreen or (not by_name and text.lower() not in name.lower()) or not fits(name, e.CachedControlType, text, hwnd == front):
                    continue
                els.append(e)
                found.append((name, e.CachedControlType))
            if (best := rank(found, text)) is not None:
                e = els[best]
                r = e.CachedBoundingRectangle
                center = ((r.left + r.right) // 2, (r.top + r.bottom) // 2) if r.right > r.left and r.bottom > r.top else None
                self.last_win = hwnd
                return e, found[best][0], found[best][1], center, title
        return None

    def buttons(self) -> str:
        """The buttons of the page he last clicked in: after a miss Gemini reads the real ones instead of guessing again."""
        uia, m = self._uia(), self.m
        try:
            page = self._page_el()  # the web page, without the browser's own
            arr = (page or uia.ElementFromHandle(self.last_win or _front()[0])).FindAllBuildCache(4, uia.CreatePropertyCondition(m.UIA_ControlTypePropertyId, 50000), self.req)
            names = [(e.CachedName or "")[:60] for e in map(arr.GetElement, range(min(arr.Length, 60))) if not e.CachedIsOffscreen]
        except Exception:  # noqa: BLE001 — no list is no reason to fail
            return ""
        names = list(dict.fromkeys(n for n in names if n))[:15]
        return " Buttons there now: " + " | ".join(names) + "." if names else ""

    def at(self, x: int, y: int, what: str, job: _Job) -> str:
        """A click on a point of the screen (0-1000 across and down, of the main monitor: what the copilot sees), for what
        has no text: an icon, a square of a board, a canvas. It looks at what is under the point first."""
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        px = min(u.GetSystemMetrics(0) - 1, x * u.GetSystemMetrics(0) // 1000)
        py = min(u.GetSystemMetrics(1) - 1, y * u.GetSystemMetrics(1) // 1000)
        uia, names, kinds, e = self._uia(), [], set(), None
        try:
            e = up = uia.ElementFromPoint(wintypes.POINT(px, py))
            for _ in range(4):  # the icon, then the button it's in
                if not up or up.CurrentControlType in (50030, 50032, 50033):  # the page, the window
                    break
                names.append((up.CurrentName or "").strip())
                kinds.add(up.CurrentControlType)
                up = uia.ControlViewWalker.GetParentElement(up)
        except Exception:  # noqa: BLE001 — nothing readable there (a game, a canvas): the picture is all there is
            pass
        names = [n for n in names if n and len(n) <= 60]
        # it landed on nothing to press (the desktop, a pane) with real controls next to it: he missed. A canvas has none near
        sure = time.time() - self.missed[0] < 20 and abs(px - self.missed[1]) + abs(py - self.missed[2]) < 40  # he insists: it's a drawing
        if not sure and not kinds & (ACTIONABLE | {50002, 50003, 50004, 50007, 50013, 50024}) and (close := self.near(x, y, 170)):
            self.missed = (time.time(), px, py)
            print(time.strftime("%H:%M:%S"), f"hands: '{what[:40]}' missed at {px},{py}, gave him the controls near it")
            return "NOT PRESSED: there is nothing to press at that point. " + close + "\nOnly if it's a drawing or a canvas: click_at the same point again."
        if bad := next((n for n in [what, *names] if RISKY.search(n)), ""):
            print(time.strftime("%H:%M:%S"), f"hands: not pressing '{bad[:40]}' by position")
            return f"NEEDS HIS YES: that point is '{bad}'. Not pressed: tell him to press it himself."
        if job.cancel.is_set():
            return ""
        if settings.load().get("click_ring", True) is not False:
            _show_ring(px, py)
        u.SetCursorPos(px, py)
        u.mouse_event(0x0002, 0, 0, 0, 0)  # left down
        u.mouse_event(0x0004, 0, 0, 0, 0)  # left up
        print(time.strftime("%H:%M:%S"), f"hands: click at {px},{py} for '{what[:40]}', on '{(names or ['?'])[0][:40]}'")
        return f"Clicked at ({x}, {y})" + (f", on '{names[0]}'" if names else "") + ". Look at the screen to see if it did what you wanted."

    def close(self, wins: list[tuple[int, str]], job: _Job) -> str:
        """Asks these windows to close, as their X does: an app with something unsaved can still ask him. Never by force."""
        import ctypes
        u = ctypes.windll.user32
        if job.cancel.is_set():
            return ""
        for h, _ in wins:
            u.PostMessageW(ctypes.c_void_p(h), 0x0010, None, None)  # WM_CLOSE
        until = time.time() + 2.5
        while (left := [t for h, t in wins if u.IsWindowVisible(ctypes.c_void_p(h))]) and time.time() < until:
            time.sleep(0.05)
        print(time.strftime("%H:%M:%S"), f"hands: close {[t[:40] for _, t in wins]}", "still open" if left else "closed")
        return f"Still open: '{left[0]}'. It may be asking him something (to save?): look at the screen." if left else f"Closed '{wins[0][1]}'."

    def top(self) -> tuple[int, str] | None:
        """The window he is looking at (never JARVIS's own)."""
        import ctypes
        u, dwm, H = ctypes.windll.user32, ctypes.windll.dwmapi, ctypes.c_void_p

        def real(h: int) -> bool:  # not minimized, not one of Windows' invisible ones
            hidden = ctypes.c_int(0)
            dwm.DwmGetWindowAttribute(H(h), 14, ctypes.byref(hidden), 4)  # DWMWA_CLOAKED
            return not hidden.value and not u.IsIconic(H(h))
        return next((w for w in order_windows(_windows(), _front()[0]) if w[1] != "J.A.R.V.I.S." and real(w[0])), None)

    def tab(self, said: str, job: _Job, win: tuple[int, str] | None = None) -> str:
        """Goes to the tab he names in the window he is looking at (Notepad, Chrome...). "" if it has none like that."""
        win = win or self.top()
        if not win or job.cancel.is_set():
            return ""
        arr = self._uia().ElementFromHandle(win[0]).FindAllBuildCache(4, self.uia.CreatePropertyCondition(self.m.UIA_ControlTypePropertyId, 50019), self.req)
        names = [arr.GetElement(i).CachedName or "" for i in range(arr.Length)]
        i = pick_tab(names, said)
        if i is None:
            return ""
        e = arr.GetElement(i)
        try:
            e.GetCurrentPattern(10010).QueryInterface(self.m.IUIAutomationSelectionItemPattern).Select()
        except Exception:  # noqa: BLE001 — it doesn't offer "select": a real click, if it's in sight
            r = e.CurrentBoundingRectangle
            if e.CurrentIsOffscreen or r.right <= r.left or self._press(e, ((r.left + r.right) // 2, (r.top + r.bottom) // 2)) == "nowhere":
                return f"Failed: the tab '{names[i]}' is there but can't be pressed."
        name = re.sub(r"\. (un)?modified\.$", "", names[i], flags=re.I)
        print(time.strftime("%H:%M:%S"), f"hands: tab '{name[:50]}'")
        return f"Went to the tab '{name}'."

    def close_named(self, said: str, job: _Job) -> str:
        """Closes the tab he names, not the one he is on, and leaves him where he was."""
        win = self.top()
        if not win or job.cancel.is_set():
            return "Nothing that says a window: none is open in front."
        uia, m = self._uia(), self.m
        kind = lambda t: uia.CreatePropertyCondition(m.UIA_ControlTypePropertyId, t)  # noqa: E731
        pick = lambda e: e.GetCurrentPattern(10010).QueryInterface(m.IUIAutomationSelectionItemPattern)  # noqa: E731

        def tabs() -> list:  # the window's own, not a page's
            arr = uia.ElementFromHandle(win[0]).FindAllBuildCache(4, kind(50019), self.req)
            return [e for e in map(arr.GetElement, range(arr.Length)) if self._doc_of(e) is None]

        def selected(e) -> bool:
            try:
                return bool(pick(e).CurrentIsSelected)
            except Exception:  # noqa: BLE001 — a tab on its way out offers nothing
                return False
        els = tabs()
        names = [e.CachedName or "" for e in els]
        i = pick_tab(names, said)
        if i is None:
            return f"NOT CLOSED: no tab says '{said}'. The tabs there: " + " | ".join(n[:60] for n in names[:25]) + ". Call again with tab = the one he means."
        now = next((k for k, e in enumerate(els) if selected(e)), i)
        try:
            pick(els[i]).Select()
            until, button = time.time() + 1.5, None
            while not (button := els[i].FindFirst(4, kind(50000))) and time.time() < until:  # Chrome shows the X only on the tab in front
                time.sleep(0.05)
            if not button or self._press(button, None) != "invoked":
                return f"NOT CLOSED: the tab '{names[i][:60]}' has no X to press."
        except Exception as e:  # noqa: BLE001 — the tab went away or doesn't offer it
            return f"Failed: {type(e).__name__} closing the tab '{names[i][:60]}'. Look at the screen."
        print(time.strftime("%H:%M:%S"), f"hands: closed the tab '{names[i][:50]}'")
        if now != i:  # back to where he was, once the closed one is really gone (before, the browser moved him again)
            until = time.time() + 1.5
            while time.time() < until:
                left = tabs()
                if len(left) < len(els):
                    try:
                        back = left[now - (now > i)]
                        if selected(back):
                            break
                        pick(back).Select()
                    except Exception:  # noqa: BLE001 — the bar is still moving
                        pass
                time.sleep(0.1)
        return f"Closed the tab '{names[i][:80]}'."

    def window(self, what: str, job: _Job, times: int = 1) -> str:
        """minimize, maximize, close or close_tab (as many as `times`) for the window he is looking at."""
        import ctypes
        u, H = ctypes.windll.user32, ctypes.c_void_p
        win, front = self.top(), _front()[0]
        if not win or job.cancel.is_set():
            return "Nothing that says a window: none is open in front."
        h, title = win
        if what == "close" or (what == "close_tab" and not _TABBED.search(title.replace("\u200b", ""))):  # an app has no tabs to him
            return self.close([win], job)
        if what == "close_tab":
            if h != front:
                u.SetForegroundWindow(H(h))
                time.sleep(0.15)
                if _front()[0] != h:  # Windows only lets the program with the last key do it: an empty one (F24)
                    _tap(0x87)
                    u.SetForegroundWindow(H(h))
                    time.sleep(0.15)
            done = 0
            while done < times and _front()[0] == h and not job.cancel.is_set():  # the last one takes the window with it
                _key(0x11)  # Ctrl
                _tap(0x57)  # W
                _key(0x11, up=True)
                done += 1
                time.sleep(0.2)
            if not done:
                return f"Failed: '{title}' didn't come to the front, no tab was closed."
            print(time.strftime("%H:%M:%S"), f"hands: closed {done} tab(s), from '{title[:50]}'")
            return f"Closed {done} tab(s), from '{title}'."
        else:
            u.ShowWindowAsync(H(h), {"minimize": 6, "maximize": 3}[what])
        print(time.strftime("%H:%M:%S"), f"hands: {what} '{title[:50]}'")
        return f"Done: {what} '{title}'."

    def controls(self) -> list[tuple]:
        """(element, name, control type, rectangle, on the desktop) of what can be pressed and is really in sight on the main
        monitor: the three windows on top, the taskbar and the desktop's icons (from their own list: "Program Manager" hangs)."""
        import ctypes
        from ctypes import wintypes
        u, uia, m = ctypes.windll.user32, self._uia(), self.m
        find, at, root = u.FindWindowExW, u.WindowFromPoint, u.GetAncestor
        find.restype = at.restype = root.restype = ctypes.c_void_p
        find.argtypes, at.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p], [wintypes.POINT]
        root.argtypes = [ctypes.c_void_p, wintypes.UINT]
        if self.pressable is None:
            self.pressable = uia.CreatePropertyCondition(m.UIA_ControlTypePropertyId, 50007)  # a list's item
            for t in ACTIONABLE | {50002, 50003, 50004, 50013, 50024}:  # check box, combo box, field, radio, tree item
                self.pressable = uia.CreateOrCondition(self.pressable, uia.CreatePropertyCondition(m.UIA_ControlTypePropertyId, t))
        places = [(h, False) for h, title in _windows() if title and title != "J.A.R.V.I.S."][:3] + [(find(None, None, "Shell_TrayWnd", None), False)]
        for cls in ("Progman", "WorkerW"):
            top = None
            while top := find(None, top, cls, None):
                if view := find(top, None, "SHELLDLL_DefView", None):
                    places.append((find(view, None, "SysListView32", None), True))
        w, h, out = u.GetSystemMetrics(0), u.GetSystemMetrics(1), []
        for hwnd, desk in places:
            if not hwnd:
                continue
            try:
                arr = uia.ElementFromHandle(hwnd).FindAllBuildCache(4, self.pressable, self.req)
                for e in map(arr.GetElement, range(min(arr.Length, 1500))):
                    r, name = e.CachedBoundingRectangle, (e.CachedName or "").strip()
                    cx, cy = (r.left + r.right) // 2, (r.top + r.bottom) // 2
                    if (name and not e.CachedIsOffscreen and r.right > r.left and r.bottom > r.top and 0 <= cx < w and 0 <= cy < h
                            and root(at(wintypes.POINT(cx, cy)), 2) == root(hwnd, 2)):  # not under another window
                        out.append((e, name, e.CachedControlType, (r.left, r.top, r.right, r.bottom), desk))
            except Exception:  # noqa: BLE001 — a window that closed or refuses UIA
                continue
        return out

    def near(self, x: int, y: int, within: int = 0) -> str:
        """The 30 controls closest to a point (0-1000), numbered for click "#N". within: only up to that many pixels away."""
        import ctypes
        u = ctypes.windll.user32
        w, h = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        px, py = x * w // 1000, y * h // 1000
        found = sorted(((away(c[3], px, py), i, c) for i, c in enumerate(self.controls())), key=lambda t: t[:2])
        found = [c for d, _, c in found if not within or d <= within][:30]
        if not found:
            return ""
        self.listed = (time.time(), found)
        return "Controls there, nearest first (y, x of the middle). Press the right one with click and its number, e.g. text \"#1\":\n" + "\n".join(
            f"#{i} {c[1][:60]} ({'desktop icon' if c[4] else TYPE_NAMES.get(c[2], 'Item')}) at {(c[3][1] + c[3][3]) * 500 // h}, {(c[3][0] + c[3][2]) * 500 // w}"
            for i, c in enumerate(found, 1))

    def number(self, n: int, job: _Job) -> str:
        """Presses control #n of the last list, where it is now. A desktop icon opens (double click)."""
        when, found = self.listed
        if not 1 <= n <= len(found) or time.time() - when > 60:
            return "Nothing that says that number: the list is old or shorter. Ask for controls again."
        e, name, ctype, _, desk = found[n - 1]
        # closing is allowed here: the name is the real one, not what he thinks he sees
        if (bad := RISKY.search(name)) and bad[0].lower() not in ("close", "cerrar"):
            return f"NEEDS HIS YES: that is '{name}'. Not pressed: tell him to press it himself."
        try:
            r = e.CurrentBoundingRectangle
            if e.CurrentName.strip() != name or r.right <= r.left or not e.CurrentIsEnabled:
                raise ValueError
        except Exception:  # noqa: BLE001 — it's gone, changed or greyed out
            return f"Nothing that says '{name}' can be pressed now: the screen changed. Ask for controls again."
        if job.cancel.is_set():
            return ""
        center = ((r.left + r.right) // 2, (r.top + r.bottom) // 2)
        if settings.load().get("click_ring", True) is not False:
            _show_ring(*center)
        if desk:
            import ctypes
            u = ctypes.windll.user32
            u.SetCursorPos(*center)
            for flag in (0x0002, 0x0004, 0x0002, 0x0004):  # left down, up, twice
                u.mouse_event(flag, 0, 0, 0, 0)
            how = "double click"
        else:
            how = self._press(e, center)
        self.listed = (0.0, [])  # the screen is another one now
        print(time.strftime("%H:%M:%S"), f"hands: click #{n} '{name[:40]}' at {center[0]},{center[1]}, {how}")
        return f"Clicked '{name}'" + (" (opened it)" if desk else "") + "."

    def _doc_of(self, e):
        """The page a control is in, going up from it: an app like Claude has several, and the window's first one was empty."""
        walk = self.uia.ControlViewWalker
        try:
            for _ in range(60):
                e = walk.GetParentElement(e)
                if not e:
                    return None
                if e.CurrentControlType == 50030:
                    return e
        except Exception:  # noqa: BLE001 — it went away while climbing
            pass
        return None

    def _page_el(self):
        """That page if it's still there, else the first one of the window."""
        try:
            if self.doc and self.doc.CurrentControlType == 50030:
                return self.doc
        except Exception:  # noqa: BLE001 — another page took its place
            pass
        uia = self._uia()
        win = uia.ElementFromHandle(self.last_win or _front()[0])
        return win.FindFirst(4, uia.CreatePropertyCondition(self.m.UIA_ControlTypePropertyId, 50030)) or None

    def page(self) -> str:
        """The text of the web page he last clicked in, in reading order ("" in an app with no page): Gemini goes on from
        it instead of guessing what the next screen says."""
        uia, m = self._uia(), self.m
        try:
            kind = lambda t: uia.CreatePropertyCondition(m.UIA_ControlTypePropertyId, t)  # noqa: E731
            doc = self._page_el()
            arr = doc.FindAllBuildCache(4, uia.CreateOrCondition(kind(50006), uia.CreateOrCondition(kind(50020), kind(50000))), self.req)
            names = []
            for e in map(arr.GetElement, range(min(arr.Length, 300))):
                if e.CachedIsOffscreen:
                    continue
                r = e.CachedBoundingRectangle
                if e.CachedControlType != 50006:
                    names.append((e.CachedName or "").strip())
                elif r.bottom - r.top > 80:  # a graph, not an icon: the text alone isn't enough
                    names.append("[picture: look at the screen] " + (e.CachedName or "").strip())
        except Exception:  # noqa: BLE001 — no page: he still sees the screen
            return ""
        return "\n".join(dict.fromkeys(n for n in names if n))[:2500]

    def clicks(self, text: str, only: str, then: list[str], job: _Job) -> str:
        """The click, whatever comes right after it in the same window (each button gets a moment to appear or wake up), and
        what the page says at the end: one call instead of one per button."""
        same = (text, only, tuple(then))
        if then and self.did and self.did[0] == same and time.time() - self.did[1] < 15 and not self.find(then[0], hwnd=self.last_win):
            # Gemini sent it again: its buttons are gone, and waiting 2.5 s for each repeat was the slowest part of a task
            print(time.strftime("%H:%M:%S"), f"hands: '{text[:40]}' again, already done")
            return f"ALREADY DONE: '{text}' and {', '.join(then)} worked the first time. Don't repeat it, press what comes next." + self.buttons()
        self.did = None
        said = self.click(text, only, job)
        if not said.startswith("Clicked"):
            return said
        home, done = self.last_win, [said]
        for label in then:
            until = time.time() + 2.5
            while not job.cancel.is_set():
                hit = self.find(label, hwnd=home)
                if hit and fits(hit[1], hit[2], label, False) and hit[0].CurrentIsEnabled:
                    self._press(hit[0], hit[3])
                    print(time.strftime("%H:%M:%S"), f"hands: then '{hit[1][:40]}'")
                    done.append(f"Then pressed '{hit[1]}'.")
                    break
                if time.time() > until:
                    done.append(f"But there was no '{label}' to press.")
                    break
                time.sleep(0.1)
            if job.cancel.is_set():
                return ""
            if done[-1].startswith("But"):
                break
        time.sleep(0.35)  # the page changes first
        page = self.page()
        if not done[-1].startswith("But"):
            self.did = (same, time.time())
        before, self.seen = self.seen, set(page.split("\n"))
        new = [n for n in page.split("\n") if n not in before]
        appeared = f"\nWhat just appeared: {' | '.join(new)}" if new and len(new) <= len(self.seen) // 2 else ""  # not a whole new page
        return " ".join(done) + (f"\nOn the page now:\n{page}{appeared}" if page else "")

    def click(self, text: str, only: str, job: _Job) -> str:
        t0 = time.perf_counter()
        if letter := _ONLY_LETTER.match(text):  # "B", "Choice B": the option that starts with it, never any text with a b in it
            hit = self.find(letter[1] + ". ", only) or self.find(letter[1] + ") ", only) or self.find(text, only)
            if hit and not (hit[1].strip().lower() == text.strip().lower() or hit[1].strip()[:2].lower() in (letter[1].lower() + ".", letter[1].lower() + ")")):
                hit = None
        else:
            hit = self.find(text, only)
        if not hit and (rest := _LETTER.sub("", text.strip())) != text.strip():  # the right answer with the wrong letter
            hit = self.find(rest, only)
            if hit and not _LETTER.sub("", hit[1].strip()).lower().startswith(rest.lower()):  # "8" is not "48"
                hit = None
        t1 = time.perf_counter()
        if not hit:
            print(time.strftime("%H:%M:%S"), f"hands: no '{text[:40]}' ({(t1 - t0) * 1000:.0f} ms looking)")
            return f"Nothing that says '{text}' on screen" + (f" in '{only}'" if only else "") + "." + self.buttons()
        if job.cancel.is_set():  # he took over while it looked: press nothing
            return ""
        e, name, ctype, center, title = hit
        self.doc = self._doc_of(e)
        if not e.CurrentIsEnabled:
            print(time.strftime("%H:%M:%S"), f"hands: '{name[:40]}' is greyed out")
            return f"'{name}' is greyed out, it can't be pressed yet: something has to be picked or filled in first." + self.buttons()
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
    assert all(RISKY.search(t) for t in ("Enviar", "Delete file", "Pagar ahora", "Cerrar")) and not any(RISKY.search(t) for t in ("e4", "Settings", "Lápiz", "Posts"))
    assert _ONLY_LETTER.match("Choice B")[1] == "B" and _ONLY_LETTER.match("c.")[1] == "c" and not _ONLY_LETTER.match("Check")
    assert not fits("Los clics también funcionaron: marcar, Check y Next tardaron 0,42 s en total, falta probarlo", 50020, "Check", True)
    assert fits("Check", 50000, "check", False) and fits("B. sits", 50000, "sits", False)
    assert not fits("To learn more, check out this page", 50020, "Check", False) and fits("Learn more", 50005, "more", True)
    assert named("Claude Duet", "claude duet") and not named("Claude Duet", "Claude") and named("Claude", "claude")
    assert named("Bugatti - Google Chrome", "chrome") and not named("Discord - Google Chrome", "Discord") and named("Trello - Mis álbumes", "Trello")
    assert named("notas.txt - Notepad", "Notepad") and _BROWSER.search("x - Google Chrome") and not _BROWSER.search("Trello")
    tabs = [".env.local. Unmodified.", "elevenlabs.key. Unmodified.", "peliculas-navidad.md. Unmodified.", "plan-peliculas-navidad.md. Modified."]
    assert [pick_tab(tabs, t) for t in ("ElevenLabs", "eleven labs", "Plan Películas", "películas navidad", "Spotify", "a")] == [1, 1, 3, 2, None, None]
    assert all(SECRET.search(t) for t in ("elevenlabs.key - Notepad", ".env.local - Notepad", "API keys | ElevenLabs - Google Chrome"))
    assert not any(SECRET.search(t) for t in ("plan-peliculas-navidad.md - Notepad", "Claude", "Trello", "Monkey - Google Chrome"))
    assert all(_TABBED.search(t) for t in ("debug.log - Notepad", "x - Google Chrome")) and not any(_TABBED.search(t) for t in ("Trello", "Claude Duet"))
    assert away((94, 353, 188, 423), 240, 353) == 52 and away((0, 0, 10, 10), 5, 5) == 0 and away((0, 0, 10, 10), 13, 14) == 5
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
