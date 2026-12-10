// JARVIS on your phone. One page: password, chat, voice, conversations.
"use strict";

const LANG = (navigator.language || "es").toLowerCase().startsWith("en") ? "en" : "es";
const T = {
  es: {
    password: "Contraseña", enter: "Entrar", wrong: "Contraseña incorrecta.", locked: "Demasiados intentos. Probá de nuevo en 15 minutos.", offline: "Sin conexión.",
    conversations: "Conversaciones", new: "Nueva conversación", speak: "Leer respuestas en voz alta", logout: "Salir",
    write: "Escribile a JARVIS…", mic: "Hablar", photo: "Foto (galería o cámara)", badPhoto: "No pude abrir esa foto. Probá con otra.", send: "Enviar", brain: "Cambiar cerebro",
    pc: "PC conectada", cloudOff: "Nube · PC apagada", cloudForced: "Solo nube (tocá para usar la PC)",
    main: "Principal (la del orbe)", untitled: "Conversación", thinking: "Pensando…", pcWorking: "Tu PC está en eso…",
    pcWaiting: "Pasándoselo a tu PC…", tagPc: "PC", tagCloud: "Nube", empty: "Decime, señor.",
    delete: "¿Borrar esta conversación?", error: "No pude conectar. Revisá tu internet e intentá de nuevo.",
    noMic: "Este navegador no permite dictar. Probá con Chrome.", rename: "Nombre de la conversación:",
    bootCore: "Iniciando núcleo", bootLink: "Enlace con la PC", bootOk: "en línea", bootCloud: "apagada · uso la nube",
    bootMemory: "Cargando memoria", bootOnline: "Todos los sistemas en línea",
  },
  en: {
    password: "Password", enter: "Enter", wrong: "Wrong password.", locked: "Too many tries. Try again in 15 minutes.", offline: "No connection.",
    conversations: "Conversations", new: "New conversation", speak: "Read answers aloud", logout: "Log out",
    write: "Message JARVIS…", mic: "Talk", photo: "Photo (gallery or camera)", badPhoto: "Couldn't open that photo. Try another one.", send: "Send", brain: "Switch brain",
    pc: "PC connected", cloudOff: "Cloud · PC off", cloudForced: "Cloud only (tap to use the PC)",
    main: "Main (the orb's)", untitled: "Conversation", thinking: "Thinking…", pcWorking: "Your PC is on it…",
    pcWaiting: "Handing it to your PC…", tagPc: "PC", tagCloud: "Cloud", empty: "At your service, sir.",
    delete: "Delete this conversation?", error: "Couldn't connect. Check your internet and try again.",
    noMic: "This browser can't take dictation. Try Chrome.", rename: "Conversation name:",
    bootCore: "Starting core", bootLink: "Link to the PC", bootOk: "online", bootCloud: "off · using the cloud",
    bootMemory: "Loading memory", bootOnline: "All systems online",
  },
}[LANG];

const $ = (id) => document.getElementById(id);
const store = {
  get: (k, d = null) => { try { return JSON.parse(localStorage.getItem("jarvis." + k)) ?? d; } catch { return d; } },
  set: (k, v) => localStorage.setItem("jarvis." + k, JSON.stringify(v)),
};
const state = { conv: store.get("conv"), convs: [], pcOnline: false, busy: false, forceCloud: store.get("forceCloud", false) };

// texts (views.js adds its own to T and runs this again)
function translate() {
  document.querySelectorAll("[data-t]").forEach((e) => { if (T[e.dataset.t]) e.textContent = T[e.dataset.t]; });
  document.querySelectorAll("[data-ph]").forEach((e) => { if (T[e.dataset.ph]) e.placeholder = T[e.dataset.ph]; });
  document.querySelectorAll("[data-aria]").forEach((e) => { if (T[e.dataset.aria]) e.setAttribute("aria-label", T[e.dataset.aria]); });
  document.documentElement.lang = LANG;
}
translate();

async function api(action, body = {}) {
  const r = await fetch("/api/jarvis", {
    method: "POST",
    headers: { "Content-Type": "application/json", "x-jarvis-password": store.get("password", "") },
    body: JSON.stringify({ action, lang: LANG, ...body }),
  });
  if (r.status === 401) { showLogin(T.wrong); throw new Error("401"); }
  if (r.status === 429) { showLogin(T.locked); throw new Error("401"); }  // the door is shut for a while (same path as a wrong password)
  if (!r.ok) throw new Error(String(r.status));
  return r.json();
}

