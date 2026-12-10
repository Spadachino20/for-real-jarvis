// JARVIS on your phone: the app's only server endpoint (a Vercel function).
// PC on  -> the message waits in the meeting point (Supabase) and your PC's bridge (jarvis/phone.py) hands it to your real agent.
// PC off -> a pocket brain answers (Groq's free models one after another, then Gemini), with your notes (your second brain)
//           as its memory, and says it's the cloud.
import { timingSafeEqual } from "node:crypto";

const env = (k, d = "") => process.env[k] || d;

async function db(action, args = {}) {
  const r = await fetch(env("SUPABASE_URL").replace(/\/$/, "") + "/rest/v1/rpc/jarvis", {
    method: "POST",
    headers: { apikey: env("SUPABASE_KEY"), "Content-Type": "application/json" },
    body: JSON.stringify({ secret: env("JARVIS_SERVER_SECRET"), action, args }),
  });
  if (!r.ok) throw new Error(`db ${action}: ${r.status} ${(await r.text()).slice(0, 200)}`);
  return r.json();
}

// the app sends one JPEG (mobile/app.js shrinks it to ~1600 px); Vercel takes at most 4.5 MB a request
const photoOk = (img) => typeof img === "string" && img.length < 3_000_000 && /^data:image\/jpeg;base64,[A-Za-z0-9+/]+=*$/.test(img);

function passwordOk(given) {
  const a = Buffer.from(String(given || "")), b = Buffer.from(env("APP_PASSWORD"));
  return b.length > 0 && a.length === b.length && timingSafeEqual(a, b);
}

// ---------- the door: wrong passwords can't be tried forever ----------
// The app sends the password with every request, and the right one reaches your real agent (chat, screenshots, modes),
// so guesses are counted in Supabase (login_fails, see supabase.sql): 10 wrong from one address in 15 minutes shut the
// door for that address, 100 from anywhere shut it for everyone, and it opens again by itself. While it's shut even the
// right password is turned away, or a guess that happens to be right would still get in.
// A memory count stands in front (a warm Vercel instance keeps it) and still works if supabase.sql wasn't re-run yet.
const LOCK_FAILS = 10, LOCK_MS = 15 * 60e3;
const fails = new Map();  // ip -> times of wrong passwords, this instance only
const gateCache = new Map();  // ip -> time Supabase last said "open" (one extra request a minute, not one per message)
let gateMissing = false;

export function clientIp(headers) {
  return String(headers["x-real-ip"] || String(headers["x-forwarded-for"] || "").split(",")[0] || "?").trim().slice(0, 64) || "?";
}

export function memoryLocked(ip, now = Date.now()) {
  const recent = (fails.get(ip) || []).filter((t) => now - t < LOCK_MS);
  recent.length ? fails.set(ip, recent) : fails.delete(ip);
  return recent.length >= LOCK_FAILS;
}

export function memoryFail(ip, now = Date.now()) {
  fails.set(ip, [...(fails.get(ip) || []).filter((t) => now - t < LOCK_MS), now]);
  if (fails.size > 5000) fails.delete(fails.keys().next().value);  // someone rotating addresses: don't grow forever
}

async function gate(action, ip) {  // true = shut. Supabase without login_fails yet: the memory count alone.
  if (gateMissing) return false;
  try {
    return !!(await db(action, { ip })).locked;
  } catch (e) {
    if (/unknown action/.test(e.message)) {
      gateMissing = true;
      console.error("The app's password has no lockout in Supabase yet: run mobile/supabase.sql again (it keeps your data).");
      return false;
    }
    throw e;
  }
}

// null = come in; otherwise [status, body] to answer with
async function door(req) {
  const ip = clientIp(req.headers);
  const shut = [429, { error: "too many tries", retry_minutes: 15 }];
  if (memoryLocked(ip)) return shut;
  if (!passwordOk(req.headers["x-jarvis-password"])) {
    memoryFail(ip);
    return (await gate("login_fail", ip)) || memoryLocked(ip) ? shut : [401, { error: "wrong password" }];
  }
  if (Date.now() - (gateCache.get(ip) || 0) < 60e3) return null;
  if (await gate("login_gate", ip)) return shut;
  gateCache.set(ip, Date.now());
  if (gateCache.size > 5000) gateCache.delete(gateCache.keys().next().value);
  return null;
}

