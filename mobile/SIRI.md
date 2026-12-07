# "Hey Siri, JARVIS" (iPhone)

A shortcut that talks to your JARVIS (the PC's agent if it's on, the pocket brain if not) and does things on the
iPhone itself: alarms, calendar events, reminders, notes, opening apps. No Safari or Google needed: Shortcuts comes
with the iPhone.

How it works: the shortcut sends what you said to `/api/jarvis` (`action: "siri"`). The answer always has these
fields: `say` (what Siri reads), `action` (`alarm`, `event`, `reminder`, `note`, `open` or `none`), and `time`,
`label`, `title`, `start`, `end`, `due`, `text`, `url` (times as `YYYY-MM-DD HH:MM`, your local time).

## Build it (Shortcuts app → +)

1. **Dictate Text** (language: yours; stop listening: after pause).
2. **Get Contents of URL**: `https://<your app>.vercel.app/api/jarvis`
   - Method `POST`; header `x-jarvis-password` = your app password
   - Request body `JSON`: `action` = `siri`, `text` = *Dictated Text*, `lang` = `es` or `en`
3. Five separate **If** blocks. In each, first **Get Dictionary Value** `action` from *Contents of URL*, then:
   - is `alarm` → **Create Alarm**: time = value `time`, label = value `label`
   - is `event` → **Add New Event**: title = `title`, start = `start`, end = `end`
   - is `reminder` → **Add New Reminder**: title = `title`, alert at `due`
   - is `note` → **Create Note**: body = `text`
   - is `open` → **Open URLs**: value `url`
4. **Get Dictionary Value** `say` → **Speak Text**.
5. Name it `JARVIS`. Say "Hey Siri, JARVIS", then what you want.

If a date field won't take the text, put **Get Dates from Input** in between. The first run asks for network,
calendar and reminder access: allow them.
