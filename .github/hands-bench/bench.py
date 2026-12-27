"""Hands benchmark on a Windows VM (GitHub's windows runner): the old way (pc.ps1, a new PowerShell per action)
against the new one (jarvis/hands_win.py, in-process), on a test window and on a browser page with many links.
Every timed action is checked: the click must land, the text must appear. Prints a table (and adds it to the
job summary). Run from the repo root: python .github/hands-bench/bench.py
"""
from __future__ import annotations

import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from jarvis import hands_win  # noqa: E402

PC = ROOT / "skills" / "jarvis-pc" / "pc.ps1"
# "before": main's pc.ps1 (the workflow writes it next to this branch's, so both find data\ and settings the same way)
PC_MAIN = Path(os.environ.get("BENCH_PC_MAIN") or PC)
LOG = Path(tempfile.gettempdir()) / "hands-bench.log"
RUNS = int(os.environ.get("BENCH_RUNS", "5"))
rows: list[tuple[str, ...]] = []
seen: set = set()


def _ps(script: Path, cmd) -> tuple[float, str]:
    t0 = time.perf_counter()
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), *cmd],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    out = r.stdout.strip()
    if script == PC and PC_MAIN != PC:  # this branch's answer is only the one line the agent should read
        assert "WARNING" not in out and not out.splitlines()[0:1] == ["True"], f"junk in pc.ps1's answer: {out!r}"
    if (script, cmd[0]) not in seen:  # the whole answer once: it's what the agent reads
        seen.add((script, cmd[0]))
        print(f"  [{script.name} {cmd[0]} answered] {out!r}" + (f" stderr: {r.stderr.strip()[:300]!r}" if r.stderr.strip() else ""))
    return (time.perf_counter() - t0) * 1000, out


def old(*cmd: str) -> tuple[float, str]:
    return _ps(PC_MAIN, cmd)


def agent(*cmd: str) -> tuple[float, str]:
    return _ps(PC, cmd)


def new(*cmd: str) -> tuple[float, str]:
    t0 = time.perf_counter()
    out = hands_win.run(list(cmd), timeout=120)
    return (time.perf_counter() - t0) * 1000, out


def clicks() -> list[str]:
    return LOG.read_text(encoding="utf-8-sig").splitlines() if LOG.exists() else []


def typed() -> str:
    f = Path(str(LOG) + ".text")
    return f.read_text(encoding="utf-8-sig").strip() if f.exists() else ""


def wait_for(check, what: str, timeout: float = 20) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        if check():
            return
        time.sleep(0.1)
    raise SystemExit(f"FAILED: {what}")


def title_has(word: str) -> bool:
    return any(word.lower() in t.lower() for _, t in hands_win._windows())


def measure(label: str, fn, *cmd: str, check=None) -> list[float]:
    times = []
    time.sleep(0.6)  # the last series' click ring (0.4 s) is gone: each series starts on a quiet screen
    for i in range(RUNS):
        before = len(clicks())
        ms, out = fn(*cmd)
        if check:
            wait_for(lambda: check(before), f"{label}: the action didn't land ({out!r})", 10)
        times.append(ms)
        print(f"  {label} #{i + 1}: {ms:.0f} ms  {out[:80]}")
    return times


def row(name: str, a: list[float], b: list[float], c: list[float] | None = None) -> None:
    ma, mb = statistics.median(a), statistics.median(b)
    rows.append((name, f"{ma:,.0f} ms", f"{mb:,.0f} ms", f"{ma / mb:.0f}x" if mb else "-",
                 f"{statistics.median(c):,.0f} ms" if c else "-"))