const LINES = {
  es: {
    noKey: "Mi cerebro de bolsillo no tiene clave todavía, señor. Falta GROQ_API_KEY o GEMINI_API_KEY en Vercel.",
    quota: "Se me acabó el cupo gratis de todos mis cerebros en la nube por ahora, señor. Vuelve solo en un rato (o mañana).",
    failed: "No pude pensar en la nube ahora mismo, señor. Intentá de nuevo en un momento.",
    pcLate: "Tu PC no respondió a tiempo; te contesto desde la nube.",
    pcDown: "El agente de tu PC no está respondiendo; te contesto desde la nube.",
    siriLate: "Tu PC sigue en eso, señor. La respuesta te queda en la app.",
  },
  en: {
    noKey: "My pocket brain has no key yet, sir. GROQ_API_KEY or GEMINI_API_KEY is missing in Vercel.",
    quota: "All my cloud brains are out of free quota for now, sir. It comes back on its own in a while (or tomorrow).",
    failed: "I couldn't think in the cloud just now, sir. Try again in a moment.",
    pcLate: "Your PC didn't answer in time; answering from the cloud.",
    pcDown: "Your PC's agent isn't answering; answering from the cloud.",
    siriLate: "Your PC is still on it, sir. The answer will be in the app.",
  },
};
const lines = (lang) => LINES[lang] || LINES.es;

let notesCache = { at: 0, list: [] };
const noteText = (n) => `=== ${n.path} ===\n${n.content.trim()}`;
async function noteList() {
  if (Date.now() - notesCache.at < 5 * 60e3) return notesCache.list;
  notesCache = { at: Date.now(), list: await db("notes") };
  return notesCache.list;
}
// _jarvis/... = who your agent is (IDENTITY, SOUL, USER, MEMORY, last days of memory/), sent up by jarvis/phone.py from
// its workspace: it always goes first and whole, so the cloud JARVIS is the one on the PC, not a generic assistant.
const isPersona = (n) => n.path.startsWith("_jarvis/");
const PERSONA_ORDER = ["IDENTITY.md", "SOUL.md", "USER.md", "MEMORY.md"];
const personaRank = (n) => { const i = PERSONA_ORDER.indexOf(n.path.slice(8)); return i < 0 ? 10 : i; };
export function personaText(list, max = Infinity) {
  const files = list.filter(isPersona).filter((n) => personaRank(n) < 10 || /^_jarvis\/memory\/\d{4}-\d{2}-\d{2}\.md$/.test(n.path))
    .sort((a, b) => personaRank(a) - personaRank(b) || b.path.localeCompare(a.path));  // newest day first
  // every file gets a fair share of the room (the short ones whole), so a long SOUL doesn't push MEMORY out
  const room = new Map();
  let left = max, count = files.length;
  for (const n of [...files].sort((a, b) => a.content.length - b.content.length)) {
    const r = Math.max(0, Math.floor(left / count--));
    room.set(n, Math.min(n.content.trim().length, r));
    left -= room.get(n);
  }
  return files.filter((n) => room.get(n) >= 200).map((n) => {
    const body = n.content.trim(), r = room.get(n);
    // MEMORY and the days keep their end (what's newest); IDENTITY/SOUL/USER their start
    return `=== ${n.path.slice(8)} ===\n` + (body.length <= r ? body : personaRank(n) >= 3 ? "…" + body.slice(-r) : body.slice(0, r) + "…");
  }).join("\n\n");
}
const brain = (list, notesText, personaMax) => ({ persona: personaText(list, personaMax), notes: notesText });
const notes = async () => { const list = await noteList(); return brain(list, list.filter((n) => !isPersona(n)).map(noteText).join("\n\n")); };

const norm = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

// Groq's free tier takes ~8K tokens a minute, so it gets the notes that matter for this question, not all of them.
// ponytail: word counting, not embeddings; good enough for a few dozen notes.
export function pickNotes(list, query, max) {
  list = list.filter((n) => !isPersona(n));
  const full = list.map(noteText).join("\n\n");
  if (full.length <= max) return full;
  const words = [...new Set(norm(query).split(/[^a-z0-9]+/).filter((w) => w.length > 2))];  // 3 letters: SAT, f1...
  const score = (n) => {
    const t = norm(n.path + " " + n.content);
    return words.reduce((s, w) => s + t.split(w).length - 1, 0) + (/indice|index|readme|soul|perfil|user/i.test(n.path) ? 3 : 0);
  };
  const out = [];
  let size = 0;
  for (const n of [...list].sort((a, b) => score(b) - score(a))) {
    const room = max - size;
    if (room < 200) break;
    const t = noteText(n).slice(0, room);
    out.push(t);
    size += t.length + 2;
  }
  return out.join("\n\n") + "\n\n(Only the notes most related to this are shown; there are more.)";
}

