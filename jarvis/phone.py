"""JARVIS on your phone (the app in mobile/): while this PC is on, what you say on the phone goes to your real agent.

Outbound only: every 2 s it tells the meeting point (a Supabase database, see mobile/supabase.sql) "I'm here" and
takes the next message waiting for the PC. Nothing listens on your PC and no port is opened.
When the PC is off, the phone app answers with its pocket brain and your notes; when you come back, your agent
gets what was said meanwhile, so the conversation goes on where it was.

It starts with the orb. Link it once (the values come from the phone app's setup, mobile/README.md):
    python -m jarvis.phone link <supabase url> <publishable key> <pc secret> [folder of your notes]
It also keeps a copy of your notes (*.md in that folder, e.g. your second brain) up there for the pocket brain,
and of who your agent is (IDENTITY, SOUL, USER, MEMORY and the last days of memory/ in its workspace, under _jarvis/),
so the JARVIS in the cloud is the same one as on the PC. Settings "phone": {"persona": false} keeps those on the PC.
"""
from __future__ import annotations

import hashlib
import socket
import sys
import threading
import time
from pathlib import Path

from . import settings

POLL_SEC = 0.6  # how soon your phone's message is picked up (a tiny request each time)
NOTES_EVERY_SEC = 600
INFO_EVERY_SEC = 15  # how often the phone's PC tab gets fresh numbers
TAGS = {"typed": "[PHONE: typed on the user's phone, away from the PC - keep it short, markdown is fine] ",
        "spoken": "[PHONE VOICE: spoken on the user's phone and read aloud - answer in 1-2 short sentences, no lists or markdown] "}
SKIP_DIRS = {".git", ".obsidian", "graphify-out", "node_modules", ".trash"}


def config() -> dict:
    return settings.load().get("phone") or {}


def linked(c: dict | None = None) -> bool:
    c = config() if c is None else c
    return bool(c.get("url") and c.get("key") and c.get("secret"))


def call(action: str, args: dict | None = None, c: dict | None = None, timeout: float = 15) -> dict:
    import httpx
    c = c or config()
    r = httpx.post(c["url"].rstrip("/") + "/rest/v1/rpc/jarvis", timeout=timeout,
                   headers={"apikey": c["key"], "Content-Type": "application/json"},
                   json={"secret": c["secret"], "action": action, "args": args or {}})
    r.raise_for_status()
    return r.json() or {}


def _flat(text: str) -> str:
    """Brackets out: the brake (guard.plain) reads your words after the [...] notes, so a note must never end early."""
    return text.replace("[", "(").replace("]", ")")


def prompt(job: dict, switched: bool = False) -> str:
    """What your agent reads: the phone tag, what was said while it wasn't there, then the message.
    switched: the light house's one `claude` was just in another conversation, so it gets the last of this one too."""
    context = list((job.get("recent") if switched else job.get("context")) or [])
    if context and context[-1].get("role") == "user" and context[-1].get("content") == job["text"]:
        context.pop()  # that's this very message
    earlier = ""
    if context:
        who = {"user": "User", "assistant": "You"}
        lines = [f"{who.get(m['role'], m['role'])}{' (from the cloud, while this PC was off)' if m.get('brain') == 'cloud' else ''}: "
                 f"{_flat(m['content'])}" for m in context]
        head = ("The user switched to another conversation on their phone; its last messages" if switched
                else "Earlier in this phone conversation, while this PC was off or busy")
        earlier = f"[{head} - it was real, carry on from it:\n" + "\n".join(lines) + "]\n"
    rules = (job.get("args") or {}).get("rules")  # Siri on the iPhone: what it can do there (mobile/api/jarvis.js phoneRules)
    return TAGS["spoken" if job.get("voice") else "typed"] + (f"[{_flat(rules)}]\n" if rules else "") + earlier + job["text"]