// ---------- login ----------
function showLogin(error = "") {
  $("app").hidden = true; $("drawer").hidden = true; $("login").hidden = false;
  $("login-error").hidden = !error; $("login-error").textContent = error;
}
$("login-form").onsubmit = async (e) => {
  e.preventDefault();
  store.set("password", $("password").value);
  try { await start(); } catch (err) { if (err.message !== "401") showLogin(T.offline); }
};
$("logout").onclick = () => { localStorage.removeItem("jarvis.password"); showLogin(); };

async function start() {
  const r = await api("login");
  $("name").textContent = r.name || "JARVIS";
  document.title = r.name || "J.A.R.V.I.S.";
  $("login").hidden = true; $("app").hidden = false;
  boot(r.status);
  setStatus(r.status);
  await loadConversations();
  await openConversation(state.conv && state.convs.some((c) => c.id === state.conv) ? state.conv : state.convs[0]?.id);
}

// ---------- boot: the HUD powering up, every time you come in ----------
function boot(status) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const b = $("boot");
  $("boot-name").textContent = $("name").textContent;
  $("boot-log").innerHTML = [T.bootCore, `${T.bootLink} · ${status?.pc_online ? T.bootOk : T.bootCloud}`, T.bootMemory, T.bootOnline]
    .map((l, i) => `<li style="--d:${0.5 + i * 0.3}s">${l}</li>`).join("");  // only our own texts
  b.hidden = false; b.classList.remove("out"); orb("thinking");  // the hologram powers up, then settles
  const done = () => {
    clearTimeout(timer);
    b.classList.add("out"); $("app").classList.add("boot"); orb("");
    setTimeout(() => { b.hidden = true; }, 450);
    setTimeout(() => $("app").classList.remove("boot"), 1500);
  };
  const timer = setTimeout(done, 2400);
  b.onclick = done;  // a tap skips it
}

// ---------- status: which brain answers ----------
function setStatus(s) {
  state.pcOnline = !!(s && s.pc_online);
  const el = $("status");
  const pc = state.pcOnline && !state.forceCloud;
  el.className = "status " + (pc ? "pc" : "cloud");
  el.textContent = pc ? T.pc : state.forceCloud ? T.cloudForced : T.cloudOff;
  if (s && "pc_seen" in s) window.onStatus?.(s);  // the PC tab (views.js)
}
$("status").onclick = () => { state.forceCloud = !state.forceCloud; store.set("forceCloud", state.forceCloud); setStatus({ pc_online: state.pcOnline }); };
async function refreshStatus() {
  if (document.hidden || $("app").hidden) return;
  try { setStatus(await api("status")); } catch {}
}
setInterval(refreshStatus, 15000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) { refreshStatus(); if (state.conv && !state.busy) openConversation(state.conv); } });

// ---------- conversations ----------
const titleOf = (c) => (c.main ? T.main : c.title || T.untitled);
async function loadConversations() {
  state.convs = await api("conversations");
  const ul = $("conversations");
  ul.innerHTML = "";
  for (const c of state.convs) {
    const li = document.createElement("li");
    li.className = c.id === state.conv ? "active" : "";
    li.innerHTML = `<div class="t"><b></b><small></small></div>${c.main ? "" : '<button class="del" aria-label="x">✕</button>'}`;
    li.querySelector("b").textContent = titleOf(c);
    li.querySelector("small").textContent = c.last || "";
    li.querySelector(".t").onclick = () => { openConversation(c.id); $("drawer").hidden = true; };
    li.querySelector(".t").oncontextmenu = async (e) => {  // long press: rename
      e.preventDefault();
      if (c.main) return;
      const title = prompt(T.rename, c.title || "");
      if (title) { await api("rename", { conversation: c.id, title }); loadConversations(); }
    };
    const del = li.querySelector(".del");
    if (del) del.onclick = async () => {
      if (!confirm(T.delete)) return;
      await api("delete", { conversation: c.id });
      if (c.id === state.conv) state.conv = null;
      await loadConversations();
      if (!state.conv) openConversation(state.convs[0]?.id);
    };
    ul.appendChild(li);
  }
}
async function newConversation() {
  const r = await api("new_conversation");
  await loadConversations();
  await openConversation(r.id);
  $("drawer").hidden = true;
  $("text").focus();
}
$("new").onclick = newConversation;
$("new2").onclick = newConversation;
$("menu").onclick = () => { loadConversations(); $("drawer").hidden = false; };
$("close-drawer").onclick = () => ($("drawer").hidden = true);

