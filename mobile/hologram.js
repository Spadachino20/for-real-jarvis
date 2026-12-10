// The Holo tab: real 3D models from Sketchfab, as a hologram on the phone. No AI anywhere (0 tokens): the search is
// Sketchfab's own (api/jarvis.js holo_search) and the model turns in Sketchfab's viewer, tinted in the orb's color.
// "Show on the PC" sends that exact model to the panel's Holo view (jarvis/phone.py holo_show), PC on.
// Uses app.js's api(), T, $, and views.js's view, toast(), button(), esc().
"use strict";

Object.assign(T, {
  es: {
    tabHolo: "Holo", holoFind: "¿Qué te muestro? (ej. Bugatti Chiron)", holoGo: "Buscar", holoSearching: "Buscando en Sketchfab…",
    holoNone: "No encontré ese modelo. Probá con otras palabras (marca + modelo, en inglés suele ir mejor).",
    holoHow: "Modelos 3D reales de Sketchfab. Sin agente: 0 tokens.", holoResults: "Otros modelos", holoOnPc: "En tu PC",
    holoRecent: "Vistos en el celu", holoTint: "Holo", holoReal: "Colores", holoToPc: "Mostrar en la PC", holoSent: "En la PC:",
    holoNoDl: "Este no se puede bajar: solo se ve acá.", holoClose: "Cerrar", holoFail: "No pude buscar ahora. Intentá de nuevo.",
    holoNotExact: "No es exactamente lo que pediste: es lo más parecido que hay.",
  },
  en: {
    tabHolo: "Holo", holoFind: "What should I show you? (e.g. Bugatti Chiron)", holoGo: "Search", holoSearching: "Searching Sketchfab…",
    holoNone: "I couldn't find that model. Try other words (brand + model).",
    holoHow: "Real 3D models from Sketchfab. No agent: 0 tokens.", holoResults: "Other models", holoOnPc: "On your PC",
    holoRecent: "Seen on the phone", holoTint: "Holo", holoReal: "Colors", holoToPc: "Show on the PC", holoSent: "On the PC:",
    holoNoDl: "This one can't be downloaded: it only shows here.", holoClose: "Close", holoFail: "I couldn't search just now. Try again.",
    holoNotExact: "Not exactly what you asked for: it's the closest there is.",
  },
}[LANG]);
translate();

