// The tabs beyond the chat: PC, reminders, notes, study. Uses app.js's api(), T, store, $, render(), send().
"use strict";

Object.assign(T, {
  es: {
    tabChat: "Chat", tabPc: "PC", tabReminders: "Recordar", tabNotes: "Notas", tabStudy: "Estudio",
    modes: "Modos", actions: "Acciones", screen: "Ver pantalla", lock: "Bloquear", volDown: "Bajar", volUp: "Subir", mute: "Silencio",
    pcOff: "PC apagada", pcOn: "PC prendida", lastSeen: "Visto por última vez", never: "todavía nunca se conectó",
    agentCard: "Agente", restartAgent: "Reiniciar agente", restartAsk: "¿Reinicio el agente de la PC? Tarda unos segundos.",
    goLight: "A la casa liviana", goBig: "A la casa grande (OpenClaw)", moving: "Cambiando de casa…",
    houseLight: "casa liviana", houseBig: "casa grande", cpu: "CPU", ram: "RAM", disks: "Discos", since: "Prendida desde",
    free: "libres", topProcs: "Lo que más memoria usa", noModes: "Todavía no tenés modos: armalos con JARVIS.",
    modeRunning: "Corriendo", modeDone: "Listo", leave: "Salir de", nothingPlaying: "Nada sonando",
    needPc: "Necesito la PC prendida para eso.", failed: "No salió", working: "Haciendo…",
    newReminder: "Nuevo recordatorio", remWhat: "¿Qué te recuerdo?", once: "Una vez", daily: "Todos los días",
    weekdays: "Lunes a viernes", weekly: "Cada semana", save: "Guardar",
    remHow: "JARVIS te lo dice en voz alta en la PC. Si está apagada, queda en cola y se carga cuando se prenda.",
    upcoming: "Próximos", waitingPc: "esperando a la PC", noReminders: "Nada pendiente.", saved: "Guardado.",
    search: "Buscar en tus notas…", quickNote: "Nota rápida", noteTitle: "Título (opcional)", noteText: "Lo que no querés olvidar…",
    saveNote: "Guardar en el segundo cerebro",
    noteHow: "Va al buzón de tu segundo cerebro. JARVIS ya la puede leer; la PC la guarda como archivo cuando se prenda.",
    back: "← Notas", noNotes: "Sin notas todavía.", updated: "Actualizada",
    practice: "Práctica", newQuestion: "Nueva pregunta", easy: "Fácil", medium: "Media", hard: "Difícil",
    refreshTopics: "Actualizar temas desde mis notas", loadingTopics: "Leyendo tus notas…", anyTopic: "Lo que más necesito",
    thinkingQ: "Armando la pregunta…", hint: "Pista", correct: "¡Correcto!", wrongAns: "No. La correcta es la", explain: "Explicación",
    askJarvis: "Preguntale a JARVIS", next: "Otra", score: "aciertos",
    explainThis: "Explicame paso a paso esta pregunta de práctica y por qué la respuesta es esa:",
  },
  en: {
    tabChat: "Chat", tabPc: "PC", tabReminders: "Remind", tabNotes: "Notes", tabStudy: "Study",
    modes: "Modes", actions: "Actions", screen: "See screen", lock: "Lock", volDown: "Down", volUp: "Up", mute: "Mute",
    pcOff: "PC off", pcOn: "PC on", lastSeen: "Last seen", never: "it hasn't connected yet",
    agentCard: "Agent", restartAgent: "Restart agent", restartAsk: "Restart the PC's agent? It takes a few seconds.",
    goLight: "To the light house", goBig: "To the big house (OpenClaw)", moving: "Changing house…",
    houseLight: "light house", houseBig: "big house", cpu: "CPU", ram: "RAM", disks: "Disks", since: "On since",
    free: "free", topProcs: "Using the most memory", noModes: "No modes yet: build them with JARVIS.",
    modeRunning: "Running", modeDone: "Done", leave: "Leave", nothingPlaying: "Nothing playing",
    needPc: "I need the PC on for that.", failed: "It didn't work", working: "Working…",
    newReminder: "New reminder", remWhat: "What should I remind you?", once: "Once", daily: "Every day",
    weekdays: "Weekdays", weekly: "Every week", save: "Save",
    remHow: "JARVIS says it out loud on the PC. If it's off, it waits and is set when the PC comes on.",
    upcoming: "Upcoming", waitingPc: "waiting for the PC", noReminders: "Nothing pending.", saved: "Saved.",
    search: "Search your notes…", quickNote: "Quick note", noteTitle: "Title (optional)", noteText: "What you don't want to forget…",
    saveNote: "Save to my notes",
    noteHow: "It goes to your notes' inbox. JARVIS can read it now; the PC files it when it's on.",
    back: "← Notes", noNotes: "No notes yet.", updated: "Updated",
    practice: "Practice", newQuestion: "New question", easy: "Easy", medium: "Medium", hard: "Hard",
    refreshTopics: "Refresh topics from my notes", loadingTopics: "Reading your notes…", anyTopic: "What I need most",
    thinkingQ: "Making the question…", hint: "Hint", correct: "Correct!", wrongAns: "No. The right one is", explain: "Explanation",
    askJarvis: "Ask JARVIS", next: "Another", score: "right",
    explainThis: "Explain this practice question step by step, and why that's the answer:",
  },
}[LANG]);
translate();

