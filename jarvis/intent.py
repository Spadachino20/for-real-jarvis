"""One place that decides what JARVIS does himself (no agent, no tokens) and what goes to your agent.

The orb's voice, the orb's chat and the panel's chat all ask here, so a phrase that works by voice works typed too
(the panel's chat used to know 5 of the 10 shortcuts, and the voice didn't know the panel's).

Two steps:
1. The word rules, free and instant: each shortcut checks its own phrases, always in the same order.
2. Only if none matched and the phrase sounds like one of the PC shortcuts (short, with a word like "modo", "abrí",
   "ventilador", "luces", "temperatura"...), ONE small no-tools question (brain.quick: ~1k tokens, a couple of seconds)
   rewrites it into the phrase that shortcut understands ("poneme lo de trabajar" -> "modo trabajo"), and the rules run
   once more on that. It may only reword: a number or a name that you didn't say is never added. Everything else goes
   to your agent untouched. Only on the light house (claude-cli), where that call is cheap; never for questions, files,
   several steps or the room's lights. Off with settings "understand_unsure": false ("always": on any agent).

Self-check (no agent, no tokens):  python -m jarvis.intent
"""
import json
import re
import threading
import unicodedata
from typing import Callable

from . import settings

Say = Callable[[str], None]
Done = Callable[[str, str], None]


# the whole phrase must be one of these (addressed.only): anything more is a real question, and that's the agent's
_TIME = r"(?:qu[eé] hora (?:es|son|ser[aá]|tenemos|ten[eé]s|tienes)|la hora|what time is it|what'?s the time|the time)(?: (?:ahora|ahorita|now))?"
_DATE = (r"qu[eé] (?:d[ií]a|fecha) (?:es|tenemos|estamos)(?: hoy)?|qu[eé] d[ií]a es hoy|a qu[eé] (?:d[ií]a|fecha) estamos(?: hoy)?|"
         r"la fecha(?: de hoy)?|what(?:'?s| is) (?:the date|today'?s date)(?: today)?|what day is (?:it|today)(?: today)?")
_CAMERA = (r"(?:apag\w*|desactiv\w*|quit\w*|cerr\w*|cierr\w*|prend\w*|encend\w*|enciend\w*|activ\w*|turn (?:on|off)|switch (?:on|off)|"
           r"disable|enable|stop|start)\s+(?:la |tu |mi |the |your )?(?:c[aá]mara|camera)(?: de (?:los )?gestos| for gestures)?"
           r"|(?:la |the )?(?:c[aá]mara|camera)(?: de gestos)? (?:on|off)|turn the camera (?:on|off)")


def quick_reply(text: str, lang: str) -> str | None:
    """Questions JARVIS answers himself, instantly, without asking the agent: only when that's ALL that was asked."""
    import datetime
    from .addressed import only
    now, es = datetime.datetime.now(), lang == "es"
    days = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    months = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    if only(_TIME, text):
        return f"Son las {now:%H:%M}, señor." if es else f"It's {now:%H:%M}, sir."
    if only(_DATE, text):
        return (f"Hoy es {days[now.weekday()]} {now.day} de {months[now.month - 1]}, señor." if es
                else f"Today is {now:%A, %B} {now.day}, sir.")
    if only(_CAMERA, text):
        off = re.search(r"\b(?:apag|desactiv|quit|cerr|cierr|disable|stop)\w*|\boff\b", text, re.I)
        from .hands import CAMERA_OFF
        from .brain import note
        note(f"turned the gesture camera {'off' if off else 'on'} (he asked by voice)")
        if off:
            CAMERA_OFF.touch()
            return "Cámara apagada, señor." if es else "Camera off, sir."
        CAMERA_OFF.unlink(missing_ok=True)
        return "Cámara encendida, señor." if es else "Camera on, sir."
    return None


def _quick_reply(text: str, lang: str, ctx: dict) -> str | None:
    return quick_reply(text, lang)