async function openConversation(id) {
  if (!id) return;
  state.conv = id; store.set("conv", id);
  const msgs = await api("messages", { conversation: id });
  const chat = $("chat");
  chat.innerHTML = "";
  $("view-chat").classList.toggle("talking", msgs.length > 0);  // the hologram: big in the middle, small on top once you talk
  msgs.forEach((m) => addMessage(m.role, m.content, m.brain));
  chat.scrollTop = chat.scrollHeight;
  document.querySelectorAll("#conversations li").forEach((li, i) => li.classList.toggle("active", state.convs[i]?.id === id));
}

// ---------- messages ----------
function render(text) {  // tiny, safe markdown: **bold**, `code`, links
  const esc = text.replace(/<<PHONE[\s\S]*?>>/g, "").trim().replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  return esc.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/(https?:\/\/[^\s<]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
}
function addMessage(role, text, brain = "", cls = "") {
  $("view-chat").classList.add("talking");
  const div = document.createElement("div");
  div.className = `msg ${role} ${cls}`;
  div.innerHTML = render(text);
  if (role === "assistant" && brain) {
    const tag = document.createElement("span");
    tag.className = "tag " + brain;
    tag.textContent = "● " + (brain === "pc" ? T.tagPc : T.tagCloud);
    div.appendChild(tag);
  }
  $("chat").appendChild(div);
  $("chat").scrollTop = $("chat").scrollHeight;
  return div;
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function send(text, voice = false) {
  text = text.trim();
  const image = state.photo;
  if ((!text && !image) || state.busy || !state.conv) return;
  state.busy = true;
  setPhoto(null);
  const mine = addMessage("user", text);
  if (image) { const img = new Image(); img.className = "photo"; img.src = image; mine.prepend(img); }
  const wait = addMessage("assistant", T.thinking, "", "waiting");
  orb("thinking");
  try {
    let r = await api("send", { conversation: state.conv, text, voice, brain: state.forceCloud ? "cloud" : "auto", ...(image ? { image } : {}) });
    if (!r.done) {
      wait.textContent = T.pcWaiting;
      const until = Date.now() + 11 * 60e3;
      while (!r.done && Date.now() < until) {
        try { r = { ...(await api("wait", { job: r.job, conversation: state.conv, voice, working: !!r.working })), job: r.job }; }
        catch (e) { if (e.message === "401") throw e; await sleep(1500); }  // the server waits for the PC; only a failed ask waits here
        if (r.working) wait.textContent = T.pcWorking;
      }
    }
    wait.remove();
    if (r.note) addMessage("assistant", r.note, "", "note");
    addMessage("assistant", r.reply || "…", r.brain);
    if (r.brain === "pc") setStatus({ pc_online: true });
    if (voice || $("speak").checked) speak(r.reply || ""); else orb("");
  } catch (e) {
    wait.remove();
    if (e.message !== "401") addMessage("assistant", T.error, "", "note");
    orb("");
  } finally {
    state.busy = false;
  }
}
$("composer").onsubmit = (e) => { e.preventDefault(); const t = $("text").value; $("text").value = ""; grow(); send(t); };
$("text").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && matchMedia("(pointer: fine)").matches) { e.preventDefault(); $("composer").requestSubmit(); } });
const grow = () => { const t = $("text"); t.style.height = "auto"; t.style.height = Math.min(t.scrollHeight, 140) + "px"; };
$("text").addEventListener("input", grow);

// ---------- photos: from the gallery or the camera (the iPhone asks which), shrunk to a light JPEG before it goes ----------
function shrink(file, side = 1600, quality = 0.82) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file), img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      const k = Math.min(1, side / Math.max(img.naturalWidth, img.naturalHeight));
      const c = document.createElement("canvas");
      c.width = Math.round(img.naturalWidth * k); c.height = Math.round(img.naturalHeight * k);
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);  // browsers turn it upright (EXIF) by themselves
      const out = c.toDataURL("image/jpeg", quality);
      resolve(out.length > 2_000_000 && side > 900 ? shrink(file, side * 0.7, 0.7) : out);
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("photo")); };
    img.src = url;
  });
}
function setPhoto(dataUrl) {
  state.photo = dataUrl;
  $("photo-preview").hidden = !dataUrl;
  $("photo-preview").querySelector("img").src = dataUrl || "";
}
$("photo").onclick = () => $("photo-file").click();
$("photo-x").onclick = () => setPhoto(null);
$("photo-file").onchange = async () => {
  const file = $("photo-file").files[0];
  $("photo-file").value = "";
  if (!file) return;
  try { setPhoto(await shrink(file)); $("text").focus(); }
  catch { addMessage("assistant", T.badPhoto, "", "note"); }
};

