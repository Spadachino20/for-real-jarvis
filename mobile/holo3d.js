// The PC's hologram on the phone: the same look as the panel's Holo view (jarvis/static/holo.html), same shaders,
// same pedestal: translucent fresnel skin, sharp edges glowing, scan lines, the build-up from the floor, drifting dust.
// Loaded only when the Holo tab shows a model (mobile/hologram.js), so the 850 KB of three.js never slows the chat.
import * as THREE from "/three/three-holo.js";
const { OrbitControls, GLTFLoader, DRACOLoader, MeshoptDecoder } = THREE;

let stage = null;

function build(color) {
  const COLOR = new THREE.Color(color || "#38e1ff");
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setClearColor(0x000000, 0);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(35, 1, 0.05, 100);
  const controls = new OrbitControls(camera, renderer.domElement);
  Object.assign(controls, { enableDamping: true, dampingFactor: 0.08, autoRotate: true, autoRotateSpeed: 1.1, minDistance: 0.6, maxDistance: 30, enablePan: false });

  const uni = { uTime: { value: 0 }, uReveal: { value: 0 }, uLo: { value: 0 }, uHi: { value: 1 }, uXray: { value: 0 } };
  const VERT = `
    varying vec3 vN; varying vec3 vW;
    #include <common>
    #include <skinning_pars_vertex>
    void main() {
      #include <skinbase_vertex>
      #include <beginnormal_vertex>
      #include <skinnormal_vertex>
      #include <begin_vertex>
      #include <skinning_vertex>
      vec4 w = modelMatrix * vec4(transformed, 1.0);
      vW = w.xyz; vN = normalize(mat3(modelMatrix) * objectNormal);
      gl_Position = projectionMatrix * viewMatrix * w;
    }`;
  const SHADE = `
    uniform vec3 uColor; uniform float uTime, uReveal, uLo, uHi, uXray, uAlpha;
    varying vec3 vW;
    float revealed() {
      float h = (vW.y - uLo) / max(uHi - uLo, 1e-4);
      if (h > uReveal) discard;
      return smoothstep(0.035, 0.0, uReveal - h) * step(uReveal, 1.0);
    }
    float scan() { return 0.5 + 0.5 * sin(vW.y * 90.0 - uTime * 3.0); }`;
  const skin = (c) => new THREE.ShaderMaterial({
    uniforms: { ...uni, uColor: { value: c }, uAlpha: { value: 1 } }, vertexShader: VERT,
    fragmentShader: SHADE + `
      varying vec3 vN;
      void main() {
        float edge = revealed();
        vec3 n = normalize(vN); vec3 v = normalize(cameraPosition - vW);
        float f = pow(1.0 - abs(dot(n, v)), 2.2);
        float a = (0.07 + 0.7 * f + 0.06 * smoothstep(0.55, 1.0, scan()) + 1.2 * edge) * uAlpha * mix(1.0, 0.4, uXray);
        gl_FragColor = vec4(uColor * (0.55 + 1.1 * f + 2.5 * edge), a);
      }`,
    transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending });
  const wire = (c) => new THREE.ShaderMaterial({
    uniforms: { ...uni, uColor: { value: c }, uAlpha: { value: 1 } },
    vertexShader: `varying vec3 vW; void main() { vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: SHADE + `void main() { float edge = revealed(); gl_FragColor = vec4(uColor * (1.1 + 2.0 * edge), (0.42 + 0.12 * scan() + edge) * uAlpha * mix(1.0, 0.45, uXray)); }`,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  const HIDE = new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 2 });

  // the pedestal: rings, ticks, a sweeping arc and a soft glow on the floor
  const glow = (o) => new THREE.MeshBasicMaterial({ color: COLOR, transparent: true, opacity: o, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false });
  const base = new THREE.Group(); scene.add(base);
  const ring = (r, w, a) => { const m = new THREE.Mesh(new THREE.RingGeometry(r, r + w, 128), glow(a)); m.rotation.x = -Math.PI / 2; return m; };
  base.add(ring(1.55, 0.012, 0.9), ring(1.72, 0.004, 0.5), ring(1.05, 0.004, 0.35));
  const ticks = new THREE.Group();
  for (let i = 0; i < 72; i++) {
    const t = new THREE.Mesh(new THREE.PlaneGeometry(0.008, i % 6 ? 0.05 : 0.11), glow(0.7));
    const a = (i / 72) * Math.PI * 2; t.position.set(Math.cos(a) * 1.63, 0, Math.sin(a) * 1.63); t.rotation.set(-Math.PI / 2, 0, -a + Math.PI / 2); ticks.add(t);
  }
  base.add(ticks);
  const arc = new THREE.Mesh(new THREE.RingGeometry(1.8, 1.83, 64, 1, 0, Math.PI * 0.6), glow(0.8));
  arc.rotation.x = -Math.PI / 2; base.add(arc);
  const glowTex = (() => { const c = document.createElement("canvas"); c.width = c.height = 128; const g = c.getContext("2d");
    const r = g.createRadialGradient(64, 64, 0, 64, 64, 64); r.addColorStop(0, "rgba(255,255,255,.55)"); r.addColorStop(.5, "rgba(255,255,255,.12)"); r.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = r; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })();
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(4.2, 4.2), new THREE.MeshBasicMaterial({ map: glowTex, color: COLOR, transparent: true, opacity: 0.5, blending: THREE.AdditiveBlending, depthWrite: false }));
  floor.rotation.x = -Math.PI / 2; floor.position.y = -0.002; base.add(floor);
  const dust = (() => {
    const n = 260, p = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) { const a = Math.random() * 6.283, r = Math.sqrt(Math.random()) * 1.6; p.set([Math.cos(a) * r, Math.random() * 2.2, Math.sin(a) * r], i * 3); }
    const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(p, 3));
    return new THREE.Points(g, new THREE.PointsMaterial({ color: COLOR, size: 0.012, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false }));
  })();
  scene.add(dust);

  const s = { HIDE, renderer, scene, camera, controls, uni, holo: null, tris: 0, born: 0, hides: [], idle: 0,
              home: { pos: new THREE.Vector3(3.4, 1.9, 4.2), target: new THREE.Vector3(0, 0.6, 0) } };

  s.holoify = (root) => {  // jarvis/static/holo.html holoify(): standing on the pedestal, every mesh a hologram
    root.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(root);
    if (box.isEmpty()) throw new Error("the model is empty");
    const size = box.getSize(new THREE.Vector3()), fit = 2.4 / Math.max(size.x, size.y, size.z);
    const center = box.getCenter(new THREE.Vector3());
    root.position.sub(new THREE.Vector3(center.x, box.min.y, center.z)).multiplyScalar(fit);
    root.scale.multiplyScalar(fit);
    const wrap = new THREE.Group(); wrap.add(root); wrap.updateMatrixWorld(true);
    s.tris = 0; s.hides = [];
    const meshes = []; root.traverse((o) => { if (o.isMesh) meshes.push(o); });
    const count = (g) => (g.index ? g.index.count : g.attributes.position.count) / 3;
    const heavy = meshes.reduce((n, o) => n + count(o.geometry), 0) > 250000;  // a phone: edges only on lighter models
    for (const o of meshes) {
      const g = o.geometry;
      s.tris += count(g);
      if (!g.attributes.normal) g.computeVertexNormals();
      o.material = skin(COLOR); o.renderOrder = 2; o.frustumCulled = false;
      const h = o.clone(false); h.material = HIDE; h.renderOrder = 1; if (o.isSkinnedMesh) h.bind(o.skeleton, o.bindMatrix);
      o.parent.add(h); s.hides.push(h);
      if (!heavy) { const e = new THREE.LineSegments(new THREE.EdgesGeometry(g, 28), wire(COLOR)); e.renderOrder = 3; o.add(e); }
    }
    wrap.updateMatrixWorld(true);
    const b2 = new THREE.Box3().setFromObject(wrap), h2 = b2.getSize(new THREE.Vector3());
    uni.uLo.value = b2.min.y - 0.01; uni.uHi.value = b2.max.y + 0.01;
    const d = Math.max(3.4, Math.max(h2.x, h2.y, h2.z) * 2.0) * 1.4;  // further than the PC: a square, so the whole pedestal fits
    s.home = { pos: new THREE.Vector3(d * 0.62, Math.max(h2.y * 0.9, d * 0.32), d * 0.78), target: new THREE.Vector3(0, h2.y * 0.42, 0) };
    return wrap;
  };
  s.put = (root) => {
    const obj = s.holoify(root);
    if (s.holo) { s.scene.remove(s.holo); dispose(s.holo); }
    s.holo = obj; scene.add(obj); s.born = performance.now(); uni.uReveal.value = 0;
    s.center();
  };
  s.center = () => { camera.position.copy(s.home.pos); controls.target.copy(s.home.target); controls.update(); };
  s.xray = (on) => { uni.uXray.value = on ? 1 : 0; s.hides.forEach((h) => (h.visible = !on)); };
  controls.addEventListener("start", () => { s.idle = -1; });
  controls.addEventListener("end", () => { s.idle = performance.now(); });
  s.spin = true;
  s.frame = () => {
    const now = performance.now(), t = now / 1000;
    uni.uTime.value = t;
    if (s.holo) uni.uReveal.value = Math.min(1.2, (now - s.born) / 1700);
    if (s.idle > 0 && now - s.idle > 5000 && s.spin) { controls.autoRotate = true; s.idle = 0; }
    else if (s.idle !== 0 || !s.spin) controls.autoRotate = false;
    ticks.rotation.y = t * 0.08; arc.rotation.z = -t * 0.35;
    const p = dust.geometry.attributes.position;
    for (let i = 1; i < p.array.length; i += 3) p.array[i] = (p.array[i] + 0.0016) % 2.4;
    p.needsUpdate = true;
    controls.update();
    renderer.render(scene, camera);
  };
  s.loader = new GLTFLoader().setDRACOLoader(new DRACOLoader().setDecoderPath("/three/draco/")).setMeshoptDecoder(MeshoptDecoder);
  return s;
}

function dispose(obj) {
  obj.traverse((o) => { o.geometry?.dispose?.(); if (o.material && o.material !== stage?.HIDE) o.material.dispose?.(); });
}

/** Puts the stage in `el` (a square box). Call again to move it back after the tab was left. */
export function mount(el, color) {
  if (!stage) stage = build(color);
  el.prepend(stage.renderer.domElement);
  const fit = () => { const w = el.clientWidth || 300, h = el.clientHeight || w; stage.renderer.setSize(w, h); stage.camera.aspect = w / h; stage.camera.updateProjectionMatrix(); };
  fit(); stage.ro?.disconnect(); stage.ro = new ResizeObserver(fit); stage.ro.observe(el);
  stage.renderer.domElement.ondblclick = stage.center;
  stage.renderer.setAnimationLoop(stage.frame);
  return stage;
}
/** Off the tab: no drawing, no battery. */
export function pause() { stage?.renderer.setAnimationLoop(null); }
export const xray = (on) => stage?.xray(on);
export const spin = (on) => { if (stage) { stage.spin = on; stage.controls.autoRotate = on; } };
export const center = () => stage?.center();

// a Sketchfab glTF zip, unpacked in the browser (no library): the .gltf, its .bin; images are left out, a hologram
// doesn't use them (less to download into memory, faster on a phone)
async function unzip(buf) {
  const v = new DataView(buf), files = new Map();
  let e = buf.byteLength - 22;
  while (e >= 0 && v.getUint32(e, true) !== 0x06054b50) e--;
  if (e < 0) throw new Error("not a zip");
  let p = v.getUint32(e + 16, true);
  for (let n = v.getUint16(e + 10, true); n > 0; n--) {
    if (v.getUint32(p, true) !== 0x02014b50) break;
    const method = v.getUint16(p + 10, true), size = v.getUint32(p + 20, true), nameLen = v.getUint16(p + 28, true);
    const extra = v.getUint16(p + 30, true), comment = v.getUint16(p + 32, true), local = v.getUint32(p + 42, true);
    const name = new TextDecoder().decode(new Uint8Array(buf, p + 46, nameLen));
    p += 46 + nameLen + extra + comment;
    if (name.endsWith("/") || /\.(png|jpe?g|webp|ktx2|basis)$/i.test(name)) continue;
    const start = local + 30 + v.getUint16(local + 26, true) + v.getUint16(local + 28, true);
    const raw = new Uint8Array(buf, start, size);
    files.set(name, method === 0 ? raw.slice().buffer
      : await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).arrayBuffer());
  }
  return files;
}
const BLANK = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=";

/** Loads a model from Sketchfab's download links ({glb: {url, size}} or {gltf: ...}) and shows it. */
export async function show(links, onProgress) {
  const kind = links.glb?.url ? "glb" : "gltf", link = links[kind];
  if (!link?.url) throw new Error("no glTF");
  const r = await fetch(link.url);
  if (!r.ok) throw new Error(`download ${r.status}`);
  const total = Number(r.headers.get("content-length")) || link.size || 0;
  const reader = r.body.getReader(), parts = [];
  let got = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    parts.push(value); got += value.length;
    if (total) onProgress?.(got / total);
  }
  const buf = await new Blob(parts).arrayBuffer();
  let gltf;
  if (kind === "glb") gltf = await stage.loader.parseAsync(buf, "");
  else {
    const files = await unzip(buf);
    const main = [...files.keys()].filter((k) => k.endsWith(".gltf")).sort((a, b) => a.split("/").length - b.split("/").length)[0];
    if (!main) throw new Error("the zip had no .gltf");
    const dir = main.includes("/") ? main.slice(0, main.lastIndexOf("/") + 1) : "";
    const urls = new Map([...files].map(([k, b]) => [k, URL.createObjectURL(new Blob([b]))]));
    const manager = new THREE.LoadingManager();
    manager.setURLModifier((u) => {
      if (u.startsWith("blob:") || u.startsWith("data:")) return u;
      const key = dir + decodeURI(u).replace(/^\.\//, "");
      return urls.get(key) || BLANK;  // textures: a blank pixel, the hologram doesn't use them
    });
    const loader = new GLTFLoader(manager).setDRACOLoader(stage.loader.dracoLoader).setMeshoptDecoder(MeshoptDecoder);
    try { gltf = await loader.parseAsync(new TextDecoder().decode(files.get(main)), ""); }
    finally { urls.forEach((u) => URL.revokeObjectURL(u)); }
  }
  stage.put(gltf.scene);
  return Math.round(stage.tris);
}
