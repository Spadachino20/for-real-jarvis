"""Temperatures, fans and RGB lights, for the panel's Hardware section and a few voice phrases.

Nothing here talks to the hardware itself. Two free programs do, and JARVIS only asks them:
- LibreHardwareMonitor (LHM) with "Options > Remote Web Server > Run" on: temperatures, fan speeds and fan control,
  at http://127.0.0.1:8085. It must run as administrator to see the sensors.
- OpenRGB with its SDK server on ("SDK Server" tab > Start Server): your RGB, at 127.0.0.1:6742.
Neither installed = the section says so and the rest of JARVIS doesn't care.

Fans are the risky part, so:
- never below fan_min % (settings "hardware"), whatever the panel or your voice asks;
- while any fan is under JARVIS's hand, a guard checks every 5 s: CPU at fan_guard_c °C or more, or the sensors silent
  for 30 s, and every fan goes back to automatic (your BIOS / LHM default) at once;
- "Auto" gives a fan back; closing LHM gives them all back too.
Vendor software that drives the same chips (Armoury Crate's AsusFanControlService and Aura LightingService, Fan Xpert,
iCUE…) overwrites what you set here after a few seconds: turn those off if you want JARVIS to be in charge.
"""
from __future__ import annotations

import atexit
import json
import re
import threading
import time

if __name__ == "__main__" and not __package__:  # python jarvis/hardware.py "<words>": your agent, asking the running JARVIS
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from jarvis import hardware as _hw
    print(_hw.cli(" ".join(sys.argv[1:])))
    raise SystemExit(0)

from . import settings

_NUM = re.compile(r"-?\d+(?:[.,]\d+)?")
_CPU_HW = re.compile(r"ryzen|intel|core\(tm\)|\bcpu\b|threadripper|athlon|xeon", re.I)
_CPU_TEMP = re.compile(r"tctl|tdie|package|cpu|core \(", re.I)
_NOT_A_TEMP = re.compile(r"limit|resolution|warning|critical|threshold|\bdimm\b|\bspd\b", re.I)  # thresholds and RAM
_GPU_HW = re.compile(r"radeon|geforce|nvidia|\barc\b|graphics", re.I)
_BOARD_HW = re.compile(r"nuvoton|nct\d|ite |it\d{4}|fintek|super ?i/?o", re.I)

_manual: dict[str, float] = {}       # LHM control id -> % JARVIS set
_guard = {"thread": None, "note": "", "when": ""}
_rgb = {"client": None, "lock": threading.Lock()}
HELD = settings.DATA / "fans-held.json"  # the fans JARVIS holds: if he dies without giving them back, keep.py / the next start does


def conf() -> dict:
    """Settings, with hard floors no edit can get past: fans never under 20 %, the guard never above 90 °C."""
    c = dict(settings.load()["hardware"])
    try:
        c["fan_min"] = max(20.0, min(100.0, float(c["fan_min"])))
        c["fan_guard_c"] = max(50.0, min(90.0, float(c["fan_guard_c"])))
    except (TypeError, ValueError):
        c["fan_min"], c["fan_guard_c"] = 30.0, 85.0
    return c


def _num(text) -> float | None:
    m = _NUM.search(str(text or ""))
    return float(m.group().replace(",", ".")) if m else None


# ---------- LibreHardwareMonitor: temperatures, fans, fan control ----------

def _lhm_password(c: dict) -> str:
    """LHM 0.9.x saves SHA256(password) on exit and hashes that again on load, so its password changes on every
    restart. While it runs, its .config holds the one it accepts: read it there when settings say where."""
    if path := c.get("lhm_config"):
        try:
            with open(path, encoding="utf-8") as f:
                m = re.search(r'key="authenticationPassword"\s+value="([^"]*)"', f.read())
            if m:
                return m.group(1)
        except OSError:
            pass
    return c.get("lhm_password", "")


