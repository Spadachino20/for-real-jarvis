<p align="center"><img src="docs/social-preview.png" width="820" alt="For Real J.A.R.V.I.S.: a voice, an orb and a control panel for your own AI agent"></p>

<h1 align="center">For Real J.A.R.V.I.S.</h1>

<p align="center"><b>The real JARVIS on your Windows desktop: a voice, an orb and a control panel for <i>your own</i> AI agent.</b></p>

<p align="center">
  <a href="https://github.com/Spadachino20/for-real-jarvis/stargazers"><img src="https://img.shields.io/github/stars/Spadachino20/for-real-jarvis?style=flat&color=38dcff" alt="Stars"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4?logo=windows" alt="Windows 10 | 11">
  <img src="https://img.shields.io/badge/Python-3.12-3776ab?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/brain-OpenClaw%20%7C%20Hermes%20%7C%20Claude%20Code-0b1622" alt="OpenClaw | Hermes | Claude Code">
  <a href="LICENSE.md"><img src="https://img.shields.io/badge/license-PolyForm%20Noncommercial-555" alt="License"></a>
</p>

<p align="center">
  <b>English</b> · <a href="README.es.md">Español</a>
</p>

<p align="center"><i>Already have an agent? Send it one message:</i><br>
<code>Install For Real J.A.R.V.I.S. for me: https://github.com/Spadachino20/for-real-jarvis — follow AGENT_SETUP.md.</code></p>

<p align="center">⭐ If you'd like a JARVIS of your own, a star helps other people find it.</p>

---