(function hologram() {
  const holo = { results: [], current: null, tint: store.get("holoTint", true) };
  const recent = () => (Array.isArray(store.get("holoRecent")) ? store.get("holoRecent") : []);
  const UID = /^[0-9a-f]{32}$/;
  // Sketchfab's viewer with as little of its UI as it lets us hide; transparent, so the HUD's dark shows through
  const embed = (uid) => `https://sketchfab.com/models/${uid}/embed?` + new URLSearchParams({
    autostart: "1", preload: "1", transparent: "1", ui_theme: "dark", dnt: "1", autospin: "0.25", camera: "0",
    ui_infos: "0", ui_controls: "0", ui_stop: "0", ui_inspector: "0", ui_settings: "0", ui_help: "0", ui_vr: "0", ui_ar: "0",
    ui_annotations: "0", ui_watermark_link: "0", ui_hint: "0", ui_loading: "0", ui_animations: "0", ui_fullscreen: "1",
  });

  function show(m) {
    if (!m || !UID.test(m.uid || "")) return;
    holo.current = m;
    store.set("holoRecent", [m, ...recent().filter((x) => x.uid !== m.uid)].slice(0, 12));
    const online = state.pcOnline;
    $("holo-view").hidden = false;
    $("holo-view").innerHTML =
      `<div class="holo-frame${holo.tint ? " tint" : ""}"><iframe title="${esc(m.name)}" src="${embed(m.uid)}" allow="autoplay; fullscreen; xr-spatial-tracking" allowfullscreen></iframe><i class="holo-scan"></i></div>` +
      `<div class="row between"><div class="min"><b>${esc(m.name)}</b><br><span class="dim small">${esc([m.credit, m.license].filter(Boolean).join(" · "))}` +
      ` · <a href="${esc(m.url || `https://sketchfab.com/3d-models/${m.uid}`)}" target="_blank" rel="noopener">Sketchfab</a></span></div>` +
      `<button id="holo-tint" class="chip">${holo.tint ? T.holoReal : T.holoTint}</button></div>` +
      (m.exact === false ? `<p class="dim small">${T.holoNotExact}</p>` : "") +
      (m.downloadable === false ? `<p class="dim small">${T.holoNoDl}</p>`
        : `<button id="holo-pc" class="wide"${online ? "" : " disabled"}>${T.holoToPc}</button>${online ? "" : `<p class="dim small">${T.needPc}</p>`}`);
    $("holo-tint").onclick = () => {
      holo.tint = !holo.tint; store.set("holoTint", holo.tint);
      $("holo-view").querySelector(".holo-frame").classList.toggle("tint", holo.tint);
      $("holo-tint").textContent = holo.tint ? T.holoReal : T.holoTint;
    };
    const pc = $("holo-pc");
    if (pc) pc.onclick = async () => {
      const r = await button("holo", m.uid, pc);  // the PC downloads it (once) and opens the panel's Holo view
      if (r !== null) toast(`${T.holoSent} ${r}`);
    };
    $("holo-view").scrollIntoView({ behavior: "smooth", block: "start" });
    drawLists();
  }

  const thumbs = (list) => list.map((m, i) => `<button class="holo-thumb${holo.current?.uid === m.uid ? " on" : ""}" data-i="${i}">` +
    (m.thumb ? `<img src="${esc(m.thumb)}" alt="" loading="lazy">` : `<span class="holo-ph">◇</span>`) + `<span>${esc(m.name)}</span></button>`).join("");
  const chips = (list) => list.map((m, i) => `<button class="chip${holo.current?.uid === m.uid ? " on" : ""}" data-i="${i}">${esc(m.name || m.title)}</button>`).join("");

  function drawLists() {
    const others = holo.results;
    $("holo-results").hidden = others.length < 2;
    $("holo-results").innerHTML = `<h3>${T.holoResults}</h3><div class="holo-grid">${thumbs(others)}</div>`;
    $("holo-results").querySelectorAll("[data-i]").forEach((b) => (b.onclick = () => show(others[b.dataset.i])));

    const onPc = (view.status?.pc?.holo || []).map((h) => ({ ...h, name: h.title, downloadable: true }));  // jarvis/phone.py snapshot
    $("holo-pcs").hidden = !onPc.length;
    $("holo-pcs").innerHTML = `<h3>${T.holoOnPc}</h3><div class="chips">${chips(onPc)}</div>`;
    $("holo-pcs").querySelectorAll("[data-i]").forEach((b) => (b.onclick = () => show(onPc[b.dataset.i])));

    const seen = recent();
    $("holo-recent").hidden = !seen.length;
    $("holo-recent").innerHTML = `<h3>${T.holoRecent}</h3><div class="chips">${chips(seen)}</div>`;
    $("holo-recent").querySelectorAll("[data-i]").forEach((b) => (b.onclick = () => show(seen[b.dataset.i])));
  }

  $("holo-form").onsubmit = async (e) => {
    e.preventDefault();
    const q = $("holo-q").value.trim();
    if (!q) return;
    $("holo-q").blur();
    $("holo-msg").textContent = T.holoSearching;
    $("holo-form").classList.add("busy");
    try {
      const { results } = await api("holo_search", { q });
      holo.results = results || [];
      $("holo-msg").textContent = holo.results.length ? T.holoHow : T.holoNone;
      if (holo.results.length) show(holo.results[0]);
      else drawLists();
    } catch {
      $("holo-msg").textContent = T.holoFail;
    } finally { $("holo-form").classList.remove("busy"); }
  };

  window.loadHolo = () => {
    drawLists();
    if (holo.current && !$("holo-view").querySelector("iframe")) show(holo.current);  // back on the tab: the same model
    api("status").then((s) => { setStatus(s); drawLists(); }).catch(() => {});
  };
  window.pauseHolo = () => {  // off the tab: the 3D viewer goes away (battery), the model is remembered
    const f = $("holo-view").querySelector("iframe");
    if (f) $("holo-view").innerHTML = "";
    $("holo-view").hidden = true;
  };
})();