def _lhm(path: str, params: dict | None = None, timeout: float = 2.5):
    import httpx
    c = conf()
    auth = (c["lhm_user"], _lhm_password(c)) if c.get("lhm_user") else None
    r = httpx.get(c["lhm_url"].rstrip("/") + path, params=params, auth=auth, timeout=timeout)
    r.raise_for_status()
    return r.json()


def parse(tree: dict) -> dict:
    """LHM's data.json (a tree: computer > hardware > [sub-hardware] > group > sensor) -> flat lists the panel draws."""
    temps, fans, controls = [], [], []

    def walk(node: dict, path: list[str]) -> None:
        kids = node.get("Children") or []
        kind = node.get("Type")
        if not kids and (kind or node.get("SensorId")):  # a sensor. Older LHM has no Type: the group name says it
            group = path[-1] if path else ""
            kind = kind or {"Temperatures": "Temperature", "Fans": "Fan", "Controls": "Control"}.get(group, "")
            hw = next((p for p in reversed(path[:-1]) if p), "")
            item = {"name": node.get("Text", "?"), "hw": hw, "id": node.get("SensorId", "")}
            value, top = _num(node.get("Value")), _num(node.get("Max"))
            if value is None:
                return
            if kind == "Temperature" and 10 <= value < 150 and not _NOT_A_TEMP.search(item["name"]):  # <10 / 255 = an empty probe
                temps.append({**item, "c": round(value, 1), "max": round(top, 1) if top is not None else None})
            elif kind == "Fan" and value > 0:
                fans.append({**item, "rpm": round(value)})
            elif kind == "Control" and item["id"]:
                controls.append({**item, "pct": round(value), "jarvis": _manual.get(item["id"])})
            return
        for k in kids:
            walk(k, path + [node.get("Text", "")])

    walk(tree, [])
    cpu = [x for x in temps if _CPU_HW.search(x["hw"])]
    best = [x for x in cpu if _CPU_TEMP.search(x["name"])] or cpu or [x for x in temps if re.search(r"\bcpu\b", x["name"], re.I)]
    cpu_c = max((x["c"] for x in best), default=None)
    # the four numbers that matter, for people (the full list stays behind "see all")
    gpu = [x["c"] for x in temps if _GPU_HW.search(x["hw"]) and not _CPU_HW.search(x["hw"])]
    disk = [x["c"] for x in temps if re.search(r"composite", x["name"], re.I)]
    board = [x["c"] for x in temps if _BOARD_HW.search(x["hw"])]
    summary = [{"key": k, "c": v} for k, v in (("cpu", cpu_c), ("gpu", max(gpu, default=None)),
                                                 ("disk", max(disk, default=None)), ("board", max(board, default=None))) if v is not None]
    # each control next to its fan's RPM ("Fan #2" with "Fan #2"); no RPM = nothing plugged into that header
    rpm = {(f["hw"], f["name"]): f["rpm"] for f in fans}
    for c in controls:
        c["rpm"] = rpm.get((c["hw"], c["name"]))
    return {"temps": temps, "fans": fans, "controls": controls, "cpu_c": cpu_c, "summary": summary}


def sensors() -> dict:
    try:
        data = parse(_lhm("/data.json"))
    except Exception as e:  # noqa: BLE001
        name = type(e).__name__
        return {"error": "no_lhm" if "Connect" in name or "Timeout" in name else f"{name}: {e}"[:200]}
    c = conf()
    names = c.get("fan_names") or {}
    for x in data["controls"]:
        x["label"] = names.get(x["name"], "")
    return {**data, "fan_min": c["fan_min"], "guard_c": c["fan_guard_c"], "guard": {k: _guard[k] for k in ("note", "when")}}


def _send(control_id: str, value: float | None) -> str | None:
    """One fan to `value` % (None = back to automatic). Returns an error, or None."""
    try:
        # value=null = Control.SetDefault() (back to the BIOS), which can take LHM a few seconds
        r = _lhm("/Sensor", {"action": "Set", "id": control_id, "value": "null" if value is None else f"{value:.0f}"}, timeout=8)
    except Exception as e:  # noqa: BLE001
        return f"LibreHardwareMonitor: {type(e).__name__}"
    if r.get("result", "ok") != "ok":  # 0.9.6 answers {} when it worked; errors come as HTTP 500
        return f"LibreHardwareMonitor: {r.get('message') or r}"[:200]
    if value is None:
        _manual.pop(control_id, None)
    else:
        _manual[control_id] = value
    _remember()
    return None


