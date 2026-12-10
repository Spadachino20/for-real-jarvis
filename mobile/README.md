# JARVIS on your phone

An app for your phone (installable from the browser, no store) that talks to your JARVIS:

- **PC on:** your message goes to your real agent on the PC (OpenClaw, Hermes or Claude Code): same memory,
  same tools, it can control the PC. The answer is marked 🖥️ PC.
  In the light house (one `claude` kept open by the orb) the phone talks to that same `claude`: the brake
  (your "yes" before deleting, sending...), the daily talks and the memory work as by voice, and the orb and
  the phone take turns instead of cutting each other off.
- **PC off:** a pocket brain (Groq's free models, then Gemini when they run out) answers, with your notes as its memory. It's marked ☁️ Cloud and
  it says so: it can't touch the PC. When the PC comes back, your agent gets what was said meanwhile.
- Conversations are kept and can be resumed from either brain. "Main" is the orb's own conversation.
- Talk with the 🎙️ button (Chrome on Android) and hear the answer (or turn on "read answers aloud").
- **PC tab**: live CPU, RAM, disks and what's playing; your modes, music, volume, lock, and "see screen" (a screenshot
  on your phone). Buttons are done by the bridge itself: no agent, no tokens. They need the PC on.
- **Holo**: real 3D models from Sketchfab (search "Bugatti Chiron" and turn it with your finger) drawn as the same
  hologram as the panel's Holo view (same shaders, pedestal, X-ray), or in their real colors. No AI anywhere: 0 tokens.
  The search is public; the model download needs your Sketchfab token, which stays on the PC (the bridge hands the
  phone a download link that lasts a few minutes). Add `SKETCHFAB_TOKEN` to Vercel too if you want holograms with
  the PC off. "Show on the PC" puts that exact model in the panel's Holo view; the models already on your PC are listed too.
- **Agent** (PC tab): restart your agent, or move between the light house and OpenClaw, like the panel's Control.
- **Reminders**: set them from the phone; JARVIS says them out loud on the PC. With the PC off they wait and are set
  when it comes on.
- **Notes**: read and search your notes; a quick note goes to their inbox folder (`NOTES_INBOX`, default `buzon`), so
  the pocket brain knows it at once and the PC files it as a `.md` when it's on.
- **Study**: practice questions made from what your notes say you're studying (an exam, a subject), with a hint
  before the answer and a "ask JARVIS" button that takes it to the chat. Needs a Groq or Gemini key.

- **Siri (iPhone)**: "Hey Siri, JARVIS" talks to your JARVIS and sets alarms, calendar events, reminders and notes,
  or opens apps, on the iPhone itself, PC on or off. See [SIRI.md](SIRI.md).
- **Widget (iPhone)**: home-screen and lock-screen widget with the PC's state, what's playing, your next reminders and
  a button to talk to JARVIS. See [WIDGET.md](WIDGET.md).

```
phone app (Vercel) ──► Supabase (meeting point) ◄── jarvis/phone.py on your PC (outbound only, every 2 s)
        └──► Groq, then Gemini, when the PC is off
```

Nothing listens on your PC and no port is opened: the PC asks the meeting point for messages.

## Set it up

1. **Supabase** (free): new project → SQL editor → paste [`supabase.sql`](supabase.sql) → run.
   Make two long random secrets (one for the app's server, one for your PC) and register their SHA-256:
   ```sql
   insert into jarvis_keys values
     ('server', encode(extensions.digest('<server secret>', 'sha256'), 'hex')),
     ('pc',     encode(extensions.digest('<pc secret>', 'sha256'), 'hex'));
   ```
2. **Keys** (free, at least one): Groq https://console.groq.com/keys and Gemini https://aistudio.google.com/apikey.
   Groq goes first: each of its models has its own daily quota, so when one runs out the next one answers, and
   Gemini (which can also search Google) is the last one.
3. **Vercel**: import this repo, Root Directory `mobile`, and add these environment variables:

   | Variable | Value |
   |---|---|
   | `SUPABASE_URL` | `https://<ref>.supabase.co` |
   | `SUPABASE_KEY` | the project's publishable key |
   | `JARVIS_SERVER_SECRET` | the server secret |
   | `APP_PASSWORD` | the password you'll type on the phone: make it long (a few words, 16+ characters), since it opens your real agent |
   | `GROQ_API_KEY` | your Groq key |
   | `GEMINI_API_KEY` | your Gemini key |
   | `JARVIS_NAME` | optional, e.g. `JARVIS` |
   | `TIME_ZONE` | optional, e.g. `America/La_Paz` |
   | `SKETCHFAB_TOKEN` | optional: holograms on the phone with the PC off (sketchfab.com > Settings > Password & API) |
   | `GEMINI_MODEL` | optional, default `gemini-flash-latest` |
   | `GROQ_MODELS` | optional, the order to try them in, comma separated (see https://console.groq.com/docs/models) |

4. **Phone**: open the Vercel URL in Chrome → type the password → menu ⋮ → *Add to Home screen*.
5. **PC** (once, in the `for-real-jarvis` folder):
   ```powershell
   .venv\Scripts\python -m jarvis.phone link https://<ref>.supabase.co <publishable key> <pc secret> C:\path\to\your\notes
   ```
   The last argument is optional: a folder of `.md` notes (e.g. an Obsidian vault). They're kept up to date
   for the pocket brain every 10 minutes while the orb runs, together with who your agent is (`IDENTITY.md`, `SOUL.md`,
   `USER.md`, `MEMORY.md` and the last 5 days of `memory/` from its workspace), so the cloud JARVIS has the same
   personality and memory as the one on your PC. To keep those on the PC, set `"phone": {"persona": false}` in settings. From then on the orb links itself every time it starts.

## Good to know

- **Wrong passwords**: 10 wrong ones from one address in 15 minutes shut the app's door for that address for 15 minutes,
  and 100 from anywhere shut it for everyone (someone guessing from many addresses). It opens again by itself.
  Updating from an older version? Paste [`supabase.sql`](supabase.sql) in the SQL editor and run it again: it keeps
  your conversations and notes, and adds the count. Until then the lockout only counts per Vercel instance.

- Your notes, your agent's identity and memory files, and phone messages go to Groq or Google when the pocket brain answers. On Gemini's free tier Google may
  use them to improve its products; leave out the notes folder if that's not OK for you.
- Groq's free tier takes about 8K tokens a minute, so it gets only the notes most related to what you asked (about
  12,000 characters); Gemini gets all of them.
- If every free quota runs out, the app says so and it comes back by itself.
- A Supabase free project pauses after a week with no activity; the PC's bridge keeps it awake while it's on.
- Your agent sees phone messages tagged `[PHONE: ...]` / `[PHONE VOICE: ...]`, so it knows you're away from the PC.