const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const view = { tab: "chat", status: null };

function toast(text) {
  const d = document.createElement("div");
  d.className = "toast"; d.textContent = text;
  document.body.appendChild(d);
  setTimeout(() => d.remove(), 2600);
}
function modal(html) { $("modal-body").innerHTML = html; $("modal").hidden = false; }
$("modal-close").onclick = () => ($("modal").hidden = true);

// ---------- tabs ----------
document.querySelectorAll("#tabs button").forEach((b) => (b.onclick = () => showTab(b.dataset.tab)));
function showTab(tab) {
  view.tab = tab;
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === tab));
  document.querySelectorAll(".view").forEach((v) => (v.hidden = v.id !== "view-" + tab));
  $("new").style.visibility = tab === "chat" ? "" : "hidden";
  if (tab === "pc") refreshPc();
  if (tab === "reminders") loadReminders();
  if (tab === "notes") loadNotes();
  if (tab === "study") loadTopics();
  if (tab === "holo") window.loadHolo?.(); else window.pauseHolo?.();  // mobile/hologram.js
}

// ---------- buttons on the PC ----------
async function button(name, value = "", el = null) {
  el?.classList.add("busy");
  try {
    let r = await api("button", { name, value });
    const until = Date.now() + 40000;
    while (!r.done && Date.now() < until) {
      r = { ...(await api("button_wait", { job: r.job })), job: r.job };  // the server waits for the PC
    }
    if (r.offline || !r.done) { toast(T.needPc); return null; }
    if (!r.ok) { toast(`${T.failed}: ${r.reply || ""}`); return null; }
    setTimeout(refreshPc, 1500);
    return r.reply;
  } catch { toast(T.error); return null; } finally { el?.classList.remove("busy"); }
}
document.querySelectorAll("[data-button]").forEach((b) => (b.onclick = async () => {
  const reply = await button(b.dataset.button, b.dataset.value || "", b);
  if (b.dataset.button === "screenshot" && reply?.startsWith("data:image/")) modal(`<img src="${reply}" alt="">`);
  else if (reply) toast("✓");
}));

// ---------- the PC tab ----------
const ico = (d) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;  // the panel's line icons
const ICON = { prev: '<path d="M7 5v14M19 5 9 12l10 7z"/>', next: '<path d="M17 5v14M5 5l10 7-10 7z"/>', play: '<path d="M7 4l13 8-13 8z"/>',
  pause: '<path d="M8 5v14M16 5v14"/>', bolt: '<path d="M13 3 5 14h6l-1 7 8-11h-6z"/>', back: '<path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>' };
const bar = (pct) => `<div class="bar"><i style="width:${Math.min(100, Math.max(0, pct || 0))}%" class="${pct > 85 ? "hot" : ""}"></i></div>`;
window.onStatus = (s) => { view.status = s; if (view.tab === "pc") drawPc(); };
async function refreshPc() { try { setStatus(await api("status")); } catch {} }
setInterval(() => { if (view.tab === "pc" && !document.hidden && !$("app").hidden) refreshPc(); }, 6000);