def _remember() -> None:
    try:
        if _manual:
            HELD.parent.mkdir(exist_ok=True)
            HELD.write_text(json.dumps(sorted(_manual)), encoding="utf-8")
        else:
            HELD.unlink(missing_ok=True)
    except OSError:
        pass


def release_all() -> None:
    """Every fan JARVIS holds (or held before he crashed) back to automatic. Called on exit, by keep.py and on start."""
    try:
        held = set(json.loads(HELD.read_text(encoding="utf-8"))) if HELD.exists() else set()
    except (OSError, ValueError):
        held = set()
    for i in held | set(_manual):
        try:
            _lhm("/Sensor", {"action": "Set", "id": i, "value": "null"}, timeout=5)
        except Exception:  # noqa: BLE001
            pass  # LHM closed: it already gave them back itself
        _manual.pop(i, None)
    _remember()


atexit.register(lambda: _manual and release_all())  # JARVIS closing never leaves a fan slowed down


def set_fan(control_id: str, pct) -> str | None:
    """From the panel or the voice. pct None / "auto" = automatic. Returns an error, or None."""
    data = sensors()
    if "error" in data:
        return "Open LibreHardwareMonitor as administrator, with its web server on." if data["error"] == "no_lhm" else data["error"]
    ids = [x["id"] for x in data["controls"]] if control_id == "all" else [control_id]
    if not ids or any(i not in {x["id"] for x in data["controls"]} for i in ids):
        return "That fan isn't in LibreHardwareMonitor's list."
    auto = pct in (None, "", "auto", "null")
    if not auto:
        try:
            pct = max(float(data["fan_min"]), min(100.0, float(pct)))
        except (TypeError, ValueError):
            return "Fan speed must be a number from 0 to 100."
        hot = data["cpu_c"] is not None and data["cpu_c"] >= data["guard_c"] - 10
        if hot and any(pct < x["pct"] for x in data["controls"] if x["id"] in ids):
            return f"CPU at {data['cpu_c']:.0f} °C: I won't slow the fans down now."
    for i in ids:
        if err := _send(i, None if auto else pct):
            return err
    if _manual:
        _start_guard()
    return None


def _start_guard() -> None:
    if _guard["thread"] and _guard["thread"].is_alive():
        return

    def watch() -> None:
        silent, fought = 0, 0
        while _manual:
            time.sleep(5)
            data = sensors()
            cpu = data.get("cpu_c")
            # something else moved a fan JARVIS holds (Armoury Crate after the PC wakes up, the BIOS after sleep): set it again
            moved = [c for c in data.get("controls", []) if c["id"] in _manual and abs(c["pct"] - _manual[c["id"]]) > 5]
            for c in moved:
                _send(c["id"], _manual[c["id"]])
            fought = fought + 1 if moved else 0
            if fought == 3:
                _guard.update(note="another program keeps changing the fans (Armoury Crate / Fan Xpert?)", when=time.strftime("%H:%M"))
            silent = silent + 1 if "error" in data or cpu is None else 0  # no CPU temperature = blind: same as no readings
            why = (f"CPU {cpu:.0f} °C" if cpu is not None and cpu >= conf()["fan_guard_c"]
                   else "no CPU temperature for 30 s" if silent >= 6 else "")
            if why:
                for i in list(_manual):
                    if _send(i, None):
                        _manual.pop(i, None)  # can't reach LHM: it gives them back itself when it closes
                _guard.update(note=why, when=time.strftime("%H:%M"))
                print(f"Hardware guard: {why}, every fan back to automatic.")
        _guard["thread"] = None

    _guard["thread"] = threading.Thread(target=watch, name="fan-guard", daemon=True)
    _guard["thread"].start()