def with_photo(job: dict, text: str) -> list | None:
    """A photo sent from the phone's gallery or camera (the app shrinks it to a JPEG): text + image, the same shape as
    brain.with_screen, so every agent kind gets it the way it gets a screenshot."""
    image = str((job.get("args") or {}).get("image") or "")
    if not image.startswith("data:image/jpeg;base64,"):
        return None
    return [{"type": "text", "text": text + "\n(Attached: a photo the user just sent from their phone. Look at it to answer.)"},
            {"type": "image_url", "image_url": {"url": image}}]


def session_for(job: dict, kind: str) -> str | None:
    """The phone's main conversation is your agent's main one (the orb's); each other one gets its own session."""
    from . import brain
    if job.get("main") or kind == "claude-cli":  # the light house has one conversation (side ones forget)
        return None
    return brain.side("phone-" + str(job["conversation"])[:8])


def answer(job: dict, switched: bool = False) -> tuple[bool, str]:
    """Big house (OpenClaw/Hermes): its own session per phone conversation. Light house (claude-cli): the one `claude`
    the orb keeps open, so the brake, the daily talks and the memory work the same as by voice."""
    from . import brain
    kind = settings.load()["agent"]["kind"]
    if not brain.alive():
        brain.restart()
        return False, "agent down"
    try:
        text = prompt(job, switched)
        reply = brain.ask(with_photo(job, text) or brain.with_screen(text), session=session_for(job, kind))
    except Exception as e:  # noqa: BLE001
        print(time.strftime("%H:%M:%S"), "phone: the agent didn't answer:", type(e).__name__, str(e)[:200])
        return False, f"{type(e).__name__}"
    reply = (reply or "").strip()
    if reply.startswith("NO_REPLY"):
        reply = "…"
    return bool(reply), reply


def note_files(folder: str) -> list[dict]:
    root = Path(folder).expanduser()
    if not root.is_dir():
        return []
    out = []
    for p in sorted(root.rglob("*.md")):
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS or part.startswith(".") for part in rel.parts[:-1]):
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if len(text) <= 60_000:
            out.append({"path": rel.as_posix(), "content": text})
    return out[:300]


PERSONA = ("IDENTITY.md", "SOUL.md", "USER.md", "MEMORY.md")
PERSONA_DAYS = 5  # the newest memory/AAAA-MM-DD.md files that go up too


def persona_files(c: dict | None = None) -> list[dict]:
    """Who your agent is, from its workspace: the pocket brain reads these first, so it's the same JARVIS."""
    c = config() if c is None else c
    if c.get("persona") is False:
        return []
    s = settings.load()
    ws = (s.get("agent") or {}).get("workspace") or (s.get("agent_openclaw") or {}).get("workspace") or str(Path.home() / "jarvis")
    root = Path(ws).expanduser()
    if not root.is_dir():
        return []
    days = sorted(p for p in (root / "memory").glob("????-??-??.md")) if (root / "memory").is_dir() else []
    days = days[-PERSONA_DAYS:]  # only the dated days: no long transcripts or private-mode notes
    out = []
    for p in [root / n for n in PERSONA] + days:
        try:
            text = p.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError):
            continue
        if text:
            out.append({"path": "_jarvis/" + p.relative_to(root).as_posix(), "content": text[-60_000:]})
    return out


def brain_files(c: dict) -> list[dict]:
    """Everything the pocket brain gets: who your agent is, then your notes."""
    return persona_files(c) + (note_files(c["notes"]) if c.get("notes") else [])


# ---------- the phone's buttons: done right here, no agent and no tokens ----------

