// The Holo tab: real 3D models from Sketchfab, drawn as the same hologram as the PC's Holo view (mobile/holo3d.js:
// the panel's shaders and pedestal). No AI anywhere (0 tokens): the search is Sketchfab's own (api/jarvis.js
// holo_search). The model itself comes from Sketchfab's download links, which need the Sketchfab token: it stays on
// the PC (the bridge asks for the links, jarvis/phone.py holo_link) unless SKETCHFAB_TOKEN is set on Vercel.
// With neither, the model shows in Sketchfab's own viewer, in its real colors.
// "Show on the PC" sends that exact model to the panel's Holo view (jarvis/phone.py holo_show).
// Uses app.js's api(), T, $, state, store, and views.js's view, toast(), button(), esc().
"use strict";

Object.assign(T, {
  es: {
    tabHolo: "Holo", holoFind: "¿Qué te muestro? (ej. Bugatti Chiron)", holoGo: "Buscar", holoSearching: "Buscando en Sketchfab…",
    holoNone: "No encontré ese modelo. Probá con otras palabras (marca + modelo, en inglés suele ir mejor).",
    holoHow: "Modelos 3D reales de Sketchfab. Sin agente: 0 tokens.", holoResults: "Otros modelos", holoOnPc: "En tu PC",
    holoRecent: "Vistos en el celu", holoHolo: "Holograma", holoReal: "Colores", holoToPc: "Mostrar en la PC", holoSent: "En la PC:",
    holoNoDl: "Este no se puede bajar: solo se ve en colores.", holoFail: "No pude buscar ahora. Intentá de nuevo.",
    holoNotExact: "No es exactamente lo que pediste: es lo más parecido que hay.", holoLoading: "Materializando…",
    holoSpin: "Girar", holoXray: "Rayos X", holoCenter: "Centrar", holoTris: "triángulos",
    holoNeedPc: "Para el holograma necesito la PC prendida (tiene tu clave de Sketchfab). Mientras, en colores.",
    holoOldPc: "Para el holograma la PC necesita la última versión de JARVIS. Mientras, en colores.",
    holoBig: "Es muy pesado para el celu: en colores.", holoErr: "No pude armar el holograma:",
  },
  en: {
    tabHolo: "Holo", holoFind: "What should I show you? (e.g. Bugatti Chiron)", holoGo: "Search", holoSearching: "Searching Sketchfab…",
    holoNone: "I couldn't find that model. Try other words (brand + model).",
    holoHow: "Real 3D models from Sketchfab. No agent: 0 tokens.", holoResults: "Other models", holoOnPc: "On your PC",
    holoRecent: "Seen on the phone", holoHolo: "Hologram", holoReal: "Colors", holoToPc: "Show on the PC", holoSent: "On the PC:",
    holoNoDl: "This one can't be downloaded: colors only.", holoFail: "I couldn't search just now. Try again.",
    holoNotExact: "Not exactly what you asked for: it's the closest there is.", holoLoading: "Materializing…",
    holoSpin: "Spin", holoXray: "X-ray", holoCenter: "Center", holoTris: "triangles",
    holoNeedPc: "For the hologram I need the PC on (it has your Sketchfab key). Meanwhile, in colors.",
    holoOldPc: "For the hologram the PC needs JARVIS's latest version. Meanwhile, in colors.",
    holoBig: "Too heavy for the phone: in colors.", holoErr: "I couldn't build the hologram:",
  },
}[LANG]);
translate();