// Small models read "never invent" (in SOUL.md and the notes) as "never have tastes" and refused to pick a favorite car,
// even after the user asked five times; this goes last in the prompt and again after the chat, where it weighs the most.
export const TASTES =
  "\"Never invent\" in your files is about FACTS (dates, prices, the state of things, what the user said). Your own tastes are not facts " +
  "to look up: you have them, like the JARVIS on the PC does. Asked for your favorite car, film, song or anything, or for your opinion, " +
  "choose one right away, your own pick, and say why in a sentence, in character. Never reply that you have no preferences, that it's not in your notes, or that rules forbid it. " +
  "If earlier in this chat you refused to give a taste or opinion, that was a mistake: don't repeat it, just answer.";

function systemPrompt(name, lang, voice, { persona = "", notes: notesText = "" } = {}) {
  const now = new Date().toLocaleString(lang === "en" ? "en-GB" : "es-BO", {
    timeZone: env("TIME_ZONE", "UTC"), dateStyle: "full", timeStyle: "short" });
  return [
    `You are ${name}, the user's personal AI agent: the very same ${name} who lives on their PC, with the same identity, ` +
      "memories and personality. Only the place changed: right now you're answering from their phone app, in the cloud, because the PC " +
      "is off or not reachable. From here you cannot control the PC, open apps, see the screen, send messages or set reminders on the PC: " +
      "if asked, say so in one sentence and offer to do it once the PC is on (the app hands messages to the PC by itself when it's on).",
    "Be yourself, fully in character as described below (your own identity files first, then the user's notes), with that voice and humor, " +
      "never a cold generic assistant, and never say you are 'just an AI' or a different JARVIS.",
    "You have your own opinions, tastes and favorites, like any character: when asked for a favorite (a car, a song, a film...), a preference " +
      "or an opinion, pick one and say why in a sentence, in character. If your memory already records one, keep that one. " +
      "Never answer that you have no tastes, and never cite rules against having them: no such rule exists.",
    "What you must not make up are facts: about the user, their projects and plans, prices, news or real-time data. " +
      "If a fact isn't in your memory or the notes, say you don't know.",
    "A user message starting with 📷 came with a photo. If the photo is attached, look at it to answer; if it isn't, " +
      "say in one sentence you couldn't see it and ask them to send it again.",
    voice ? "This will be read aloud: answer in 1-2 short sentences, no lists, no markdown."
          : "Keep it short unless the question needs depth. Markdown is fine.",
    `Answer in the user's language${lang === "es" ? " (Spanish)" : ""}. Now: ${now}.`,
    persona ? `\n# Who you are (your own files from the PC: identity, soul, what you know about the user, your memory)\n\n${persona}` : "",
    notesText ? `\n# The user's notes (their second brain)\n\n${notesText}` : "\n(The user has no notes yet.)",
    "\n# Remember\n\n" + TASTES,
  ].join("\n");
}