def _copilot(text: str, lang: str, ctx: dict) -> str | None:
    if not ctx.get("orb"):  # watching the screen talks through the orb, not the panel's chat
        return None
    from . import copilot
    return copilot.reply(text, lang, ctx["say"], ctx["ears"])


def _move(text: str, lang: str, ctx: dict) -> str | None:
    from .house import move_reply
    return move_reply(text, lang)


def _mode(text: str, lang: str, ctx: dict) -> str | None:
    from .panel import mode_reply
    return mode_reply(text, lang)


def _open(text: str, lang: str, ctx: dict) -> str | None:
    from .panel import open_reply
    return open_reply(text, lang)


def _metrics(text: str, lang: str, ctx: dict) -> str | None:  # "how's my PC", temperatures, fans, RGB
    from .panel import metrics_reply
    return metrics_reply(text, lang)


def _message(text: str, lang: str, ctx: dict) -> str | None:
    from .panel import message_reply
    return message_reply(text, lang)


def _holo(text: str, lang: str, ctx: dict) -> str | None:
    from .panel import holo_reply
    return holo_reply(text, lang, ctx.get("done"))


def _show(text: str, lang: str, ctx: dict) -> str | None:
    from .panel import show_reply
    return show_reply(text, lang, ctx["say"])


def _background(text: str, lang: str, ctx: dict) -> str | None:
    if ctx.get("done") is None:  # nobody to tell when it's ready
        return None
    from .panel import background_reply
    return background_reply(text, lang, ctx["done"])


# (name, the shortcut). The order matters: the first one that answers wins.
SHORTCUTS: list[tuple[str, Callable[[str, str, dict], str | None]]] = [
    ("copilot", _copilot), ("quick", _quick_reply), ("house", _move), ("mode", _mode), ("open", _open),
    ("metrics", _metrics), ("message", _message), ("holo", _holo), ("show", _show), ("background", _background),
]
# what step 2 may reword into: the PC shortcuts (the rest already read meaning on their own, or are the agent's job)
REWORDABLE = {"mode", "open", "metrics", "house", "copilot"}

_HINT = re.compile(r"\bmod[oe]s?\b|\b(?:abr|[aá]br|ejecut|lanz|inici|open|launch|start)\w*|ventilad|cooler|\bfans?\b|\brgb\b|\bleds?\b|"
                   r"\b(?:cpu|gpu|ram)\b|\bcompu\b|\bpc\b|openclaw|casa (?:liviana|grande)|copilot", re.I)
# sounds like a PC word but it's your agent's job: never reworded into a shortcut (a wrong shortcut is worse than a slower answer)
#  - a question about the world, or help ("qué temperatura hace hoy", "mi pc anda lenta qué le pasa")
#  - files, web, mail, sign-ins ("abrí el archivo de mate y resumilo", "iniciá sesión en mi correo")
#  - several steps ("abrí steam y poné modo forza"), a time ("apagá la pc en una hora")
#  - the room's lights ("apagá las luces": the RGB shortcut only when he says rgb/leds)
_AGENTS = re.compile(r"\b(?:qu[eé] (?:es|le pasa|onda con\b(?!.*\b(?:cpu|gpu|ram)\b))|por ?qu[eé]|para qu[eé]|c[oó]mo (?:hago|se|puedo)|cu[aá]nt[oa]s?|"
                     r"cu[aá]ndo|d[oó]nde|qui[eé]n|lent[oa]|trab[oó]|colg|tild|archivo|carpeta|descargas|documento|tarea|correo|mail|sesi[oó]n|"
                     r"p[aá]gina|web|link|video|youtube|clima|hace (?:fr[ií]o|calor)|hoy|ma[nñ]ana|hora|minuto|resum|busc|explic|"
                     r"y|e|luego|despu[eé]s|and|then|cuarto|pieza|habitaci[oó]n|living|luz|luces|lights?)\b", re.I)

