// JARVIS widget for the iPhone home screen (and lock screen), made with the free Scriptable app.
// Shows whether your PC is on (🖥️ PC) or JARVIS is on the cloud brain, CPU and RAM, what's playing, the next reminders,
// and buttons to talk ("Hey Siri, JARVIS" shortcut), open the app or its PC tab. Set-up: mobile/WIDGET.md
//
// The first time, run it inside Scriptable: it asks your app's address and password and keeps them in the iPhone's Keychain.

const KEY_URL = "jarvis.url", KEY_PASS = "jarvis.password";
const CYAN = new Color("#38e1ff"), BG = new Color("#02060b"), BG2 = new Color("#0b2a3d"), TEXT = new Color("#dff4ff"),
      SOFT = new Color("#7fa3bb"), DIM = new Color("#3f5a6e"), PC = new Color("#3ddc97"), CLOUD = new Color("#b48cff"), HOT = new Color("#ff8a1f");
const ES = !Device.language().startsWith("en");
const T = ES
  ? { pc: "PC en línea", cloud: "Nube", seen: "PC vista", talk: "Hablar", app: "App", panel: "PC", none: "Sin recordatorios",
      next: "Próximo", waiting: "espera a la PC", nothing: "Nada sonando", error: "Sin conexión", setup: "Tocá para configurar en Scriptable",
      askUrl: "Dirección de tu app", askPass: "Contraseña de la app", saved: "Listo. Agregá el widget a tu pantalla de inicio.",
      wrong: "Contraseña incorrecta", locked: "Demasiados intentos, esperá 15 min", today: "hoy", tomorrow: "mañana" }
  : { pc: "PC online", cloud: "Cloud", seen: "PC seen", talk: "Talk", app: "App", panel: "PC", none: "No reminders",
      next: "Next", waiting: "waits for the PC", nothing: "Nothing playing", error: "Offline", setup: "Tap to set up in Scriptable",
      askUrl: "Your app's address", askPass: "App password", saved: "Done. Add the widget to your home screen.",
      wrong: "Wrong password", locked: "Too many tries, wait 15 min", today: "today", tomorrow: "tomorrow" };

const base = () => (Keychain.contains(KEY_URL) ? Keychain.get(KEY_URL) : "").replace(/\/$/, "");
const SHORTCUT = "shortcuts://run-shortcut?name=" + encodeURIComponent("JARVIS");

async function setup() {
  const a = new Alert();
  a.title = "J.A.R.V.I.S.";
  a.addTextField("https://jarvis-cel.vercel.app", base() || "https://jarvis-cel.vercel.app");
  a.addSecureTextField(T.askPass, "");
  a.message = `${T.askUrl} · ${T.askPass}`;
  a.addAction("OK"); a.addCancelAction("Cancel");
  if ((await a.present()) === -1) return false;
  Keychain.set(KEY_URL, a.textFieldValue(0).trim().replace(/\/$/, ""));
  Keychain.set(KEY_PASS, a.textFieldValue(1));
  return true;
}

async function fetchData() {
  const r = new Request(base() + "/api/jarvis");
  r.method = "POST"; r.timeoutInterval = 15;
  r.headers = { "Content-Type": "application/json", "x-jarvis-password": Keychain.get(KEY_PASS) };
  r.body = JSON.stringify({ action: "widget", lang: ES ? "es" : "en" });
  const d = await r.loadJSON();
  if (r.response.statusCode === 401) throw new Error(T.wrong);
  if (r.response.statusCode === 429) throw new Error(T.locked);
  if (d.error) throw new Error(d.error);
  return d;
}

async function logo() {  // the app's own icon, kept on the phone so the widget draws even offline
  const fm = FileManager.local(), path = fm.joinPath(fm.cacheDirectory(), "jarvis-logo-v2.png");
  if (fm.fileExists(path)) return fm.readImage(path);
  try {
    const img = await new Request(base() + "/icons/orb-192.png?v=2").loadImage();
    fm.writeImage(path, img);
    return img;
  } catch { return null; }
}

// "2026-12-03T18:30" / "2026-12-03 18:30" -> "hoy 18:30", "mañana 09:00", "05/12 10:00"
function when(at) {
  const [d, t = ""] = String(at).replace("T", " ").split(" ");
  const day = new Date(d + "T00:00:00"), today = new Date(); today.setHours(0, 0, 0, 0);
  const diff = Math.round((day - today) / 864e5);
  const label = diff === 0 ? T.today : diff === 1 ? T.tomorrow : d.slice(8, 10) + "/" + d.slice(5, 7);
  return `${label} ${t.slice(0, 5)}`.trim();
}