def snapshot() -> dict:
    """What the phone's PC tab shows."""
    from . import house, panel, reminders
    info: dict = {"host": socket.gethostname(), "agent": settings.load()["agent"]["kind"], "name": settings.identity()["short"],
                  "house": house.where(), "time": time.strftime("%H:%M")}
    for key, sec, get in (("pc", 20, panel.pc), ("music", 8, panel.music), ("modes", 60, panel.modes)):
        try:
            info[key] = panel._cached(key, sec, get)
        except Exception as e:  # noqa: BLE001 — a part that fails just stays out
            print("phone: snapshot", key, type(e).__name__)
    info["mode"] = {k: panel._mode.get(k) for k in ("name", "state", "result", "time", "active")}
    info["reminders"] = sorted(reminders.load(), key=lambda r: r["at"])[:30]
    try:  # the PC tab's "restart agent" and "change house" buttons only show where they'd work
        from . import brain
        info["restart"] = bool(brain.can_restart())
    except Exception:  # noqa: BLE001
        pass
    info["houses"] = bool(settings.load().get("agent_openclaw"))
    info["holo"] = holo_gallery()
    return info


def holo_gallery() -> list[dict]:
    """The real models in the panel's Holo view (newest first), so the phone can show them too. Scenes the agent wrote
    and charts stay on the PC: they're drawn by the PC's own Holo view."""
    try:
        from . import holo
    except ImportError:  # this PC doesn't have the Holo view yet
        return []
    out, seen = [], set()
    for i in holo.state()["list"]:
        if i.get("kind") == "model" and i.get("uid") and i["uid"] not in seen:
            seen.add(i["uid"])
            out.append({k: i.get(k, "") for k in ("uid", "title", "credit", "license")})
    return out[:12]


def holo_link(uid: str) -> tuple[bool, str]:
    """Sketchfab's download links for one model, so the phone draws it as the same hologram as the PC's Holo view.
    The links are signed and last a few minutes; the token itself never leaves the PC."""
    import json
    import re
    if not re.fullmatch(r"[0-9a-f]{32}", uid or ""):
        return False, "bad model id"
    token = str(settings.load().get("sketchfab_token") or "").strip()
    if not token:
        return False, "no sketchfab_token in data\\settings.json"
    import httpx
    r = httpx.get(f"https://api.sketchfab.com/v3/models/{uid}/download", headers={"Authorization": f"Token {token}"}, timeout=20)
    if r.status_code >= 400:
        return False, f"Sketchfab {r.status_code}"
    d = r.json()
    return True, json.dumps({k: {"url": d[k]["url"], "size": d[k].get("size") or 0} for k in ("glb", "gltf") if (d.get(k) or {}).get("url")})


def holo_show(uid: str) -> tuple[bool, str]:
    """The phone's "show it on the PC": that exact Sketchfab model into the panel's Holo view. No agent, no tokens."""
    import re
    if not re.fullmatch(r"[0-9a-f]{32}", uid or ""):
        return False, "bad model id"
    try:
        from . import holo, panel
    except ImportError:
        return False, "this PC doesn't have the Holo view yet"
    for i in holo._index():  # shown before: again at once, no download
        if i.get("uid") == uid and not i.get("error") and (holo.BASE / i["file"]).exists():
            entry = holo._add(dict(i))
            break
    else:
        token = holo._token()
        if not token:
            return False, "no sketchfab_token in data\\settings.json"
        import httpx
        r = httpx.get(f"{holo.API}/models/{uid}", headers={"Authorization": f"Token {token}"}, timeout=20)
        r.raise_for_status()
        m = r.json()
        if not m.get("isDownloadable"):
            return False, "Sketchfab doesn't let this one be downloaded"
        file = holo._download(uid, token)
        lic, user = m.get("license") or {}, m.get("user") or {}
        entry = holo._add({"kind": "model", "query": holo._norm(m.get("name") or uid), "title": m.get("name") or uid, "uid": uid,
                           "file": file.relative_to(holo.BASE).as_posix(), "faces": holo._faces(m),
                           "credit": user.get("displayName") or user.get("username") or "",
                           "license": lic.get("label") or lic.get("slug") or "",
                           "url": m.get("viewerUrl") or f"https://sketchfab.com/3d-models/{uid}"})
    if hasattr(panel, "open_holo"):
        panel.open_holo()
    try:
        from . import brain
        brain.note(f"he put '{entry.get('title')}' (a real Sketchfab model) in the Holo view from his phone")
    except Exception:  # noqa: BLE001
        pass
    return True, entry.get("title") or "ok"