_REWORD = """You route a short request to a PC assistant. Decide if it asks for ONE of these local shortcuts, and if so rewrite it
into the phrase that shortcut understands. Do not answer the request.

Shortcuts and the phrases they understand:
- "mode": run one of the user's modes. Phrase: "modo <mode name>" / "<mode name> mode". The user's modes: {modes}.
  Only if the request clearly means one of these modes.
- "open": open ONE app on the PC. Phrase: "abre <app>" / "open <app>" (just the app's name, 1-3 words). Not files, not websites, not several things.
- "metrics": THIS PC's state, its temperatures, its fans or its RGB lights (not the weather, not a room's lights,
  not "why is it slow"). Phrases: "cómo va mi pc" / "how's my pc",
  "temperatura de la pc", "ventiladores al <N>%" / "fans to <N>%", "ventiladores en automático", "apagá las luces rgb",
  "luces rgb en <color>" / "rgb <color>".
- "house": move the assistant between OpenClaw (big house) and the light house. Phrases: "mudate a openclaw", "volvé a la casa liviana".
- "copilot": watch the screen live with the user. Phrases: "acompañame" / "watch my screen with me", "dejá de mirar" / "stop watching".
- "agent": anything else (questions, several steps, files, web, messages, anything unclear).

Rules: never add a number, a name, an app or a color that the request doesn't say. If unsure, "agent".
The phrase is in the request's language ({lang}).

Request: {text}

Reply JSON only: {{"to": "mode|open|metrics|house|copilot|agent", "phrase": "..."}}"""

_cache: dict[str, tuple[str, str]] = {}  # same words -> same decision, without asking again
_cache_lock = threading.Lock()


def _plain(text: str) -> str:
    return unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode().strip(" ¿?¡!.,")


def worth_asking(text: str) -> bool:
    """Step 2 only for short phrases that sound like a PC shortcut: everything else goes straight to the agent."""
    words = text.split()
    return 1 <= len(words) <= 8 and bool(_HINT.search(text)) and not _AGENTS.search(text)


def _cheap() -> bool:
    """Step 2 is one small no-tools call only on the light house (claude-cli). On other agents brain.quick is a whole
    agent run (with tools, ~10-20 s) before your agent even starts: it'd make JARVIS slow and could even act. There the
    phrase goes straight to your agent, which knows the same shortcuts (skills jarvis-pc, jarvis-modes)."""
    return settings.load()["agent"].get("kind") == "claude-cli" or settings.load().get("understand_unsure") == "always"


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def accept(original: str, to: str, phrase: str) -> bool:
    """Only a rewording: a shortcut it may use, a short phrase, and no number the request didn't have."""
    return (to in REWORDABLE and 0 < len(phrase) <= 60 and _plain(phrase) != _plain(original)
            and _numbers(phrase) <= _numbers(original))


def reword(text: str, lang: str, ask: Callable[[str], str] | None = None) -> tuple[str, str]:
    """(shortcut, phrase) from one small question, or ("agent", "") when it's not a shortcut or anything fails."""
    key = _plain(text)
    with _cache_lock:
        if key in _cache:
            return _cache[key]
    if ask is None:
        from . import brain
        ask = lambda prompt: brain.quick(prompt, timeout=8)  # longer and he notices: then the agent  # noqa: E731
    names = ", ".join(f'"{m.get("title") or m.get("id")}"' for m in settings.modes()) or "(none yet)"
    try:
        got = ask(_REWORD.format(modes=names, lang="Spanish" if lang == "es" else "English", text=text[:300]))
        m = re.search(r"\{.*\}", got or "", re.S)
        spec = json.loads(m.group(0)) if m else {}
        to, phrase = str(spec.get("to", "agent")), str(spec.get("phrase", "")).strip()
    except Exception as e:  # noqa: BLE001 — not understood = your agent gets it, as before
        print("intent:", type(e).__name__, str(e)[:160])
        return "agent", ""
    result = (to, phrase) if accept(text, to, phrase) else ("agent", "")
    with _cache_lock:
        if len(_cache) > 300:
            _cache.clear()
        _cache[key] = result
    return result