const local = (iso) => { const x = new Date(iso), p = (n) => String(n).padStart(2, "0");
  return `${x.getFullYear()}-${p(x.getMonth() + 1)}-${p(x.getDate())} ${p(x.getHours())}:${p(x.getMinutes())}`; };

function text(stack, s, size, color = TEXT, weight = "medium", lines = 1) {
  const t = stack.addText(String(s));
  t.font = weight === "bold" ? Font.boldSystemFont(size) : weight === "mono" ? Font.regularMonospacedSystemFont(size) : Font.mediumSystemFont(size);
  t.textColor = color; t.lineLimit = lines; t.minimumScaleFactor = 0.7;
  return t;
}

function bar(stack, label, pct, width) {
  const row = stack.addStack(); row.centerAlignContent();
  text(row, label, 10, SOFT, "mono"); row.addSpacer(4);
  const v = pct == null ? 0 : Math.max(0, Math.min(100, pct));
  const ctx = new DrawContext(); ctx.size = new Size(width, 6); ctx.opaque = false; ctx.respectScreenScale = true;
  const track = new Path(); track.addRoundedRect(new Rect(0, 0, width, 6), 3, 3);
  ctx.addPath(track); ctx.setFillColor(new Color("#17384f")); ctx.fillPath();
  if (v > 0) {
    const fill = new Path(); fill.addRoundedRect(new Rect(0, 0, Math.max(6, width * v / 100), 6), 3, 3);
    ctx.addPath(fill); ctx.setFillColor(v > 85 ? HOT : CYAN); ctx.fillPath();
  }
  row.addImage(ctx.getImage()).imageSize = new Size(width, 6);
  row.addSpacer(4);
  text(row, pct == null ? "–" : `${Math.round(pct)}%`, 10, TEXT, "mono");
}

function chip(stack, label, url, color = CYAN) {
  const c = stack.addStack();
  c.url = url; c.setPadding(5, 9, 5, 9); c.cornerRadius = 9;
  c.backgroundColor = new Color(color.hex, 0.14); c.borderColor = new Color(color.hex, 0.55); c.borderWidth = 1;
  c.centerAlignContent();
  text(c, label, 11, color, "bold");
}

function header(w, d, img, small) {
  const h = w.addStack(); h.centerAlignContent();
  if (img) { const i = h.addImage(img); i.imageSize = new Size(small ? 26 : 30, small ? 26 : 30); i.cornerRadius = 7; h.addSpacer(7); }
  const col = h.addStack(); col.layoutVertically();
  const name = text(col, (d?.name || "JARVIS").toUpperCase().split("").join(" "), small ? 11 : 13, CYAN, "bold");
  name.shadowColor = CYAN; name.shadowRadius = 4;
  const st = col.addStack(); st.centerAlignContent();
  const online = d?.pc_online;
  const dot = st.addText("●"); dot.font = Font.systemFont(8); dot.textColor = !d ? DIM : online ? PC : CLOUD;
  st.addSpacer(3);
  text(st, !d ? T.error : online ? (small ? "PC" : T.pc + (d.host ? " · " + d.host : "")) : T.cloud, 10, SOFT);
}

function reminders(stack, d, max) {
  const list = (d.reminders || []).slice(0, max);
  if (!list.length) { text(stack, T.none, 11, DIM); return; }
  for (const r of list) {
    const row = stack.addStack(); row.centerAlignContent();
    text(row, "◷ " + when(r.at), 10, r.waiting ? new Color("#ffb347") : CYAN, "mono");
    row.addSpacer(6);
    text(row, r.text, 11, TEXT);
    stack.addSpacer(2);
  }
}

function music(stack, d) {
  const m = d.music;
  const row = stack.addStack(); row.centerAlignContent();
  text(row, m ? (m.playing ? "▶︎ " : "❚❚ ") : "♪ ", 10, m ? CYAN : DIM);
  if (m) { text(row, m.title, 11, TEXT, "bold"); if (m.artist) { row.addSpacer(4); text(row, m.artist, 10, SOFT); } }
  else text(row, T.nothing, 11, DIM);
}

function background(w) {
  const g = new LinearGradient();
  g.colors = [BG2, BG]; g.locations = [0, 1];
  g.startPoint = new Point(0.5, 0); g.endPoint = new Point(0.5, 1);
  w.backgroundGradient = g;
}

