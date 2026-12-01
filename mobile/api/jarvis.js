// JARVIS on your phone: the app's only server endpoint (a Vercel function).
// PC on  -> the message waits in the meeting point (Supabase) and your PC's bridge (jarvis/phone.py) hands it to your real agent.
// PC off -> a pocket brain (Gemini) answers, with your notes (your second brain) as its memory, and says it's the cloud.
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

function passwordOk(given) {
  const a = Buffer.from(String(given || "")), b = Buffer.from(env("APP_PASSWORD"));
  return b.length > 0 && a.length === b.length && timingSafeEqual(a, b);
}

const LINES = {
  es: {
    noKey: "Mi cerebro de bolsillo no tiene clave de Gemini todavía, señor. Falta la variable GEMINI_API_KEY en Vercel.",
    quota: "Me quedé sin cupo gratis de Gemini por ahora, señor. Vuelve solo en un rato (o mañana).",
    failed: "No pude pensar en la nube ahora mismo, señor. Intentá de nuevo en un momento.",
    pcLate: "Tu PC no respondió a tiempo; te contesto desde la nube.",
    pcDown: "El agente de tu PC no está respondiendo; te contesto desde la nube.",
  },
  en: {
    noKey: "My pocket brain has no Gemini key yet, sir. GEMINI_API_KEY is missing in Vercel.",
    quota: "I'm out of free Gemini quota for now, sir. It comes back on its own in a while (or tomorrow).",
    failed: "I couldn't think in the cloud just now, sir. Try again in a moment.",
    pcLate: "Your PC didn't answer in time; answering from the cloud.",
    pcDown: "Your PC's agent isn't answering; answering from the cloud.",
  },
};
const lines = (lang) => LINES[lang] || LINES.es;

let notesCache = { at: 0, text: "" };
async function notes() {
  if (Date.now() - notesCache.at < 5 * 60e3) return notesCache.text;
  const list = await db("notes");
  notesCache = { at: Date.now(), text: list.map((n) => `=== ${n.path} ===\n${n.content.trim()}`).join("\n\n") };
  return notesCache.text;
}

function systemPrompt(name, lang, voice, notesText) {
  const now = new Date().toLocaleString(lang === "en" ? "en-GB" : "es-BO", {
    timeZone: env("TIME_ZONE", "UTC"), dateStyle: "full", timeStyle: "short" });
  return [
    `You are ${name}, the user's personal AI agent. Right now you're answering from their phone app, in the cloud: ` +
      "the computer where your full self lives is off or not reachable. From here you cannot control the PC, open apps, " +
      "see the screen, send messages or set reminders on the PC: if asked, say so in one sentence and offer to do it once the PC is on " +
      "(the app hands messages to the PC by itself when it's on).",
    "Your identity, personality and everything you know about the user are in their notes below (their second brain). " +
      "Follow the personality described there for you, and use the notes whenever the user asks about themselves, their projects or plans. " +
      "If something isn't in the notes, say you don't know; never invent facts, prices or real-time data.",
    voice ? "This will be read aloud: answer in 1-2 short sentences, no lists, no markdown."
          : "Keep it short unless the question needs depth. Markdown is fine.",
    `Answer in the user's language${lang === "es" ? " (Spanish)" : ""}. Now: ${now}.`,
    notesText ? `\n# The user's notes\n\n${notesText}` : "\n(The user has no notes yet.)",
  ].join("\n");
}

async function gemini(system, history, useSearch = true, model = env("GEMINI_MODEL", "gemini-flash-latest")) {
  const body = {
    systemInstruction: { parts: [{ text: system }] },
    contents: history.map((m) => ({ role: m.role === "assistant" ? "model" : "user", parts: [{ text: m.content }] })),
    generationConfig: { temperature: 0.7, maxOutputTokens: 1024 },
  };
  if (useSearch) body.tools = [{ google_search: {} }];
  const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`, {
    method: "POST", headers: { "x-goog-api-key": env("GEMINI_API_KEY"), "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (r.status === 429) {
    const e = new Error("quota"); e.quota = true; throw e;
  }
  if (r.status === 404 && model !== "gemini-2.5-flash") return gemini(system, history, useSearch, "gemini-2.5-flash");
  if (r.status === 400 && useSearch) return gemini(system, history, false, model);  // a model without search
  if (!r.ok) throw new Error(`gemini ${r.status}: ${(await r.text()).slice(0, 300)}`);
  const data = await r.json();
  return (data.candidates?.[0]?.content?.parts || []).map((p) => p.text || "").join("").trim();
}

async function cloudAnswer(conversation, voice, lang, note = "") {
  const L = lines(lang);
  let reply;
  if (!env("GEMINI_API_KEY")) {
    reply = L.noKey;
  } else {
    try {
      const history = (await db("messages", { conversation, limit: 24 })).filter((m) => m.content);
      while (history.length && history[0].role !== "user") history.shift();
      reply = await gemini(systemPrompt(env("JARVIS_NAME", "JARVIS"), lang, voice, await notes()), history) || L.failed;
    } catch (e) {
      console.error("cloud brain:", e.message);
      reply = e.quota ? L.quota : L.failed;
    }
  }
  await db("say", { conversation, role: "assistant", content: reply, brain: "cloud" });
  return { done: true, brain: "cloud", reply, note };
}

export default async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).json({ error: "POST only" });
  if (!passwordOk(req.headers["x-jarvis-password"])) return res.status(401).json({ error: "wrong password" });
  const b = req.body || {};
  const lang = b.lang === "en" ? "en" : "es";
  try {
    switch (b.action) {
      case "login":
        return res.json({ ok: true, name: env("JARVIS_NAME", "JARVIS"), status: await db("status") });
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
        const text = String(b.text || "").trim().slice(0, 8000);
        if (!text || !b.conversation) return res.status(400).json({ error: "empty" });
        await db("say", { conversation: b.conversation, role: "user", content: text });
        const status = b.brain === "cloud" ? { pc_online: false } : await db("status");
        if (status.pc_online) {
          const job = await db("enqueue", { conversation: b.conversation, text, voice: !!b.voice });
          return res.json({ done: false, brain: "pc", job: job.id });
        }
        return res.json(await cloudAnswer(b.conversation, !!b.voice, lang));
      }

      case "wait": {  // the phone asks how its message to the PC is going
        const job = await db("job", { id: b.job });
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
    return res.status(500).json({ error: "server error" });
  }
}
