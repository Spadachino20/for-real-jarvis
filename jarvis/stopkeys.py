"""Esc twice = stop. And while the copilot's hands act, the mouse moving = he took over.

One small thread polls the keyboard (GetAsyncKeyState, no hook, no admin) about 25 times a second:
- Esc pressed twice within 0.6 s: the copilot's hands stop at once, and if JARVIS is talking or working on an
  answer, the whole answer stops too (the same as cutting him off with a gesture). When JARVIS is idle, a
  double Esc in a game does nothing to him.
- while the hands are acting, the cursor leaving where they put it stops them (jarvis/copilot.py check_mouse).

Settings: "esc_stop": false turns it off.
"""
from __future__ import annotations

import sys
import time

VK_ESCAPE = 0x1B
WINDOW = 0.6  # seconds between the two presses


class Double:
    """Pure logic, testable anywhere: feed it the key state every poll, it says when a double press lands."""

    def __init__(self, window: float = WINDOW) -> None:
        self.window, self.down, self.last = window, False, None

    def feed(self, pressed: bool, now: float) -> bool:
        fired = False
        if pressed and not self.down:  # a new press (key going down)
            if self.last is not None and now - self.last <= self.window:
                fired, self.last = True, None
            else:
                self.last = now
        self.down = pressed
        return fired


def _esc_down() -> bool:
    import ctypes
    return bool(ctypes.windll.user32.GetAsyncKeyState(VK_ESCAPE) & 0x8000)


def watch(stop_all, busy) -> None:
    """Runs forever in a daemon thread. stop_all() cuts the answer; busy() says whether there is one to cut."""
    if sys.platform != "win32":
        return
    from . import copilot
    esc = Double()
    while True:
        try:
            if esc.feed(_esc_down(), time.time()):
                stopped = copilot.hold("Esc twice")
                if busy():
                    print(time.strftime("%H:%M:%S"), "stopkeys: Esc twice, stopping the answer")
                    stop_all()
                elif stopped:
                    print(time.strftime("%H:%M:%S"), "stopkeys: Esc twice, hands stopped")
            copilot.check_mouse()
        except Exception as e:  # noqa: BLE001  (never let the watcher die)
            print("stopkeys:", type(e).__name__, e)
            time.sleep(1)
        time.sleep(0.04)


if __name__ == "__main__":
    d = Double()
    assert not d.feed(True, 0.0) and not d.feed(True, 0.1)  # holding the key is one press
    assert not d.feed(False, 0.2) and d.feed(True, 0.5)  # second press in time
    assert not d.feed(False, 0.6) and not d.feed(True, 0.7)  # a third press starts over
    assert not d.feed(False, 0.8) and not d.feed(True, 2.0)  # too slow
    assert not d.feed(False, 2.1) and d.feed(True, 2.4)
    print("stopkeys ok")