(function hologram() {
  const holo = { results: [], current: null, real: store.get("holoReal", false), n: 0, H: null };
  const recent = () => (Array.isArray(store.get("holoRecent")) ? store.get("holoRecent") : []);
  const UID = /^[0-9a-f]{32}$/;
  const MAX_MB = 60;  // a phone's memory: heavier models show in colors
  const cyan = () => getComputedStyle(document.documentElement).getPropertyValue("--cyan").trim() || "#38e1ff";
  const embed = (uid) => `https://sketchfab.com/models/${uid}/embed?` + new URLSearchParams({
    autostart: "1", preload: "1", ui_theme: "dark", dnt: "1", autospin: "0.25", ui_infos: "0", ui_controls: "0", ui_stop: "0",
    ui_inspector: "0", ui_settings: "0", ui_help: "0", ui_vr: "0", ui_ar: "0", ui_annotations: "0", ui_watermark_link: "0", ui_hint: "0",
  });

  // the download links: from Vercel when it has the token, else from the PC's bridge (no agent, no tokens)
  async function links(uid) {
    const r = await api("holo_link", { uid });
    if (r.links) return r.links;
    if (r.error) throw new Error(r.error);
    if (!state.pcOnline) throw new Error("needPc");
    let b = await api("button", { name: "holo_link", value: uid });
    const until = Date.now() + 30000;
    while (!b.done && Date.now() < until) b = { ...(await api("button_wait", { job: b.job })), job: b.job };
    if (b.offline || !b.done) throw new Error("needPc");
    if (!b.ok) throw new Error(b.reply || "?");
    return JSON.parse(b.reply);
  }

  function frame(m) {
    const online = state.pcOnline;
    $("holo-view").hidden = false;
    $("holo-view").innerHTML =
      `<div class="holo-frame" id="holo-stage"><i class="hc tl"></i><i class="hc tr"></i><i class="hc bl"></i><i class="hc br"></i>` +
      `<div class="holo-info"><small>HOLO</small><b>${esc(m.name)}</b></div><div class="holo-stats" id="holo-stats"></div>` +
      `<div class="holo-msg" id="holo-msg2"></div>` +
      `<div class="holo-tools" id="holo-tools" hidden><button id="h-spin" aria-pressed="true">${T.holoSpin}</button>` +
      `<button id="h-xray" aria-pressed="false">${T.holoXray}</button><button id="h-center">${T.holoCenter}</button></div></div>` +
      `<div class="row between"><div class="min"><span class="dim small">${esc([m.credit, m.license].filter(Boolean).join(" · "))}` +
      ` · <a href="${esc(m.url || `https://sketchfab.com/3d-models/${m.uid}`)}" target="_blank" rel="noopener">Sketchfab</a></span></div>` +
      `<button id="holo-mode" class="chip">${holo.real ? T.holoHolo : T.holoReal}</button></div>` +
      (m.exact === false ? `<p class="dim small">${T.holoNotExact}</p>` : "") +
      (m.downloadable === false ? "" :
        `<button id="holo-pc" class="wide"${online ? "" : " disabled"}>${T.holoToPc}</button>${online ? "" : `<p class="dim small">${T.needPc}</p>`}`);
    $("holo-mode").onclick = () => { holo.real = !holo.real; store.set("holoReal", holo.real); show(m); };
    const pc = $("holo-pc");
    if (pc) pc.onclick = async () => {
      const r = await button("holo", m.uid, pc);  // the PC downloads it (once) and opens the panel's Holo view
      if (r !== null) toast(`${T.holoSent} ${r}`);
    };
  }
  const say = (html) => { const el = $("holo-msg2"); if (el) el.innerHTML = html; };

  function colors(m, why) {  // Sketchfab's own viewer, real colors
    holo.H?.pause();
    $("holo-tools").hidden = true; $("holo-stats").textContent = "";
    $("holo-stage").querySelector("canvas")?.remove();
    $("holo-stage").classList.add("real");
    $("holo-stage").insertAdjacentHTML("afterbegin", `<iframe title="${esc(m.name)}" src="${embed(m.uid)}" allow="autoplay; fullscreen; xr-spatial-tracking" allowfullscreen></iframe>`);
    say(""); if (why) $("holo-view").insertAdjacentHTML("beforeend", `<p class="dim small">${why}</p>`);
  }

  async function show(m) {
    if (!m || !UID.test(m.uid || "")) return;
    holo.current = m;
    const n = ++holo.n;
    store.set("holoRecent", [m, ...recent().filter((x) => x.uid !== m.uid)].slice(0, 12));
    frame(m); drawList();
    $("holo-view").scrollIntoView({ behavior: "smooth", block: "start" });
    if (holo.real || m.downloadable === false) return colors(m, m.downloadable === false ? T.holoNoDl : "");
    say(`<b>${T.holoLoading}</b>`);
    try {
      const [H, l] = await Promise.all([holo.H || import("/holo3d.js"), links(m.uid)]);
      holo.H = H;
      if (n !== holo.n) return;
      const size = (l.glb || l.gltf || {}).size || 0;
      if (size > MAX_MB * 1e6) return colors(m, T.holoBig);
      H.mount($("holo-stage"), cyan());
      const tris = await H.show(l, (f) => n === holo.n && say(`<b>${T.holoLoading}</b>${Math.round(f * 100)} %`));
      if (n !== holo.n) return;
      say("");
      $("holo-stats").innerHTML = `<b>${tris.toLocaleString()}</b> ${T.holoTris}`;
      $("holo-tools").hidden = false;
      const press = (b, on) => b.setAttribute("aria-pressed", on);
      $("h-spin").onclick = () => { const on = $("h-spin").getAttribute("aria-pressed") !== "true"; press($("h-spin"), on); H.spin(on); };
      $("h-xray").onclick = () => { const on = $("h-xray").getAttribute("aria-pressed") !== "true"; press($("h-xray"), on); H.xray(on); };
      $("h-center").onclick = () => H.center();
    } catch (e) {
      if (n !== holo.n) return;
      console.error(e);
      colors(m, e.message === "needPc" ? T.holoNeedPc : e.message === "unknown button" ? T.holoOldPc : `${T.holoErr} ${esc(e.message || e)}`);
    }
  }

  const thumbs = (list) => list.map((m, i) => `<button class="holo-thumb${holo.current?.uid === m.uid ? " on" : ""}" data-i="${i}">` +
    (m.thumb ? `<img src="${esc(m.thumb)}" alt="" loading="lazy">` : `<span class="holo-ph">◇</span>`) + `<span>${esc(m.name)}</span></button>`).join("");
  const chips = (list) => list.map((m, i) => `<button class="chip${holo.current?.uid === m.uid ? " on" : ""}" data-i="${i}">${esc(m.name || m.title)}</button>`).join("");

  function drawList() {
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
      else drawList();
    } catch {
      $("holo-msg").textContent = T.holoFail;
    } finally { $("holo-form").classList.remove("busy"); }
  };

  window.loadHolo = () => {
    drawList();
    if (holo.current && $("holo-view").hidden) show(holo.current);  // back on the tab: the same model
    api("status").then((s) => { setStatus(s); drawList(); }).catch(() => {});
  };
  window.pauseHolo = () => {  // off the tab: nothing draws (battery); the model is shown again on the way back
    if ($("holo-view").hidden) return;
    holo.n++; holo.H?.pause();
    $("holo-view").innerHTML = ""; $("holo-view").hidden = true;
  };
})();