def screenshot() -> str:
    import base64
    from PIL import Image
    from . import brain
    image = Image.open(brain.capture())
    image.thumbnail((1400, 1400))
    from io import BytesIO
    buf = BytesIO()
    image.convert("RGB").save(buf, "JPEG", quality=70)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def speech(text: str) -> str:
    """The orb's own voice for the phone (same voice as on the PC): a light WAV as a data URL."""
    import base64
    import io
    import wave
    import numpy as np
    from . import voice
    s = settings.load()
    audio, sr = voice._synth(voice.clean(text)[:1500], s["voice"], s["speak_english"] or s["language"] == "en")
    audio = np.asarray(audio, dtype=np.float32).ravel()
    n = max(1, int(len(audio) * 16000 / sr))  # 16 kHz: plenty for a voice, a third lighter
    audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    return "data:audio/wav;base64," + base64.b64encode(buf.getvalue()).decode()


def action(name: str, value: str = "") -> tuple[bool, str]:
    """One button. Returns (ok, what to show)."""
    from . import panel, reminders
    if name in ("music", "volume"):
        err = panel.control(name, value)
        panel._cache.pop("music", None)
        return err is None, err or "ok"
    if name == "mode":
        err = panel.run_mode(value, by="the phone")
        return err is None, err or "ok"
    if name == "mode_exit":
        err = panel.run_mode(value, leaving=True, by="the phone")
        return err is None, err or "ok"
    if name == "screenshot":
        return True, screenshot()
    if name == "tts":
        return True, speech(value)
    if name == "lock":
        import ctypes
        return bool(ctypes.windll.user32.LockWorkStation()), "ok"
    if name == "reminder_remove":
        return True, reminders.main(["remove", str(value)])
    if name == "holo":
        return holo_show(value.strip())
    if name == "holo_link":
        return holo_link(value.strip())
    if name == "restart_agent":
        err = panel.control("restart_agent", "")
        return err is None, err or "ok"
    if name == "house" and value in ("light", "big"):
        err = panel.control("house", value)
        return err is None, err or "ok"
    if name == "status":
        return True, "ok"
    return False, "unknown button"


def inbox_item(item: dict, notes_folder: str) -> str:
    """What waited for the PC: a reminder to set, a quick note to file."""
    from . import reminders
    p = item.get("payload") or {}
    if item["kind"] == "reminder":
        return reminders.main(["add", p["when"], p["text"], *([p["repeat"]] if p.get("repeat") else [])])
    if item["kind"] == "note":
        root = Path(notes_folder).expanduser() if notes_folder else settings.DATA / "phone-notes"
        target = (root / p["path"]).resolve()
        if root.resolve() not in target.parents or target.suffix != ".md":
            return "note refused: bad path"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(p["content"], encoding="utf-8")
        return f"note filed: {target}"
    return "unknown"