def local_reply(text: str, lang: str, *, say: Say | None = None, done: Done | None = None, ears=None, orb: bool = False,
                ask: Callable[[str], str] | None = None) -> str | None:
    """What JARVIS answers himself, or None: then it's your agent's.
    say: speaks a line when he's free (the orb), done(summary, full): a background job finished,
    ears: the orb's ears (or None), orb: asked through the orb (voice or its chat), not the panel."""
    reply = _local(text, lang, {"say": say or (lambda _s: None), "done": done, "ears": ears, "orb": orb}, ask)
    if reply:
        from . import brain
        brain.local_turn(text, reply)  # the agent never saw this exchange: so "?" next refers to it, not to an older one
    return reply


def _local(text: str, lang: str, ctx: dict, ask) -> str | None:
    for _name, shortcut in SHORTCUTS:
        if reply := shortcut(text, lang, ctx):
            return reply
    if not settings.load().get("understand_unsure", True) or not worth_asking(text) or (ask is None and not _cheap()):
        return None
    to, phrase = reword(text, lang, ask)
    if to == "agent":
        return None
    reply = dict(SHORTCUTS)[to](phrase, lang, ctx)
    print(f"intent: «{text[:80]}» -> {to}: «{phrase}»" + ("" if reply else " (the rule still didn't take it: the agent's)"))
    return reply


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    assert worth_asking("poneme lo de trabajar en modo serio") and worth_asking("bajale a los ventiladores")
    assert not worth_asking("qué opinás de la película que vimos ayer con mi hermano en el cine")  # long and no hint
    assert not worth_asking("hola")
    for t in ("qué temperatura hace hoy en santa cruz", "mi pc anda re lenta qué le pasa", "apagá las luces", "abrí el archivo de mate y resumilo",
              "abrí mi tarea de química", "abre la carpeta de descargas", "abrí steam y poné modo forza", "apagá la pc en una hora",
              "iniciá sesión en mi correo", "abrime el youtube", "la pc se trabó", "qué es el modo de producción capitalista", "temperatura",
              "prendé la luz del cuarto"):
        assert not worth_asking(t), t  # the agent's: a wrong shortcut is worse than a slower answer
    for t in ("pasame a modo juego", "bajale a los ventiladores", "abrí la calculadora", "qué onda con mi ram", "abrime el chrome porfa"):
        assert worth_asking(t), t
    assert accept("ponele el modo de laburo", "mode", "modo trabajo")
    assert not accept("bajale a los ventiladores", "metrics", "ventiladores al 30%")  # 30 wasn't said
    assert accept("ventiladores a 40 porfa che", "metrics", "ventiladores al 40%")
    assert not accept("abrí mi tarea", "agent", "")
    assert not accept("modo trabajo", "mode", "modo trabajo")  # same words: the rules already said no
    assert not accept("borrá todo", "delete", "borrá todo")  # only the PC shortcuts
    asked = []
    to, phrase = reword("ponele lo de laburar", "es", lambda p: asked.append(p) or '{"to": "mode", "phrase": "modo trabajo"}')
    assert (to, phrase) == ("mode", "modo trabajo") and len(asked) == 1
    assert reword("ponele lo de laburar", "es", lambda p: asked.append(p) or "{}") == ("mode", "modo trabajo") and len(asked) == 1  # cached
    assert reword("ventiladores a full", "es", lambda p: '{"to": "metrics", "phrase": "ventiladores al 100%"}') == ("agent", "")
    assert reword("abrí lo de siempre", "es", lambda p: "not json") == ("agent", "")
    assert [n for n, _ in SHORTCUTS][:2] == ["copilot", "quick"] and REWORDABLE <= {n for n, _ in SHORTCUTS}
    for q in ("jarvis a que hora es el goty 2029 en bolivia", "?", "jarvis te pregunte a que hora el goty 2026 en bolivia",
              "qué hora es en Japón", "qué día es el GOTY", "qué cámara me compro para encender el stream"):
        assert quick_reply(q, "es") is None, q  # a question that asks more is the agent's
    assert quick_reply("Jarvis, ¿me decís la hora, señor?", "es").startswith("Son las") and quick_reply("qué día es hoy", "es").startswith("Hoy es")
    print("intent ok")
