"""The panel: http://127.0.0.1:18790, served from inside the orb.

Reads from two places: the PC (psutil, pc.ps1, the orb's log) and your agent (chat; with OpenClaw also tokens,
automations, sessions and logs through its gateway, see gateway.py).
Buttons (modes, chat, agent tasks, automations) require a key generated on every start that only travels inside
the page served here, plus Host/Origin checks: a website open in your browser can't press them.
"""
from __future__ import annotations

import json
import os
import random
import re
import secrets
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from . import brain, holo, holochart, settings

PORT = 18790
LOG = settings.DATA / "jarvis.log"
PC_PS1 = settings.ROOT / "skills" / "jarvis-pc" / "pc.ps1"
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
KEY = secrets.token_urlsafe(24)  # one per orb start
BOOT = secrets.token_hex(4)  # not secret: lets an open Holo view see the orb restarted (its KEY is stale) and reload
HERE = Path(__file__).parent

# What the panel's buttons ask your agent to do. The skills (skills/) teach the agent how.
TASKS = {
    "personalize": "[PANEL] The user pressed 'Personalize JARVIS'. Run your jarvis-personalize skill now: start the "
                   "interview with its first question. Remember: you keep your current personality unless they say otherwise.",
    "create-mode": "[PANEL] The user pressed 'Create a mode'. Run your jarvis-modes skill now and start with its first question.",
}

_cache: dict[str, tuple[float, object]] = {}
_gateway = None
_mode = {"name": None, "state": "free", "result": "", "time": "", "active": None}
_mode_lock = threading.Lock()  # the panel, your voice and the phone can all start a mode at once: one gets it
_chat = {"waiting": False, "error": ""}


def kind() -> str:
    return settings.load()["agent"]["kind"]


def gateway():
    global _gateway
    if _gateway is None:
        from .gateway import Gateway
        _gateway = Gateway()
    return _gateway


def _cached(key: str, sec: float, compute: Callable[[], object]) -> object:
    """Expensive things are recomputed at most every `sec`. A broken source returns {"error": …} and the rest lives on."""
    when, value = _cache.get(key, (0.0, None))
    if time.time() - when > sec:
        try:
            value = compute()
        except Exception as e:  # noqa: BLE001
            value = {"error": f"{type(e).__name__}: {e}"[:240]}
        _cache[key] = (time.time(), value)
    return value


def _ps(*args: str, timeout: int = 20) -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PC_PS1), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    return r.stdout.strip()


# "Abre Spotify", and how the ears mishear it ("Al Spotify", "Habré Spotify"). One app and nothing else: anything longer is the agent's
_OPEN = re.compile(r"^\W*(?:(?:por favor|please|quiero que|pod[eé]s|puedes|can you|che|dale|ey|hey|jarvis)\W+)*(abr[a-zéí]{0,3}|[aá]breme|habr[a-zéí]{0,3}|abra|al|"
                   r"ejecuta|ejecut[aá]|inicia|lanza|open|launch)\s+(?:el |la |mi |the |my )?([\w.+&' -]{2,28}?)(?:\W+(?:por favor|porfa|porfis|plis|pls|xfa|please|se[nñ]or|ya|ahora|r[aá]pido|rapidito|che))*\W*$", re.I)


def open_reply(text: str, lang: str = "en") -> str | None:
    """Opens an app right here (~2 s, checked), without asking the agent. None: not that, or no such app on this PC."""
    m = _OPEN.match(text)
    if not m or re.search(r"\b(?:y|and|c[aá]mara|camera)\b", m.group(2), re.I) or len(m.group(2).split()) > 3:
        return None
    from .addressed import _PC
    app = m.group(2).strip()
    if re.match(r"(?:al|hab|abril)", m.group(1), re.I) and not re.fullmatch(_PC, app, re.I):  # misheard: only a known app
        return None
    if re.fullmatch(r"eso|esto|es[ao]|lo|la|otr[ao]|todo|it|this|that", app, re.I):
        return None
    out = _ps("open", app, timeout=40)
    if not out or out.startswith(("no app called", "Actions:")):
        return None
    es, app = lang == "es", out.split(" opened")[0].split(" was already")[0].split(" did NOT")[0]
    brain.note(f"opened an app because he asked by voice ({out[:120]})")
    if "did NOT open" in out:
        return f"Mandé abrir {app}, pero no quedó abierto, señor." if es else f"I tried to open {app}, sir, but it didn't stay open."
    if "already open" in out:
        return f"{app} ya estaba abierto, señor." if es else f"{app} was already open, sir."
    if " opened" in out:
        return f"{app} abierto, señor." if es else f"{app} is open, sir."
    return "Ya se lo abro, señor." if es else "Opening it, sir."


def _when(ms: float | None, fmt: str = "%d/%m %H:%M") -> str:
    return time.strftime(fmt, time.localtime(ms / 1000)) if ms else ""


# ---------- the PC ----------

def timings(n: int = 14) -> list[dict]:
    """From the orb's log, one line per answer:
    "18:35:12 timings voice: understand 1.20s | agent 4.20s | speak 6.60s | mic 0.52s | tts 0.31s | total 6.40s".
    mic, tts and total only exist in lines from voice answers written since they were added."""
    line = re.compile(r"^(\d\d:\d\d):\d\d timings (\w+): (.*)$")
    try:
        lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-600:]
    except OSError:
        return []
    rows = []
    for m in filter(None, map(line.match, lines)):
        row = {"time": m[1], "via": m[2], **{k: float(v) for k, v in re.findall(r"(\w+) ([\d.]+)s", m[3])}}
        if "agent" in row:
            rows.append(row)
    return rows[-n:]


def music() -> dict:
    text = _ps("music", "status", timeout=10)
    m = re.match(r"^(\w+) (playing|paused|stopped): (.*?) - (.*)$", text)
    if not m:
        return {"text": text or "Nothing playing"}
    app, state, artist, title = m.groups()
    return {"app": app, "state": state, "artist": artist, "title": title}


def pc() -> dict:
    import psutil
    disks = []
    for p in psutil.disk_partitions():
        try:
            u = psutil.disk_usage(p.mountpoint)
            disks.append({"letter": p.device[:2], "free_gb": round(u.free / 2**30), "pct": u.percent})
        except OSError:
            continue
    procs = sorted(psutil.process_iter(["name", "memory_info"]),
                   key=lambda p: p.info["memory_info"].rss if p.info["memory_info"] else 0, reverse=True)[:6]
    ram = psutil.virtual_memory()
    return {"cpu": psutil.cpu_percent(interval=0.3), "ram_pct": ram.percent,
            "ram_used": round(ram.used / 2**30, 1), "ram_total": round(ram.total / 2**30, 1),
            "since": time.strftime("%d/%m %H:%M", time.localtime(psutil.boot_time())), "disks": disks,
            "processes": [{"name": p.info["name"], "mb": round(p.info["memory_info"].rss / 2**20)} for p in procs]}


def crashes() -> dict:
    """Blue screens (1001), hard shutdowns (41) and corrected hardware errors (WHEA 19) in 30 days."""
    script = (
        "$e = Get-WinEvent -FilterHashtable @{LogName='System'; Id=41,1001,19; StartTime=(Get-Date).AddDays(-30)} -ErrorAction SilentlyContinue | "
        "? { ($_.Id -ne 1001 -or $_.ProviderName -match 'WER') -and ($_.Id -ne 19 -or $_.ProviderName -match 'WHEA') }; "
        "$e | % { [pscustomobject]@{ id = $_.Id; when = $_.TimeCreated.ToString('dd/MM HH:mm'); "
        "code = [regex]::Match($_.Message, '0x[0-9a-fA-F]{8,}').Value } } | ConvertTo-Json -Compress")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
    events = json.loads(r.stdout) if r.stdout.strip() else []
    events = events if isinstance(events, list) else [events]
    return {"bluescreens": [e for e in events if e["id"] == 1001],
            "shutdowns": sum(e["id"] == 41 for e in events), "hardware": sum(e["id"] == 19 for e in events)}


def orb_log(n: int = 40) -> list[str]:
    try:
        return LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
    except OSError:
        return []


def modes() -> list[dict]:
    return [{"id": m.get("id"), "title": m.get("title") or m.get("id"), "description": m.get("description", ""),
             "icon": m.get("icon", "bolt"), "confirm": m.get("confirm", ""), "sticky": bool(m.get("exit_message"))}
            for m in settings.modes() if m.get("id")]


# ---------- your agent ----------

def main_session() -> dict:
    """OpenClaw main session: model, context used and whether it's working right now."""
    session = settings.load()["agent"]["session"]
    for s in gateway().call("sessions.list", {"limit": 30, "sortBy": "activity"}).get("sessions", []):
        if s.get("key") == session:
            return {"model": s.get("model"), "context": s.get("totalTokens") or 0,
                    "context_max": s.get("contextTokens") or 0, "working": bool(s.get("hasActiveRun"))}
    return {}


def _session_name(key: str, label: str | None = None) -> str:
    if label:
        return label
    if key == settings.load()["agent"]["session"]:
        return "Main (orb and panel)"
    m = re.search(r"(whatsapp|telegram|discord|signal):direct:(\S+)", key)
    if m:
        return f"{m.group(1).title()} {m.group(2)}"
    return re.sub(r"^agent:[^:]+:(explicit:)?", "", key)


LIGHT_TOKENS = {"total": 0, "input": 0, "output": 0, "cache": 0, "cost": 0, "today": 0, "daily": [], "sessions": [], "models": []}