async function build(d, error) {
  const fam = config.widgetFamily || "medium", w = new ListWidget(), img = await logo();
  w.url = base() || "scriptable:///run/" + encodeURIComponent(Script.name());
  w.refreshAfterDate = new Date(Date.now() + 5 * 60e3);  // iOS decides the real moment; usually every 5-15 minutes

  if (fam.startsWith("accessory")) {  // lock screen
    if (fam === "accessoryCircular") {
      w.addAccessoryWidgetBackground = true;
      const s = w.addStack(); s.layoutVertically(); s.centerAlignContent();
      const t = s.addText(d?.pc_online ? "PC" : "☁︎"); t.font = Font.boldSystemFont(14); t.centerAlignText();
      if (d?.cpu != null && d.pc_online) { const c = s.addText(`${Math.round(d.cpu)}%`); c.font = Font.systemFont(10); c.centerAlignText(); }
    } else if (fam === "accessoryInline") {
      w.addText(`JARVIS · ${!d ? T.error : d.pc_online ? `PC ${d.cpu != null ? Math.round(d.cpu) + "%" : ""}` : T.cloud}`);
    } else {
      text(w, `JARVIS · ${!d ? T.error : d.pc_online ? "PC" : T.cloud}`, 12, Color.white(), "bold");
      const r = d?.reminders?.[0];
      text(w, r ? `${when(r.at)} ${r.text}` : T.none, 11, Color.white(), "medium", 2);
    }
    return w;
  }

  background(w);
  const small = fam === "small";
  w.setPadding(small ? 12 : 14, 14, small ? 12 : 14, 14);
  header(w, d, img, small);
  w.addSpacer(small ? 8 : 10);

  if (!d) {
    text(w, error || T.error, 11, SOFT, "medium", 3);
    w.addSpacer();
    if (!Keychain.contains(KEY_PASS)) text(w, T.setup, 10, DIM, "medium", 2);
    return w;
  }

  if (small) {
    if (d.pc_online) { bar(w, "CPU", d.cpu, 54); w.addSpacer(3); bar(w, "RAM", d.ram, 54); }
    else text(w, d.pc_seen ? `${T.seen} ${when(local(d.pc_seen))}` : T.cloud, 10, SOFT, "medium", 2);
    w.addSpacer();
    const r = d.reminders?.[0];
    if (r) { text(w, "◷ " + when(r.at), 9, CYAN, "mono"); text(w, r.text, 11, TEXT, "medium", 2); }
    else text(w, T.none, 10, DIM);
    w.url = SHORTCUT;  // a small widget is one big button: talk to JARVIS
    return w;
  }

  const body = w.addStack();
  const left = body.addStack(); left.layoutVertically();
  if (d.pc_online) {
    bar(left, "CPU", d.cpu, 70); left.addSpacer(4); bar(left, "RAM", d.ram, 70); left.addSpacer(6);
    music(left, d);
    if (d.mode) { left.addSpacer(3); text(left, "⚡ " + d.mode, 10, new Color("#ffb347")); }
  } else {
    text(left, d.pc_seen ? `${T.seen}: ${when(local(d.pc_seen))}` : T.cloud, 11, SOFT, "medium", 2);
  }
  body.addSpacer();
  if (fam === "medium") {
    const right = body.addStack(); right.layoutVertically(); right.size = new Size(140, 0);
    text(right, T.next.toUpperCase(), 9, DIM, "bold"); right.addSpacer(3);
    reminders(right, d, 2);
  }
  if (fam !== "medium") {
    w.addSpacer(12);
    text(w, T.next.toUpperCase(), 9, DIM, "bold"); w.addSpacer(4);
    reminders(w, d, 3);
  }
  w.addSpacer();
  const buttons = w.addStack(); buttons.centerAlignContent();
  chip(buttons, "🎙 " + T.talk, SHORTCUT); buttons.addSpacer(6);
  chip(buttons, T.app, base() + "/#chat", SOFT); buttons.addSpacer(6);
  chip(buttons, T.panel, base() + "/#pc", d.pc_online ? PC : DIM);
  buttons.addSpacer();
  const at = buttons.addDate(new Date()); at.applyTimeStyle(); at.font = Font.regularMonospacedSystemFont(9); at.textColor = DIM;
  return w;
}

// ---------- run ----------
if (config.runsInApp && (!Keychain.contains(KEY_PASS) || args.queryParameters.setup)) {
  if (await setup()) { const a = new Alert(); a.title = "J.A.R.V.I.S."; a.message = T.saved; a.addAction("OK"); await a.present(); }
}
let data = null, err = "";
if (Keychain.contains(KEY_PASS)) {
  try { data = await fetchData(); } catch (e) { err = e.message; }
} else err = T.setup;
const widget = await build(data, err);
if (config.runsInWidget || config.runsInAccessoryWidget) Script.setWidget(widget);
else await widget.presentMedium();
Script.complete();