function drawPc() {
  const s = view.status || {}, info = s.pc || {}, online = !!s.pc_online;
  const seen = s.pc_seen ? new Date(s.pc_seen).toLocaleString(LANG === "en" ? "en-GB" : "es-BO", { dateStyle: "short", timeStyle: "short" }) : T.never;
  $("pc-head").innerHTML = `<div class="row between"><span class="pchead"><i class="dot${online ? " ok" : ""}"></i>${online ? T.pcOn : T.pcOff}</span>` +
    `<span class="dim small">${esc(info.host || "")}${info.house ? " · " + (info.house === "light" ? T.houseLight : T.houseBig) : ""}</span></div>` +
    (online ? "" : `<p class="dim small">${T.lastSeen}: ${esc(seen)}</p>`);
  document.querySelectorAll("#view-pc .card:not(#pc-head)").forEach((c) => c.classList.toggle("off", !online));

  const m = info.music;
  $("pc-music").hidden = !m;
  if (m) $("pc-music").innerHTML = `<div class="row between"><div class="min"><b class="track-title">${esc(m.title || T.nothingPlaying)}</b><br><span class="dim small">${esc(m.artist || m.app || "")}</span></div>` +
    `<div class="row"><button class="icon" data-m="previous">${ico(ICON.prev)}</button><button class="icon" data-m="${m.state === "playing" ? "pause" : "play"}">${ico(m.state === "playing" ? ICON.pause : ICON.play)}</button><button class="icon" data-m="next">${ico(ICON.next)}</button></div></div>`;
  $("pc-music").querySelectorAll("[data-m]").forEach((b) => (b.onclick = () => button("music", b.dataset.m, b)));

  const modes = info.modes || [], mode = info.mode || {};
  $("pc-modes").innerHTML = modes.length ? modes.map((x) => `<button class="tile" data-mode="${esc(x.id)}">${ico(ICON.bolt)}<span>${esc(x.title)}</span></button>`).join("") +
      (mode.active ? `<button class="tile warn" data-exit="${esc(mode.active)}">${ico(ICON.back)}<span>${T.leave} ${esc(modes.find((x) => x.id === mode.active)?.title || mode.active)}</span></button>` : "")
    : `<p class="dim small">${T.noModes}</p>`;
  $("pc-modes").querySelectorAll("[data-mode]").forEach((b) => (b.onclick = () => {
    const x = modes.find((y) => y.id === b.dataset.mode);
    if (x?.confirm && !confirm(x.confirm)) return;
    button("mode", b.dataset.mode, b).then((r) => r !== null && toast(`▸ ${x?.title || b.dataset.mode}`));
  }));
  $("pc-modes").querySelectorAll("[data-exit]").forEach((b) => (b.onclick = () => button("mode_exit", b.dataset.exit, b).then((r) => r !== null && toast("↩"))));
  $("pc-mode").textContent = mode.name ? `${mode.state === "running" ? T.modeRunning : T.modeDone}: ${mode.name} ${mode.time || ""} ${mode.state === "running" ? "" : (mode.result || "").slice(0, 160)}` : "";

  // the agent: restart it, or change house (light = one `claude`, big = OpenClaw), like the panel's Control section
  $("pc-agent").hidden = !online || !(info.restart || info.houses);
  $("pc-agent").innerHTML = `<h3>${T.agentCard}</h3><div class="grid">` +
    (info.restart ? `<button class="tile" data-agent="restart">${ico('<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 4v7h-7"/>')}<span>${T.restartAgent}</span></button>` : "") +
    (info.houses ? `<button class="tile" data-agent="house">${ico('<path d="M4 11 12 4l8 7v9H4z"/><path d="M10 20v-6h4v6"/>')}<span>${info.house === "light" ? T.goBig : T.goLight}</span></button>` : "") +
    `</div>`;
  $("pc-agent").querySelectorAll("[data-agent]").forEach((b) => (b.onclick = async () => {
    if (b.dataset.agent === "restart") {
      if (confirm(T.restartAsk) && (await button("restart_agent", "", b)) !== null) toast("✓");
    } else if ((await button("house", info.house === "light" ? "big" : "light", b)) !== null) toast(T.moving);
  }));

  const pc = info.pc;
  $("pc-metrics").innerHTML = !pc ? "" :
    `<div class="metric"><span>${T.cpu}</span><b>${pc.cpu ?? "?"}%</b></div>${bar(pc.cpu)}` +
    `<div class="metric"><span>${T.ram}</span><b>${pc.ram_used ?? "?"} / ${pc.ram_total ?? "?"} GB</b></div>${bar(pc.ram_pct)}` +
    (pc.disks || []).map((d) => `<div class="metric"><span>${T.disks} ${esc(d.letter)}</span><b>${d.free_gb} GB ${T.free}</b></div>${bar(d.pct)}`).join("") +
    (pc.since ? `<p class="dim small">${T.since} ${esc(pc.since)}</p>` : "") +
    (pc.processes?.length ? `<details><summary class="dim small">${T.topProcs}</summary>${pc.processes.map((p) => `<div class="metric small"><span>${esc(p.name)}</span><span>${p.mb} MB</span></div>`).join("")}</details>` : "");
}