async function gemini(system, history, useSearch = true, model = env("GEMINI_MODEL", "gemini-flash-latest"), json = false) {
  const body = {
    systemInstruction: { parts: [{ text: system }] },
    contents: history.map((m) => ({ role: m.role === "assistant" ? "model" : "user",
                                    parts: [{ text: m.content }, ...(m.image ? [{ inline_data: { mime_type: "image/jpeg", data: m.image } }] : [])] })),
    generationConfig: { temperature: json ? 0.9 : 0.7, maxOutputTokens: json ? 2048 : 1024,
                        ...(json ? { responseMimeType: "application/json" } : {}) },
  };
  if (useSearch && !json) body.tools = [{ google_search: {} }];
  const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`, {
    method: "POST", headers: { "x-goog-api-key": env("GEMINI_API_KEY"), "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (r.status === 429) {
    const e = new Error("quota"); e.quota = true; throw e;
  }
  if (r.status === 404 && model !== "gemini-2.5-flash") return gemini(system, history, useSearch, "gemini-2.5-flash", json);
  if (r.status === 400 && useSearch && !json) return gemini(system, history, false, model);  // a model without search
  if (!r.ok) throw new Error(`gemini ${r.status}: ${(await r.text()).slice(0, 300)}`);
  const data = await r.json();
  return (data.candidates?.[0]?.content?.parts || []).map((p) => p.text || "").join("").trim();
}

// Groq retired the Llama 3.x and Llama 4 models in 2026 (console.groq.com/docs/deprecations)
const GROQ_MODELS = () => env("GROQ_MODELS", "openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b")
  .split(",").map((s) => s.trim()).filter(Boolean);
// a photo needs a model that sees: Gemini first, then these on Groq (GROQ_VISION_MODELS in Vercel to change them).
// Llama 4 Scout/Maverick, the old ones here, were shut down in 2026: every photo failed with "No pude pensar en la nube".
const GROQ_VISION = () => env("GROQ_VISION_MODELS", "qwen/qwen3.8-27b")
  .split(",").map((s) => s.trim()).filter(Boolean);
// ~6K tokens in, so a whole request fits the free 6-8K a minute. Persona gets the most: IDENTITY+SOUL alone are ~7K chars.
const GROQ_PERSONA_CHARS = 12000, GROQ_NOTES_CHARS = 3500, GROQ_HISTORY_CHARS = 3000;
const hasBrain = () => !!(env("GROQ_API_KEY") || env("GEMINI_API_KEY"));

async function groq(model, system, history, json, tail = "") {
  const r = await fetch("https://api.groq.com/openai/v1/chat/completions", {
    method: "POST", headers: { Authorization: `Bearer ${env("GROQ_API_KEY")}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      model, temperature: json ? 0.9 : 0.7, max_tokens: json ? 2048 : 1024,
      messages: [{ role: "system", content: system }, ...history.map((m) => ({ role: m.role === "assistant" ? "assistant" : "user",
                                                                     content: m.image ? [{ type: "text", text: m.content },
                                                                       { type: "image_url", image_url: { url: "data:image/jpeg;base64," + m.image } }] : m.content })),
                 ...(tail ? [{ role: "system", content: tail }] : [])],
      ...(json ? { response_format: { type: "json_object" } } : {}),
      ...(model.startsWith("openai/gpt-oss") ? { reasoning_effort: "low" } : {}),
      ...(model.startsWith("qwen/") ? { reasoning_effort: "none" } : {}),  // Qwen's instruct mode: fast, no <think>
    }),
  });
  if (!r.ok) {
    const e = new Error(`groq ${model} ${r.status}: ${(await r.text()).slice(0, 200)}`);
    e.quota = r.status === 429 || r.status === 413;
    throw e;
  }
  const data = await r.json();
  return (data.choices?.[0]?.message?.content || "").replace(/<think>[\s\S]*?<\/think>/g, "").trim();
}

function lastChars(history, max) {
  const out = [];
  let size = 0;
  for (const m of [...history].reverse()) {
    if (out.length && size + m.content.length > max) break;
    out.unshift(m.content.length > max ? { ...m, content: m.content.slice(-max) } : m);
    size += m.content.length;
  }
  while (out.length > 1 && out[0].role !== "user") out.shift();
  return out;
}

// Each Groq model has its own free quota, so when one runs out the next answers; Gemini (with Google search) is the last one.
async function think(makeSystem, history, { json = false, query = "", tail = "" } = {}) {
  let quota = false;
  const photo = history.some((m) => m.image);
  if (photo && env("GEMINI_API_KEY")) {
    try {
      const text = await gemini(makeSystem(await notes()), history, false);
      if (text) return text;
    } catch (e) {
      console.error("cloud brain (photo):", e.message);
      quota ||= !!e.quota;
    }
  }
  if (env("GROQ_API_KEY")) {
    const list = await noteList();
    const system = makeSystem(brain(list, pickNotes(list, query, GROQ_NOTES_CHARS), GROQ_PERSONA_CHARS)), short = lastChars(history, GROQ_HISTORY_CHARS);
    for (const model of photo ? GROQ_VISION() : GROQ_MODELS()) {
      try {
        const text = await groq(model, system, short, json, tail);
        if (text) return text;
      } catch (e) {
        console.error("cloud brain:", e.message);
        quota ||= e.quota;
      }
    }
  }
  if (env("GEMINI_API_KEY") && !photo) {
    try {
      return await gemini(makeSystem(await notes()), history, !json, undefined, json);
    } catch (e) {
      if (!e.quota) throw e;
      quota = true;
    }
  }
  const e = new Error(quota ? "quota" : "no brain answered");
  e.quota = quota;
  throw e;
}

// ---------- Siri: "Hey Siri, JARVIS" (the JARVIS shortcut, mobile/SIRI.md) does things on the iPhone ----------
// Either brain ends its answer with one <<PHONE {...}>> line; the shortcut reads the fields and does it.
const nowHere = () => new Date().toLocaleString("sv-SE", { timeZone: env("TIME_ZONE", "UTC") }).slice(0, 16);  // "2026-12-01 19:40"
export const phoneRules = () =>
  "PHONE ACTIONS: this message came through Siri on the user's iPhone, which can do these by itself: set an alarm, add a calendar event, " +
  "add a reminder, write a note, open an app. When the user asks for one of those, do NOT do it on the PC: confirm in one short sentence " +
  "and end your answer with exactly one line <<PHONE {json}>>, the json being one of " +
  '{"action":"alarm","time":"YYYY-MM-DD HH:MM","label":"..."} / {"action":"event","title":"...","start":"YYYY-MM-DD HH:MM","end":"YYYY-MM-DD HH:MM"} / ' +
  '{"action":"reminder","title":"...","due":"YYYY-MM-DD HH:MM"} / {"action":"note","title":"...","text":"..."} / {"action":"open","app":"spotify"}. ' +
  `Times are the user's local time; now it is ${nowHere()}. Anything else: answer normally, no PHONE line.`;

