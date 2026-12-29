<p align="center"><img src="docs/social-preview.png" width="820" alt="For Real J.A.R.V.I.S.: una voz, un orbe y un panel para tu propio agente de IA"></p>

<h1 align="center">For Real J.A.R.V.I.S.</h1>

<p align="center"><b>El JARVIS de verdad en tu escritorio de Windows: una voz, un orbe y un panel de control para <i>tu propio</i> agente de IA.</b></p>

<p align="center">
  <a href="https://github.com/Spadachino20/for-real-jarvis/stargazers"><img src="https://img.shields.io/github/stars/Spadachino20/for-real-jarvis?style=flat&color=38dcff" alt="Estrellas"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078d4?logo=windows" alt="Windows 10 | 11">
  <img src="https://img.shields.io/badge/Python-3.12-3776ab?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/cerebro-OpenClaw%20%7C%20Hermes%20%7C%20Claude%20Code-0b1622" alt="OpenClaw | Hermes | Claude Code">
  <a href="LICENSE.md"><img src="https://img.shields.io/badge/licencia-PolyForm%20Noncommercial-555" alt="Licencia"></a>
</p>

<p align="center">
  <a href="README.md">English</a> · <b>Español</b>
</p>

<p align="center"><i>¿Ya tenés un agente? Mandale un solo mensaje:</i><br>
<code>Instalame For Real J.A.R.V.I.S.: https://github.com/Spadachino20/for-real-jarvis — seguí AGENT_SETUP.md.</code></p>

<p align="center">⭐ Si querés tu propio JARVIS, una estrella ayuda a que más gente lo encuentre.</p>

---