// ---------- reminders ----------
function defaultWhen() {
  const d = new Date(Date.now() + 3600e3); d.setMinutes(0, 0, 0);
  return new Date(d - d.getTimezoneOffset() * 60e3).toISOString().slice(0, 16);
}
$("rem-when").value = defaultWhen();
const fmtWhen = (iso) => new Date(iso).toLocaleString(LANG === "en" ? "en-GB" : "es-BO", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const REPEAT = () => ({ daily: T.daily, weekdays: T.weekdays, weekly: T.weekly });

async function loadReminders() {
  try {
    const [inbox, s] = await Promise.all([api("inbox"), api("status")]);
    setStatus(s);
    const waiting = inbox.filter((i) => i.kind === "reminder");
    const onPc = s.pc?.reminders || [];
    const items = [
      ...waiting.map((i) => ({ at: i.payload.when, text: i.payload.text, repeat: i.payload.repeat, inbox: i.id })),
      ...onPc.map((r) => ({ at: r.at, text: r.text, repeat: r.repeat, id: r.id })),
    ].sort((a, b) => a.at.localeCompare(b.at));
    $("rem-list").innerHTML = items.length ? items.map((r) =>
      `<li><div class="min"><b>${esc(r.text)}</b><br><span class="dim small">${esc(fmtWhen(r.at))}${r.repeat ? " · " + esc(REPEAT()[r.repeat] || r.repeat) : ""}` +
      `${r.inbox ? " · ◆ " + T.waitingPc : ""}</span></div>` +
      `<button class="del" ${r.inbox ? `data-inbox="${r.inbox}"` : `data-rem="${r.id}"`}>✕</button></li>`).join("")
      : `<li class="dim">${T.noReminders}</li>`;
    $("rem-list").querySelectorAll("[data-inbox]").forEach((b) => (b.onclick = async () => { await api("inbox_cancel", { id: Number(b.dataset.inbox) }); loadReminders(); }));
    $("rem-list").querySelectorAll("[data-rem]").forEach((b) => (b.onclick = async () => { if (await button("reminder_remove", b.dataset.rem, b) !== null) setTimeout(loadReminders, 2500); }));
  } catch {}
}
$("rem-form").onsubmit = async (e) => {
  e.preventDefault();
  try {
    await api("reminder_add", { text: $("rem-text").value, when: $("rem-when").value, repeat: $("rem-repeat").value });
    $("rem-text").value = ""; $("rem-when").value = defaultWhen(); $("rem-repeat").value = "";
    toast(T.saved); loadReminders();
  } catch { toast(T.error); }
};

// ---------- notes ----------
let allNotes = [];
function md(text) {  // enough markdown for notes: headings, lists, tables, bold, code, [[links]]
  const inline = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_, p, label) => `<a href="#" data-note="${esc(p.trim())}">${esc(label || p.trim().split("/").pop())}</a>`)
    .replace(/(https?:\/\/[^\s<)]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
  const out = []; let list = false, code = false;
  for (const line of text.split("\n")) {
    if (line.startsWith("```")) { out.push(code ? "</pre>" : "<pre>"); code = !code; continue; }
    if (code) { out.push(esc(line)); continue; }
    const li = line.match(/^\s*[-*]\s+(.*)/);
    if (li && !list) { out.push("<ul>"); list = true; } else if (!li && list) { out.push("</ul>"); list = false; }
    const h = line.match(/^(#{1,4})\s+(.*)/);
    if (h) out.push(`<h${h[1].length + 1}>${inline(h[2])}</h${h[1].length + 1}>`);
    else if (li) out.push(`<li>${inline(li[1])}</li>`);
    else if (/^\|.*\|$/.test(line.trim())) { if (!/^\|[\s:|-]+\|$/.test(line.trim())) out.push(`<div class="trow">${line.trim().slice(1, -1).split("|").map((c) => `<span>${inline(c.trim())}</span>`).join("")}</div>`); }
    else if (line.trim()) out.push(`<p>${inline(line)}</p>`);
  }
  if (list) out.push("</ul>");
  return out.join("");
}
async function loadNotes() {
  try { allNotes = await api("notes"); drawNotes(); } catch {}
}
function drawNotes() {
  const q = $("notes-search").value.trim().toLowerCase();
  $("note-view").hidden = true; $("notes-list").hidden = false;
  const found = allNotes.filter((n) => !q || n.path.toLowerCase().includes(q) || n.content.toLowerCase().includes(q));
  const groups = {};
  found.forEach((n) => (groups[n.path.includes("/") ? n.path.split("/")[0] : "·"] ||= []).push(n));
  $("notes-list").innerHTML = !found.length ? `<p class="dim">${T.noNotes}</p>` : Object.entries(groups).map(([g, ns]) =>
    `<div class="card">${g === "·" ? "" : `<h3>${esc(g)}</h3>`}<ul class="list">${ns.map((n) => {
      const title = (n.content.match(/^#\s+(.+)/m) || [])[1] || n.path.split("/").pop().replace(/\.md$/, "");
      const at = q ? n.content.toLowerCase().indexOf(q) : -1;
      const snip = at >= 0 ? "…" + n.content.slice(Math.max(0, at - 40), at + 80).replace(/\s+/g, " ") + "…" : "";
      return `<li data-open="${esc(n.path)}"><div class="min"><b>${esc(title)}</b>${snip ? `<br><span class="dim small">${esc(snip)}</span>` : ""}</div></li>`;
    }).join("")}</ul></div>`).join("");
  $("notes-list").querySelectorAll("[data-open]").forEach((li) => (li.onclick = () => openNote(li.dataset.open)));
}
function openNote(path) {
  const n = allNotes.find((x) => x.path === path || x.path === path + ".md");
  if (!n) return;
  $("notes-list").hidden = true;
  const v = $("note-view");
  v.hidden = false;
  v.innerHTML = `<button class="link" id="note-back">${T.back}</button><p class="dim small">${esc(n.path)}${n.updated_at ? " · " + T.updated + " " + esc(new Date(n.updated_at).toLocaleDateString()) : ""}</p>${md(n.content)}`;
  $("note-back").onclick = drawNotes;
  v.querySelectorAll("[data-note]").forEach((a) => (a.onclick = (e) => { e.preventDefault(); openNote(a.dataset.note); }));
  $("view-notes").scrollTop = 0;
}
$("notes-search").oninput = drawNotes;
$("note-new").onclick = () => { $("note-form").hidden = !$("note-form").hidden; if (!$("note-form").hidden) $("note-text").focus(); };
$("note-form").onsubmit = async (e) => {
  e.preventDefault();
  try {
    await api("note_add", { title: $("note-title").value, text: $("note-text").value });
    $("note-title").value = ""; $("note-text").value = ""; $("note-form").hidden = true;
    toast(T.saved); loadNotes();
  } catch { toast(T.error); }
};

// ---------- study ----------
const quizState = { topic: store.get("topic", ""), q: null, answered: false };
function drawScore() {
  const sc = store.get("score", { right: 0, total: 0 });
  $("score").textContent = sc.total ? `${sc.right}/${sc.total} ${T.score}` : "";
}
async function loadTopics(force = false) {
  drawScore();
  let topics = store.get("topics", null);
  if (!topics || force) {
    $("topics").innerHTML = `<span class="dim small">${T.loadingTopics}</span>`;
    try {
      const r = await api("quiz_topics");
      if (r.error) { $("topics").innerHTML = `<span class="dim small">${esc(r.error)}</span>`; return; }
      topics = r.topics; store.set("topics", topics);
    } catch { $("topics").innerHTML = ""; toast(T.error); return; }
  }
  $("topics").innerHTML = [`<button class="chip" data-topic="">${T.anyTopic}</button>`, ...topics.map((t) => `<button class="chip" data-topic="${esc(t)}">${esc(t)}</button>`)].join("");
  $("topics").querySelectorAll(".chip").forEach((c) => {
    c.classList.toggle("on", c.dataset.topic === quizState.topic);
    c.onclick = () => { quizState.topic = c.dataset.topic; store.set("topic", quizState.topic); loadTopics(); };
  });
}
$("topics-refresh").onclick = () => loadTopics(true);
$("quiz-new").onclick = newQuestion;

async function newQuestion() {
  const box = $("quiz");
  box.hidden = false; box.innerHTML = `<p class="dim">${T.thinkingQ}</p>`;
  try {
    const q = await api("quiz", { topic: quizState.topic, level: $("level").value });
    if (q.error) { box.innerHTML = `<p class="dim">${esc(q.error)}</p>`; return; }
    quizState.q = q; quizState.answered = false;
    box.innerHTML = `<p class="dim small">${esc(q.topic || "")}</p><p class="question">${esc(q.question)}</p>` +
      q.options.map((o, i) => `<button class="option" data-i="${i}"><b>${"ABCD"[i]}</b> ${esc(o.replace(/^[A-D][).:]\s*/, ""))}</button>`).join("") +
      `<div class="row"><button class="link" id="q-hint">${T.hint}</button></div><div id="q-after"></div>`;
    $("q-hint").onclick = () => { $("q-hint").outerHTML = `<p class="hint">${esc(q.hint)}</p>`; };
    box.querySelectorAll(".option").forEach((b) => (b.onclick = () => answer(Number(b.dataset.i))));
    box.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch { box.innerHTML = `<p class="dim">${T.error}</p>`; }
}
function answer(i) {
  const q = quizState.q;
  if (!q || quizState.answered) return;
  quizState.answered = true;
  const ok = i === q.answer;
  const sc = store.get("score", { right: 0, total: 0 });
  store.set("score", { right: sc.right + (ok ? 1 : 0), total: sc.total + 1 });
  drawScore();
  $("quiz").querySelectorAll(".option").forEach((b) => {
    const n = Number(b.dataset.i);
    b.classList.toggle("right", n === q.answer); b.classList.toggle("bad", n === i && !ok); b.disabled = true;
  });
  $("q-after").innerHTML = `<p class="${ok ? "ok" : "ko"}">${ok ? T.correct : `${T.wrongAns} ${"ABCD"[q.answer]}.`}</p>` +
    `<p><b>${T.explain}:</b> ${esc(q.explanation)}</p>` +
    `<div class="row"><button class="wide" id="q-next">${T.next}</button><button class="link" id="q-ask">${T.askJarvis}</button></div>`;
  $("q-next").onclick = newQuestion;
  $("q-ask").onclick = () => {
    showTab("chat");
    send(`${T.explainThis}\n\n${q.question}\n${q.options.map((o, n) => `${"ABCD"[n]}) ${o.replace(/^[A-D][).:]\s*/, "")}`).join("\n")}\n(${"ABCD"[q.answer]})`);
  };
}

// Deep links (the home-screen widget opens /#pc, /#reminders...): start on that tab.
const fromLink = () => { const t = location.hash.slice(1); if (["chat", "pc", "reminders", "notes", "study"].includes(t)) showTab(t); };
addEventListener("hashchange", fromLink);
fromLink();
