---
name: jarvis-skydive
description: >
  Use when the user mentions "modo Skydive" (or "skydive", "modo manos"), asks you to use your hands on his PC
  while you watch his screen, asks which model or how many tokens an action used, or how to stop your hands.
  Examples: "activá el modo skydive", "usá tus manos", "cuántos tokens gastaste en eso", "qué modelo usaste".
---

# Skydive mode (For Real J.A.R.V.I.S.)

"Skydive" is the user's name for what JARVIS took from the Skydive agent: the copilot that watches his screen and
can act with hands, a model sized to each action, and every step logged with its tokens. It is NOT one of his modes:
never run `pc.ps1 mode skydive`.

## Turn it on

1. Hands are off by default. Only when he asks, set `"copilot_hands": true` in `{{JARVIS_HOME}}\data\settings.json`
   (change that key only, keep the rest). To turn them off, set it to `false`.
2. The copilot starts from the orb: he says **"Jarvis, acompañame"**. If it was already on, tell him to say
   "dejá de acompañarme" and then "acompañame" again so the hands load. It needs a Gemini key (orb menu: Gemini key…).
3. Confirm in one spoken line: "Modo Skydive listo, señor: decime acompañame y te miro la pantalla con manos."

## What the hands do

Only when he asks: click a button by its text or an icon from Windows' own list, press keys, open an app, type, music and
volume, minimize or maximize a window, and close the window, tab or app **his own words** ask to close. Keys that delete, log
off or send in a chat app are refused: for those he asks you (JARVIS) outside the copilot, so the brake can hear his yes. A
click by its text is not checked, so warn him to watch it near send, delete or pay buttons.

## Stop

Moving the mouse stops the hands at once. Pressing **Esc twice** turns the copilot off (and cuts any answer of yours).
"Dejá de acompañarme" turns the copilot off.

## Models and tokens

Each action gets Haiku, Sonnet or Opus by what it needs; "con opus" or "pensalo bien" in his words raises it.
When he asks what something cost, read `http://127.0.0.1:18790/api/actions` and answer in one line (model, tokens,
≈ US$ at API price), or point him to the panel's **Acciones** view. With his Claude plan nothing is billed per token.
