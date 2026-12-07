# JARVIS widget (iPhone home screen and lock screen)

An app installed from the browser can't put widgets on the iPhone, so the widget runs in **Scriptable**, a free
App Store app that draws widgets from a script. It shows:

- 🖥️ **PC online** (with CPU and RAM, what's playing and the active mode) or ☁️ **Cloud** (when the PC was last seen)
- your next reminders (the ones still waiting for the PC are in orange)
- buttons: **🎙 Talk** (runs your "JARVIS" Siri shortcut, see [SIRI.md](SIRI.md)), **App** and **PC** (opens the app on that tab)

Sizes: small (tap it to talk to JARVIS), medium, large, and the lock screen (round, inline and rectangular).

## Set it up

1. Install **Scriptable** from the App Store.
2. In Scriptable: **+** → paste all of [`widget/JARVIS.js`](widget/JARVIS.js) → name it `JARVIS`.
   (Or open `https://<your app>.vercel.app/widget/JARVIS.js` on the iPhone, copy it all, and paste it.)
3. Run it once (▶︎): it asks your app's address and password and keeps them in the iPhone's Keychain.
   To change them later, run it from Scriptable with `?setup=1`, or delete and re-add the script.
4. Home screen: long press → **+** → Scriptable → pick a size → **Add**. Long press the widget → **Edit widget** →
   Script: `JARVIS`.
5. Lock screen: long press it → **Customize** → Lock screen → add a Scriptable widget → Script: `JARVIS`.

iOS decides when widgets refresh (usually every 5 to 15 minutes); the time in the corner says when it last did.
It makes one small request (`action: "widget"`) to your app each time.