class Bridge:
    def __init__(self) -> None:
        self.busy = threading.Event()
        self.notes_hash, self.notes_at = "", 0.0
        self.online = False
        self.last_conv = ""  # the light house's last phone conversation
        self.info_at = 0.0
        self.fresh = False  # a button changed something: send new numbers at once

    def _button(self, job: dict, c: dict) -> None:
        a = job.get("args") or {}
        try:
            ok, reply = action(a.get("name", ""), str(a.get("value", "")))
        except Exception as e:  # noqa: BLE001
            ok, reply = False, f"{type(e).__name__}: {e}"[:200]
        print(time.strftime("%H:%M:%S"), "phone button:", a.get("name"), a.get("value"), "->", "ok" if ok else reply)
        self.fresh = True
        try:
            call("done", {"id": job["id"], "reply": reply, "ok": ok}, c, timeout=30)
        except Exception as e:  # noqa: BLE001
            print("phone: button result not sent:", type(e).__name__)

    def _inbox(self, items: list[dict], c: dict) -> None:
        done = []
        for item in items:
            try:
                print(time.strftime("%H:%M:%S"), "phone inbox:", item["kind"], "->", inbox_item(item, c.get("notes", "")))
            except Exception as e:  # noqa: BLE001 — a bad one must not block the rest forever
                print("phone inbox:", item.get("kind"), type(e).__name__, e)
            done.append(item["id"])
        if done:
            call("inbox_done", {"ids": done}, c)
            self.fresh, self.notes_at = True, 0.0  # a filed note goes up to the pocket brain with the next sync

    def _work(self, job: dict, c: dict) -> None:
        try:
            print(time.strftime("%H:%M:%S"), "phone:", job["text"][:80].encode("ascii", "replace").decode())
            light = settings.load()["agent"]["kind"] == "claude-cli"
            ok, reply = answer(job, switched=light and bool(self.last_conv) and job["conversation"] != self.last_conv)
            self.last_conv = job["conversation"]
            for _ in range(3):
                try:
                    call("done", {"id": job["id"], "reply": reply, "ok": ok}, c)
                    break
                except Exception:  # noqa: BLE001 — a hiccup in the network: try again
                    time.sleep(3)
        finally:
            self.busy.clear()

    def _sync_notes(self, c: dict) -> None:
        if time.time() - self.notes_at < NOTES_EVERY_SEC:
            return
        self.notes_at = time.time()
        files = brain_files(c)
        digest = hashlib.sha256(repr(files).encode()).hexdigest()
        if files and digest != self.notes_hash:
            r = call("notes", {"notes": files, "full": True}, c, timeout=60)
            self.notes_hash = digest
            print(time.strftime("%H:%M:%S"), f"phone: {r.get('count')} notes up to date for the pocket brain")

    def step(self) -> None:
        c = config()
        if not linked(c):
            time.sleep(30)  # not linked yet: look again later (linking needs no restart)
            return
        args: dict = {"busy": self.busy.is_set()}
        if self.fresh or time.time() - self.info_at > INFO_EVERY_SEC:
            self.fresh, self.info_at = False, time.time()
            args["info"] = snapshot()
        r = call("poll", args, c)
        if not self.online:
            self.online = True
            print(time.strftime("%H:%M:%S"), "phone: linked, your phone can reach JARVIS on this PC")
        if r.get("inbox"):
            self._inbox(r["inbox"], c)
        if (job := r.get("job")) and job.get("kind") == "action":
            threading.Thread(target=self._button, args=(job, c), daemon=True, name="phone-button").start()
        elif job:
            self.busy.set()
            threading.Thread(target=self._work, args=(job, c), daemon=True, name="phone-job").start()
        try:
            self._sync_notes(c)
        except Exception as e:  # noqa: BLE001
            print("phone: couldn't upload the notes:", type(e).__name__)
        time.sleep(POLL_SEC)

    def run(self) -> None:
        failures = 0
        while True:
            try:
                self.step()
                failures = 0
            except Exception as e:  # noqa: BLE001 — no internet, a bad secret...: wait longer each time, never die
                failures += 1
                if self.online or failures == 1:
                    print(time.strftime("%H:%M:%S"), "phone: can't reach the meeting point:", type(e).__name__, str(e)[:120])
                self.online = False
                time.sleep(min(60, 2 * failures))


def run() -> None:
    """The orb starts this in a thread: it idles until you link it."""
    Bridge().run()