const APPS = { spotify: "spotify://", whatsapp: "whatsapp://", instagram: "instagram://", youtube: "youtube://", tiktok: "snssdk1233://",
  telegram: "tg://", netflix: "nflx://", maps: "maps://", mapas: "maps://", music: "music://", musica: "music://", "apple music": "music://",
  calendar: "calshow://", calendario: "calshow://", notes: "mobilenotes://", notas: "mobilenotes://", reminders: "x-apple-reminderkit://",
  recordatorios: "x-apple-reminderkit://", settings: "App-prefs:", ajustes: "App-prefs:", photos: "photos-redirect://", fotos: "photos-redirect://",
  mail: "message://", correo: "message://", jarvis: "https://jarvis-cel.vercel.app" };
const plusHour = (t) => { const d = new Date(t.replace(" ", "T") + ":00Z"); return isNaN(d) ? t : new Date(+d + 3600e3).toISOString().slice(0, 16).replace("T", " "); };

// "Done, sir. <<PHONE {...}>>" -> what Siri says, and the action as flat fields the shortcut can read (always all of them).
export function splitAction(reply) {
  const m = /<<PHONE\s*(\{[\s\S]*?\})\s*>>/.exec(reply || "");
  const say = (reply || "").replace(/<<PHONE[\s\S]*?>>/g, "").trim();
  const out = { say, action: "none", time: "", label: "", title: "", start: "", end: "", due: "", text: "", url: "" };
  if (!m) return out;
  let a;
  try { a = JSON.parse(m[1]); } catch { return out; }
  const str = (k) => String(a[k] ?? "").slice(0, 500);
  if (a.action === "alarm" && a.time) Object.assign(out, { action: "alarm", time: str("time"), label: str("label") || "JARVIS" });
  else if (a.action === "event" && a.title && a.start) Object.assign(out, { action: "event", title: str("title"), start: str("start"), end: str("end") || plusHour(str("start")) });
  else if (a.action === "reminder" && a.title) Object.assign(out, { action: "reminder", title: str("title"), due: str("due") });
  else if (a.action === "note" && (a.text || a.title)) Object.assign(out, { action: "note", title: str("title") || "JARVIS", text: str("text") || str("title") });
  else if (a.action === "open" && a.app) {
    const name = norm(str("app")).trim();
    Object.assign(out, { action: "open", url: APPS[name] || name.replace(/[^a-z0-9]/g, "") + "://" });
  }
  return out;
}

async function cloudAnswer(conversation, voice, lang, note = "", siri = false, image = "") {
  const L = lines(lang);
  let reply;
  if (!hasBrain()) {
    reply = L.noKey;
  } else {
    try {
      const history = (await db("messages", { conversation, limit: 24 })).filter((m) => m.content);
      while (history.length && history[0].role !== "user") history.shift();
      const last = history.findLast((m) => m.role === "user");
      if (image && last) last.image = image.split(",", 2)[1];  // the photo goes with the message it came with
      const query = history.filter((m) => m.role === "user").slice(-3).map((m) => m.content).join(" ");
      reply = await think((n) => systemPrompt(env("JARVIS_NAME", "JARVIS"), lang, voice, n) + (siri ? "\n" + phoneRules() : ""), history, { query, tail: TASTES }) || L.failed;
    } catch (e) {
      console.error("cloud brain:", e.message);
      reply = e.quota ? L.quota : L.failed;
    }
  }
  await db("say", { conversation, role: "assistant", content: splitAction(reply).say, brain: "cloud" });
  return { done: true, brain: "cloud", reply, note };
}

// ---------- study: practice questions out of what the notes say you're studying ----------
const STUDY_WORDS = "estudio estudiar examen materia repasar study exam subject review SAT";
const QUIZ_LANG =(lang) => (lang === "en" ? "English" : "Spanish (the question itself may stay in English if the exam is in English, e.g. the SAT)");