// ---------- voice ----------
function orb(mode) { $("orb").className = "orb " + (mode || ""); }
$("speak").checked = store.get("speak", false);
$("speak").onchange = () => store.set("speak", $("speak").checked);

// The PC's own voice when it's on (the bridge makes it, jarvis/phone.py speech); the phone's voice when it's off.
const player = new Audio();
const SILENT = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=";
// the iPhone only lets a page play sound it started from a tap: the first tap unlocks the player for later
document.addEventListener("pointerdown", () => { player.src = SILENT; player.play().catch(() => {}); }, { once: true });

async function pcVoice(clean) {
  if (!state.pcOnline || state.forceCloud) return false;
  try {
    let r = await api("button", { name: "tts", value: clean.slice(0, 1500) });
    const until = Date.now() + 30000;
    while (!r.done && Date.now() < until) r = { ...(await api("button_wait", { job: r.job })), job: r.job };
    if (!r.ok || !String(r.reply || "").startsWith("data:audio")) return false;
    player.src = r.reply;
    player.onplay = () => orb("speaking");
    player.onended = player.onerror = () => orb("");
    await player.play();
    return true;
  } catch { return false; }
}

async function speak(text) {
  const clean = (text || "").replace(/<<PHONE[\s\S]*?>>/g, "").replace(/[*_`#>]/g, "").replace(/https?:\/\/\S+/g, "").replace(/\p{Extended_Pictographic}/gu, "").trim();
  if (!clean) return orb("");
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  if (await pcVoice(clean)) return;
  if (!("speechSynthesis" in window)) return orb("");
  const u = new SpeechSynthesisUtterance(clean);
  const voices = speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase().startsWith(LANG));
  u.voice = voices.find((v) => /jorge|juan|diego|carlos|daniel|arthur|male|hombre/i.test(v.name)) || voices[0] || null;  // a man's voice if the phone has one
  u.lang = u.voice?.lang || (LANG === "en" ? "en-GB" : "es-US");
  u.rate = 1.05;
  u.onstart = () => orb("speaking");
  u.onend = u.onerror = () => orb("");
  speechSynthesis.speak(u);
}

const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let rec = null;
$("mic").onclick = () => {
  if (rec) { rec.stop(); return; }
  if (!Recognition) { addMessage("assistant", T.noMic, "", "note"); return; }
  player.pause(); if ("speechSynthesis" in window) speechSynthesis.cancel();  // talking over him shuts him up
  rec = new Recognition();
  rec.lang = LANG === "en" ? "en-US" : "es-419";
  rec.interimResults = true;
  let finalText = "";
  rec.onresult = (e) => {
    let interim = "";
    for (const r of e.results) (r.isFinal ? (finalText = r[0].transcript) : (interim += r[0].transcript));
    $("text").value = finalText || interim; grow();
  };
  rec.onstart = () => { $("mic").classList.add("on"); orb("listening"); };
  rec.onend = () => {
    $("mic").classList.remove("on"); orb(""); rec = null;
    const t = $("text").value;
    if (t.trim()) { $("text").value = ""; grow(); send(t, true); }  // a photo waiting goes with what you said
  };
  rec.onerror = () => {};
  rec.start();
};

// ---------- iPhone keyboard: it doesn't shrink the page, it slides it up (header gone, composer cut). Fit to what's visible. ----------
if (window.visualViewport) {
  const fit = () => { document.documentElement.style.setProperty("--app-h", visualViewport.height + "px"); window.scrollTo(0, 0); };
  visualViewport.addEventListener("resize", fit);
  visualViewport.addEventListener("scroll", fit);
  fit();
}
$("text").addEventListener("focus", () => $("app").classList.add("typing"));
$("text").addEventListener("blur", () => $("app").classList.remove("typing"));
// tapping send or the mic keeps the keyboard up (and the button where your finger is)
["send", "mic"].forEach((id) => $(id).addEventListener("pointerdown", (e) => { if (document.activeElement === $("text")) e.preventDefault(); }));

// ---------- go ----------
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
if (store.get("password")) start().catch((e) => { if (e.message !== "401") showLogin(T.offline); });
else showLogin();