def tokens() -> dict:
    if kind() == "claude-cli":  # light house: no gateway to count them (claude counts them in your Claude plan)
        return LIGHT_TOKENS
    g = gateway()
    cost = g.call("usage.cost", {"days": 30}, timeout=40)
    sessions = g.call("sessions.usage", {"limit": 60}, timeout=40).get("sessions", [])
    by_model: dict[str, int] = {}
    rows = []
    for s in sessions:
        u = s.get("usage") or {}
        for m in u.get("modelUsage") or []:
            name = f"{m.get('provider', '')}/{m.get('model', '')}".strip("/") or "unknown"
            by_model[name] = by_model.get(name, 0) + int((m.get("totals") or m).get("totalTokens") or 0)
        counts = u.get("messageCounts") or {}
        rows.append({"session": _session_name(s.get("key", ""), s.get("label")), "tokens": u.get("totalTokens") or 0,
                     "cost": u.get("totalCost") or 0, "messages": counts.get("total", 0), "errors": counts.get("errors", 0)})
    rows.sort(key=lambda r: r["tokens"], reverse=True)
    t, today = cost.get("totals", {}), time.strftime("%Y-%m-%d")
    return {"total": t.get("totalTokens", 0), "input": t.get("input", 0), "output": t.get("output", 0),
            "cache": t.get("cacheRead", 0), "cost": round(t.get("totalCost", 0), 2),
            "today": next((d["totalTokens"] for d in cost.get("daily", []) if d["date"] == today), 0),
            "daily": [{"date": d["date"][5:], "tokens": d["totalTokens"]} for d in cost.get("daily", [])],
            "sessions": rows[:10],
            "models": sorted(({"model": k, "tokens": v} for k, v in by_model.items() if v), key=lambda x: -x["tokens"])}


def automations() -> list[dict]:
    from datetime import datetime
    from . import reminders
    out = [{"id": f"local:{r['id']}", "name": r["text"], "enabled": True, "every": r.get("repeat") or "once",  # this PC's own: the orb says them
            "next": datetime.fromisoformat(r["at"]).strftime("%d/%m %H:%M"), "last": "", "status": "", "channel": "", "internal": False, "local": True}
           for r in sorted(reminders.load(), key=lambda r: r["at"])]
    if kind() == "claude-cli" or not _cached("agent", 5, brain.alive):  # OpenClaw's own live in its gateway
        return out
    for j in gateway().call("cron.list", {"includeDisabled": True}).get("jobs", []):  # without it, paused ones vanish
        st, h = j.get("state") or {}, j.get("schedule") or {}
        every = {"every": f"every {round(h.get('everyMs', 0) / 60000)} min", "cron": f"cron {h.get('expr', '')}",
                 "at": "once"}.get(h.get("kind"), h.get("kind", ""))
        out.append({"id": j["id"], "name": re.sub(r"^(Reminder|Recordatorio):\s*", "", j.get("displayName") or j.get("name") or ""),
                    "enabled": j.get("enabled", False), "every": every,
                    "next": _when(st.get("nextRunAtMs") or j.get("nextRunAtMs")), "last": _when(st.get("lastRunAtMs")),
                    "status": st.get("lastStatus") or "", "channel": (j.get("delivery") or {}).get("channel") or "",
                    "internal": (j.get("declarationKey") or "").startswith(("heartbeat:", "memory-core"))})
    return out


def sessions() -> list[dict]:
    if kind() == "claude-cli":
        return [{"name": "JARVIS (light house)", "model": settings.load()["agent"].get("model", ""), "tokens": 0,
                 "active": brain._cli.lock.locked(), "last": ""}]
    return [{"name": _session_name(s.get("key", ""), s.get("displayName") or s.get("label")), "model": s.get("model") or "",
             "tokens": s.get("totalTokens") or 0, "active": bool(s.get("hasActiveRun")),
             "last": _when(s.get("lastActivityAt") or s.get("updatedAt"))}
            for s in gateway().call("sessions.list", {"limit": 40, "sortBy": "activity"}).get("sessions", [])]


def chat() -> list[dict]:
    if kind() == "claude-cli":  # light house: what was said since he moved in (voice and chat)
        out = []
        for turn in brain._cli.log[-20:]:
            you, _, him = turn.partition("\nJARVIS: ")
            out += [{"role": "user", "text": you.removeprefix("ST: ").replace(brain.CHAT_TAG, ""), "tools": [], "time": ""},
                    {"role": "assistant", "text": him, "tools": [], "time": ""}]
        return out
    if kind() != "openclaw":  # other agents: the conversation the orb itself keeps
        return [{"role": m["role"], "text": m["content"], "tools": [], "time": ""} for m in brain._history[-40:]]
    out = []
    for m in gateway().call("chat.history", {"sessionKey": settings.load()["agent"]["session"], "limit": 40}).get("messages", []):
        parts = m.get("content") if isinstance(m.get("content"), list) else [{"type": "text", "text": m.get("content", "")}]
        text = " ".join(p.get("text", "") for p in parts if p.get("type") == "text").strip()
        tools = [p.get("name", "").replace("mcp__openclaw__", "") for p in parts if p.get("type") == "toolcall"]
        if text or tools:
            out.append({"role": m.get("role"), "text": text, "tools": tools, "time": _when(m.get("timestamp"), "%H:%M")})
    return out


def logs() -> dict:
    lines = []
    for raw in gateway().call("logs.tail", {"limit": 60}).get("lines", []):
        try:
            d = json.loads(raw)
        except ValueError:
            lines.append({"time": "", "level": "", "source": "", "text": raw[:300]})
            continue
        meta, source = d.get("_meta") or {}, d.get("0", "")
        try:
            source = " ".join(str(v) for v in json.loads(source).values()) if source.startswith("{") else source
        except ValueError:
            pass
        text = d.get("1")
        text = text if isinstance(text, str) else json.dumps(text, ensure_ascii=False)
        stamp = meta.get("date", "")
        try:
            from datetime import datetime
            stamp = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone().strftime("%H:%M:%S")
        except ValueError:
            pass
        lines.append({"time": stamp, "level": meta.get("logLevelName", ""), "source": source[:40], "text": text[:300]})
    return {"gateway": lines[::-1]}


# ---------- actions (POST with the key only) ----------

def _in_thread(f: Callable[[], None]) -> None:
    threading.Thread(target=f, daemon=True).start()


_MODE_WORDS = {"modo", "mode", "juguemos", "jugar", "jugamos", "lets", "let's", "play", "activa", "activar", "pon", "pone", "poné", "el", "la", "de", "a", "al", "jarvis", "hey", "on",
               # how he says it out loud: "pasame a modo trabajo", "poneme el modo estudio porfa", "che activame modo forza"
               "pasa", "pasame", "poneme", "ponme", "ponele", "activame", "arranca", "arrancame", "cambia", "cambiame", "metete", "entra", "en", "che", "dale",
               "porfa", "porfis", "plis", "xfa", "please", "ya", "ahora", "senor"}


def mode_for(text: str) -> dict | None:
    """'modo forza' / 'juguemos f1' / 'work mode' -> that mode, right here: no agent, no tokens, can't fail halfway."""
    import difflib
    import unicodedata
    plain = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    words = re.findall(r"[a-z0-9']+", plain)
    if not words or len(words) > 6 or {"salir", "sal", "exit", "leave", "quit", "crea", "crear", "create"} & set(words) or not {"modo", "mode", "juguemos", "jugamos", "play"} & set(words):
        return None
    rest = " ".join(w for w in words if w not in _MODE_WORDS)
    names = {}
    for m in settings.modes():
        for n in (m.get("id"), m.get("title")):
            if n:
                names[unicodedata.normalize("NFKD", n.lower()).encode("ascii", "ignore").decode()] = m
    hit = difflib.get_close_matches(rest, names, n=1, cutoff=0.6)
    return names[hit[0]] if hit else None


# ---------- "where were we?": the real window and request, not a generic summary ----------

WHERE = settings.DATA / "where.json"
_WHERE_ASK = re.compile(r"d[oó]nde (?:[ií]bamos|est[aá]bamos|quedamos|nos quedamos)|where were we", re.I)


def _foreground() -> tuple[int, str, str]:
    """(hwnd, title, program) of the window in front."""
    import ctypes
    import psutil
    u = ctypes.windll.user32
    hwnd, buf, pid = u.GetForegroundWindow(), ctypes.create_unicode_buffer(512), ctypes.c_ulong()
    u.GetWindow.restype = ctypes.c_void_p
    u.GetWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    while hwnd:  # typing in the orb puts the orb in front: take the first real window behind it
        u.GetWindowTextW(ctypes.c_void_p(hwnd), buf, 512)
        u.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
        if pid.value != os.getpid() and buf.value and u.IsWindowVisible(ctypes.c_void_p(hwnd)):
            break
        hwnd = u.GetWindow(ctypes.c_void_p(hwnd), 2)  # GW_HWNDNEXT
    try:
        program = psutil.Process(pid.value).name().removesuffix(".exe")
    except psutil.Error:
        program = ""
    return (hwnd or 0, buf.value, program) if hwnd else (0, "", "")


def remember(text: str) -> None:
    """Called on every turn with the orb: notes the window you were in and what you asked. Keeps the last 5."""
    if _WHERE_ASK.search(text) or len(text.split()) < 3:  # "sí", "dale": not a task worth coming back to
        return
    try:
        hwnd, title, program = _foreground()
        if not title:
            return
        past = json.loads(WHERE.read_text(encoding="utf-8")) if WHERE.exists() else []
        past = (past + [{"at": time.time(), "hwnd": hwnd, "title": title, "program": program, "asked": text[:200]}])[-5:]
        WHERE.write_text(json.dumps(past, ensure_ascii=False), encoding="utf-8")
    except Exception as e:  # noqa: BLE001 — never break a turn for this
        print("where.json:", e)


def _bring_back(entry: dict) -> bool:
    import ctypes
    u, found = ctypes.windll.user32, []
    PROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def each(hwnd, _):
        if u.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(512)
            u.GetWindowTextW(hwnd, buf, 512)
            if buf.value == entry["title"]:
                found.append(hwnd)
        return True
    u.EnumWindows(PROC(each), 0)
    hwnd = found[0] if found else (entry["hwnd"] if u.IsWindow(entry["hwnd"]) else 0)
    if not hwnd:  # closed: open the same program again
        if entry["program"]:
            _ps("open", entry["program"])
            return True
        return False
    u.ShowWindow(hwnd, 9)  # SW_RESTORE
    u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)  # an Alt tap lets us take the focus
    u.SetForegroundWindow(hwnd)
    return True


