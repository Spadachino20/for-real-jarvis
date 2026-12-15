"""Which Claude model does each kind of work, and what each action cost (one line per action in data/actions.jsonl).

Three sizes, picked by what the work needs (settings agent.models / agent.route change them):
  fast  Haiku   his everyday questions, apps, music, tiny JSON questions, reading a hidden command for the brake
  mid   Sonnet  when he asks to think: "analizá", "compará", "planificá", "pros y contras"
  hard  Opus    when he asks for the hardest: "a fondo", "investigá a fondo", "en profundidad", "con opus"
An action is anything JARVIS did: an answer (turn), a side task, a tiny question, a PC shortcut (pc.ps1), the copilot's
words or hands, the brake. A task is one thing he asked for: every action it took shares its id (data/task-now.json).
Standard library only: guard.py (its own process) uses it, and pc.ps1 writes the same lines.  Self-test: python -m jarvis.actions
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
LOG, NOW = DATA / "actions.jsonl", DATA / "task-now.json"

TIERS = {"fast": "claude-haiku-5-5", "mid": "claude-sonnet-5-5", "hard": "claude-opus-5-5"}
# US$ per million tokens (input, output) at Anthropic's API prices (Nov 2026). Cached input is read at ~5% of the price.
# With a Claude subscription nothing is billed per token: it's an equivalent, to see which actions weigh the most.
PRICE = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0)}
CACHED = 0.05
ROUTE = {  # kind of work -> the smallest size it gets (his own words can raise it, see level())
    "chat": "fast",        # what he says or types to JARVIS
    "background": "fast",  # "hacelo en segundo plano": sized by his words, like chat
    "holo": "fast",        # building a 3D scene: sized by his words
    "show": "fast",
    "quick": "fast",       # one tiny JSON question, no tools (chart data, rewording a phrase)
    "brake": "fast",       # explaining a hidden command to him (guard.py): Haiku reads it, it never decides
    "memory": "fast",      # distilling what to remember
    "warmup": "fast", "who": "fast", "name": "fast",
}
_WORDS = {"chat", "background", "holo", "show"}  # his words can ask for a bigger model here; never for the brake or tiny questions
_RANK = ("haiku", "sonnet", "opus", "fable", "mythos")
# worth Sonnet: thinking, not doing
THINK = re.compile(r"\b(?:anali[zc]\w*|compar[aáeo]\w*|investig\w*|planific\w*|estrategia|pens[aá] bien|piensa bien|paso a paso|pros y contras|"
                   r"analy[sz]e\w*|compare|research|strategy|think (?:hard|carefully)|step by step|pros and cons)\b", re.I)
# worth Opus: he asks for the deepest work by name
DEEP = re.compile(r"\b(?:a fondo|en profundidad|lo m[aá]s (?:dif[ií]cil|complejo)|pensalo (?:muy )?bien|tomate (?:tu |el )?tiempo|"
                  r"in depth|deep dive|thoroughly|take your time|hardest)\b", re.I)
_ASKED = re.compile(r"\b(?:con|us[aá]|usando|with|use)\s+(haiku|sonnet|opus)\b", re.I)


def level(spoken: str) -> str:
    """The size his own words ask for."""
    if m := _ASKED.search(spoken or ""):
        return {"haiku": "fast", "sonnet": "mid", "opus": "hard"}[m.group(1).lower()]
    if len((spoken or "").split()) <= 4:
        return "fast"
    return "hard" if DEEP.search(spoken) else "mid" if THINK.search(spoken) else "fast"


def _rank(model: str) -> int:
    return next((i for i, n in enumerate(_RANK) if n in str(model)), -1)


def models(a: dict, his: bool = True) -> dict:
    """The model of each size: TIERS, his agent.models, agent.model_hard as "mid" and, for his conversation (his), the
    chat model he picked in the panel as "fast" (a tiny question or the brake stay on Haiku even if he picked Opus)."""
    m = {**TIERS, **(a.get("models") or {})}
    if his and str(a.get("model", "")).startswith("claude"):
        m["fast"] = a["model"]
    if a.get("model_hard"):
        m["mid"] = a["model_hard"]
    return m


def pick(kind: str, spoken: str = "", a: dict | None = None) -> str:
    """The Claude model for this work. a: settings agent. auto_models false = one model for everything (as before)."""
    a = a or {}
    m = models(a, kind in _WORDS)
    if a.get("auto_models") is False:
        return m["mid"] if a.get("model_hard") and level(spoken) != "fast" and kind in _WORDS else m["fast"]
    tier = {**ROUTE, **(a.get("route") or {})}.get(kind, "fast")
    if kind in _WORDS and "fast mid hard".index(level(spoken)) > "fast mid hard".index(tier):
        tier = level(spoken)
    got = m.get(tier) or m["fast"]
    if kind in _WORDS and _ASKED.search(spoken or "") is None and _rank(got) < _rank(m["fast"]):
        got = m["fast"]  # never below the model he picked for his conversation
    return got


def kind_of(session: str | None) -> str:
    """brain.side(name) -> name ("for-real-jarvis-holo", "agent:main:holo" -> "holo")."""
    s = str(session or "")
    return re.sub(r"^.*:|^for-real-jarvis-", "", s).split("-")[0] or "chat"


# ---------- the log ----------
_lock = threading.Lock()


def cost(model: str, used: dict | None) -> float | None:
    """~US$ of these tokens (None: a model with no price here, like Gemini or OpenClaw's own)."""
    p = next((v for k, v in PRICE.items() if str(model).startswith(k)), None)
    if not p or not used:
        return None if not p else 0.0
    cached = used.get("cached", 0)
    fresh = max(0, used.get("input", 0) - cached)
    return round((fresh * p[0] + cached * p[0] * CACHED + used.get("output", 0) * p[1]) / 1e6, 5)


def add_usage(total: dict, u: dict) -> dict:
    """Adds one API message's usage (Anthropic shape) to {"input", "output", "cached"}; input counts cached reads too."""
    cached = u.get("cache_read_input_tokens") or 0
    total["input"] = total.get("input", 0) + (u.get("input_tokens") or 0) + cached + (u.get("cache_creation_input_tokens") or 0)
    total["output"] = total.get("output", 0) + (u.get("output_tokens") or 0)
    total["cached"] = total.get("cached", 0) + cached
    return total


def _key(what: str) -> str:
    return re.sub(r"\W+", " ", re.sub(r"^\s*(?:\[[^\]]*\]\s*)+", "", what or "")).strip().lower()[:60]


def begin(what: str) -> str:
    """He asked for something: a new task (the same one if it's the same words within a minute, like the orb's
    shortcut and then the agent for one phrase)."""
    now = _read_now()
    if now and now.get("key") == _key(what) and time.time() - now.get("t", 0) < 60:
        return now["id"]
    tid = "t" + format(int(time.time() * 1000), "x")
    try:
        DATA.mkdir(exist_ok=True)
        NOW.write_text(json.dumps({"id": tid, "what": _short(what), "key": _key(what), "t": time.time()}), encoding="utf-8")
    except OSError:
        pass
    return tid


def _read_now() -> dict:
    try:
        return json.loads(NOW.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def current(fresh: float = 1800) -> str:
    """The task being worked on now ("" if none lately)."""
    now = _read_now()
    return now.get("id", "") if time.time() - now.get("t", 0) < fresh else ""


def _short(text: str, n: int = 90) -> str:
    text = " ".join(re.sub(r"^\s*(?:\[[^\]]*\]\s*)+", "", str(text or "")).split())
    return text if len(text) <= n else text[:n - 1] + "…"


def log(kind: str, what: str, model: str = "", used: dict | None = None, task: str | None = None, ok: bool = True,
        note: str = "", ms: int | None = None) -> dict:
    """One action. kind: turn, side, quick, pc, copilot, hands, brake. used: {"input", "output", "cached"}."""
    used = used or {}
    line = {"t": round(time.time(), 1), "task": current() if task is None else task, "kind": kind, "what": _short(what),
            "model": model, "in": int(used.get("input", 0)), "out": int(used.get("output", 0)), "cached": int(used.get("cached", 0)),
            "usd": cost(model, used), "ok": ok}
    if note:
        line["note"] = _short(note, 140)
    if ms is not None:
        line["ms"] = int(ms)
    try:
        with _lock:
            DATA.mkdir(exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
            if LOG.stat().st_size > 2_000_000:  # the last ~3000 actions are plenty
                keep = LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-3000:]
                LOG.write_text("\n".join(keep) + "\n", encoding="utf-8")
    except OSError as e:
        print("actions log:", e)
    return line


QUIET = {"music status", "pc-status", "modes"}  # reads the panel polls: pc.ps1 doesn't log them, and older lines are skipped


def recent(n: int = 400) -> list[dict]:
    try:
        lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
    except OSError:
        return []
    out = []
    for raw in lines:
        try:
            r = json.loads(raw)
        except ValueError:
            continue
        if not (r.get("kind") == "pc" and str(r.get("what", "")).strip().lower() in QUIET):
            out.append(r)
    return out


def summary(a: dict | None = None) -> dict:
    """For the panel: today's totals by model, the last tasks with their actions, and which model does what."""
    rows = recent()
    start = time.mktime(time.strptime(time.strftime("%Y-%m-%d"), "%Y-%m-%d"))
    today: dict = {}
    for r in rows:
        if r.get("t", 0) < start or not (r.get("in") or r.get("out")):
            continue
        m = today.setdefault(r.get("model") or "?", {"tokens": 0, "usd": 0.0, "actions": 0})
        m["tokens"] += r.get("in", 0) + r.get("out", 0)
        m["usd"] = round(m["usd"] + (r.get("usd") or 0), 5)
        m["actions"] += 1
    tasks: dict = {}
    for n, r in enumerate(rows):
        tid = r.get("task") or "-" + str(r.get("t"))
        t = tasks.setdefault(tid, {"id": tid, "t": r.get("t"), "what": "", "tokens": 0, "usd": 0.0, "actions": []})
        if not t["what"] or r.get("kind") in ("turn", "side") and t["what"].startswith(("pc ", "quick")):
            t["what"] = r.get("what") if r.get("kind") != "pc" else "pc " + str(r.get("what"))
        t["tokens"] += r.get("in", 0) + r.get("out", 0)
        t["usd"] = round(t["usd"] + (r.get("usd") or 0), 5)
        t["actions"].append(r)
        t["t"], t["n"] = r.get("t"), n
    last = sorted(tasks.values(), key=lambda x: (-(x["t"] or 0), -x["n"]))[:40]
    for t in last:
        t["actions"] = t["actions"][-25:]
        del t["n"]
    a = a or {}
    which = {k: pick(k, "", a) for k in ("chat", "quick", "brake", "memory", "background", "holo")}
    which.update({"think": pick("chat", "analizá y compará los pros y contras de esto", a),
                  "deep": pick("chat", "investigá esto a fondo y en profundidad por favor", a)})
    return {"today": today, "tasks": last, "models": which, "prices": PRICE}


if __name__ == "__main__":
    a = {"model": "claude-haiku-5-5"}
    assert pick("chat", "poné música", a) == "claude-haiku-5-5"
    assert pick("chat", "analizá bien los pros y contras de esto", a) == "claude-sonnet-5-5"
    assert pick("chat", "investigá a fondo cómo funciona el turbo de mi auto", a) == "claude-opus-5-5"
    assert pick("chat", "explicame esto con opus por favor", a) == "claude-opus-5-5"
    assert pick("quick", "investigá a fondo todo esto ya mismo", a) == "claude-haiku-5-5"  # tiny questions stay tiny
    assert pick("brake", "", a) == pick("quick", "", {"model": "claude-opus-5-5"}) == "claude-haiku-5-5"
    assert pick("chat", "analizá bien los pros y contras de esto", {"model": "claude-opus-5-5"}) == "claude-opus-5-5"  # never below his pick
    assert pick("chat", "analizá bien los pros y contras", {**a, "model_hard": "claude-opus-5-5"}) == "claude-opus-5-5"
    assert pick("chat", "analizá bien los pros y contras", {**a, "auto_models": False}) == "claude-haiku-5-5"
    assert pick("holo", "", {**a, "route": {"holo": "mid"}}) == "claude-sonnet-5-5"
    assert kind_of("for-real-jarvis-holo") == kind_of("agent:main:holo") == "holo" and kind_of(None) == "chat" and kind_of("memory") == "memory"
    assert kind_of("for-real-jarvis-phone-1a2b") == "phone"
    assert cost("claude-haiku-5-5", {"input": 1_000_000, "output": 1_000_000, "cached": 0}) == 0.6
    assert cost("claude-opus-5-5", {"input": 1_000_000, "output": 0, "cached": 1_000_000}) == 0.2
    assert cost("gemini-4-live", {"input": 5}) is None
    u = add_usage({}, {"input_tokens": 10, "cache_read_input_tokens": 90, "output_tokens": 5})
    assert u == {"input": 100, "output": 5, "cached": 90}
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        DATA, LOG, NOW = Path(d), Path(d) / "actions.jsonl", Path(d) / "task-now.json"
        t1 = begin("[VOICE: read aloud] abrí Spotify")
        assert begin("abrí spotify") == t1 and current() == t1
        log("turn", "abrí Spotify", "claude-haiku-5-5", {"input": 3000, "output": 40, "cached": 2500})
        log("pc", "open spotify", ms=900)
        for _ in range(3):
            log("pc", "music status")  # what pc.ps1 wrote before it stopped logging the panel's polls
        NOW.write_text(json.dumps({"id": "old", "t": 0}))
        t2 = begin("analizá los pros y contras del Corolla")
        assert t2 != t1
        log("turn", "analizá…", "claude-sonnet-5-5", {"input": 20000, "output": 600})
        s = summary(a)
        assert [t["id"] for t in s["tasks"]] == [t2, t1] and len(s["tasks"][1]["actions"]) == 2
        assert s["today"]["claude-haiku-5-5"]["actions"] == 1 and s["models"]["deep"] == "claude-opus-5-5"
    print("actions ok")