La mayoría de los proyectos "JARVIS" son un chatbot con una piel bonita. Este es una **puerta a un agente de verdad**
que ya vive en tu PC: [OpenClaw](https://github.com/openclaw/openclaw) o [Hermes Agent](https://github.com/NousResearch/hermes-agent).
Tu agente conserva su cerebro, su memoria, sus herramientas y sus canales (WhatsApp, Telegram, Discord...). Este repo le da:

- 🟦 **Un orbe** que flota sobre tu pantalla y muestra qué está haciendo JARVIS (escuchando, pensando, hablando).
- 🎙️ **Una voz**: decí *"Hey Jarvis"* (o apretá **Ctrl+Shift+J**), hablale, y cortalo con *"pará"*.
- 👀 **"Mirá mi pantalla"**: ve lo que vos ves, solo cuando se lo pedís (el orbe destella en blanco cada vez que mira).
- 🎮 **Modo copiloto** *(nuevo)*: *"Jarvis, acompañame"* y mira tu pantalla **en vivo** mientras jugás o trabajás,
  te va guiando y te avisa sin que le preguntes. Misma voz, misma memoria: el truco que te enseñó hoy
  se lo acuerda la semana que viene. Decí *"dejá de acompañarme"* y vuelve a lo normal.
- 🎄 **Un gorrito navideño** para el orbe en diciembre (opcional, `christmas_hat`).
- 🔔 **Habla primero**: te avisa cuando la RAM, un disco o la batería están en problemas, y te da la bienvenida cuando
  volvés a sentarte (la hora, en qué estabas, tu próximo recordatorio).
- 🧭 **"¿En qué estábamos?"**: te devuelve a la ventana donde estabas y te recuerda qué le habías pedido.
- 🖥️ **Control de la PC**: abrir/cerrar apps, música, volumen, archivos, YouTube, portapapeles, dictado, salud de la PC.
- ⚡ **Modos** que armás *con* JARVIS: una frase prepara tu PC ("modo trabajo", "vamos a jugar").
- 🧠 **Personalización**: JARVIS te entrevista y recuerda lo que importa.
- 📊 **Un panel** (instalable como app): chat, modos, uso de tokens, automatizaciones, sesiones, PC y logs.

Viene como un **esqueleto**: sin modos, sin personalidad, nada de nadie. JARVIS los arma con vos.

## Qué necesitás

| | |
|---|---|
| Windows 10 u 11 | el orbe, la voz y el control de la PC son solo para Windows |
| Un cerebro | **OpenClaw** (recomendado: el panel completo funciona), **Hermes Agent** o **Claude Code** |
| Python 3.12 | el instalador ofrece instalarlo |
| Un micrófono | con auriculares anda mejor (no se escucha a sí mismo) |
| Una clave de Gemini *(opcional)* | solo para el modo copiloto; gratis en [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |

### ¿Todavía no tenés un agente?

JARVIS primero necesita un cerebro. Creá uno acá y volvé:

- **OpenClaw** → [github.com/openclaw/openclaw](https://github.com/openclaw/openclaw) (recomendado)
- **Hermes Agent** → [github.com/NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent)
- **Claude Code** → [claude.com/claude-code](https://claude.com/claude-code): el instalador le arma a JARVIS su propia carpeta (`~\jarvis-agent`) y piensa con tu plan de Claude

### ¿Ya tenés uno? Tu agente lo puede instalar por vos

Mandale a tu agente este mensaje:

> Instalame For Real J.A.R.V.I.S.: https://github.com/Spadachino20/for-real-jarvis — seguí AGENT_SETUP.md.

Clona el repo, corre el instalador y se conecta solo. **Tu agente conserva su personalidad, su nombre, su
memoria y sus notas.** JARVIS solo le cambia la personalidad si *vos* se lo pedís (mirá [Personalizar](#personalizar-a-jarvis)).

### ¿Quién vive en el orbe?

El instalador pregunta una sola cosa. JARVIS es un cuerpo (orbe, oídos, voz, panel, manos sobre la PC); el cerebro es uno de estos:

| | Tu agente toma el orbe (recomendado) | Un JARVIS aparte |
|---|---|---|
| Ejemplo | Pablo, tu agente de OpenClaw: el orbe muestra una **P** y responde a "Hey Pablo" | Pablo se queda en tu WhatsApp; el orbe es JARVIS |
| Modelo | el que Pablo ya usa, nada que configurar | un segundo agente de OpenClaw (mismo modelo y claves), o Claude Code |
| Memoria | la de Pablo | la propia de JARVIS, desde cero |

Qué funciona con cada cerebro:

| | OpenClaw | Hermes | Claude Code | Cualquier API compatible con OpenAI (Ollama...) |
|---|---|---|---|---|
| Orbe, voz, modos, abrir apps, alertas de la PC, recordatorios en voz alta | sí | sí | sí | sí (no puede poner recordatorios solo) |
| Actúa sobre la PC (archivos, apps, web) | sí | sí | sí | no: solo habla |
| Panel: tokens, automatizaciones, sesiones, logs | sí | no | en parte | no |
| **El freno** (pide tu sí antes de borrar, enviar...) | no: las reglas de tu agente | no: las reglas de tu agente | sí | - |
| Memoria diaria y conversaciones cortas | las de tu agente | las de tu agente | sí | no |
| Un modelo más grande solo para preguntas difíciles | no | no | sí | no |

Para la última columna, después de instalar, poné a mano en `data/settings.json`:
`"agent": {"kind": "openai", "url": "http://127.0.0.1:11434", "model": "<modelo>"}`.

## Instalarlo vos mismo

```powershell
git clone https://github.com/Spadachino20/for-real-jarvis.git
cd for-real-jarvis
powershell -ExecutionPolicy Bypass -File install.ps1
```

El instalador encuentra tu agente, prepara Python y la voz, copia 6 skills a tu agente
(`jarvis-pc`, `jarvis-modes`, `jarvis-personalize`, `jarvis-reminders`, `jarvis-holo`, `jarvis-skydive`) y pone un acceso directo **JARVIS** con el
orbe en tu escritorio. Pregunta antes de cambiar algo en la configuración de tu agente, y lo podés volver a correr cuando quieras.
Sin torch: las librerías pesan ~160 MB, más la voz (~120 MB) y Whisper la primera vez que escucha.

## Primeros pasos

1. Doble clic en **JARVIS** en tu escritorio. El orbe aparece arriba a la derecha (la primera vez tarda ~20 s).
2. Decí **"Hey Jarvis, ¿qué hora es?"**, o solo "Jarvis", esperá el pitido y preguntá.
3. Clic derecho en el orbe → **Abrir panel** → **Personalizar JARVIS**. Te va a hacer unas preguntas.
4. En el panel → **Crear un modo**. Va a armar tu primer modo con vos.

Truco: en Chrome o Edge, abrí el panel y elegí **Instalar app**: tiene su propia ventana y el ícono del orbe,
y lo podés anclar a la barra de tareas.

## Personalizar a JARVIS

Apretá **Personalizar JARVIS** en el panel (o decí *"personalizá a JARVIS"*). Tu agente va a:

1. Preguntarte si **mantiene su personalidad actual** (lo predeterminado) o toma la de JARVIS (el mayordomo
   tranquilo y de humor seco de las películas).
2. Entrevistarte, una pregunta a la vez: tu nombre, idioma, a qué te dedicás, tus apps, cómo te gustan las respuestas...
3. Mostrarte lo que aprendió y **guardarlo solo si decís que sí**. *Suma* a lo que ya sabe de vos;
   nunca borra tus notas.

Correlo de nuevo cuando quieras.

### El nombre y el color de tu agente en el orbe

¿Tu agente se llama F.R.I.D.A.Y., EDITH o ULTRON? **La primera vez que arranca, JARVIS le pregunta su nombre a tu agente**
(OpenClaw, Hermes o cualquier otro) y el orbe y el panel lo adoptan: su nombre, su letra, su color si su persona
tiene uno, y además se despierta con "Hey Friday". La entrevista lo puede cambiar después. Es un archivito:

```json
// data/identity.json
{ "name": "F.R.I.D.A.Y.", "letter": "F", "color": "#ff8a3d" }
```

Cambialo cuando quieras (o pedíselo a tu agente). Escribí `{}` para volver a J.A.R.V.I.S.; borralo y JARVIS le
pregunta de nuevo a tu agente en el próximo arranque.

## Modos

Un modo es una frase que prepara tu PC: abre apps, cierra las que estorban, pone una playlist de Spotify
y hasta puede cambiar cómo trabaja JARVIS (por ejemplo, "respuestas cortas y técnicas" en un modo de código).
Los modos que cierran apps preguntan primero ("…¿Sigo?"), también por voz: decí "sí" para seguir.

El repo no trae **ninguno**. Apretá **Crear un modo** en el panel (o decí *"creá un modo trabajo"*) y JARVIS te pregunta:
para qué es, qué abrir, qué cerrar, qué playlist, y si tiene que comportarse distinto. Lo guarda en
`data/modes.json` y aparece como botón en el panel. Después decí *"modo trabajo"* o hacé clic.

<details>
<summary>El formato, si lo querés editar a mano</summary>

```json
{
  "modes": [
    {
      "id": "work",
      "title": "Trabajo",
      "description": "Playlist para concentrarse, editor abierto, sin distracciones",
      "icon": "briefcase",
      "open": ["Code", "https://calendar.google.com"],
      "close": ["Discord", "steam"],
      "playlist": "spotify:playlist:XXXXXXXXXXXXXXXXXXXXXX",
      "playlist_name": "Focus",
      "tell_agent": "Modo trabajo: respuestas cortas y técnicas.",
      "exit_message": "Salimos del modo trabajo: todo normal.",
      "confirm": "Esto cierra Discord y Steam. ¿Sigo?"
    }
  ]
}
```

- `open`: nombres de apps del menú Inicio, rutas `.lnk` / `.exe`, carpetas o URLs. `close`: nombres de proceso sin `.exe`.
- `game`: `true` para modos de juego: durante 4 horas JARVIS avisa de la RAM antes (85 %), antes de que un crash arruine la partida.
- `tell_agent` / `exit_message`: qué tiene que hacer tu agente mientras el modo está activo, y cuando salís.
- `icon`: `briefcase`, `code`, `gamepad`, `car`, `shield`, `book`, `moon`, `music` o `bolt`.
</details>

## Una voz mejor (clave gratis de ElevenLabs)

JARVIS habla con una voz local (Kokoro) de entrada. Para una mucho más natural, usá ElevenLabs:
su plan gratis incluye acceso a la API con una cuota mensual de caracteres.

1. Creá una cuenta gratis en [elevenlabs.io](https://elevenlabs.io).
2. Andá a **Developers → API Keys → Create API Key**. Dale acceso a **Text to Speech** y **Voices (read)**,
   y copiá la clave.
3. Clic derecho en el orbe → **Voz de ElevenLabs…** → pegá la clave → OK.

JARVIS revisa la clave, la guarda solo en tu PC (`data/elevenlabs.key`), cambia a la voz "Daniel" y te
saluda. Elegí otra en clic derecho → **Voz**. Si la clave se agota o no hay internet, vuelve solo a la voz
local. Para dejar de usarla, elegí una voz que no sea de ElevenLabs (o borrá el archivo).

## Modo copiloto

JARVIS mira tu pantalla **en vivo** (más o menos un cuadro por segundo) y te habla mientras jugás o trabajás:
te explica qué pasa, contesta *"¿qué hago acá?"* y habla solo cuando algo importa.
Por dentro usa Gemini Live de Google, pero sigue siendo **JARVIS**: su voz, cómo te llama, y todo lo que
hablan queda en su memoria, así que el truco que te mostró hoy lo sigue sabiendo la semana que viene.

1. Sacá una clave gratis en [aistudio.google.com/apikey](https://aistudio.google.com/apikey).
2. Clic derecho en el orbe → **Clave de Gemini (copiloto)…** y pegala (queda en `data/`, nunca se sube).
3. Decí *"Jarvis, acompañame"* (o *"modo copiloto"*).

Apagalo con *"dejá de acompañarme"*, *"ya no es necesario que me acompañes"* o *"desactivá el modo copiloto"*;
también se apaga solo tras 10 minutos de pantalla quieta. El plan gratis alcanza para sesiones normales;
Gemini gratis puede usar lo que ve para mejorar sus modelos, así que no lo dejes prendido sobre cosas privadas.

**Manos (opcional, apagado de fábrica).** Con `"copilot_hands": true` también lo hace por vos, rápido y sin narrar:

- **Varios pasos de una**: aprieta botones por su texto, lee lo que dice la página después y sigue hasta terminar.
- **Íconos sin texto**: los elige de la lista numerada de controles que le da Windows, y apunta a ojo solo si no hay lista.
- **Ventanas y pestañas**: *"minimizá esto"*, *"cerrá esta pestaña"*, *"cerrá la pestaña del correo"*, *"cerrá todas las pestañas"*,
  *"cerrá Chrome"*, *"andá a la pestaña de notas"*. Solo cierra algo si lo piden tus palabras, nunca porque lo diga la pantalla.
- **Apps, escribir, música y volumen**, como antes.

Mientras haya abierta una ventana cuyo título parezca una clave (`.key`, `.env`, "API keys"...), no manda imágenes. Se guía solo
por el título: una clave dentro de un archivo común no la detecta.

Puede equivocarse: **el clic por texto no revisa si el botón es enviar, borrar o pagar**, así que miralo cerca de esos.
Si movés el mouse, las manos paran 20 segundos; **Esc dos veces** apaga el copiloto y corta cualquier respuesta de JARVIS.

## Qué le podés decir

| | |
|---|---|
| "Abrí Spotify" / "Cerrá Discord" | apps, incluidas las de la Store |
| "Pausá", "siguiente canción", "¿qué está sonando?", "subile" | música y volumen |
| "Buscá mi CV y abrilo" | búsqueda de Windows |
| "Poné lofi en YouTube" | el primer video, reproduciéndose |
| "Mirá mi pantalla: ¿dónde está el botón de guardar?" | captura + los ojos de tu agente |
| "¿Cómo está mi PC?" | CPU, GPU, RAM, discos y pantallazos azules |
| "Traducí lo que copié y dejalo copiado" | portapapeles |
| "Escribí: nos vemos a las cinco" | escribe donde está tu cursor |
| "Recordame en 10 minutos tomar agua" | llega por tu canal de chat |
| "Modo trabajo", "juguemos F1" | tus modos |
| "¿En qué estábamos?" | vuelve a tu última ventana y pedido |
| "Mostrame los juegos más jugados en Steam" | una tabla en la sección Mostrar del panel; él solo dice una línea |
| "Haceme un holograma de un Toyota Corolla", "un gráfico 3D de mis gastos" | un holograma 3D en la pestaña Holo del panel que girás con el mouse (modelos reales de Sketchfab con un `sketchfab_token` gratis, o uno que arma él) |
| "Mandame mis recordatorios por WhatsApp" | a tu propio chat, completos, sin confirmar (`whatsapp_me`, con OpenClaw) |
| "Poné una playlist navideña en YouTube Music" | busca una y la pone en tu app de YouTube Music |
| "Dale play", "abrí mi X" cuando el primer intento falla | busca la app o el acceso directo (`apps`), aprieta botones por su texto (`click`) y teclas (`keys`) |
| "Decile a Ana que llego tarde" | WhatsApp a un contacto de `whatsapp_contacts`, después de que digas que sí |
| "Investigá X en segundo plano" / "…y avisame cuando termines" | trabaja en otra sesión y te avisa cuando está listo |
| "Pará" / "Jarvis, …" mientras habla | lo corta |
| "Acompañame" / "Modo copiloto" | modo copiloto: mira en vivo y te va guiando |
| "Cerrá esta pestaña" / "Cerrá la pestaña del correo" / "Cerrá Chrome" | en modo copiloto, con `copilot_hands` prendido |
| "Dejá de acompañarme" / "Desactivá el modo copiloto" | vuelve a lo normal |

## El panel

`http://127.0.0.1:18790` (clic derecho en el orbe → Abrir panel). Secciones: **Inicio** (orbe, resumen, modos), **Control** (cambiar de modelo, música, acciones rápidas, interruptores),
**Chat** (la misma conversación que el orbe), **Modos**, **Tokens** (30 días, por día, sesión y modelo),
**Acciones** (cada paso de JARVIS agrupado por tarea, con el modelo que usó, sus tokens y ≈ US$ a precio de API),
**Automatizaciones** (correr / pausar), **Sesiones**, **PC**, **Holo** (hologramas que girás con el mouse), **Hardware** y **Logs**.

**Hardware** muestra las temperaturas, te deja elegir la velocidad de cada ventilador y cambia tu RGB, con dos programas gratis:
[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (abrilo como administrador y activá
*Options → Remote Web Server → Run*) y [OpenRGB](https://openrgb.org) (*SDK Server → Start Server*). Sin ellos la sección
te explica cómo. JARVIS nunca pone un ventilador por debajo de `hardware.fan_min` (30 %), y si la CPU llega a
`hardware.fan_guard_c` (85 °C) o los sensores dejan de responder 30 s, todos los ventiladores vuelven a automático. La app de
tu marca (Armoury Crate / Aura, Fan Xpert, iCUE…) maneja los mismos chips y pisa estos cambios: cerrala si querés que mande
JARVIS. Por voz: *"qué temperatura tiene la CPU"*, *"poné el RGB en rojo"*, *"ventiladores al 50 por ciento"*, *"ventiladores en automático"*.
Cerrar JARVIS (o que se caiga) devuelve todos los ventiladores a automático. Seguridad al instalarlos: usá versiones nuevas
(traen el driver PawnIO; las viejas usan WinRing0, que Windows Defender marca), activá la autenticación del servidor web de
LHM (usuario en `hardware.lhm_user`; LHM 0.9.x cambia su contraseña en cada reinicio, así que poné en `hardware.lhm_config`
la ruta de su `LibreHardwareMonitor.config` y JARVIS la lee de ahí) y bloqueá los puertos 8085 y 6742 en el firewall,
porque LHM escucha en toda tu red aunque le pidas 127.0.0.1, y dejá la RAM fuera de OpenRGB salvo que esté en su lista de compatibles.

Tokens, Automatizaciones, Sesiones y Logs vienen del gateway de OpenClaw; con Hermes esas secciones lo avisan.
El panel solo responde en esta PC, y sus botones necesitan una clave que cambia en cada arranque, así que ninguna
página web que visités puede apretarlos.

## Configuración

`data/settings.json` (lo crea el instalador; todas las claves son opcionales). La tabla completa de claves está en
el [README en inglés](README.md#settings); las más usadas:

| Clave | Predeterminado | |
|---|---|---|
| `agent.kind` | `openclaw` | `openclaw`, `hermes`, `claude-cli` u `openai` (cualquier agente compatible con OpenAI) |
| `language` | `en` | `en` o `es`: lo que hablás vos, y el idioma del panel |
| `speak_english` | `true` | respuestas habladas en inglés aunque vos hables en español |
| `voice` | `bm_lewis` | cualquier voz de Kokoro, o `elevenlabs:<voz>` con tu clave en `data/elevenlabs.key` |
| `microphone` / `output` | el de Windows | parte del nombre del dispositivo (`python -m jarvis --mics` elige el mejor micrófono) |
| `hotkey` | `ctrl+shift+j` | p. ej. `ctrl+shift+f9`, `pause` |
| `interruptible` | `true` | ponelo en `false` si usás parlantes en vez de auriculares |
| `understand_unsure` | `true` | una frase corta que suena a un atajo de la PC (un modo, una app, ventiladores, luces, temperaturas) pero no coincide con ninguna regla recibe UNA pregunta chica que la reformula ("poneme lo de trabajar" → "modo trabajo"); nunca agrega un número o un nombre que no dijiste. Solo en la casa liviana (`claude-cli`), donde esa pregunta es barata, y nunca para preguntas, archivos, varios pasos o las luces del cuarto. `false` = directo a tu agente, `"always"` = con cualquier agente |
| `agent.auto_models` | `true` | solo `claude-cli`: cada acción usa el modelo que necesita (`jarvis/actions.py`): Haiku para la charla de todos los días, preguntas rápidas, memoria y el freno; Sonnet cuando decís "analizá / compará / planificá"; Opus con "a fondo / pensalo bien" o "con opus". Nunca por debajo del modelo que elegiste en el panel. `false` = siempre tu modelo |
| `agent.models` / `agent.route` | — | solo `claude-cli`: `{"fast": …, "mid": …, "hard": …}` cambia los tres modelos; `{"holo": "mid"}` le fija un nivel a un tipo de acción (`chat`, `quick`, `brake`, `memory`, `background`, `holo`, `show`) |
| `copilot_hands` | `false` | el modo copiloto puede hacer clic, apretar teclas, abrir apps, escribir, música y volumen (ver Modo copiloto) |
| `click_ring` / `esc_stop` | `true` / `true` | el anillo donde `pc.ps1` va a hacer clic / Esc dos veces frena a JARVIS y a las manos del copiloto |
| `alerts` / `welcome_back` | `true` | alertas de la PC en voz alta / "bienvenido de vuelta" tras 10 min fuera |
| `open_mic` | `false` | sin palabra de activación: solo órdenes que él puede hacer ("abrí Forza") y seguimientos de lo que acaba de decir |
| `whisper_model` | `"small"` | **En una laptop:** `"base"` (~120 MB, ~0,7 s por frase) en vez de `"small"` (~260 MB, ~1,9 s). Whisper y Parakeet andan sin torch (CPU o NVIDIA) |
| `onset_min_rms` | `0.012` | qué tan fuerte tiene que empezar "Jarvis" para el bip rápido; subilo si el ruido lo despierta |
| `copilot_voice` | `"jarvis"` | `"gemini"` usa la voz propia de Gemini: ~2 s más rápido, pero no es la de JARVIS |
| `copilot_model` / `copilot_gemini_voice` | `"gemini-4-live"` / `"Charon"` | el modelo Live y su voz |
| `copilot_idle_min` / `copilot_change` | `10` / `3.0` | minutos de pantalla quieta antes de apagarse / cuánto tiene que cambiar la pantalla para mandar un cuadro |
| `copilot_duplex` | `false` | `true` deja el micrófono abierto mientras habla (solo con auriculares) |
| `christmas_hat` | `true` | el orbe usa gorrito en diciembre |

### Gestos con la mano (webcam)

`python -m jarvis.hands` abre una ventana de prueba. Mantené un gesto y apretá su número para grabarlo desde el ángulo
de tu propia cámara (aunque apunte al teclado): **1** puño, **2** palma abierta, **4** pulgar arriba, **5**/**6** deslizar a la derecha/izquierda, **7** cuernos,
y **0** mientras escribís normal, así escribir nunca dispara nada. Después poné `"gestures": true`. Decí "apagá la cámara" / "prendé la cámara" para pausarlos; mientras está apagada, la webcam queda libre.

| Gesto | Qué hace |
|---|---|
| ✊ puño (0,4 s) | mientras habla o piensa: frena todo (voz, pensamiento, herramientas) y le dice a tu agente lo que escuchó; si no, minimiza la ventana de adelante |
| ✋ palma abierta (1 s) | play/pausa de la música |
| 👍 pulgar arriba (1 s) | "sí" a su pregunta |
| 🤘 cuernos (1 s) | arranca `horns_mode` |
| deslizar a la derecha / izquierda (entrenado con 5 / 6) | canción siguiente / anterior |

Necesita `pip install mediapipe opencv-python` y el modelo de manos de MediaPipe en `models/`
([hand_landmarker.task](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task)).

Todo lo personal (configuración, modos, claves, logs) vive en `data/`, que nunca sale de tu PC.

## Si algo falla

- **No veo el orbe** → doble clic en **JARVIS** en el escritorio: lo reinicia.
- **"Tu agente no responde"** → arrancá tu agente (`openclaw gateway` / `hermes gateway`). Con OpenClaw,
  revisá que `gateway.http.endpoints.chatCompletions.enabled` esté en `true`.
- **Se escucha a sí mismo** → usá auriculares, o poné `"interruptible": false`.
- **No me escucha** → `.venv\Scripts\python.exe -m jarvis --mics`.
- **Cualquier otra cosa** → `.venv\Scripts\python.exe -m jarvis --selftest` y `data\jarvis.log`.

## Cómo está hecho

```
jarvis/
  __main__.py   arranca el orbe, los oídos y el panel
  brain.py      habla con tu agente (API compatible con OpenAI en localhost)
  voice.py      oídos (RealtimeSTT: Silero VAD + faster-whisper) y voz (Kokoro / ElevenLabs)
  stt.py        oídos Parakeet TDT v3 opcionales: "stt": "parakeet" + pip install "onnx-asr[cpu,hub]" (~10x más rápido en CPU)
  widget.py     el orbe (tkinter)
  panel.py      el servidor del panel (http.server de Python) + panel.html
  gateway.py    cliente del gateway de OpenClaw (RPC por WebSocket) para tokens, automatizaciones, sesiones y logs
  copilot.py    modo copiloto (Gemini Live por websocket: pantalla + micrófono entran, sale la voz de JARVIS)
skills/         lo que aprende tu agente: control de la PC, modos, personalización, recordatorios
install.ps1     el instalador de un solo paso
requirements*.txt  lo que instala pip: requirements.txt, después requirements-nodeps.txt con --no-deps (deja torch afuera);
                   requirements-torch.txt es opcional y no hace falta
```

## Licencia

[PolyForm Noncommercial 1.0.0](LICENSE.md): libre para usar, cambiar y compartir **sin fines comerciales**.
Venderlo, o usarlo para ganar plata, necesita el permiso del autor.

"J.A.R.V.I.S." es un guiño a las películas; este es un proyecto independiente de fans, sin relación con Marvel ni Disney.