def where_reply(text: str, lang: str = "en") -> str | None:
    if not _WHERE_ASK.search(text):
        return None
    es = lang == "es"
    try:
        entry = json.loads(WHERE.read_text(encoding="utf-8"))[-1]
    except (OSError, ValueError, IndexError):
        return "Todavía no tengo nada anotado, señor." if es else "I haven't noted anything yet, sir."
    back = _bring_back(entry)
    mins = round((time.time() - entry["at"]) / 60)
    ago = (f"hace {mins} min" if es else f"{mins} min ago") if mins else ("recién" if es else "just now")
    where = f"{entry['program']} ({entry['title'][:60]})"
    if es:
        return f"Estabas en {where}, {ago}. Me habías pedido: «{entry['asked']}»." + ("" if back else " La ventana ya no está.")
    return f"You were in {where}, {ago}. You'd asked me: \"{entry['asked']}\"." + ("" if back else " That window is gone.")


# ---------- background tasks: "look into X and let me know" ----------

_BACKGROUND = re.compile(r"segundo plano|de fondo|avis[aá]me cuando (?:termines|est[eé]|lo tengas)|in the background|let me know when (?:you're|it's) done", re.I)
_bg = {"busy": False}


def background_reply(text: str, lang: str, done: Callable[[str, str], None]) -> str | None:
    """Runs the task in another session of your agent and calls done(spoken summary, full answer) when it's ready."""
    if not _BACKGROUND.search(text):
        return None
    es = lang == "es"
    if _bg["busy"]:
        return "Todavía estoy con la tarea anterior, señor." if es else "I'm still on the previous task, sir."
    _bg["busy"] = True

    def work() -> None:
        try:
            answer = brain.ask("[BACKGROUND TASK - the user is doing something else. Start with ONE short sentence that "
                               "sums up the result (it will be read aloud), then a blank line, then the details.]\n" + text,
                               timeout=1800, session=brain.side("background"))
            done(answer.split("\n\n")[0].strip(), answer)
        except Exception as e:  # noqa: BLE001
            done(("No pude terminar la tarea: " if es else "I couldn't finish the task: ") + type(e).__name__, str(e)[:300])
        finally:
            _bg["busy"] = False
    _in_thread(work)
    return "Entendido, señor. Le aviso cuando termine." if es else "On it, sir. I'll let you know when it's done."


# ---------- holograms: "haceme un holograma de un Corolla" -> modeled in the background, he says when it's ready ----------

_HOLO = re.compile(r"holo?gram|\bholos?\b|proyecci[oó]n|(?:modelo|dibujo|gr[aá]fico|maqueta|render|model|drawing|chart)s? (?:en |in )?3\s?d\b|"
                   r"\b3\s?d (?:model|drawing|chart|render)|\b(?:en|in) 3\s?d\b|tridimensional|\bmaqueta|"
                   # "hacé el modelo del DeLorean", "modelame un Ferrari", "build a model of a Ferrari" (not "a business model")
                   r"\b(?:hac[eé]|haceme|hazme|haz|cre[aá]|cr[eé]ame|arm[aá]|armame|mostr[aá]me|muestra(?:me)?|make|build|show me)\s+(?:me\s+)?"
                   r"(?:un|una|el|la|a|the)?\s*(?:modelo|model)\s+(?:de[l]?|of)\s+(?!(?:negocio|negocios|datos|lenguaje|ia|ai|business|data|language)\b)|"
                   r"\bmodel[aá](?:me)?\s+(?:un|una|el|la)\b|"
                   # "dame tres gráficos de...", "haceme un gráfico de barras": charts go to the Holo view, never a web page
                   r"\b(?:dame|haceme|hazme|hac[eé]|hacer|hacerme|arm[aá](?:me)?|mostr[aá](?:me)?|muestra(?:me)?|dibuj[aá](?:me)?|"
                   r"quiero|make|draw|show|give)\s+(?:me\s+)?(?:\w+\s+){0,2}(?:gr[aá]fic[oa]s?|charts?|graphs?)\b", re.I)
# what to look for: the request without "Jarvis, haceme un holograma de un ..." around it
_HOLO_WORDS = re.compile(r"\b(?:jarvis|por favor|please|s[eé]ñor|sir|hac[eé]|haceme|hazme|haz|cre[aá]|cr[eé]ame|arm[aá]|armame|"
                         r"arm[aá]s|hac[eé]s|mostr[aá]s|pas[aá]s|hacelo|hazlo|hac[eé] eso|mostralo|mu[eé]stralo|ponelo|p[oó]nlo|pasalo|p[aá]salo|armalo|[aá]rmalo|eso|esto|mismo|it|that|this|same|do|"
                         r"mostr[aá](?:me)?|muestra(?:me)?|pas[aá](?:me)?|p[aá]s[ae]me|tra[eé](?:me)?|tr[aá]eme|dame|ense[nñ][aá]me|pon[eé]|ponme|poneme|quiero|quisiera|ver|make|build|show|"
                         r"me|give|create|model[aá](?:me)?|can you|could you|pod[eé]s|puedes|"
                         r"holo?gramas?|holograms?|holos?|armaduras?|trajes?|figuras?|versi[oó]n|proyecci[oó]n|modelos?|models?|dibujos?|drawings?|gr[aá]ficos?|charts?|maquetas?|renders?|"
                         r"en 3\s?d|in 3\s?d|3\s?d|tridimensional(?:es)?|"
                         r"un|una|uno|unos|unas|el|la|los|las|lo|del|de|of|a|an|the|some|for|para|mi|my|tu|your|otro|otra|another)\b", re.I)


# "superrr, ahora...", "dale, y ahora...": said around the request, not part of what to show
_CHATTER = re.compile(r"\b(?:su+pe+r+|genial|bien|bueno|buen[ií]simo|dale|ok(?:ey|ay)?|perfecto|excelente|incre[ií]ble|wow|"
                      r"gracias|porfa|porfis|porfavor|plis|pls|luego|despu[eé]s|ahora|ya|y|tambi[eé]n|otra vez|de nuevo|nuevo|nuevamente|great|cool|nice|awesome|thanks|now|and|also|again|"
                      r"ahi|ah[ií]|aca|ac[aá]|here|there)\b", re.I)
# "un holo sorpresa", "de tu elección", "el que quieras": JARVIS picks
_SURPRISE = re.compile(r"sorpresa|sorprend|(?:tu|su) elecci[oó]n|\beleg[ií]\b|\belige\b|\bescog|\bdecid[ií]\b|\bque (?:vos |t[uú] |usted )?quier(?:as|a|es)\b|"
                       r"(?:que|lo que) (?:se )?te (?:guste|ocurra|parezca)|(?:que|lo que) (?:se )?le (?:guste|ocurra|parezca)|el tuyo|tu favorito|"
                       r"cualquier(?:a| cosa)|al azar|aleatori|random|surprise|your (?:choice|pick)|you (?:choose|pick)|whatever you (?:want|like)|anything", re.I)
# what JARVIS picks for a surprise: well-known things with good real models on Sketchfab (spoken name, search words)
HOLO_SURPRISES = [("el Halcón Milenario", "Millennium Falcon"), ("un Tiranosaurio Rex", "T-Rex"), ("el cohete Saturno V", "Saturn V"),
                  ("un Lamborghini Aventador", "Lamborghini Aventador"), ("el DeLorean", "DeLorean"), ("el transbordador espacial", "Space Shuttle"),
                  ("un X-Wing", "X-Wing"), ("la Estrella de la Muerte", "Death Star"), ("un Porsche 911", "Porsche 911"),
                  ("el SR-71 Blackbird", "SR-71 Blackbird"), ("el módulo lunar del Apolo", "Lunar Module"), ("Optimus Prime", "Optimus Prime"),
                  ("un Batimóvil", "Batmobile"), ("la Torre Eiffel", "Eiffel Tower"), ("un Ford Mustang", "Ford Mustang"),
                  ("un Nissan Skyline GT-R", "Nissan Skyline"), ("el Titanic", "Titanic"), ("un Pokémon: Pikachu", "Pikachu")]


def holo_subject(text: str) -> str:
    """'Jarvis, haceme un holograma de un Audi R8 por favor' -> 'Audi R8'. 'superrr, ahora hacé un holo del Audi' -> 'Audi'."""
    clean = re.sub(r"[¿?¡!.,:;\"']", " ", text)
    m = list(re.finditer(r"holo?gramas?|holograms?|\bholos?\b|proyecci[oó]n|\bmaquetas?\b|\b(?:model|modelo)s?\b", clean, re.I))
    if m:  # what follows "holograma ..." is the thing; only when nothing follows, what came before ("el Audi en holograma")
        after, before = clean[m[-1].end():], clean[:m[0].start()]
        clean = after if _CHATTER.sub(" ", _HOLO_WORDS.sub(" ", after)).strip() else before
    rest = " ".join(_CHATTER.sub(" ", _HOLO_WORDS.sub(" ", clean)).split())
    rest = re.sub(r"^(?:(?:en|in|como|as)\b\s*)+|(?:\s*\b(?:en|in|como|as))+$", "", rest, flags=re.I)
    return rest[:80]  # "el Audi en holograma" -> "Audi"


def holo_surprise(text: str) -> bool:
    return bool(_SURPRISE.search(text))


_holo_bg = {"busy": False}
announce: dict = {"done": None}  # the orb's "say this when you're free" (set by __main__), for requests typed in the panel

