"""Esc twice = stop. And while the copilot's hands act, the mouse moving = he took over.

One small thread polls the keyboard (GetAsyncKeyState, no hook, no admin) about 25 times a second:
- Esc pressed twice within 0.6 s: the copilot turns off (hands and screen watching), and if JARVIS is talking or
  working on an answer, the whole answer stops too (the same as cutting him off with a gesture). With no copilot and
  JARVIS idle, a double Esc in a game does nothing to him.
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


def on_double(stop_all, busy) -> None:
    from . import copilot
    copilot.hold("Esc twice")  # first: an action in flight is cut where it is
    if busy():
        print(time.strftime("%H:%M:%S"), "stopkeys: Esc twice, stopping the answer")
        stop_all()
    if copilot.active():  # after stop_all, so it doesn't cut the "I'll stop watching"
        print(time.strftime("%H:%M:%S"), "stopkeys: Esc twice, copilot off")
        copilot._session.finish()


def watch(stop_all, busy) -> None:
    """Runs forever in a daemon thread. stop_all() cuts the answer; busy() says whether there is one to cut."""
    if sys.platform != "win32":
        return
    from . import copilot
    esc = Double()
    while True:
        try:
            if esc.feed(_esc_down(), time.time()):
                on_double(stop_all, busy)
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
    from . import copilot
    done = []

    class _Watching:
        running, acting_until, hold_until = True, 0.0, 0.0

        def finish(self):
            done.append("off")

    copilot._session = _Watching()
    on_double(lambda: done.append("cut"), lambda: True)
    assert done == ["cut", "off"], done
    copilot._session = None
    on_double(lambda: done.append("cut"), lambda: False)
    assert done == ["cut", "off"], done
    print("stopkeys ok")