def main() -> None:
    assert sys.platform == "win32" and hands_win.available("click"), "needs Windows and comtypes"
    LOG.unlink(missing_ok=True)
    form = subprocess.Popen(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File",
                             str(Path(__file__).with_name("form.ps1")), "-Log", str(LOG)])
    wait_for(lambda: title_has("JARVIS Bench"), "the test window never opened")
    time.sleep(1)

    clicked = lambda name: (lambda n: len(clicks()) > n and clicks()[-1] == f"click {name}")  # noqa: E731
    warm, _ = new("warm")
    print(f"loading UI Automation and the ring (once, when the copilot starts): {warm:.0f} ms")
    rows.append(("Load once when the copilot starts", "-", f"{warm:,.0f} ms", "-", "-"))
    first, out = new("click", "Settings")
    wait_for(lambda: clicked("Settings")(0), f"first fast click didn't land ({out!r})")
    print(f"first fast click: {first:.0f} ms  {out}")

    print("click 'Settings' on the test window")
    row("Click a button", measure("old", old, "click", "Settings", check=clicked("Settings")),
        measure("new", new, "click", "Settings", check=clicked("Settings")),
        measure("agent", agent, "click", "Settings", check=clicked("Settings")))
    print("click 'Play' (must not hit 'Play my playlist')")
    row("Click, exact text first", measure("old", old, "click", "Play", check=clicked("Play")),
        measure("new", new, "click", "Play", check=clicked("Play")),
        measure("agent", agent, "click", "Play", check=clicked("Play")))

    print("type into the box")
    o, n = [], []
    for i in range(RUNS):
        for fn, bucket, word in ((old, o, f"viejo{i}"), (new, n, f"nuevo{i}")):
            new("click", "Box")
            time.sleep(0.3)
            new("keys", "{END}+{HOME}{DEL}")  # a WinForms box has no Ctrl+A
            wait_for(lambda: typed() == "", "the box didn't clear")
            ms, out = fn("type", word)
            wait_for(lambda w=word: typed() == w, f"typing {word!r} didn't land ({out!r}, box has {typed()!r})")
            bucket.append(ms)
            print(f"  type {word}: {ms:.0f} ms")
    row("Type text", o, n)

    print("keys and volume")
    row("Press keys", measure("old", old, "keys", "{END}"), measure("new", new, "keys", "{END}"), measure("agent", agent, "keys", "{END}"))
    row("Volume", measure("old", old, "volume", "up", "1"), measure("new", new, "volume", "up", "1"))
    form.kill()

    # a browser page with a lot of elements, like a real site: the old click searched every window's whole tree
    page = Path(tempfile.gettempdir()) / "hands-bench.html"
    links = "".join(f'<a href="#{i}">Producto {i}</a> ' for i in range(1500))
    page.write_text("<html><head><title>Bench page</title></head><body>"  # the button where it's seen, the links after it
                    '<button onclick="document.title=\'Bench done \'+Date.now()">Confirmar pedido</button><br>'
                    f"{links}</body></html>", encoding="utf-8")
    edge = next((p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                             r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if Path(p).exists()), None)
    if edge:
        prof = Path(tempfile.mkdtemp())
        browser = subprocess.Popen([edge, "--no-first-run", "--no-default-browser-check", f"--user-data-dir={prof}",
                                    "--force-renderer-accessibility", "--new-window", page.as_uri()])
        try:
            wait_for(lambda: title_has("Bench page"), "the browser page never opened", 40)
            time.sleep(3)
            done = lambda: title_has("Bench done")  # noqa: E731
            o, n, a = [], [], []
            for i in range(RUNS):
                for fn, bucket in ((old, o), (new, n), (agent, a)):
                    ms, out = fn("click", "Confirmar pedido")
                    wait_for(done, f"the browser click didn't land ({out!r})", 10)
                    bucket.append(ms)
                    print(f"  browser click: {ms:.0f} ms  {out[:80]}")
                    new("keys", "{F5}")  # reload: the title goes back to "Bench page"
                    wait_for(lambda: not done(), "the page didn't reload", 15)
                    time.sleep(1.5)
            row("Click in a page with 1,500 links", o, n, a)
        finally:
            browser.kill()
    else:
        print("no Edge on this machine: browser test skipped")

    table = ["| Action | Before (main's pc.ps1) | After, copilot (hands_win) | Faster | After, agent (this pc.ps1) |",
             "|---|---:|---:|---:|---:|"]
    table += ["| " + " | ".join(r) + " |" for r in rows]
    text = f"Median of {RUNS} runs each, every action checked as landed.\n\n" + "\n".join(table)
    print(text)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(summary).write_text("## Copilot hands: before and after\n\n" + text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