HOLO_TASK = ("[HOLOGRAM TASK - in the background: he is doing something else and gets told when it's ready. Use your "
             "jarvis-holo skill. The Holo view ONLY, through pc.ps1 holo / holo-file: never write an HTML page, never "
             "open the browser. {tried}You have at most 14 steps and every step costs ~20k tokens: no exploring. "
             "Real model first: ONE `holo` with a better English name if that makes sense. Else build it with the kit "
             "(holo-file) from what you know of its real shape and size (look up a photo only if you must), then ONE "
             "holo-snap and look at only the side and photo-front34 pictures; fix once only if something is clearly off. Then answer with ONE short sentence to be read aloud, in the "
             "SAME language as his request (\"Listo, señor: el Toyota Corolla ya está en el holograma.\" / \"Done, sir: "
             "the Toyota Corolla hologram is ready.\"), a blank line, and what you showed (model and author, or that you built it).]\n")


_ES_EN = {"armadura": "armor", "casco": "helmet", "motor": "engine", "avion": "airplane", "avión": "airplane", "auto": "car",
          "coche": "car", "carro": "car", "camion": "truck", "camión": "truck", "moto": "motorcycle", "barco": "ship",
          "nave": "spaceship", "cohete": "rocket", "zapatillas": "sneakers", "zapatilla": "sneaker", "torre": "tower",
          "puente": "bridge", "casa": "house", "castillo": "castle", "espada": "sword", "escudo": "shield", "guitarra": "guitar",
          "corazon": "heart", "corazón": "heart", "cerebro": "brain", "craneo": "skull", "cráneo": "skull", "esqueleto": "skeleton",
          "dinosaurio": "dinosaur", "perro": "dog", "gato": "cat", "caballo": "horse", "tiburon": "shark", "tiburón": "shark",
          "dragon": "dragon", "dragón": "dragon", "sistema": "system", "solar": "solar", "planeta": "planet", "tierra": "earth",
          "luna": "moon", "reloj": "watch", "anillo": "ring", "silla": "chair", "mesa": "table", "arma": "weapon",
          "pistola": "pistol", "rifle": "rifle", "traje": "suit", "robot": "robot", "estatua": "statue", "piramide": "pyramid",
          "pirámide": "pyramid", "helicoptero": "helicopter", "helicóptero": "helicopter", "tanque": "tank", "submarino": "submarine"}


def holo_queries(what: str) -> list[str]:
    """What to search Sketchfab for, best first: as he said it, in English, then shorter (the name without the extra
    word in front: "armadura iron man" -> "iron man"). At most 4 searches."""
    words = what.split()
    en = [_ES_EN.get(w.lower(), w) for w in words]
    out = [" ".join(words), " ".join(en)]
    for k in range(len(en) - 1, 1, -1):  # without the words in front ("armadura", "casco"): the name stays, 2+ words
        out.append(" ".join(en[-k:]))
    seen, res = set(), []
    for q in out:
        if q.lower() not in seen:
            seen.add(q.lower()); res.append(q)
    return res[:4]


def holo_workdir() -> str:
    """A light folder for the hologram worker: only what modeling needs, so each step doesn't re-read his whole
    workspace (that made a hologram cost ~250k tokens)."""
    root = settings.ROOT
    folder = settings.DATA / "holo" / "worker"
    folder.mkdir(parents=True, exist_ok=True)
    note = (f"You are JARVIS's hologram worker on Windows. JARVIS_HOME is {root}.\n"
            f"First read {root / 'skills' / 'jarvis-holo' / 'SKILL.md'} and follow it ({{{{JARVIS_HOME}}}} there means {root}).\n"
            f"Commands: powershell -NoProfile -File \"{root / 'skills' / 'jarvis-pc' / 'pc.ps1'}\" holo | holo-file | holo-snap.\n"
            "Be brief: few steps, no exploring, no extra files. Address him as señor.\n")
    md = folder / "CLAUDE.md"
    if not md.exists() or md.read_text(encoding="utf-8") != note:
        md.write_text(note, encoding="utf-8")
    return str(folder)


HOLO_TURNS = 14  # the most steps the worker gets: every step re-sends its whole context (~20k tokens)
_holo_offer: dict = {}  # "no real model of X: shall I build it?" waiting for his yes
_BUILD_IT = re.compile(r"\bmodel[aá]lo\b|\barm[aá]lo\b|\bhacelo\b|\bconstru[ií]lo\b|\bbuild it\b|\bmake it\b", re.I)


def _holo_agent(text: str, tried: str, es: bool, say_es: bool, tell: Callable[[str, str], None]) -> None:
    """The worker builds it (the expensive path: only when there's no real model and he said yes, or it's a chart)."""
    try:
        before, used = holo.newest(), {}
        answer = brain.ask(HOLO_TASK.format(tried=tried) + text, timeout=1800, session=brain.side("holo"), usage=used,
                           about=text, workdir=holo_workdir(), max_turns=HOLO_TURNS)
        holo.spent(before, used)  # what it cost, always: on the hologram and under the answer
        cost = holo.tokens_line(used, es) or ("Tokens: el agente no los informó." if es else "Tokens: the agent didn't report them.")
        if not answer.strip():  # it hit the step limit
            answer = ("Corté el modelado para no gastar más, señor: quedó lo último que alcanzó a mostrar." if say_es
                      else "I stopped the modeling so it wouldn't cost more, sir: the last version it showed stays.")
        tell(answer.split("\n\n")[0].strip(), answer + "\n\n" + cost)
    except Exception as e:  # noqa: BLE001
        tell(("No pude terminar el modelado: " if say_es else "I couldn't finish the model: ") + type(e).__name__, str(e)[:300])
    finally:
        _holo_bg["busy"] = False


def _draw_chart(title: str, items: list, unit: str, which: list[str], es: bool, tokens: dict, where: str) -> str:
    """The chart scene, shown; the line to say."""
    before = holo.newest()
    path = holo.BASE / "charts" / f"chart-{int(time.time())}.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(holochart.scene(title, items, unit, which), encoding="utf-8")
    got = holo.built(str(path), title)
    if got.get("error"):
        return ("No pude armar el gráfico: " if es else "I couldn't build the chart: ") + got["error"]
    open_holo()
    holo.spent(before, tokens)
    names = {"bar": ("de barras", "bar"), "pie": ("circular", "pie"), "line": ("de líneas", "line")}
    brain.note(f"drew '{title}' as hologram charts ({', '.join(names[k][1] for k in which)}) with these numbers {where}: "
               f"{'; '.join(f'{n} {v:g}' for n, v in items)}{' ' + unit if unit else ''}. If he wants other numbers, he can say them")
    t = title[:1].lower() + title[1:] if title not in ("Gráfico", "Chart") else ""
    if es:
        kind = names[which[0]][0] if len(which) == 1 else ", ".join(names[k][0] for k in which[:-1]) + " y " + names[which[-1]][0]
        what = f"gráfico {kind}" if len(which) == 1 else f"gráficos {kind}"
        return f"Listo, señor: {t + ', en ' if t else ''}{what}."
    return f"There you go, sir: {title + ', as ' if t else ''}{' and '.join(names[k][1] for k in which)} chart{'s' if len(which) > 1 else ''}."


def holo_chart(text: str, es: bool, say_es: bool | None = None, tell: Callable[[str, str], None] | None = None,
               prefer_last: bool = False, title: str = "") -> str:
    """'hacé un gráfico de barras y uno circular en el holo' -> the numbers he gave, or the ones in JARVIS's last answer,
    drawn by a fixed scene (jarvis/holochart.py), 0 tokens. 'gráficos de las empresas que más valen' with no numbers
    around -> ONE small no-tools question for the data (~3.5k tokens), then drawn the same way. The agent used to write
    each chart: ~140k tokens, and it didn't see the conversation, so it made data up."""
    say_es = es if say_es is None else say_es
    which = holochart.kinds(text)
    zero = {"input": 0, "output": 0, "total": 0}
    items, unit = holochart.parse(text)
    if items:
        return _draw_chart("Gráfico" if es else "Chart", items, unit, which, es, zero, "he gave")
    about = holochart.topic(text)
    if (prefer_last or not about) and brain.last["answer"]:  # "un gráfico de eso": the list JARVIS just gave
        items, unit = holochart.parse(brain.last["answer"])
        if items:
            return _draw_chart(title or holochart.title_of(brain.last["user"]), items, unit, which, es, zero, "from your last answer")
    if not about:
        return ("¿Sobre qué quiere el gráfico, señor? Por ejemplo: «un gráfico de las empresas que más valen»." if es else
                "What should the chart be about, sir? For example: \"a chart of the most valuable companies\".")
    tell = tell or announce["done"] or (lambda _s, _f: None)
    box: dict = {"said": None, "late": False}
    lock, ready = threading.Lock(), threading.Event()

    def say(line: str, full: str) -> None:  # quick enough: it IS the answer; else told when it's ready
        with lock:
            box["said"], late = (line, full), box["late"]
        ready.set()
        if late:
            tell(line, full)

    def work() -> None:
        used: dict = {}
        try:
            got = brain.quick(holochart.DATA_ASK.format(q=text, lang="Spanish" if es else "English"), usage=used)
            items, unit, title = holochart.from_json(got)
            if not items:
                say("No conseguí los datos, señor." if say_es else "I couldn't get the data, sir.", got[:300])
                return
            said = _draw_chart(title or about, items, unit, which, say_es, used or zero, "you looked up (approximate, from what you know)")
            say(said, said + "\n\n" + (holo.tokens_line(used, es) or ""))
        except Exception as e:  # noqa: BLE001
            say(("No pude armar el gráfico: " if say_es else "I couldn't build the chart: ") + type(e).__name__, str(e)[:300])
    _in_thread(work)
    ready.wait(12)
    with lock:
        box["late"] = box["said"] is None
        if box["said"]:
            return box["said"][0]  # (the Holo view shows the tokens)
    return "Busco los datos y lo armo, señor; le aviso." if es else "Getting the numbers and drawing it, sir."