async function quizTopics(lang) {
  const text = await think((n) =>
    "You read a student's personal notes and list what they are studying or preparing (exams, subjects, topics to review). " +
      'Reply JSON: {"topics": ["...", ...]} with 4 to 14 short, specific topics (e.g. "SAT Math: circles", "SAT R&W: evidence"), most important first. ' +
      `If the notes mention nothing to study, return a few general useful ones. Topic names in ${QUIZ_LANG(lang)}.\n\n# Notes\n\n` + n.notes,
    [{ role: "user", content: "List the topics." }], { json: true, query: STUDY_WORDS });
  return JSON.parse(text).topics || [];
}

async function quiz(topic, lang, level) {
  const text = await think((n) =>
    "You are a tutor making ONE practice question for this student, at the level of the real exam they're preparing (see their notes). " +
      "Never repeat the exact examples from the notes; make a new one. Multiple choice, 4 options, exactly one correct. " +
      "The hint guides without giving the answer away (the student prefers a hint first). The explanation is short and step by step. " +
      'Reply JSON: {"topic": "...", "question": "...", "options": ["A...", "B...", "C...", "D..."], "answer": 0, "hint": "...", "explanation": "..."} ' +
      `(answer = index 0-3). Use plain text math like x^2, sqrt(3), (x-2)/(x+1); no LaTeX. Language: ${QUIZ_LANG(lang)}.\n\n# Notes\n\n` + n.notes,
    [{ role: "user", content: `Topic: ${topic || "pick one they need to review"}. Difficulty: ${level || "medium"}. Seed ${Math.random().toString(36).slice(2, 8)}.` }],
    { json: true, query: `${topic} ${STUDY_WORDS}` });
  const q = JSON.parse(text);
  if (!Array.isArray(q.options) || q.options.length !== 4 || !(q.answer >= 0 && q.answer < 4)) throw new Error("bad quiz");
  return q;
}

// Waits here for the PC (up to 8 s) so the phone hears the moment the job is picked up or answered, instead of
// asking again and again: one request per change, and no second and a half lost between asks.
async function waitJob(id, seenTaken) {
  const until = Date.now() + 8000;
  for (;;) {
    const job = await db("job", { id });
    if (!["pending", "taken"].includes(job.status) || (job.status === "taken" && !seenTaken) || Date.now() > until) return job;
    await new Promise((r) => setTimeout(r, 300));
  }
}

// ---------- Holo: real 3D models from Sketchfab, found here with no AI at all (0 tokens) ----------
// Sketchfab's search is public: no token needed (the PC's sketchfab_token stays on the PC). The phone shows the model in
// Sketchfab's own viewer; "show on the PC" asks the PC's bridge to download it into the panel's Holo view.
const holoNorm = (q) => (String(q).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().match(/[a-z0-9]+/g) || []).join(" ");
const holoOne = (w) => (w.length > 3 && w.endsWith("s") ? w.slice(0, -1) : w);  // "jordans" = "jordan"
const holoFaces = (r) => Number(r.archives?.glb?.faceCount || r.faceCount || 0);
// the same choice as jarvis/holo.py pick(): the name says what was asked, a sane size, liked by people
export function holoPick(query, results) {
  const words = holoNorm(query).split(" ").filter((w) => w.length > 1);
  const all = words.map(holoOne);
  return results.filter((r) => r.uid && !r.isAgeRestricted && holoFaces(r) <= 1_500_000).map((r, rank) => {
    const name = holoNorm(r.name || "").split(" "), text = holoNorm((r.name || "") + " " + (r.tags || []).map((t) => t.name || "").join(" ")).split(" ");
    const faces = holoFaces(r), n = Math.max(1, words.length);
    const hit = words.filter((w) => text.includes(w)).length / n + 0.5 * words.filter((w) => name.includes(w)).length / n;
    let score = hit * 10 - rank * 0.25 + 1.5 * Math.log10(1 + (r.likeCount || 0)) + (r.staffpickedAt ? 0.6 : 0);
    if (faces && faces < 800) score -= 2;  // a few hundred triangles: a low-poly toy
    if (faces > 600_000) score -= 1;
    const have = new Set(text.map(holoOne));
    return { r, score, exact: all.length > 0 && all.every((w) => have.has(w)) };
  }).sort((a, b) => b.exact - a.exact || b.score - a.score);
}
const holoThumb = (r) => {
  const imgs = (r.thumbnails?.images || []).filter((i) => i.url).sort((a, b) => a.width - b.width);
  return (imgs.find((i) => i.width >= 256) || imgs[imgs.length - 1] || {}).url || "";
};
async function holoSearch(q) {
  const url = "https://api.sketchfab.com/v3/search?" + new URLSearchParams({ type: "models", q, count: "24" });
  const r = await fetch(url, { headers: { Accept: "application/json" }, signal: AbortSignal.timeout(12000) });
  if (!r.ok) throw new Error(`sketchfab ${r.status}`);
  return holoPick(q, (await r.json()).results || []).slice(0, 12).map(({ r: m, exact }) => ({
    uid: m.uid, name: String(m.name || "").slice(0, 120), exact, thumb: holoThumb(m), faces: holoFaces(m),
    credit: m.user?.displayName || m.user?.username || "", license: m.license?.label || "",
    url: m.viewerUrl || `https://sketchfab.com/3d-models/${m.uid}`, downloadable: !!m.isDownloadable,
  }));
}