# ---------- OpenRGB: lights ----------

def _client():
    from openrgb import OpenRGBClient  # pip install openrgb-python
    if _rgb["client"] is None:
        host, _, port = conf()["openrgb"].partition(":")
        _rgb["client"] = OpenRGBClient(host or "127.0.0.1", int(port or 6742), "JARVIS")
    return _rgb["client"]


def _with_client(work):
    """Runs work(client) once, and again on a fresh connection if OpenRGB restarted in between."""
    with _rgb["lock"]:
        for attempt in (0, 1):
            try:
                c = _client()
                if attempt:
                    c.update()
                return work(c)
            except ImportError:
                raise
            except Exception:  # noqa: BLE001
                try:
                    _rgb["client"] and _rgb["client"].disconnect()
                except Exception:  # noqa: BLE001
                    pass
                _rgb["client"] = None
                if attempt:
                    raise


def lights() -> dict:
    def read(c) -> dict:
        c.update()
        devices = []
        for d in c.devices:
            col = d.colors[0] if d.colors else None
            devices.append({"id": d.id, "name": d.name, "type": getattr(d.type, "name", str(d.type)).lower(),
                            "mode": d.modes[d.active_mode].name if d.modes else "", "modes": [m.name for m in d.modes],
                            "color": f"#{col.red:02x}{col.green:02x}{col.blue:02x}" if col else None, "leds": len(d.leds)})
        return {"devices": devices}
    try:
        return _with_client(read)
    except ImportError:
        return {"error": "no_lib"}
    except Exception as e:  # noqa: BLE001
        name = type(e).__name__
        return {"error": "no_openrgb" if "Connection" in name or "Timeout" in name or "OSError" in name else f"{name}: {e}"[:200]}


LIGHTS_LAST = settings.DATA / "lights-last.json"  # put back after a restart or when the PC wakes up (the board forgets Direct colors)


def set_lights(action: str, device="all", value: str = "", remember: bool = True) -> str | None:
    """action: color (#rrggbb), effect (a mode name the device has), off. device: an OpenRGB id or "all"."""
    err = _set_lights(action, device, value)
    if not err and remember:
        try:
            LIGHTS_LAST.write_text(json.dumps({"action": action, "device": device, "value": value}), encoding="utf-8")
        except OSError:
            pass
    return err