HOLO_INTENT = """JARVIS (a voice assistant that shows 3D holograms and 3D charts) got this request: «{text}»
The conversation just before: he said «{user}»; JARVIS answered «{answer}»
Reply with JSON only:
{{"kind": "model" | "chart" | "surprise" | "unclear",
 "search": "for a model: English words to find a real 3D model on Sketchfab (brand + model, or the thing's plain name), else empty",
 "spoken": "for a model: its short name in the language of his request, else empty",
 "uses_previous": true if it refers to what was just talked about ("hacelo", "eso", "esos datos"), else false,
 "title": "for a chart: a short title in his language (e.g. Los 5 mejores juegos de la historia), else empty",
 "answer_first": true if he ALSO asks a question that must be answered before drawing (e.g. "cuáles son los 5 mejores juegos y luego armame un holo"), else false}}
"surprise" = he lets JARVIS pick. "chart" = numbers, rankings, lists, comparisons (also when answer_first). "unclear" = no way to tell what to show."""
_SEQUENCE = re.compile(r"\b(?:luego|despu[eé]s|and then|then|y (?:me )?(?:arm|hac|mostr|pas)\w*)\b|\b(?:cu[aá]l(?:es)?|qui[eé]n(?:es)?|d[ií]me|decime|what|which|who)\b", re.I)
_holo_after: dict = {}  # "dime X y luego armame un holo": drawn from the answer when it comes


def holo_intent(text: str) -> dict:
    """What he wants, read by one small no-tools call (~1.6k tokens, ~3 s) instead of guessing from words: for
    requests the quick word rules can't be sure of ("son los 5 mejores juegos y luego me armas un holo porfa")."""
    used: dict = {}
    try:
        got = brain.quick(HOLO_INTENT.format(text=text[:400], user=brain.last["user"][-300:], answer=brain.last["answer"][:900]), usage=used, timeout=25)
        m = re.search(r"\{.*\}", got, re.S)
        spec = json.loads(m.group(0)) if m else {}
    except Exception as e:  # noqa: BLE001
        print("holo intent:", type(e).__name__, e)
        spec = {}
    spec["tokens"] = used
    if spec.get("kind") not in ("model", "chart", "surprise", "unclear"):
        spec["kind"] = "unclear"
    return spec


def _holo_answered(user: str, answer: str) -> None:
    """After the agent answered the question part of "dime X y luego armame un holo": the hologram, from that answer."""
    job = dict(_holo_after)
    if not job or time.time() - job.get("at", 0) > 300:
        return
    _holo_after.clear()

    def run() -> None:
        es = job["lang"] == "es"
        say_es = es and not settings.load().get("speak_english")
        tell = announce["done"] or (lambda _s, _f: None)
        if holochart.parse(answer)[0]:
            said = holo_chart(job["text"], es, say_es, tell, prefer_last=True, title=job.get("title") or "")
        else:
            spec = holo_intent(job["text"])
            said = holo_reply(f"holograma de {spec['search']}", job["lang"]) if spec.get("kind") == "model" and spec.get("search") else None
        if said:
            tell(said, said)
    _in_thread(run)


brain.after_answer.append(_holo_answered)


def holo_reply(text: str, lang: str, done: Callable[[str, str], None] | None = None) -> str | None:
    """A hologram request. A real Sketchfab model is tried first, right here: found within a few seconds, the answer IS
    "here it is". No real model: he's asked before the worker builds one (that costs ~100-300k tokens). Charts and
    diagrams have no real model, so the worker builds those straight away, with a step limit."""
    es = lang == "es"
    tell = done or announce["done"] or (lambda _s, _f: None)
    say_es = es and not settings.load().get("speak_english")  # what is said out loud goes in the voice's language
    offer = _holo_offer.get("text") if time.time() - _holo_offer.get("at", 0) < 120 else None
    if offer and (_YES.match(text) or (_BUILD_IT.search(text) and len(text.split()) <= 4)) and not _holo_bg["busy"]:  # "sí, modelalo"
        _holo_offer.clear()
        _holo_bg["busy"] = True
        _in_thread(lambda: _holo_agent(offer, f"Sketchfab had no real model of it. ", es, say_es, tell))
        return "Lo modelo y le aviso, señor." if es else "Building it now, sir. I'll let you know."
    if not _HOLO.search(text):
        return None
    if _holo_bg["busy"]:
        return "Todavía estoy modelando el anterior, señor." if es else "I'm still modeling the last one, sir."
    _holo_offer.clear()
    surprise = holo_surprise(text)
    what = "" if surprise else holo_subject(text)
    request = text  # what the worker gets if he says "sí, modelalo"
    charty = re.search(r"gr[aá]fic|chart|graph|diagram|estad[ií]st|barras|circular|torta", text, re.I)
    # sure from the words alone: "holo de un Audi R8", "un gráfico de barras: enero 10...", "un holo sorpresa"
    sure = (surprise and not _SEQUENCE.search(text)) or (charty and holochart.parse(text)[0]) or \
        (what and not charty and len(what.split()) <= 5 and len(text.split()) <= 14 and not _SEQUENCE.search(text))
    intent: dict = {}
    if not sure:  # anything else: read it properly (one small call), never guess
        intent = holo_intent(text)
        kind = intent["kind"]
        if intent.get("answer_first"):  # the agent answers the question; the hologram is drawn from that answer
            _holo_after.update(text=text, lang=lang, at=time.time(), title=str(intent.get("title") or "")[:70])
            brain.note("he asked a question AND for a hologram of it: answer ONLY the question, in words. JARVIS draws the "
                       "hologram from your answer by itself right after: don't make any hologram, chart, file or web page")
            return None
        if kind == "unclear":
            return "¿De qué lo quiere, señor?" if es else "Of what, sir?"
        if kind == "chart":
            return holo_chart(brain.last["user"] if intent.get("uses_previous") and brain.last["user"] else text, es, say_es, tell,
                              prefer_last=bool(intent.get("uses_previous")), title=str(intent.get("title") or "")[:70])
        surprise = kind == "surprise"
        what = "" if surprise else str(intent.get("search") or "").strip()[:80]
        if not what and not surprise:
            return "¿De qué lo quiere, señor?" if es else "Of what, sir?"
        if intent.get("uses_previous") and brain.last["user"]:
            request = brain.last["user"]
    elif charty:
        return holo_chart(text, es, say_es, tell)  # drawn here from his numbers: no agent, no tokens
    name = str(intent.get("spoken") or "").strip() or (what.title() if what.islower() else what)
    shown = {i.get("query") for i in holo._index()[:12]}  # a surprise isn't something he just saw
    picks = [p for p in random.sample(HOLO_SURPRISES, len(HOLO_SURPRISES)) if p[1].lower() not in shown][:4] if surprise else []
    if surprise and not picks:
        picks = random.sample(HOLO_SURPRISES, 4)
    _holo_bg["busy"] = True
    said = {"es": name, "en": name}
    ready = (lambda es_: (f"Listo, señor: {said['es']}." if es_ else f"There you go, sir: {said['en']}.") if not surprise else
             (f"Le elegí {said['es']}, señor." if es_ else f"I picked {said['en']} for you, sir."))
    nothing = (lambda es_: ("No pude traerle una sorpresa ahora, señor. Dígame qué quiere ver." if es_ else
                            "I couldn't get you a surprise right now, sir. Tell me what you'd like to see.")) if surprise else \
        (lambda es_: ("No entendí bien qué mostrar, señor. ¿De qué lo quiere?" if es_ else "I didn't quite get what to show, sir. Of what?")
         if unsure["yes"] else f"No encontré un modelo real de {name}, señor. ¿Lo modelo yo? Gasta bastantes tokens." if es_
         else f"I found no real model of {name}, sir. Shall I build one? It takes quite a few tokens.")
    unsure = {"yes": False}
    first: dict = {"answered": False, "found": None}
    lock, decided = threading.Lock(), threading.Event()

    def work() -> None:
        try:
            before = holo.newest()
            got: dict = {}
            for es_name, en_name in (picks or [(what, what)]):
                for q in holo_queries(en_name):  # real model: no agent, no tokens
                    got = holo.find(q, strict=True)
                    if got.get("entry") or got.get("error") == "NO_TOKEN":
                        break
                if got.get("entry") or got.get("error") == "NO_TOKEN":
                    if picks:
                        said.update(es=es_name, en=en_name)
                    break
            if not got.get("entry") and got.get("error") != "NO_TOKEN" and not picks and not intent:  # the words misled: read it properly once
                again = holo_intent(text)
                if again["kind"] == "model" and again.get("search") and again["search"].lower() != what.lower():
                    for q in holo_queries(again["search"]):
                        got = holo.find(q, strict=True)
                        if got.get("entry"):
                            said.update(es=again.get("spoken") or again["search"], en=again["search"])
                            break
                elif again["kind"] != "model":
                    unsure["yes"] = True  # don't offer to build a guess
            entry = got.get("entry")
            if entry:  # the view picks it up in ~1 s: he's told now, while it loads, not after it confirms
                open_holo()
                holo.spent(before, {"input": 0, "output": 0, "total": 0})
                why = ("he asked for a surprise hologram of your choice, so you picked" if surprise else "he asked for a hologram, so you showed")
                brain.note(f"{why} '{entry.get('title')}' (a real Sketchfab model{', by ' + entry['credit'] if entry.get('credit') else ''}) "
                           "in the Holo view. If he asks why, it's your pick: say so naturally (well-known, looks great in 3D)")
            elif not surprise and not unsure["yes"]:  # (a surprise that found nothing isn't worth tokens: he just hears so)
                _holo_offer.update(text=request, at=time.time())
            with lock:
                late, first["found"] = first["answered"], bool(entry)
            decided.set()
            credit = (f" ({entry['credit']}, {entry['license']}, Sketchfab)" if entry and entry.get("credit") else "")
            if late:  # he was told "looking for it": now say how it went
                if entry:
                    tell(ready(say_es), f"{entry['title']}{credit}\n\n" + ("Tokens: 0 (modelo real de Sketchfab, sin usar al agente)."
                                                                         if es else "Tokens: 0 (a real Sketchfab model, no agent needed)."))
                else:
                    tell(nothing(say_es), nothing(es))
            if entry:  # the view says if it couldn't show it after all (then the next try picks another model)
                seen = holo._wait(entry["n"], 40)
                if seen is not None and not seen.get("ok"):
                    tell("No pude mostrarlo, señor; pídamelo de nuevo." if say_es else "I couldn't show it, sir; ask me again.",
                         f"{entry['title']}: {seen.get('error')}")
        except Exception as e:  # noqa: BLE001
            decided.set()
            tell(("No pude buscarlo: " if say_es else "I couldn't look it up: ") + type(e).__name__, str(e)[:300])
        finally:
            _holo_bg["busy"] = False
    fresh = time.time() - _show["seen"] > 10  # no panel open: it opens now and takes a moment to load
    open_holo()  # open the view now, while Sketchfab is searched, not after
    _in_thread(work)
    decided.wait(8.0 if fresh else 5.0)
    with lock:
        first["answered"] = True
        found = first["found"]
    if found:
        return ready(es)
    if found is None:
        return "Lo busco, señor; le aviso." if es else "Looking for it, sir."
    return nothing(es)


