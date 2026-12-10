"""For Real J.A.R.V.I.S. — a desktop orb, a voice and a panel for YOUR agent.

  python -m jarvis              orb + voice ("Hey Jarvis") + panel
  python -m jarvis --no-voice   orb + panel only, type to him
  python -m jarvis --text ".."  one question from the console (answer spoken aloud)
  python -m jarvis --mics       pick the microphone that hears you best
  python -m jarvis --selftest   self-tests of every piece
"""
from __future__ import annotations

import subprocess
import sys
import re
import threading

from . import settings
from . import lean

lean.install()  # before anything imports RealtimeSTT: no torch, no onnx arenas (~300 MB less)

if sys.stdout is None:  # pythonw (no console): everything goes to the log
    settings.DATA.mkdir(exist_ok=True)
    _log = open(settings.DATA / "jarvis.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _log
else:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

GREETING = {"en": ('Online, sir. Say "Hey {name}" or press {key}.', "Online, sir."),
            "es": ('En línea, señor. Diga "oye {name}" o apriete {key}.', "En línea, señor.")}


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


def selftest() -> None:
    for module in ("settings", "brain", "voice", "panel"):
        r = subprocess.run([sys.executable, "-m", f"jarvis.{module}"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        print(f"{module:9}", "OK  " if r.returncode == 0 else "FAIL", (r.stdout or r.stderr).strip().splitlines()[-1:])


def check_agent() -> int:
    """Does the brain answer? One word, in a side conversation (install.ps1, AGENT_SETUP.md)."""
    import re
    from . import brain
    a = settings.load()["agent"]
    try:
        if not brain.alive():
            raise ConnectionError(f"nothing is listening at {a['url']}")
        reply = brain.ask("[WARMUP - reply only: OK]", timeout=120, session=brain.side("warmup"))
        if not reply.strip():
            raise RuntimeError("it answered nothing" + (" (run `claude` once to log in)" if a["kind"] == "claude-cli" else ""))
        if re.search(r"not logged in|/login|invalid api key|authenticat", reply, re.I):
            raise PermissionError("it isn't logged in" + (": run `claude auth login` in a terminal" if a["kind"] == "claude-cli" else ""))
        print("Your agent answers:", reply.strip()[:60].encode("ascii", "replace").decode())
        return 0
    except Exception as e:  # noqa: BLE001
        print("Your agent does NOT answer:", type(e).__name__, str(e)[:200])
        return 1


def already_running() -> bool:
    """One orb per Windows session: if autostart and a double click collide, the second one leaves."""
    import ctypes
    global _mutex  # held while the process lives
    _mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\ForRealJarvis_orb")
    return ctypes.windll.kernel32.GetLastError() == 183  # ERROR_ALREADY_EXISTS


def kill_orphans() -> None:
    """A JARVIS that was killed leaves its Whisper workers (~500 MB) and maybe its `claude` behind: close those whose parent is gone."""
    import os
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "$all = (Get-Process).Id; Get-CimInstance Win32_Process -Filter \"Name like 'python%' or Name='claude.exe'\" | "
                        "? { ($_.CommandLine -like '*spawn_main*' -or ($_.CommandLine -like '*stream-json*' -and $_.CommandLine -like '*jarvis/guard.py*')) -and $all -notcontains $_.ParentProcessId } | % ProcessId"],
                       capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
    for pid in r.stdout.split():
        os.kill(int(pid), 9)
        print("closed an orphan worker:", pid)


def app(with_voice: bool) -> None:
    if already_running():
        print("JARVIS is already running.")
        return
    import time
    threading.Thread(target=kill_orphans, daemon=True).start()
    from .brain import Brain
    from .voice import SAMPLE, VOICES, level, say
    from .widget import Orb
    s = settings.load()
    lang = s["language"] if s["language"] in GREETING else "en"
    parts = {"brain": None, "ears": None}
    turn = threading.Lock()  # one answer at a time

    def finished(summary: str, full: str) -> None:
        """A background task is done: say the summary when JARVIS is free; the whole answer goes to the orb's chat."""
        with turn:
            orb.show("JARVIS", full)
            if parts["ears"]:
                parts["ears"].speak(summary)

    from . import panel as _panel
    _panel.announce["done"] = finished  # a hologram asked for in the panel's chat is announced out loud too

    def said(text: str) -> None:
        """Speak one line when JARVIS is free (the rest is on screen)."""
        with turn:
            orb.show("JARVIS", text)
            if parts["ears"]:
                parts["ears"].speak(text)

    def timings(via: str, phrase: dict, t0: float, t1: float) -> None:
        """One line per answer in the log; the panel's latency card reads it (panel.timings).
        mic: you stopped talking -> the mic closed the phrase. understand: -> the text. agent: -> its first sentence.
        tts: first sentence -> you hear it. speak: first sentence -> he's done. total: you stopped -> you hear him."""
        ears, now = parts["ears"], time.time()
        heard_at = getattr(ears, "first_audio_at", None) if via == "voice" else None
        line = (f"understand {phrase.get('understand', 0.0):.2f}s | agent {t1 - t0:.2f}s | speak {now - t1:.2f}s"
                + (f" | mic {phrase['mic']:.2f}s" if "mic" in phrase else "")
                + (f" | tts {heard_at - t1:.2f}s" if heard_at and heard_at >= t1 else "")
                + (f" | total {heard_at - phrase['voice_end']:.2f}s" if heard_at and "voice_end" in phrase else ""))
        print(time.strftime("%H:%M:%S"), f"timings {via}: {line}")

    def think(text: str, voice: bool) -> None:
        phrase = dict(getattr(parts["ears"], "last_turn", {})) if voice and parts["ears"] else {}  # this phrase's, before the next one
        with turn:
            orb.set_state("thinking")
            while parts["brain"] is None:
                time.sleep(0.3)
            t0 = time.time()
            from .house import move_reply
            from .panel import show_reply, holo_reply, background_reply, message_reply, metrics_reply, mode_reply, open_reply, remember, where_reply
            spoken = "en" if voice and settings.load()["speak_english"] else lang  # local replies in the language he speaks
            from . import copilot
            if copilot.active():  # typed in the orb's chat while it watches
                copilot.ask(text)
                orb.set_state("idle")
                return
            if not (reply := where_reply(text, spoken)):
                remember(text)
            if reply or (reply := copilot.reply(text, spoken, said, parts["ears"]) or quick_reply(text, spoken) or move_reply(text, spoken) or mode_reply(text, spoken) or open_reply(text, spoken) or metrics_reply(text, spoken) or message_reply(text, spoken) or holo_reply(text, spoken, finished) or show_reply(text, spoken, said) or background_reply(text, spoken, finished)):  # modes run here, not through the agent: instant and reliable
                orb.show("JARVIS", reply)
                from . import brain
                brain.local_turn(text, reply)  # so "?" or "no, te pregunté otra cosa" next reaches an agent that knows what just happened
                if voice and parts["ears"]:
                    parts["ears"].speak(reply)
                else:
                    orb.set_state("idle")
                return
            if voice and parts["ears"]:
                # the voice starts with the first sentence; the rest keeps arriving in parallel
                pieces = parts["brain"].answer_by_sentence(text, voice=True)
                got_first = threading.Event()

                def maybe_filler() -> None:  # only if the agent is slow: a quick answer needs no "one moment"
                    if not got_first.wait(0.6):
                        parts["ears"].filler()
                    if not got_first.wait(7):  # using tools: say so instead of 30 s of silence; the answer still comes spoken
                        parts["ears"].filler("En eso estoy, señor. Le aviso cuando termine." if spoken == "es"
                                             else "Working on it, sir. I'll let you know when it's done.")
                        orb.set_state("thinking")
                threading.Thread(target=maybe_filler, daemon=True).start()
                first = next(pieces, "")
                got_first.set()
                t1, rest = time.time(), []

                def the_rest():  # each sentence is spoken as soon as it arrives
                    for sentence in pieces:
                        rest.append(sentence)
                        yield sentence

                if not first:  # the agent had nothing to say (NO_REPLY)
                    orb.set_state("idle")
                    return
                parts["ears"].speak(first, then=the_rest())
                orb.show("JARVIS", " ".join([first, *rest]).strip())
            else:
                reply = parts["brain"].answer(text, voice=voice)
                t1 = time.time()
                orb.show("JARVIS", reply)
                if voice and parts["ears"]:
                    parts["ears"].speak(reply)
                else:
                    orb.set_state("idle")
            timings("voice" if voice else "chat", phrase, t0, t1)

    def clapped() -> None:
        """Clap-clap (or snap-snap): straight into work mode, no agent in between."""
        want = settings.load().get("clap_mode", "auto")
        modes = settings.modes()
        if want == "auto":
            mode = next((m for m in modes if re.search(r"work|trabaj", f"{m.get('id', '')} {m.get('title', '')}", re.I)), None)
        else:
            mode = next((m for m in modes if m.get("id") == want), None)
        es = lang == "es" and not settings.load()["speak_english"]  # same language as his voice
        if not turn.acquire(blocking=False):  # busy answering: ignore the claps
            return
        try:
            print(time.strftime("%H:%M:%S"), "clap-clap:", mode and mode.get("id"))
            if mode is None:
                reply = ("No tengo un modo trabajo todavía, señor. Pídame que lo creemos." if es
                         else "I don't have a work mode yet, sir. Ask me to set one up.")
            else:
                from .panel import run_mode
                title = mode.get("title") or mode["id"]
                reply = run_mode(mode["id"], by="a double clap") or (f"Modo {title} activado, señor." if es else f"Activating {mode.get('title_en', 'work' if want == 'auto' else title)} mode, sir.")  # claps are deliberate: no "shall I?"
            orb.show("JARVIS", reply)
            parts["ears"].speak(reply)
        finally:
            turn.release()

    def stop_all() -> None:
        """Fist: silence now, stop the agent's run (thinking, tools, writing), and leave it a note with what you heard."""
        from .voice import cut
        from . import brain
        cut()
        if not turn.locked():
            return
        brain.STOPPED.set()
        orb.set_state("idle")
        said = " ".join(getattr(parts["ears"], "said", []) if parts["ears"] and parts["ears"].speaking else [])
        if settings.load()["agent"]["kind"] == "claude-cli":
            brain._cli.stop()  # kills its thinking and tools; the next question opens a fresh one
            brain.note("he cut you off while you answered; he only heard: «" + (said[-300:] or "nothing") + "», the rest he did NOT hear")
            print(time.strftime("%H:%M:%S"), "stopped by fist (claude-cli)")
            return
        if settings.load()["agent"]["kind"] != "openclaw":
            return
        from .panel import gateway
        key = settings.load()["agent"]["session"]
        try:
            gateway().call("chat.abort", {"sessionKey": key})
            gateway().call("chat.inject", {"sessionKey": key, "label": "cut off", "message":
                "[He cut me off with a gesture. He only heard: «" + (said[-600:] or "nothing") +
                "». Anything after that he did NOT hear and was NOT done; don't assume it.]"})
            print(time.strftime("%H:%M:%S"), "stopped by fist after:", len(said.split()), "words")
        except Exception as e:  # noqa: BLE001
            print("couldn't stop the agent:", e)

    def gesture(name: str) -> None:
        import ctypes
        if name == "puño":  # busy: stop him; idle: minimize the window in front
            if turn.locked() or (parts["ears"] and parts["ears"].speaking):
                stop_all()
            else:
                ctypes.windll.user32.ShowWindow(ctypes.windll.user32.GetForegroundWindow(), 6)  # SW_MINIMIZE
        elif name == "palma":  # music play/pause (any player)
            ctypes.windll.user32.keybd_event(0xB3, 0, 0, 0)
            ctypes.windll.user32.keybd_event(0xB3, 0, 2, 0)
        elif name.startswith("barrer"):  # next / previous song
            key = 0xB0 if name == "barrer derecha" else 0xB1
            ctypes.windll.user32.keybd_event(key, 0, 0, 0)
            ctypes.windll.user32.keybd_event(key, 0, 2, 0)
        elif name == "cuernos":  # settings "horns_mode" (default: juego)
            from .panel import run_mode
            if mode := next((m for m in settings.modes() if m.get("id") == settings.load().get("horns_mode", "juego")), None):
                said(run_mode(mode["id"], by="the horns gesture") or f"Activating {mode.get('title_en', mode.get('title') or mode['id'])} mode, sir.")
        elif name == "pulgar arriba":  # "yes" to his question
            from .panel import _pending
            if _pending:
                threading.Thread(target=think, args=("sí", True), daemon=True).start()

    def overheard(text: str, note: str) -> None:
        """Open mic, without his name: nothing is shown or said unless the agent takes it as his."""
        phrase = dict(getattr(parts["ears"], "last_turn", {}))
        if parts["brain"] is None or not turn.acquire(blocking=False):
            return  # busy with something you did ask him
        try:
            t0, rest = time.time(), []
            from .addressed import ORDER
            from .panel import open_reply
            if note == ORDER:  # an order without his name: the same beep as "Jarvis", before doing anything
                parts["doing"] = text
                orb.set_state("thinking")
                orb.show(you, text)
                from .voice import beep
                threading.Thread(target=beep, daemon=True).start()
            if note == ORDER and (reply := open_reply(text, "en" if settings.load()["speak_english"] else lang)):
                orb.show("JARVIS", reply)
                parts["ears"].speak(reply)
                return
            pieces, got = parts["brain"].answer_by_sentence(text, voice=True, open_mic=note), threading.Event()
            if note == ORDER:
                def slow() -> None:
                    if not got.wait(2.5):
                        parts["ears"].filler()
                threading.Thread(target=slow, daemon=True).start()
            first = next(pieces, "")
            got.set()
            if not first:
                orb.set_state("idle")
                print(time.strftime("%H:%M:%S"), f"open mic: not for him ({time.time() - t0:.1f}s)")
                parts["ears"]._talk_until = 0.0  # you moved on: no more guessing until you talk to him again
                return
            t1 = time.time()
            if note != ORDER:
                orb.show(you, text)

            def the_rest():
                for sentence in pieces:
                    rest.append(sentence)
                    yield sentence

            parts["ears"].speak(first, then=the_rest())
            orb.show("JARVIS", " ".join([first, *rest]).strip())
            timings("voice", phrase, t0, t1)
        finally:
            parts["doing"] = ""
            turn.release()

    def heard(text: str, note: str = "") -> None:
        if note:
            return overheard(text, note)
        if turn.locked() and re.sub(r"\W", "", text).lower() == re.sub(r"\W", "", parts.get("doing") or "").lower():
            return  # the order you just gave without his name, repeated with it: he's already on it
        orb.show(you, text)
        think(text, voice=True)

    def typed(text: str) -> None:
        orb.show(you, text)
        threading.Thread(target=think, args=(text, False), daemon=True).start()

    def mute(off: bool) -> None:
        if parts["ears"]:
            parts["ears"].mute(off)

    def quit_() -> None:
        if parts["ears"]:
            parts["ears"].close()
        orb.close()

    def pick_voice(code: str) -> None:
        settings.save("voice", code)
        from .voice import warm_fillers
        threading.Thread(target=warm_fillers, daemon=True).start()
        english = settings.load()["speak_english"] or lang == "en"
        threading.Thread(target=say, args=(SAMPLE["en" if english else lang],), daemon=True).start()

    def pick_english(on: bool) -> None:
        settings.save("speak_english", on)
        from .voice import warm_fillers
        threading.Thread(target=warm_fillers, daemon=True).start()
        threading.Thread(target=say, args=(SAMPLE["en" if on else lang],), daemon=True).start()

    you = "You" if lang == "en" else "Vos"
    orb = Orb(typed, mute, quit_, VOICES, s["voice"], pick_voice, s["speak_english"], pick_english, level, lang)

    def orb_info() -> dict:
        """What the panel shows about the orb (read from the panel's thread)."""
        now = settings.load()
        return {"state": orb.state, "mic": not orb.muted, "voice": now["voice"].replace("elevenlabs:", ""),
                "speaks": "English" if now["speak_english"] else now["language"],
                "hotkey": now["hotkey"].title() if with_voice else "—", "language": now["language"]}

    from .panel import start as start_panel
    orb.panel_url = start_panel(orb_info)

    def boot() -> None:
        from . import house
        house.announce = said
        house.start()  # settings start_house "light": no OpenClaw needed when the PC turns on
        parts["brain"] = Brain()
        from .phone import run as phone_bridge  # your phone reaches this JARVIS while the PC is on (idle until linked)
        threading.Thread(target=phone_bridge, daemon=True, name="phone").start()
        if with_voice:
            from .voice import Ears, hotkey_listener
            parts["ears"] = Ears(heard, orb.set_state)
            threading.Thread(target=hotkey_listener, args=(parts["ears"].by_hotkey,), daemon=True).start()
            from .voice import ClapDetector
            parts["ears"].claps = ClapDetector(clapped)
            parts["ears"].on_barge = stop_all  # talking over him stops the whole answer, not just this sentence
            text, spoken = GREETING[lang]
            if not settings.IDENTITY.exists() and settings.load()["agent"]["kind"] != "claude-cli":
                from .brain import asked
                asked.wait(40)  # first start: it's being asked its name, so it greets with it
            orb.show("JARVIS", text.format(key=s["hotkey"].title(), name=settings.identity()["short"].title()))
            say(spoken if not s["speak_english"] else GREETING["en"][1])
            from .voice import warm_fillers
            threading.Thread(target=warm_fillers, daemon=True).start()  # "Right away, sir" ready in memory

            def speak_first(text: str) -> bool:  # JARVIS talks without being asked: only when he's free
                if not turn.acquire(timeout=20):  # busy answering: wait a bit, then drop it
                    print(time.strftime("%H:%M:%S"), "proactive: skipped (busy):", text[:60])
                    return False
                else:
                    try:
                        orb.show("JARVIS", text)
                        parts["ears"].speak(text)
                    finally:
                        turn.release()
                    return True
            from .reminders import watch as watch_reminders
            threading.Thread(target=watch_reminders, args=(speak_first,), daemon=True).start()
            if settings.load().get("gestures"):  # webcam hands: python -m jarvis.hands trains them
                from .hands import watch as watch_hands
                threading.Thread(target=watch_hands, args=(gesture,), daemon=True).start()
            from .proactive import watch
            threading.Thread(target=watch, args=(speak_first,), daemon=True).start()
            parts["ears"].loop()
        else:
            orb.set_state("idle")
            orb.show("JARVIS", GREETING[lang][1])

    threading.Thread(target=boot, daemon=True).start()
    orb.run()


def main() -> None:
    args = sys.argv[1:]
    if args[:1] == ["--selftest"]:
        selftest()
    elif args[:1] == ["--check-agent"]:
        sys.exit(check_agent())
    elif args[:1] == ["--mics"]:
        from .voice import pick_microphone
        pick_microphone()
    elif args[:1] == ["--text"]:
        from .brain import Brain
        from .voice import say
        reply = Brain().answer(" ".join(args[1:]), voice=True)
        print("JARVIS:", reply)
        say(reply)
    else:
        app(with_voice="--no-voice" not in args)


if __name__ == "__main__":
    main()