def restore_lights() -> None:
    """The last lights JARVIS set, again (OpenRGB may still be starting: tries for a minute)."""
    try:
        last = json.loads(LIGHTS_LAST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    for _ in range(12):
        if not _set_lights(last.get("action", ""), last.get("device", "all"), last.get("value", "")):
            return
        time.sleep(5)


def _set_lights(action: str, device="all", value: str = "") -> str | None:
    from openrgb.utils import RGBColor
    if action == "color" and not re.fullmatch(r"#?[0-9a-fA-F]{6}", value or ""):
        return "Color must look like #00aaff."

    def work(c) -> str | None:
        c.update()
        devs = c.devices if device == "all" else [d for d in c.devices if str(d.id) == str(device)]
        if not devs:
            return "No such RGB device."
        done = 0
        for d in devs:
            if action == "off":
                d.off()
            elif action == "color":
                d.set_custom_mode()  # "Direct" on most boards: one color, instant
                d.set_color(RGBColor.fromHEX(value.lstrip("#")))
            elif action == "effect":
                if not any(m.name.lower() == value.lower() for m in d.modes):
                    continue  # this device doesn't have that effect: leave it as it is
                d.set_mode(value)
            else:
                return "Unknown lights action."
            done += 1
        return None if done else f"None of your RGB devices has the effect '{value}'."
    try:
        return _with_client(work)
    except ImportError:
        return "Install openrgb-python in JARVIS's .venv first."
    except (ConnectionError, TimeoutError, OSError):
        return "Open OpenRGB with its SDK server on."
    except Exception as e:  # noqa: BLE001
        return f"OpenRGB: {type(e).__name__}: {e}"[:200]


# ---------- what the panel calls ----------

def state() -> dict:
    return {"sensors": sensors(), "lights": lights()}


def act(data: dict) -> str | None:
    what = str(data.get("what", ""))
    if what == "fan":
        return set_fan(str(data.get("id", "")), data.get("value"))
    if what == "lights":
        return set_lights(str(data.get("action", "")), data.get("device", "all"), str(data.get("value", "")))
    return "Unknown hardware action."


# ---------- your agent asks through a file: only the JARVIS that runs can hold a fan (one that exits gives it back) ----------

REQUEST, RESULT = settings.DATA / "hardware-request.json", settings.DATA / "hardware-result.json"


def serve_requests() -> None:
    """Runs inside JARVIS (started by the panel): does what `python jarvis/hardware.py "<words>"` asked."""
    def loop() -> None:
        tick = time.time()
        while True:
            time.sleep(0.5)
            if time.time() - tick > 30:  # the PC slept and woke up: boards reset lights and fans then
                threading.Thread(target=_after_wake, daemon=True).start()
            tick = time.time()
            try:
                if not REQUEST.exists():
                    continue
                ask = json.loads(REQUEST.read_text(encoding="utf-8"))
                REQUEST.unlink(missing_ok=True)
                text, lang = str(ask.get("text", ""))[:300], str(ask.get("lang") or settings.load()["language"])
                answer = reply(text, lang) or ("No entendí qué cambiar." if lang == "es" else "I didn't get what to change.")
                RESULT.write_text(json.dumps({"id": ask.get("id"), "answer": answer}, ensure_ascii=False), encoding="utf-8")
            except Exception as e:  # noqa: BLE001
                print("Hardware request:", e)
    threading.Thread(target=loop, name="hardware-requests", daemon=True).start()


def _after_wake() -> None:
    time.sleep(10)  # let LHM, OpenRGB and the board settle
    restore_lights()
    for i, v in list(_manual.items()):
        _send(i, v)


def cli(words: str) -> str:
    """For your agent: asks the running JARVIS, waits up to 15 s for its answer."""
    rid = f"{time.time():.6f}"
    RESULT.unlink(missing_ok=True)
    REQUEST.write_text(json.dumps({"id": rid, "text": words}, ensure_ascii=False), encoding="utf-8")
    for _ in range(30):
        time.sleep(0.5)
        try:
            got = json.loads(RESULT.read_text(encoding="utf-8"))
            if got.get("id") == rid:
                RESULT.unlink(missing_ok=True)
                return got["answer"]
        except (OSError, ValueError):
            pass
    REQUEST.unlink(missing_ok=True)
    return "JARVIS isn't running: open it first (the change has to live inside JARVIS)."


# ---------- by voice: "¿qué temperatura tiene la CPU?", "poné las luces en rojo", "ventiladores al 50" ----------

_PC = r"(?:pc|compu\w*|computadora|cpu|procesador|placa|computer|processor)"
_TEMP = re.compile(rf"(?:temperatura|qu[eé] tan caliente|how hot|temperature)\b.*\b{_PC}\b|\b{_PC}\b.*(?:temperatura|caliente|temperature|how hot)", re.I)
_LIGHTS = re.compile(rf"\brgb\b|\bleds?\b|luces (?:de|del) (?:la |el )?{_PC}|{_PC} lights", re.I)  # "apagá la luz" is the room's: the agent's
_LIGHTS_OFF = re.compile(r"apag[aá]\w*|turn (?:off|out)|\boff\b", re.I)
_FANS = re.compile(r"ventilador(?:es)?|coolers?|\b(?:pc|cpu|case) fans?\b|\bthe fans\b", re.I)
_FAN_AUTO = re.compile(r"autom[aá]tic|\bauto\b|normal", re.I)
_ES = {"Open OpenRGB with its SDK server on.": "abra OpenRGB con el servidor SDK prendido.",
       "Open LibreHardwareMonitor as administrator, with its web server on.": "abra LibreHardwareMonitor como administrador, con el servidor web prendido.",
       "That fan isn't in LibreHardwareMonitor's list.": "LibreHardwareMonitor no ve control de ventiladores."}
_PCT = re.compile(r"(\d{1,3})\s*(?:%|por ?ciento|percent)")
_AL = re.compile(r"\b(?:al|a|to|en)\s+(\d{1,3})\b")
_WHICH = {"case": re.compile(r"gabinete|\bcase\b|\bcaja\b|chasis|frontal", re.I),
          "cpu": re.compile(r"procesador|\bcpu\b|processor|disipador", re.I)}


def _target(text: str) -> str | None:
    """Which fan the words mean: "Fan #7", or the one whose fan_names label says gabinete / procesador. None = all."""
    if m := re.search(r"fan\s*#?\s*(\d)", text, re.I):
        name = f"Fan #{m.group(1)}"
    else:
        name = None
    s = sensors()
    for c in s.get("controls", []):
        if name and c["name"].lower() == name.lower():
            return c["id"]
        if not name:
            for rx in _WHICH.values():
                if rx.search(text) and rx.search(c.get("label", "")):
                    return c["id"]
    return None
COLORS = {"rojo": "ff0000", "red": "ff0000", "verde": "00ff00", "green": "00ff00", "azul": "0040ff", "blue": "0040ff",
          "blanco": "ffffff", "white": "ffffff", "amarillo": "ffcc00", "yellow": "ffcc00", "naranja": "ff6000", "orange": "ff6000",
          "violeta": "8a2be2", "morado": "8a2be2", "lila": "b57edc", "purple": "8a2be2", "rosa": "ff2a8a", "pink": "ff2a8a",
          "celeste": "00c8ff", "cyan": "00e5ff", "cian": "00e5ff", "turquesa": "00e5c8"}


def reply(text: str, lang: str) -> str | None:
    """A spoken answer, or None when it isn't about temperatures, fans or lights."""
    es = lang == "es"
    if _TEMP.search(text) and not _LIGHTS.search(text):
        s = sensors()
        if "error" in s:
            return ("No puedo leer las temperaturas: abra LibreHardwareMonitor como administrador, señor." if es
                    else "I can't read the temperatures: open LibreHardwareMonitor as administrator, sir.")
        if s["cpu_c"] is None:
            return "No encuentro la temperatura de la CPU." if es else "I can't find the CPU temperature."
        hot = s["cpu_c"] >= s["guard_c"] - 10
        if es:
            return f"La CPU está a {s['cpu_c']:.0f} grados" + (", bastante caliente." if hot else ", todo en orden.")
        return f"The CPU is at {s['cpu_c']:.0f} degrees" + (", running hot." if hot else ", all good.")
    if _LIGHTS.search(text):
        low = text.lower()
        color = next((v for k, v in COLORS.items() if re.search(rf"\b{k}\b", low)), None)
        if _LIGHTS_OFF.search(low):
            err = set_lights("off")
        elif color:
            err = set_lights("color", "all", "#" + color)
        else:
            return None  # "make the lights pretty": the agent's
        if err:
            return ("No pude con las luces: " + _ES.get(err, err)) if es else "Couldn't change the lights: " + err
        return "Listo, señor." if es else "Done, sir."
    if _FANS.search(text) or re.search(r"\bfan\s*#?\s*\d", text, re.I):
        which = _target(text) or "all"
        if _FAN_AUTO.search(text):
            err = set_fan(which, "auto")
        elif m := _PCT.search(text) or _AL.search(text):
            err = set_fan(which, m.group(1))
        else:
            return None
        if err:
            if err.startswith("CPU at"):
                return "La CPU está muy caliente: no le bajo los ventiladores ahora." if es else err
            return ("No pude con los ventiladores: " + _ES.get(err, err)) if es else "Couldn't change the fans: " + err
        return "Listo, señor." if es else "Done, sir."
    return None