# ---------- PC metrics out loud, and WhatsApp to your contacts (with a yes first) ----------

# the whole phrase (addressed.only): "explicame las métricas de YouTube" is the agent's
_METRICS = (r"c[oó]mo (?:va|anda|est[aá]) (?:la|mi) (?:pc|compu\w*)(?: ahora)?|(?:las |mis )?m[eé]tricas(?: de (?:la|mi) (?:pc|compu\w*))?|"
            r"(?:dame |pasame )?(?:el )?(?:estado|uso) de (?:la|mi) (?:pc|compu\w*)|how(?:'s| is) (?:my|the) pc(?: doing)?|(?:my )?pc stats")
_MESSAGE = re.compile(r"(?:dec[ií]le|mand[aá]le|escrib[ií]le|avis[aá]le|tell|text|message)\s+(?:a\s+)?([\w.]+)\s*(?:que|:|,|that)?\s+(.+)", re.I)


def gpu_percent() -> int | None:
    r = subprocess.run(["powershell", "-NoProfile", "-Command", r"((Get-Counter '\GPU Engine(*engtype_3D)\Utilization Percentage')"
                        ".CounterSamples | Measure-Object CookedValue -Sum).Sum"], capture_output=True, text=True,
                       timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        return min(100, round(float(r.stdout.strip().replace(",", "."))))
    except ValueError:
        return None


def metrics_reply(text: str, lang: str) -> str | None:
    from . import hardware
    if reply := hardware.reply(text, lang):  # temperatures, fans, RGB
        return reply
    from .addressed import only
    if not only(_METRICS, text):
        return None
    import psutil
    cpu, ram, gpu = psutil.cpu_percent(interval=1), psutil.virtual_memory().percent, gpu_percent()
    top = max(psutil.process_iter(["name", "memory_info"]), key=lambda p: p.info["memory_info"].rss if p.info["memory_info"] else 0)
    name = (top.info["name"] or "?").removesuffix(".exe")
    g = f", GPU {gpu}%" if gpu is not None else ""
    if lang == "es":
        return f"CPU {cpu:.0f}%{g}, RAM {ram:.0f}%. Lo que más memoria usa: {name}."
    return f"CPU {cpu:.0f}%{g}, RAM {ram:.0f}%. Using the most memory: {name}."


def message_reply(text: str, lang: str) -> str | None:
    """'tell Ana I'm running late' -> asks first, then your agent sends it. Only to settings' whatsapp_contacts."""
    import difflib
    m = _MESSAGE.search(text)
    contacts = settings.load().get("whatsapp_contacts") or []
    if not m or not contacts:
        return None
    low = [c.lower() for c in contacts]
    hit = difflib.get_close_matches(m.group(1).lower(), low, n=1, cutoff=0.7)
    if not hit:
        return None
    who, what, es = contacts[low.index(hit[0])], m.group(2).strip().rstrip("."), lang == "es"

    def send() -> str:
        return brain.ask(f"[VOICE - the user confirmed out loud] Send this WhatsApp message to {who}, exactly as written: "
                         f"«{what}». Then answer in one short sentence.", timeout=120)
    _pending.update(run=send, at=time.time())
    return f"¿Le mando a {who}: «{what}»?" if es else f"Shall I send {who}: \"{what}\"?"


def whatsapp_me(text: str) -> str | None:
    """To his own WhatsApp chat (settings whatsapp_me) through the gateway connection the panel already has:
    ~1 s, instead of starting OpenClaw's whole CLI (`openclaw message send`) for one message. Returns an error, or None."""
    import uuid
    me = str(settings.load().get("whatsapp_me", "")).strip()
    if not me:
        return 'Set your number first: "whatsapp_me": "+591..." in data\\settings.json.'
    if not text.strip():
        return "Empty message."
    t0 = time.time()
    r = gateway().call("send", {"to": me, "message": text, "channel": "whatsapp", "idempotencyKey": str(uuid.uuid4())}, timeout=30)
    print(time.strftime("%H:%M:%S"), f"whatsapp-me: sent in {time.time() - t0:.2f}s ({r.get('messageId', '?')})")
    return None


# ---------- "show me": big answers go to the panel instead of being read aloud ----------

_SHOW = re.compile(r"^\W*(?:jarvis\W+)?(?:mu[eé]strame|mostrame|show me|display)\b", re.I)
_show = {"id": 0, "title": "", "text": "", "time": "", "seen": 0.0}


def show_reply(text: str, lang: str, done: Callable[[str], None]) -> str | None:
    """Asks the agent for something to look at, puts it in the panel's Show section and opens it."""
    if not _SHOW.search(text) or re.search(r"pantalla|screen", text, re.I):  # "show me my screen" is the screenshot
        return None

    def work() -> None:
        try:
            answer = brain.ask("[SHOW - this answer is DISPLAYED in a panel, not read aloud. Start with ONE short sentence "
                               "to say out loud, then a blank line, then the content in markdown: tables, lists and "
                               "headings welcome.]\n" + text, timeout=300)
        except Exception as e:  # noqa: BLE001
            answer = f"{type(e).__name__}: {e}"[:300]
        spoken, _, body = answer.partition("\n\n")
        _show.update(id=_show["id"] + 1, title=text[:120], text=body.strip() or spoken, time=time.strftime("%H:%M"))
        if time.time() - _show["seen"] > 10:  # no panel open: open one
            os.startfile(f"http://127.0.0.1:{PORT}/#show")
        done(spoken.strip())
    _in_thread(work)
    return "Ahora se lo muestro, señor." if lang == "es" else "Putting it on screen, sir."


def open_holo() -> None:
    """A new hologram: an open panel jumps to its Holo tab by itself; with none open, open one there."""
    _cache.pop("holo", None)
    if time.time() - _show["seen"] > 10 and time.time() - _show.get("opened", 0) > 20 and hasattr(os, "startfile"):
        _show["opened"] = time.time()  # one tab, even if it's still loading when the model arrives
        os.startfile(f"http://127.0.0.1:{PORT}/#hologram")


_pending: dict = {}  # a mode waiting for your "yes" (modes with "confirm")
_YES = re.compile(r"^\W*(s[ií]|dale|ok|okay|yes|yeah|sure|hazlo|hacelo|segu[ií]|sigue|adelante|go|do it|confirmo|proced[eé]?|proceed|c)\b", re.I)


def mode_reply(text: str, lang: str = "en") -> str | None:
    """Voice/chat shortcut for modes. Returns what to answer, or None if the text isn't about a mode.
    A mode with "confirm" asks first; the next message decides (yes runs it, anything else cancels)."""
    es = lang == "es"
    if _pending:
        go, at = _pending.pop("run"), _pending.pop("at")
        if time.time() - at < 60 and _YES.match(text):
            return go()
        if re.match(r"^\W*(no|nah|cancel|cancela|para|stop)\b", text, re.I):
            return "Cancelado, señor." if es else "Cancelled, sir."
    mode = mode_for(text)
    if not mode:
        return None
    if mode.get("confirm"):
        _pending.update(run=lambda: run_mode(mode["id"]) or (f"Modo {mode.get('title') or mode['id']}, señor." if es
                        else f"{mode.get('title') or mode['id']} mode, sir."), at=time.time())
        return mode["confirm"]
    return run_mode(mode["id"]) or (f"Modo {mode.get('title') or mode['id']}, señor." if es else f"{mode.get('title') or mode['id']} mode, sir.")


def ask_first(mode: dict, by: str, es: bool) -> str | None:
    """Claps or a gesture started a mode that closes apps (or has "confirm"): ask first, the next "sí" runs it.
    Returns the question, or None when the mode can just run. A pop in the mic once ran Juego and closed everything."""
    close = mode.get("close") or []
    if not (close or mode.get("confirm")):
        return None
    title = mode.get("title") or mode["id"]
    _pending.update(run=lambda: run_mode(mode["id"], by=by) or (f"Modo {title}, señor." if es else f"{title} mode, sir."),
                    at=time.time())
    apps = ", ".join(str(a).split(".")[0] for a in (close if isinstance(close, list) else [close])[:4])  # WhatsApp.Root -> WhatsApp
    if not apps:
        return mode["confirm"]
    if es:
        return f"Modo {title}: cierra {apps}. ¿Sigo, señor?"
    return f"{title} mode closes {apps}. Shall I, sir?"


def run_mode(mode_id: str, leaving: bool = False, by: str = "the panel or a voice shortcut") -> str | None:
    mode = next((m for m in settings.modes() if m.get("id") == mode_id), None)
    if mode is None:
        return "Unknown mode."
    with _mode_lock:  # checked and taken in one step: two quick presses used to both see "free" and run it twice
        if _mode["state"] == "running":
            return "A mode is already running."
        _mode.update(name=mode.get("title") or mode_id, state="running", result="", time=time.strftime("%H:%M"))

    def work() -> None:
        try:
            if leaving:
                result = "JARVIS: " + brain.ask("[PANEL] " + mode["exit_message"], timeout=120)
                _mode["active"] = None
            else:
                _mode["game_until"] = time.time() + 4 * 3600 if mode.get("game") else 0  # proactive watches harder
                result = _ps("mode", mode_id, timeout=120)
                from .house import follow_mode
                follow_mode(mode)  # game: JARVIS moves to his light house; anything else: back home
                if mode.get("tell_agent"):
                    result += "\nJARVIS: " + brain.ask("[PANEL] " + mode["tell_agent"], timeout=120)
                _mode["active"] = mode_id if mode.get("exit_message") else _mode["active"]
            _mode.update(state="done", result=result)
            brain.note(f"{'left' if leaving else 'ran'} the '{mode.get('title') or mode_id}' mode (started by {by}): {result[:200]}")
        except Exception as e:  # noqa: BLE001
            _mode.update(state="error", result=f"{type(e).__name__}: {e}"[:300])

    _in_thread(work)
    return None


def send_chat(text: str) -> str | None:
    if _chat["waiting"]:
        return "JARVIS is still answering your last message."

    def work() -> None:
        _chat.update(waiting=True, error="")
        try:
            brain.ask(brain.CHAT_TAG + text)
        except Exception as e:  # noqa: BLE001
            _chat["error"] = f"{type(e).__name__}: {e}"[:200]
        finally:
            _chat["waiting"] = False
            _cache.pop("chat", None)

    _in_thread(work)
    return None


def automation(job_id: str, action: str, data: dict | None = None) -> str | None:
    from . import reminders
    if action == "add":  # the panel's form: same as "recordame…" by voice
        data = data or {}
        try:
            out = reminders.main(["add", str(data.get("when", "")).strip(), str(data.get("text", "")).strip()[:200]] + ([data["repeat"]] if data.get("repeat") else []))
        except ValueError:
            return "When: 16:30, +10m, +2h or 2026-11-28T09:00."
        _cache.pop("automations", None)
        return None if out.startswith("Saved") else out
    if job_id.startswith("local:"):
        _cache.pop("automations", None)
        return None if reminders.main(["remove", job_id[6:]]) == "Removed." else "That reminder is gone."
    if kind() != "openclaw":
        return "OpenClaw only."
    g = gateway()
    if action == "run":
        g.call("cron.run", {"id": job_id})
    elif action in ("pause", "resume"):
        g.call("cron.update", {"id": job_id, "patch": {"enabled": action == "resume"}})
    else:
        return "Unknown action."
    _cache.pop("automations", None)
    return None


# ---------- server ----------

# ---------- control: model, music, quick actions, settings ----------

OPENCLAW_JSON = Path.home() / ".openclaw" / "openclaw.json"
LIGHT_MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]  # the light house is one `claude`: Claude only
TOGGLES = ("speak_english", "interruptible")