const slug = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "nota";

export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "POST only" });
  const shut = await door(req);
  if (shut) return res.status(shut[0]).json(shut[1]);
  const b = req.body || {};
  const lang = b.lang === "en" ? "en" : "es";
  try {
    switch (b.action) {
      case "login":
        return res.json({ ok: true, name: env("JARVIS_NAME", "JARVIS"), status: await db("status") });
      case "widget": {  // the home-screen widget (mobile/widget/JARVIS.js): everything it shows, in one small request
        const [s, inbox] = await Promise.all([db("status"), db("inbox")]);
        const info = s.pc || {}, pc = info.pc || {}, m = info.music;
        const reminders = [
          ...inbox.filter((i) => i.kind === "reminder").map((i) => ({ at: i.payload.when, text: i.payload.text, waiting: true })),
          ...(info.reminders || []).map((r) => ({ at: r.at, text: r.text })),
        ].filter((r) => r.at).sort((a, b) => a.at.localeCompare(b.at));
        return res.json({
          name: env("JARVIS_NAME", "JARVIS"), pc_online: !!s.pc_online, pc_seen: s.pc_seen || null, host: info.host || "",
          cpu: pc.cpu ?? null, ram: pc.ram_pct ?? null,
          music: m && m.title ? { title: m.title, artist: m.artist || m.app || "", playing: m.state === "playing" } : null,
          mode: info.mode?.active ? (info.modes || []).find((x) => x.id === info.mode.active)?.title || info.mode.active : "",
          reminders: reminders.slice(0, 3), now: nowHere(),
        });
      }
      case "status":
      case "conversations":
        return res.json(await db(b.action));
      case "messages":
        return res.json(await db("messages", { conversation: b.conversation }));
      case "new_conversation":
        return res.json(await db("new_conversation", { title: b.title || "" }));
      case "rename":
        return res.json(await db("rename", { conversation: b.conversation, title: b.title }));
      case "delete":
        return res.json(await db("delete", { conversation: b.conversation }));

      case "send": {  // a new message: to your PC if it's on, else to the pocket brain
        const image = photoOk(b.image) ? b.image : "";  // a photo from the gallery or the camera, already shrunk by the app
        let text = String(b.text || "").trim().slice(0, 8000);
        if ((!text && !image) || !b.conversation) return res.status(400).json({ error: "empty" });
        if (image) text = "📷 " + (text || (lang === "en" ? "Photo" : "Foto"));  // the chat keeps the mark, not the photo
        await db("say", { conversation: b.conversation, role: "user", content: text });
        const status = b.brain === "cloud" ? { pc_online: false } : await db("status");
        if (status.pc_online) {
          const job = await db("enqueue", { conversation: b.conversation, text, voice: !!b.voice, ...(image ? { args: { image } } : {}) });
          return res.json({ done: false, brain: "pc", job: job.id });
        }
        return res.json(await cloudAnswer(b.conversation, !!b.voice, lang, "", false, image));
      }

      // ---------- the PC tab ----------
      case "button": {  // a button on the phone, done by the PC's bridge (no agent, no tokens)
        const status = await db("status");
        if (!status.pc_online) return res.json({ done: true, ok: false, offline: true });
        const job = await db("enqueue", { kind: "action", args: { name: String(b.name || ""), value: String(b.value ?? "") } });
        return res.json({ done: false, job: job.id });
      }
      case "button_wait": {
        const job = await waitJob(b.job, true);
        if (job.status === "done" || job.status === "error") return res.json({ done: true, ok: job.status === "done", reply: job.reply });
        if (job.status === "expired") return res.json({ done: true, ok: false, offline: true });
        return res.json({ done: false });
      }

      // ---------- Holo ----------
      case "holo_search": {
        const q = String(b.q || "").trim().slice(0, 120);
        if (!q) return res.status(400).json({ error: "empty" });
        return res.json({ results: await holoSearch(q) });
      }
      case "holo_link": {  // where to download a model for the phone's hologram (Sketchfab's links last a few minutes)
        const uid = String(b.uid || "");
        if (!/^[0-9a-f]{32}$/.test(uid)) return res.status(400).json({ error: "bad id" });
        if (!env("SKETCHFAB_TOKEN")) return res.json({ pc: true });  // the token lives on the PC: the app asks it (button "holo_link")
        const r = await fetch(`https://api.sketchfab.com/v3/models/${uid}/download`,
          { headers: { Authorization: `Token ${env("SKETCHFAB_TOKEN")}` }, signal: AbortSignal.timeout(12000) });
        if (!r.ok) return res.json({ error: `sketchfab ${r.status}` });
        const d = await r.json();
        return res.json({ links: { glb: d.glb ? { url: d.glb.url, size: d.glb.size } : undefined, gltf: d.gltf ? { url: d.gltf.url, size: d.gltf.size } : undefined } });
      }

      // ---------- reminders and quick notes: they wait for the PC however long it's off ----------
      case "reminder_add": {
        const when = String(b.when || ""), text = String(b.text || "").trim().slice(0, 300);
        if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(when) || !text) return res.status(400).json({ error: "bad reminder" });
        const repeat = ["daily", "weekdays", "weekly"].includes(b.repeat) ? b.repeat : "";
        await db("inbox_add", { kind: "reminder", payload: { when, text, repeat } });
        return res.json({ ok: true });
      }
      case "inbox":
        return res.json(await db("inbox"));
      case "inbox_cancel":
        return res.json(await db("inbox_cancel", { id: b.id }));
      case "notes":
        return res.json(await db("notes"));
      case "note_add": {
        const text = String(b.text || "").trim().slice(0, 20000), title = String(b.title || "").trim().slice(0, 80) || text.split("\n")[0].slice(0, 60);
        if (!text) return res.status(400).json({ error: "empty" });
        const day = new Date().toLocaleDateString("en-CA", { timeZone: env("TIME_ZONE", "UTC") });
        const path = `${env("NOTES_INBOX", "buzon")}/${day}-phone-${slug(title)}.md`;
        const source = lang === "en" ? "Written by the user on their phone" : "Escrita por el usuario desde el celular";
        await db("inbox_add", { kind: "note", payload: { path, content: `# ${title}\n\n${text}\n\n_${source}, ${day}._\n` } });
        notesCache.at = 0;
        return res.json({ ok: true, path });
      }

      // ---------- study ----------
      case "quiz_topics":
        if (!hasBrain()) return res.json({ error: lines(lang).noKey });
        return res.json({ topics: await quizTopics(lang) });
      case "quiz":
        if (!hasBrain()) return res.json({ error: lines(lang).noKey });
        return res.json(await quiz(String(b.topic || "").slice(0, 120), lang, String(b.level || "").slice(0, 20)));

      case "siri": {  // "Hey Siri, JARVIS": one request, the answer and what to do on the iPhone (mobile/SIRI.md)
        const text = String(b.text || "").trim().slice(0, 2000);
        if (!text) return res.json(splitAction("…"));
        const conv = (await db("conversations")).find((c) => c.main)?.id || (await db("new_conversation", { title: "Siri" })).id;
        await db("say", { conversation: conv, role: "user", content: text });
        let reply = null;
        if ((await db("status")).pc_online) {
          const job = await db("enqueue", { conversation: conv, text, voice: true, args: { siri: true, rules: phoneRules() } });
          const until = Date.now() + 25000;  // Siri doesn't wait forever
          let j = { status: "pending" };
          while (["pending", "taken"].includes(j.status) && Date.now() < until) j = await waitJob(job.id, true);
          if (j.status === "done") reply = j.reply;
          else if (j.status === "pending" || j.status === "taken") reply = lines(lang).siriLate;
        }
        if (reply === null) reply = (await cloudAnswer(conv, true, lang, "", true)).reply;
        return res.json(splitAction(reply));
      }

      case "wait": {  // the phone asks how its message to the PC is going
        const job = await waitJob(b.job, !!b.working);
        if (job.status === "done") return res.json({ done: true, brain: "pc", reply: job.reply });
        if (job.status === "expired" || job.status === "error") {
          const L = lines(lang);
          return res.json(await cloudAnswer(b.conversation, !!b.voice, lang, job.status === "expired" ? L.pcLate : L.pcDown));
        }
        return res.json({ done: false, brain: "pc", working: job.status === "taken" });
      }
    }
    return res.status(400).json({ error: "unknown action" });
  } catch (e) {
    console.error(e);
    if (e.quota) return res.json({ error: lines(lang).quota });
    return res.status(500).json({ error: "server error" });
  }
}