def link(url: str, key: str, secret: str, notes: str = "") -> None:
    c = {"url": url.strip(), "key": key.strip(), "secret": secret.strip(), "notes": notes.strip()}
    call("poll", {"info": {"host": socket.gethostname(), "linking": True}, "busy": True}, c)  # raises if anything is wrong
    settings.save("phone", c)
    print("Linked. With the orb running, your phone now reaches JARVIS on this PC.")
    if n := brain_files(c):
        print(f"{call('notes', {'notes': n, 'full': True}, c, timeout=60).get('count')} notes uploaded for the pocket brain.")


def _check() -> None:
    job = {"text": "abrí spotify", "voice": False, "main": True, "conversation": "391e381a-0000",
           "context": [{"role": "user", "content": "hola"}, {"role": "assistant", "content": "Buenas", "brain": "cloud"},
                       {"role": "user", "content": "abrí spotify"}]}
    p = prompt(job)
    assert p.startswith(TAGS["typed"]) and "User: hola" in p and "You (from the cloud" in p and p.endswith("abrí spotify")
    assert p.count("abrí spotify") == 1
    assert prompt({"text": "hola", "voice": True, "context": [{"role": "user", "content": "hola"}]}) == TAGS["spoken"] + "hola"
    assert session_for(job, "openclaw") is None and session_for({**job, "main": False}, "claude-cli") is None
    assert session_for({**job, "main": False}, "openclaw").endswith("phone-391e381a")  # brain.side's prefix depends on your agent
    assert not linked({"url": "x", "key": "y"})
    other = {**job, "context": [{"role": "user", "content": "sí"}], "text": "sí",
             "recent": [{"role": "user", "content": "borrá [todo]"}, {"role": "assistant", "content": "¿Borro la carpeta?"}, {"role": "user", "content": "sí"}]}
    from . import guard
    s = prompt(other, switched=True)
    assert "switched" in s and "borrá (todo)" in s and guard.plain(s) == "sí" and guard.says_yes(guard.plain(s))
    assert guard.plain(p) == "abrí spotify"
    assert with_photo(job, "hola") is None
    photo = with_photo({**job, "args": {"image": "data:image/jpeg;base64,AAAA"}}, "📷 ¿qué es esto?")
    assert photo[0]["text"].startswith("📷 ¿qué es esto?") and photo[1]["image_url"]["url"].endswith("AAAA")
    siri = prompt({**job, "args": {"rules": "PHONE ACTIONS: end with <<PHONE {json}>>"}})
    assert "<<PHONE {json}>>" in siri and guard.plain(siri) == "abrí spotify"  # Siri's rules never hide your words from the brake
    import tempfile
    with tempfile.TemporaryDirectory() as ws:
        (Path(ws) / "memory").mkdir()
        for name, text in (("SOUL.md", "Tenés opiniones."), ("MEMORY.md", "Auto favorito: ..."), ("memory/2026-12-01.md", "viejo"),
                           *((f"memory/2026-12-{d:02}.md", f"día {d}") for d in range(2, 2 + PERSONA_DAYS)), ("notes.md", "no"), ("memory/private-mode.md", "no"), ("memory/zz-charlas.md", "no")):
            (Path(ws) / name).write_text(text, encoding="utf-8")
        real = settings.load
        settings.load = lambda: {"agent": {"kind": "openclaw"}, "agent_openclaw": {"workspace": ws}}
        try:
            paths = [f["path"] for f in persona_files({})]
            assert persona_files({"persona": False}) == []
        finally:
            settings.load = real
        assert paths[:2] == ["_jarvis/SOUL.md", "_jarvis/MEMORY.md"] and len(paths) == 2 + PERSONA_DAYS, paths
        assert "_jarvis/memory/2026-12-01.md" not in paths and "_jarvis/notes.md" not in paths
        assert not any("private" in p or "charlas" in p for p in paths)
    print("phone ok; linked:", linked())


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["link"] and len(a) >= 4:
        link(*a[1:5])
    elif a[:1] == ["--check"]:
        _check()
    elif not a:
        print("Waiting for your phone's messages (Ctrl+C to stop)...")
        run()
    else:
        print(__doc__)