def models() -> dict:
    """OpenClaw: the primary model and the ones its allowlist lets you pick. Others: read-only."""
    if kind() == "claude-cli":  # picked here, used from his next message on (brain switches it mid-conversation)
        return {"current": settings.load()["agent"].get("model", ""), "allowed": LIGHT_MODELS, "fallbacks": [], "can_set": True}
    if kind() != "openclaw":
        return {"current": settings.load()["agent"].get("model", ""), "allowed": [], "fallbacks": [], "can_set": False}
    d = json.loads(OPENCLAW_JSON.read_text(encoding="utf-8-sig"))["agents"]["defaults"]
    model = d.get("model", {})
    allowed = d.get("modelPolicy", {}).get("allow") or sorted(k for k in d.get("models", {}) if "*" not in k)
    try:  # what the conversation really uses (it can be pinned to another model than the default)
        main = next(s for s in gateway().call("sessions.list", {}).get("sessions", []) if s.get("key") == settings.load()["agent"]["session"])
        current = f"{main.get('modelProvider')}/{main.get('model')}" if main.get("model") else model.get("primary", "")
    except Exception:  # noqa: BLE001
        current = model.get("primary", "")
    return {"current": current, "fallbacks": model.get("fallbacks", []), "allowed": allowed, "can_set": True}


def _set_default_model(value: str) -> None:
    """agents.defaults.model.primary in openclaw.json, off the panel's clock (the conversation already moved)."""
    t0 = time.time()
    try:
        r = subprocess.run(["openclaw.cmd", "config", "set", "agents.defaults.model.primary", value], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=120, creationflags=subprocess.CREATE_NO_WINDOW)
        print(time.strftime("%H:%M:%S"), f"model: default {value} in {time.time() - t0:.1f}s" +
              ("" if r.returncode == 0 else " FAILED: " + (r.stderr or r.stdout).strip()[-200:]))
    except Exception as e:  # noqa: BLE001
        print(time.strftime("%H:%M:%S"), "model: couldn't set the default:", e)
    _cache.pop("models", None)


def house_up() -> bool:
    from . import house
    return house.gateway_up()


def control_info() -> dict:
    s = settings.load()
    from . import house
    return {"models": _cached("models", 10, models), "settings": {k: bool(s[k]) for k in TOGGLES},
            "house": {"where": house.where(), "moving": house._moving.locked(), "can": bool(s.get("agent_openclaw"))},
            "restart": brain.can_restart()}


def control(action: str, value: str) -> str | None:
    """Buttons of the Control section. Returns an error, or None."""
    if action == "model":
        info = models()
        if not info["can_set"] or value not in info["allowed"]:
            return "That model isn't in your agent's allowed list."
        if kind() == "claude-cli":
            settings.save("agent", {**settings.load()["agent"], "model": value})
            _cache.pop("models", None)
            return None
        # The conversation first, through the gateway connection we already have: instant, and it's what JARVIS answers
        # with. The default (other chats, cron) goes in the background: `openclaw config set` is a whole Node start
        # (~10-20 s on Windows) and the panel used to wait for it before saying anything.
        t0 = time.time()
        try:
            gateway().call("sessions.patch", {"key": settings.load()["agent"]["session"], "model": value}, timeout=10)
        except Exception as e:  # noqa: BLE001
            return f"Couldn't change this conversation's model: {e}"[:240]
        _cache.pop("models", None); _cache.pop("main", None)
        print(time.strftime("%H:%M:%S"), f"model: conversation on {value} in {time.time() - t0:.2f}s")
        _in_thread(lambda: _set_default_model(value))
        return None
    if action == "music" and value in ("play", "pause", "next", "previous"):
        _in_thread(lambda: (_ps("music", value), _cache.pop("music", None)))
    elif action == "volume" and value in ("up", "down", "mute"):
        _ps("volume", value)
    elif action == "setting" and value in TOGGLES:
        settings.save(value, not settings.load()[value])
    elif action == "house" and value in ("light", "big", "light-soon"):  # by hand, e.g. when Claude's limit runs out
        from . import house
        if not settings.load().get("agent_openclaw"):
            return "Only one house: add agent_openclaw to data/settings.json."
        if value == "light-soon":  # asked from inside OpenClaw (pc.ps1 house light): let him answer before closing it
            _in_thread(lambda: (time.sleep(8), house.to_light("he asked you to come back to it, OpenClaw is closed", tell=True)))
        else:
            _in_thread(house.to_light if value == "light" else house.to_big)
        _cache.pop("models", None); _cache.pop("agent", None)
    elif action == "restart_agent":
        return None if brain.restart(by_hand=True) else "Set agent.restart_command in data/settings.json first (how your agent starts)."
    elif action == "screenshot":
        _in_thread(lambda: os.startfile(_ps("screenshot")))
    elif action == "folder":
        os.startfile(settings.DATA)
    else:
        return "Unknown action."
    return None


def status(orb: Callable[[], dict]) -> dict:
    _show["seen"] = time.time()  # an open panel polls this every few seconds
    up = _cached("agent", 5, brain.alive)
    return {"now": time.strftime("%H:%M:%S"), "agent": up, "kind": kind(), "orb": orb(),
            "main": _cached("main", 6, main_session) if up and kind() == "openclaw" else {},
            "timings": _cached("timings", 3, timings), "music": _cached("music", 8, music),
            "pc": _cached("pc", 20, pc), "temps": _cached("temps", 5, _temps), "crashes": _cached("crashes", 300, crashes), "tokens": _cached("tokens", 30, brain.tokens_today),
            "modes": modes(), "mode": _mode, "chat": _chat, "show": {"id": _show["id"]}, "look": look(),
            "holo": {"id": _cached("holo", 1, holo.current_id)}}


def _temps() -> dict:
    """Just the CPU temperature for Home, when LibreHardwareMonitor is there."""
    from . import hardware
    s = hardware.sensors()
    return {"cpu_c": s.get("cpu_c")} if "error" not in s else {}


def look() -> str:
    """Changes when the panel's looks do (data/identity.json or panel.html): the open panel reloads itself."""
    return "|".join(str(p.stat().st_mtime_ns) if p.exists() else "-" for p in (settings.IDENTITY, HERE / "panel.html"))


OPENCLAW_ONLY = {"/api/tokens": ("tokens", 60, tokens),
                 "/api/sessions": ("sessions", 10, sessions), "/api/logs": ("logs", 4, logs)}
THREE_FILES = {"/static/three/three-holo.js": "text/javascript; charset=utf-8", "/static/three/draco/draco_wasm_wrapper.js":
               "text/javascript; charset=utf-8", "/static/three/draco/draco_decoder.wasm": "application/wasm",
               "/static/holo-kit.js": "text/javascript; charset=utf-8"}