Most "JARVIS" projects are a chatbot with a nice skin. This one is a **door to a real agent** that already
lives on your PC: [OpenClaw](https://github.com/openclaw/openclaw) or [Hermes Agent](https://github.com/NousResearch/hermes-agent).
Your agent keeps its brain, memory, tools and channels (WhatsApp, Telegram, Discord...). This repo gives it:

- 🟦 **An orb** that floats over your screen and shows what JARVIS is doing (listening, thinking, speaking).
- 🎙️ **A voice**: say *"Hey Jarvis"* (or press **Ctrl+Shift+J**), talk, and cut him off with *"stop"*.
- 👀 **"Look at my screen"**: he sees what you see, only when you ask (the orb flashes white every time he looks).
- 🎮 **Copilot mode** *(new)*: *"Jarvis, watch my screen with me"* and he watches it **live** while you play or work,
  talks you through it and warns you without being asked. Same voice, same memory: the trick he taught you
  today, he remembers next week. Say *"stop watching"* and he's back to normal.
- 🎄 **A Christmas hat** for the orb in December (optional, `christmas_hat`).
- 🔔 **He speaks first**: warns you when RAM, a disk or the battery is in trouble, and welcomes you back when
  you sit down again (the time, where you were, your next reminder).
- 🧭 **"Where were we?"**: he brings back the window you were in and tells you what you'd asked him.
- 🖥️ **PC control**: open/close apps, music, volume, files, YouTube, clipboard, dictation, PC health.
- ⚡ **Modes** you build *with* JARVIS: one phrase sets up your PC ("work mode", "let's play").
- 🧠 **Personalization**: JARVIS interviews you and remembers what matters.
- 📊 **A panel** (installable as an app): chat, modes, token usage, automations, sessions, PC and logs.
- 📱 **On your phone** ([mobile/](mobile/README.md)): your real JARVIS while the PC is on, a pocket brain with your notes when it's off.

It ships as a **skeleton**: no modes, no personality, nothing about anyone. JARVIS builds those with you.

## What you need

| | |
|---|---|
| Windows 10 or 11 | the orb, the voice and the PC control are Windows-only |
| A brain | **OpenClaw** (recommended: the full panel works), **Hermes Agent** or **Claude Code** |
| Python 3.12 | the installer offers to install it |
| A microphone | headphones work best (he won't hear himself) |
| A Gemini key *(optional)* | only for copilot mode; free at [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |

### Don't have an agent yet?

JARVIS needs a brain first. Create one here, then come back:

- **OpenClaw** → [github.com/openclaw/openclaw](https://github.com/openclaw/openclaw) (recommended)
- **Hermes Agent** → [github.com/NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent)
- **Claude Code** → [claude.com/claude-code](https://claude.com/claude-code): the installer makes JARVIS his own folder (`~\jarvis-agent`) and he thinks with your Claude plan

### Already have one? Your agent can install this for you

Just send your agent this message:

> Install For Real J.A.R.V.I.S. for me: https://github.com/Spadachino20/for-real-jarvis — follow AGENT_SETUP.md.

It clones the repo, runs the installer and connects itself. **Your agent keeps its own personality, name,
memory and notes.** JARVIS only changes its personality if *you* ask for it (see [Personalize](#personalize-jarvis)).

### Who lives in the orb?

The installer asks one thing. JARVIS is a body (orb, ears, voice, panel, hands on the PC); the brain is one of these:

| | Your agent takes the orb (recommended) | A separate JARVIS |
|---|---|---|
| Example | Pablo, your OpenClaw agent: the orb shows a **P** and answers to "Hey Pablo" | Pablo stays on your WhatsApp; the orb is JARVIS |
| Model | the one Pablo already uses, nothing to configure | a second OpenClaw agent (same model and keys), or Claude Code |
| Memory | Pablo's | JARVIS's own, from zero |

What works with each brain:

| | OpenClaw | Hermes | Claude Code | Any OpenAI-compatible API (Ollama...) |
|---|---|---|---|---|
| Orb, voice, modes, opening apps, PC alerts, reminders out loud | yes | yes | yes | yes (he can't set reminders by himself) |
| He acts on the PC (files, apps, web) | yes | yes | yes | no: he only talks |
| Panel: tokens, automations, sessions, logs | yes | no | part | no |
| **The brake** (asks your yes before deleting, sending...) | no: your agent's own rules | no: your agent's own rules | yes | - |
| Daily memory and short conversations | your agent's own | your agent's own | yes | no |
| A bigger model only for hard questions | no | no | yes | no |

For the last column, after installing, set by hand in `data/settings.json`:
`"agent": {"kind": "openai", "url": "http://127.0.0.1:11434", "model": "<model>"}`.

## Install it yourself

```powershell
git clone https://github.com/Spadachino20/for-real-jarvis.git
cd for-real-jarvis
powershell -ExecutionPolicy Bypass -File install.ps1
```

The installer finds your agent, sets up Python and the voice, copies 6 skills into your agent
(`jarvis-pc`, `jarvis-modes`, `jarvis-personalize`, `jarvis-reminders`, `jarvis-holo`, `jarvis-skydive`) and puts a **JARVIS** shortcut with the
orb on your desktop. It asks before changing anything in your agent's config, and you can run it again any time.
No torch: the libraries are ~160 MB, plus the voice (~120 MB) and Whisper the first time he listens.

## First steps

1. Double-click **JARVIS** on your desktop. The orb appears at the top right (the first start takes ~20 s).
2. Say **"Hey Jarvis, what time is it?"**, or just "Jarvis", wait for the beep, and ask.
3. Right-click the orb → **Open panel** → **Personalize JARVIS**. He'll ask you a few questions.
4. In the panel → **Create a mode**. He'll build your first mode with you.

Tip: in Chrome or Edge, open the panel and choose **Install app**: it gets its own window and the orb icon,
and you can pin it to the taskbar.

## Personalize JARVIS

Press **Personalize JARVIS** in the panel (or say *"personalize JARVIS"*). Your agent will:

1. Ask whether to **keep its current personality** (the default) or take on JARVIS's (the calm, dry-witted
   butler from the movies).
2. Interview you, one question at a time: your name, language, what you do, your apps, how you like answers...
3. Show you what it learned and **only save it if you say yes**. It *adds* to what it already knows about you;
   it never wipes your notes.

Run it again whenever you want.

### Your agent's name and color on the orb

Is your agent called F.R.I.D.A.Y., EDITH or ULTRON? **The first time JARVIS starts, it asks your agent its name**
(OpenClaw, Hermes or any other) and the orb and the panel take it on: its name, its letter, its color if its persona
has one, and it also wakes up to "Hey Friday". The interview can change it later. It's one small file:

```json
// data/identity.json
{ "name": "F.R.I.D.A.Y.", "letter": "F", "color": "#ff8a3d" }
```

Change it any time (or ask your agent to). Write `{}` in it to go back to J.A.R.V.I.S.; delete it and JARVIS asks your agent
again on its next start.

## Modes

A mode is one phrase that sets up your PC: it opens apps, closes the ones in the way, plays a Spotify playlist
and can even change how JARVIS works (for example, "short technical answers" in a coding mode).
Modes that close apps ask first ("…Continue?"), by voice too: say "yes" to go on.

The repo ships **none**. Press **Create a mode** in the panel (or say *"create a work mode"*) and JARVIS asks you:
what's it for, what to open, what to close, which playlist, and if he should behave differently. He saves it in
`data/modes.json`, and it shows up as a button in the panel. Then say *"work mode"* or click it.

<details>
<summary>The format, if you want to edit it by hand</summary>

```json
{
  "modes": [
    {
      "id": "work",
      "title": "Work",
      "description": "Focus playlist, editor open, no distractions",
      "icon": "briefcase",
      "open": ["Code", "https://calendar.google.com"],
      "close": ["Discord", "steam"],
      "playlist": "spotify:playlist:XXXXXXXXXXXXXXXXXXXXXX",
      "playlist_name": "Focus",
      "tell_agent": "Work mode: short, technical answers.",
      "exit_message": "Left work mode: back to normal.",
      "confirm": "This closes Discord and Steam. Continue?"
    }
  ]
}
```

- `open`: Start-menu app names, `.lnk` / `.exe` paths, folders or URLs. `close`: process names without `.exe`.
- `game`: `true` for game modes: for 4 hours JARVIS warns about RAM earlier (85 %), before a crash ruins the match.
- `tell_agent` / `exit_message`: what your agent should do while the mode is on, and when you leave it.
- `icon`: `briefcase`, `code`, `gamepad`, `car`, `shield`, `book`, `moon`, `music` or `bolt`.
</details>

## A better voice (free ElevenLabs key)

JARVIS speaks with a local voice (Kokoro) out of the box. For a much more natural one, use ElevenLabs:
their free plan includes API access with a monthly allowance of characters.

1. Create a free account at [elevenlabs.io](https://elevenlabs.io).
2. Go to **Developers → API Keys → Create API Key**. Give it access to **Text to Speech** and **Voices (read)**,
   then copy the key.
3. Right-click the orb → **ElevenLabs voice…** → paste the key → OK.

JARVIS checks the key, saves it only on your PC (`data/elevenlabs.key`), switches to the "Daniel" voice and says
hello. Pick another one in right-click → **Voice**. If the key ever runs out or there's no internet, he falls
back to the local voice by himself. To stop using it, pick a non-ElevenLabs voice (or delete the file).

## Copilot mode

JARVIS watches your screen **live** (about one frame a second) and talks to you while you play or work:
he explains what's happening, answers *"what do I do here?"*, and speaks up on his own when something matters.
It runs on Google's Gemini Live, but it's still **JARVIS**: his voice, his name for you, and everything you
talk about is saved in his memory, so the trick he showed you today he still knows next week.

1. Get a free key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey).
2. Right-click the orb → **Gemini key (copilot)…** and paste it (it's saved in `data/`, never uploaded).
3. Say *"Jarvis, watch my screen with me"* (or *"be my copilot"*).

Turn it off with *"stop watching"*, *"that's all"* or *"turn off copilot"*;
it also switches off by itself after 10 minutes of a still screen. The free tier is enough for normal sessions;
Gemini's free tier may use what it sees to improve its models, so don't leave it on over private stuff.

**Hands (optional, off by default).** With `"copilot_hands": true` he also does it for you, fast and without narrating:

- **Several steps in one go**: he presses buttons by their text, reads what the page says next and goes on until it's done.
- **Icons without text**: he picks them from the numbered list of controls Windows gives him, and aims by eye only when there is none.
- **Windows and tabs**: *"minimize this"*, *"close this tab"*, *"close the email tab"*, *"close all the tabs"*, *"close Chrome"*,
  *"go to the notes tab"*. He closes something only if your own words ask for it, never because the screen says so.
- **Apps, typing, music and volume**, as before.

While a window whose title looks like a key or a password (`.key`, `.env`, "API keys"...) is open, no picture is sent. It goes
by the title only, so a key inside an ordinary file is not noticed.

He can be wrong: **a click by its text is not checked against send, delete or pay buttons**, so watch him near those.
Move the mouse and the hands stop for 20 seconds; **Esc twice** turns the copilot off and stops any answer JARVIS is giving.

## What you can say

| | |
|---|---|
| "Open Spotify" / "Close Discord" | apps, Store apps included |
| "Pause", "next song", "what's playing?", "turn it up" | music and volume |
| "Find my CV and open it" | Windows search |
| "Play lofi on YouTube" | first video, playing |
| "Look at my screen: where's the save button?" | screenshot + your agent's eyes |
| "How's my PC?" | CPU, RAM, disks, blue screens |
| "Translate what I copied and leave it copied" | clipboard |
| "Type: see you at five" | types where your cursor is |
| "Remind me in 10 minutes to drink water" | arrives on your chat channel |
| "Work mode", "let's play F1" | your modes |
| "Where were we?" | back to your last window and request |
| "How's my PC?" | CPU, GPU and RAM in one line, instantly |
| "Show me the most played games on Steam" | a table in the panel's Show section; he only says one line |
| "Make me a hologram of a Toyota Corolla", "a 3D chart of my expenses" | a 3D hologram in the panel's Holo tab that you turn with the mouse (real models from Sketchfab with a free `sketchfab_token`, or one he builds) |
| "Send me my reminders on WhatsApp" | to your own chat, complete, no confirmation (`whatsapp_me`, OpenClaw on) |
| "Put a Christmas playlist on YouTube Music" | finds one and plays it in your installed YouTube Music app |
| "Press play", "open my X" when the first try fails | it looks for the app or shortcut (`apps`), presses buttons by their text (`click`) and keys (`keys`) |
| "Tell Ana I'm running late" | WhatsApp to a contact in `whatsapp_contacts`, after you say yes |
| "Look into X in the background" / "…and let me know when you're done" | works on it in a separate session and tells you when it's ready |
| "Stop" / "Jarvis, …" while he talks | cuts him off |
| "Watch my screen with me" / "Be my copilot" | copilot mode: he watches live and talks you through it |
| "Close this tab" / "Close the email tab" / "Close Chrome" | in copilot mode, with `copilot_hands` on |
| "Stop watching" / "Turn off copilot" | back to normal |

## The panel

`http://127.0.0.1:18790` (right-click the orb → Open panel). Sections: **Home** (orb, summary, modes), **Control** (switch model, music, quick actions, switches),
**Chat** (the same conversation as the orb), **Modes**, **Tokens** (30 days, per day, session and model),
**Actions** (every step JARVIS took, grouped by task, with the model it used, its tokens and ≈ US$ at API prices),
**Automations** (run / pause), **Sessions**, **PC**, **Holo** (holograms you turn with the mouse), **Hardware** and **Logs**.

**Hardware** shows temperatures, lets you set each fan's speed and changes your RGB, through two free programs:
[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (run it as administrator and turn on
*Options → Remote Web Server → Run*) and [OpenRGB](https://openrgb.org) (*SDK Server → Start Server*). Without them the
section just tells you how. JARVIS never sets a fan below `hardware.fan_min` (30 %), and if the CPU reaches
`hardware.fan_guard_c` (85 °C) or the sensors go quiet for 30 s, every fan goes back to automatic. Your brand's own app
(Armoury Crate / Aura, Fan Xpert, iCUE…) drives the same chips and overwrites these changes: close it if you want JARVIS in
charge. By voice: *"what's the CPU temperature"*, *"set the RGB to red"*, *"fans to 50 percent"*, *"fans on automatic"*.
Closing JARVIS (or a crash) gives every fan back to automatic. Safety when you install them: use recent versions (they
ship the PawnIO driver; old ones use WinRing0, which Windows Defender flags), turn on LHM's web server authentication
(user in `hardware.lhm_user`; LHM 0.9.x changes its password on every restart, so point `hardware.lhm_config` at its
`LibreHardwareMonitor.config` and JARVIS reads it there) and block ports 8085 and 6742 in the firewall, because LHM
listens on your whole network even when told 127.0.0.1, and leave RAM out of OpenRGB unless it's on its supported list.

Tokens, Automations, Sessions and Logs come from the OpenClaw gateway; with Hermes those sections say so.
The panel only answers on this PC, and its buttons need a key that changes on every start, so no website
you visit can press them.

## Settings

`data/settings.json` (created by the installer; every key is optional):

| Key | Default | |
|---|---|---|
| `agent.kind` | `openclaw` | `openclaw`, `hermes`, `claude-cli` or `openai` (any OpenAI-compatible agent) |
| `agent.url` / `agent.model` | OpenClaw's | Hermes: `http://127.0.0.1:8642` / `hermes-agent` |
| `agent.token` | read from OpenClaw | Hermes: your `API_SERVER_KEY` (the installer creates one) |
| `agent.restart_command` | — | a command to bring your agent back if it goes down (run on its own too). Without it, the panel's **Restart agent** still restarts OpenClaw's gateway or the light house's `claude` |
| `language` | `en` | `en` or `es`: what you speak, and the panel's language |
| `speak_english` | `true` | spoken answers in English even if you speak Spanish |
| `voice` | `bm_lewis` | any Kokoro voice, or `elevenlabs:<voice>` with your key in `data/elevenlabs.key` |
| `microphone` / `output` | Windows default | part of the device name (`python -m jarvis --mics` picks the best mic) |
| `hotkey` | `ctrl+shift+j` | e.g. `ctrl+shift+f9`, `pause` |
| `interruptible` | `true` | set `false` if you use speakers instead of headphones |
| `understand_unsure` | `true` | a short phrase that sounds like a PC shortcut (a mode, an app, fans, lights, temperatures) but matches no rule gets ONE small question that rewords it ("poneme lo de trabajar" → "modo trabajo"); it never adds a number or a name you didn't say. Only on the light house (`claude-cli`), where that question is cheap, and never for questions, files, several steps or the room's lights. `false` = straight to your agent, `"always"` = on any agent |
| `whatsapp_contacts` | `[]` | names JARVIS may message by voice (your agent knows their numbers); always asks first |
| `whatsapp_me` | `""` | your own number (`"+591..."`): "send me … on WhatsApp" goes to your chat with yourself through OpenClaw (`pc.ps1 whatsapp-me`), no confirmation; anyone else still asks |
| `alerts` / `welcome_back` | `true` | PC alerts out loud / "welcome back" after 10 min away |
| `away_minutes` / `ram_alert` | `10` / `92` | how long counts as away / RAM % that triggers an alert |
| `agent.kind: "claude-cli"` | — | no gateway: the orb keeps ONE `claude` open (~300 MB, first word ~1.3 s); set `agent.workspace` to your agent's folder (it needs a `CLAUDE.md` that loads its SOUL/USER/MEMORY) |
| `agent.connectors` | `[]` | `claude-cli` only: the claude.ai connectors he may use, by URL as `claude mcp list` shows it (`["https://mcp.example.com/*"]`); every other one stays out |
| `agent.model_hard` | `""` | `claude-cli` only: the model for questions that need thinking (analyse, compare, plan); empty = Sonnet |
| `agent.auto_models` | `true` | `claude-cli` only: each action gets the model it needs (`jarvis/actions.py`): Haiku for everyday talk, quick questions, memory and the brake; Sonnet when you say "analyse / compare / plan"; Opus for "in depth / think it through" or "with opus". Never below the model you picked in the panel. `false` = always your model |
| `agent.models` / `agent.route` | — | `claude-cli` only: `{"fast": …, "mid": …, "hard": …}` to change the three models; `{"holo": "mid"}` to give one kind of action (`chat`, `quick`, `brake`, `memory`, `background`, `holo`, `show`) a fixed level |
| `copilot_hands` | `false` | copilot mode may click, press keys, open apps, type, music and volume (see Copilot mode) |
| `click_ring` / `esc_stop` | `true` / `true` | the ring where `pc.ps1` is about to click / Esc twice stops JARVIS and the copilot's hands |
| `agent.max_context` | `90000` | `claude-cli` only: past these tokens (and every new day) he starts a fresh conversation that knows the last of the old one; the rest stays in `data/talks` |
| `send_ok` | `[]` | sites the agent may post to when you name them in the order ("post about X on Moltbook"): `["moltbook.com"]` |
| `push_ok` | `[]` | the brake (`jarvis/guard.py`) asks your yes before shutting down, deleting, force-closing, sending, pushing, installing... (both houses: `claude-cli` and OpenClaw, through `openclaw/jarvis-guard.ts`); folders named here may be pushed without asking |
| `open_mic` | `false` | no wake word: orders only he can do ("abrí Forza") and follow-ups to what he just said; anything else is ignored, and your agent can stay silent (NO_REPLY). `jarvis/addressed.py` |
| `open_mic: "all"` | | every phrase near the mic goes to your agent, which answers or stays silent by itself: it no longer misses what's for him, and costs one short turn per phrase
| `barge_in` | `false` | with headphones: start talking over him and he goes quiet at once, and takes what you said as the next request (without headphones he'd cut himself) |
| `start_house` | — | `"light"` (needs `agent_openclaw`): JARVIS starts in the light `claude` house, no OpenClaw needed at boot, and goes to OpenClaw only when you say "switch to OpenClaw" ("mudate a OpenClaw"); "back to the light house" closes it |
| `agent_openclaw` | — | your OpenClaw agent config: then game modes move JARVIS to the light `claude` house and close OpenClaw (~1.7 GB freed), other modes bring him back, conversation included |
| `clap_mode` / `horns_mode` | `""` / `juego` | the mode two claps / the 🤘 gesture start |
| `gestures` | `false` | webcam hand gestures, trained on your own hands (see below) |
| `fast_wake` / `wake_threshold` | `true` / `0.5` | beep ~0.2 s after "Hey Jarvis" (openWakeWord) instead of after the transcription |
| `trust_wake` | `true` | when the beep already fired in a phrase but Parakeet loses "Jarvis" in the full transcription, he keeps the phrase instead of going back to sleep; `false` = the stricter old check |
| `whisper_model` | `"small"` | **On a laptop:** `"base"` (~120 MB, ~0.7 s per phrase) instead of `"small"` (~260 MB, ~1.9 s). Whisper and Parakeet run without torch (CPU or NVIDIA); `"stt": "parakeet"` is ~10x faster but takes ~850 MB |
| `onset_min_rms` | `0.012` | how loud "Jarvis" must start for the fast beep; raise it if a noisy room wakes him |
| `copilot_voice` | `"jarvis"` | `"gemini"` uses Gemini's own voice: ~2 s faster, but it's not JARVIS's |
| `copilot_model` / `copilot_gemini_voice` | `"gemini-4-live"` / `"Charon"` | the Live model and its voice |
| `copilot_idle_min` / `copilot_change` | `10` / `3.0` | minutes of a still screen before it turns off / how much the screen must change to send a frame |
| `copilot_duplex` | `false` | `true` keeps the mic open while he talks (only with headphones) |
| `christmas_hat` | `true` | the orb wears a hat in December |

### Hand gestures (webcam)

`python -m jarvis.hands` opens a test window. Hold a gesture and press its number to record it from your own
camera angle (even pointing down at the keyboard): **1** fist, **2** open palm, **4** thumbs up, **5**/**6** swipe right/left, **7** horns,
and **0** while you type normally, so typing never fires anything. Then set `"gestures": true`. Say "apagá la cámara" / "prendé la cámara" (or "camera off / on") to pause them; while off, the webcam is released.

| Gesture | What it does |
|---|---|
| ✊ fist (0.4 s) | while he talks or thinks: stops everything (voice, thinking, tools) and tells your agent what you heard; otherwise minimizes the window in front |
| ✋ open palm (1 s) | play/pause music |
| 👍 thumbs up (1 s) | "yes" to his question |
| 🤘 horns (1 s) | starts `horns_mode` |
| swipe right / left (trained with 5 / 6) | next / previous song |

Needs `pip install mediapipe opencv-python` and the MediaPipe hand model in `models/`
([hand_landmarker.task](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task)).

Everything personal (settings, modes, keys, logs) lives in `data/`, which never leaves your PC.

## Troubleshooting

- **I don't see the orb** → double-click **JARVIS** on the desktop: it restarts it.
- **"Your agent isn't answering"** → start your agent (`openclaw gateway` / `hermes gateway`). For OpenClaw,
  check `gateway.http.endpoints.chatCompletions.enabled` is `true`.
- **He hears himself** → use headphones, or set `"interruptible": false`.
- **He doesn't hear me** → `.venv\Scripts\python.exe -m jarvis --mics`.
- **Everything else** → `.venv\Scripts\python.exe -m jarvis --selftest` and `data\jarvis.log`.

## How it's built

```
jarvis/
  __main__.py   starts the orb, the ears and the panel
  brain.py      talks to your agent (OpenAI-compatible API on localhost)
  voice.py      ears (RealtimeSTT: Silero VAD + faster-whisper) and voice (Kokoro / ElevenLabs)
  stt.py        optional Parakeet TDT v3 ears: "stt": "parakeet" + pip install "onnx-asr[cpu,hub]" (~10x faster on CPU)
  widget.py     the orb (tkinter)
  copilot.py    copilot mode (Gemini Live over a websocket: screen + mic in, JARVIS's voice out)
  panel.py      the panel's server (Python's http.server) + panel.html
  gateway.py    OpenClaw gateway client (WebSocket RPC) for tokens, automations, sessions and logs
skills/         what your agent learns: PC control, modes, personalization, reminders
install.ps1     the one-step installer
requirements*.txt  what pip installs: requirements.txt, then requirements-nodeps.txt with --no-deps (keeps torch out);
                   requirements-torch.txt is optional and not needed
```

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md): free to use, change and share **for non-commercial purposes**.
Selling it, or using it to make money, needs the author's permission.

"J.A.R.V.I.S." is a nod to the films; this is an independent fan project, not affiliated with Marvel or Disney.