ICONS = {"/static/orb-192.png": (192, False), "/static/orb-512.png": (512, False),
         "/static/orb-maskable.png": (512, True), "/static/orb.ico": (0, False), "/favicon.ico": (0, False)}


def start(orb: Callable[[], dict]) -> str | None:
    """Starts the panel in a thread. Returns its URL, or None if the port is busy."""
    page = HERE / "panel.html"  # read on every visit: editing it doesn't need an orb restart
    from . import hardware
    if hardware.HELD.exists():  # the last JARVIS died holding fans down: back to automatic
        _in_thread(hardware.release_all)
    _in_thread(hardware.restore_lights)  # the colors you last chose, after a restart
    hardware.serve_requests()  # your agent's fan / RGB asks (python jarvis/hardware.py "<words>")

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8", frame: str = "DENY") -> None:
            try:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Frame-Options", frame)
                self.end_headers()
                self.wfile.write(body)
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
                pass  # the browser left mid-answer

        def _json(self, data, code: int = 200) -> None:
            self._send(code, json.dumps(data, ensure_ascii=False).encode())

        def do_GET(self) -> None:  # noqa: N802
            if self.headers.get("Host") not in HOSTS:  # odd names pointing to 127.0.0.1 (DNS rebinding)
                return self._json({"error": "host"}, 403)
            path = self.path.split("?")[0]
            if path in ("/", "/index.html"):
                ident = settings.identity()
                html = page.read_text(encoding="utf-8").replace("__KEY__", KEY).replace("__LANG__", settings.load()["language"])
                html = html.replace("__GRAPH__", "" if settings.load()["graph"] else "hidden")
                for k in ("name", "short", "letter", "color"):
                    html = html.replace(f"__{k.upper()}__", ident[k])
                return self._send(200, html.encode(), "text/html; charset=utf-8")
            if path in ICONS:  # the orb icon in your agent's letter and color
                from .icon import draw, ico
                ident = settings.identity()
                if path.endswith(".ico"):
                    return self._send(200, ico(ident["letter"], ident["color"]), "image/x-icon")
                size, maskable = ICONS[path]
                return self._send(200, draw(ident["letter"], ident["color"], size, maskable), "image/png")
            if path == "/static/manifest.webmanifest":
                ident = settings.identity()
                manifest = json.loads((HERE / "static" / "manifest.webmanifest").read_text(encoding="utf-8"))
                manifest.update(name=ident["name"], short_name=ident["short"])
                return self._send(200, json.dumps(manifest).encode(), "application/manifest+json")
            if path == "/graph":  # your own graph page (settings "graph"), shown in the Graph tab
                file = Path(settings.load()["graph"] or "-")
                if file.suffix.lower() != ".html" or not file.is_file():
                    return self._json({"error": "not found"}, 404)
                skin = (HERE / "static" / "graph-skin.html").read_bytes()  # lights and community focus, kept apart from graphify's file
                return self._send(200, file.read_bytes().replace(b"</body>", skin + b"</body>", 1), "text/html; charset=utf-8", frame="SAMEORIGIN")
            if path == "/holo":  # the Holo view (holograms you turn with the mouse), alone or inside the panel's Holo tab
                ident = settings.identity()
                html = (HERE / "static" / "holo.html").read_text(encoding="utf-8").replace("__KEY__", KEY).replace("__BOOT__", BOOT).replace("__LANG__", settings.load()["language"])
                for k in ("name", "short", "color"):
                    html = html.replace(f"__{k.upper()}__", ident[k])
                return self._send(200, html.encode(), "text/html; charset=utf-8", frame="SAMEORIGIN")
            if path in THREE_FILES:  # three.js for the Holo view, kept here so it works offline
                return self._send(200, (HERE / path.lstrip("/")).read_bytes(), THREE_FILES[path])
            if path.startswith("/holo/files/"):
                from urllib.parse import unquote
                got = holo.file(unquote(path[len("/holo/files/"):]))
                return self._send(200, *got) if got else self._json({"error": "not found"}, 404)
            if path == "/api/holo":
                return self._json({**holo.state(), "boot": BOOT})
            if path == "/api/orblog":
                return self._json(orb_log()[::-1])
            if path == "/api/status":
                return self._json(status(orb))
            if path == "/api/control":
                return self._json(control_info())
            if path == "/api/show":
                return self._json({k: _show[k] for k in ("id", "title", "text", "time")})
            if path == "/api/chat":
                return self._json(_cached("chat", 2, chat) if _cached("agent", 5, brain.alive) else {"error": "agent_down"})
            if path == "/api/hardware":  # temperatures and fans (LibreHardwareMonitor), lights (OpenRGB)
                from . import hardware
                return self._json(_cached("hardware", 2, hardware.state))
            if path == "/api/actions":  # every action with its model and tokens, grouped by task (jarvis/actions.py)
                from . import actions
                return self._json(_cached("actions", 3, lambda: actions.summary(settings.load()["agent"])))
            if path == "/api/automations":  # your reminders here, plus OpenClaw's scheduled tasks when it's the agent
                return self._json(_cached("automations", 8, automations))
            if path in OPENCLAW_ONLY:
                if kind() != "openclaw":
                    return self._json({"error": "openclaw_only"})
                if not _cached("agent", 5, brain.alive):
                    return self._json({"error": "agent_down"})
                return self._json(_cached(*OPENCLAW_ONLY[path]))
            self._json({"error": "not found"}, 404)

        def do_POST(self) -> None:  # noqa: N802
            origin = self.headers.get("Origin")
            if (self.headers.get("Host") not in HOSTS or (origin and origin.split("//")[-1] not in HOSTS)
                    or not secrets.compare_digest(self.headers.get("X-Jarvis-Key", ""), KEY)):
                return self._json({"error": "forbidden"}, 403)
            try:
                limit = 16_000_000 if self.path.startswith("/api/holo") else 20000  # the Holo view sends its snapshots
                size = min(int(self.headers.get("Content-Length") or 0), limit)
                data = json.loads(self.rfile.read(size) or b"{}")
                path = self.path.split("?")[0]
                if path == "/api/holo":  # pc.ps1 holo / holo-file (your agent), and the Holo view saying it showed it
                    _cache.pop("holo", None)
                    return self._json(holo.post(data, open_holo, settings.load()["language"]))
                if path == "/api/mode":
                    error = run_mode(str(data.get("id", "")), bool(data.get("leave")))
                elif path == "/api/chat":
                    text = str(data.get("text", "")).strip()[:4000]
                    lang = settings.load()["language"]
                    if text.lower() in ("/new", "/reset") and kind() == "openclaw":  # a real new session, not a message
                        gateway().call("sessions.reset", {"key": settings.load()["agent"]["session"]})
                        _cache.pop("chat", None)
                        return self._json({"ok": True, "error": None})
                    from .intent import local_reply  # the same shortcuts as by voice (jarvis/intent.py)
                    reply = local_reply(text, lang, done=announce.get("done")) if text else None
                    error = reply if reply else (send_chat(text) if text else "Empty message.")  # the reply shows as a toast
                elif path == "/api/control":
                    error = control(str(data.get("action", "")), str(data.get("value", "")))
                elif path == "/api/whatsapp-me":  # pc.ps1 whatsapp-me: the fast way, while OpenClaw is up
                    error = whatsapp_me(str(data.get("text", ""))[:6000]) if house_up() else "OpenClaw is closed (light house)."
                elif path == "/api/task":
                    task = TASKS.get(str(data.get("task", "")))
                    error = send_chat(task) if task else "Unknown task."
                elif path == "/api/automation":
                    error = automation(str(data.get("id", "")), str(data.get("action", "")), data)
                elif path == "/api/hardware":
                    from . import hardware
                    error = hardware.act(data)
                    _cache.pop("hardware", None); _cache.pop("temps", None)
                else:
                    return self._json({"error": "not found"}, 404)
            except Exception as e:  # noqa: BLE001
                error = f"{type(e).__name__}: {e}"[:240]
            self._json({"ok": not error, "error": error})

        def log_message(self, *_args) -> None:  # no noise in the log
            pass

    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError as e:
        print(f"Panel: couldn't open port {PORT}: {e}")
        return None
    try:  # so pc.ps1 (your agent's PC shortcuts) can ask the orb for things: WhatsApp in ~1 s, changing houses
        (settings.DATA / "panel.key").write_text(KEY, encoding="utf-8")
    except OSError as e:
        print("Panel: couldn't write data/panel.key:", e)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{PORT}"


if __name__ == "__main__":  # self-test of every read (presses no buttons)
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    reads = [("pc", pc), ("crashes", crashes), ("modes", modes)]
    if brain.alive() and kind() == "openclaw":
        reads += [("main", main_session), ("tokens", tokens), ("automations", automations), ("sessions", sessions),
                  ("chat", chat), ("logs", logs)]
    for name, f in reads:
        t0 = time.time()
        value = f()
        print(f"{name:12} {time.time() - t0:4.1f}s", json.dumps(value, ensure_ascii=False)[:160])
    assert _session_name("agent:main:whatsapp:direct:+100") == "Whatsapp +100"
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        LOG = Path(d) / "jarvis.log"
        LOG.write_text("18:35:12 timings voice: understand 1.2s | agent 4.2s | speak 6.6s\n18:35:13 heard: hola\n"
                       "18:36:00 timings voice: understand 0.40s | agent 1.10s | speak 3.00s | mic 0.52s | tts 0.31s | total 2.45s\n",
                       encoding="utf-8")
        old, new = timings()
        assert old == {"time": "18:35", "via": "voice", "understand": 1.2, "agent": 4.2, "speak": 6.6}, old
        assert new["mic"] == 0.52 and new["tts"] == 0.31 and new["total"] == 2.45, new
    print("panel ok")
