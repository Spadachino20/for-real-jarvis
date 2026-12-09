// Bugatti Chiron Super Sport (2021): 4.733 m long (longtail), 2.038 m wide, 1.212 m high, 2.711 m wheelbase,
// 285/30 R20 front (0.68 m), 355/25 R21 rear (0.71 m). Built from its real silhouette: low narrow center body with a
// teardrop cabin, big front fenders and rear haunches, the C-line, horseshoe grille, quad headlights, central fin,
// full-width rear light bar, longtail with four exhausts.
export default function build(THREE, kit) {
  const L = 4.733, W = 2.038, H = 1.212, front = L / 2, xf = front - 0.98, xr = xf - 2.711;
  const Rf = 0.34, Rr = 0.355, g = new THREE.Group();
  const T = (x) => (front - x) / L;                      // 0 at the nose, 1 at the tail

  // ---- center body: hood, teardrop cabin, engine deck, longtail ----
  const top = kit.curve([[0, .30], [.07, .40], [.15, .47], [.235, .54], [.29, .74], [.35, .93],
                         [.42, 1.0], [.50, .985], [.58, .91], [.66, .82], [.76, .775], [.88, .76], [.96, .755], [.99, .70], [1, .56]].map(([t, v]) => [t, v * H]));
  const half = kit.curve([[0, .66], [.05, .80], [.12, .86], [.3, .86], [.5, .84], [.75, .90], [.92, .92], [.99, .86], [1, .80]].map(([t, v]) => [t, v * W / 2]));
  const arch = (x, xa, R) => { const r = R * 1.12, d = x - xa; return Math.abs(d) < r ? R + Math.sqrt(r * r - d * d) * 0.97 : 0; };
  const bottom = (x) => Math.max(x > front - 0.06 ? 0.10 + (x - (front - 0.06)) * 2 : x < -front + 0.25 ? 0.12 + (-front + 0.25 - x) * 0.6 : 0.095, arch(x, xf, Rf), arch(x, xr, Rr));
  const cabin = (t) => (t > .24 && t < .70) ? 0.56 : 1;   // the glass leans in hard: a narrow cockpit between the fenders
  const sections = [];
  for (let i = 0; i <= 160; i++) {
    const t = i / 160, x = front - t * L;
    sections.push({x, bottom: Math.min(bottom(x), top(t) - 0.12), top: top(t), width: half(t) * 2, round: 3.2, pinch: cabin(t)});
  }
  const body = kit.loft(sections, {lines: true}); g.add(body);

  // ---- front fenders and rear haunches: the shoulders that rise above the hood and the deck ----
  // each one: [from x, to x], its top and width along it (0 = front end, 1 = back end), so it grows out of the nose
  // and melts into the tail instead of popping up
  const pod = (x0, x1, tops, widths, z, R, xa) => {
    const top = kit.curve(tops), wid = kit.curve(widths), s = [];
    for (let i = 0; i <= 40; i++) {
      const k = i / 40, x = x0 + (x1 - x0) * k, cut = arch(x, xa, R) - 0.02;
      s.push({x, bottom: Math.max(0.30, cut), top: Math.max(top(k), cut + 0.1), width: wid(k), round: 2.6});
    }
    const m = kit.loft(s, {lines: false}); m.position.z = z; return m;
  };
  for (const side of [1, -1]) {
    g.add(pod(front - 0.04, xf - 0.75, [[0, .40], [.35, .62], [.58, .70], [.85, .63], [1, .47]], [[0, .26], [.4, .62], [.65, .66], [1, .32]], side * (W / 2 - 0.33), Rf, xf));
    g.add(pod(xr + 1.0, -front + 0.04, [[0, .60], [.35, .83], [.6, .86], [.9, .82], [1, .78]], [[0, .26], [.3, .66], [.8, .68], [1, .62]], side * (W / 2 - 0.34), Rr, xr));
  }

  // ---- wheels: 20" front, 21" rear, ten thin spokes ----
  for (const side of [1, -1]) {
    const f = kit.wheel(Rf * 2, 0.285, {spokes: 10}); f.position.set(xf, Rf, side * (W / 2 - 0.20)); if (side < 0) f.rotation.y = Math.PI; g.add(f);
    const r = kit.wheel(Rr * 2, 0.355, {spokes: 10}); r.position.set(xr, Rr, side * (W / 2 - 0.22)); if (side < 0) r.rotation.y = Math.PI; g.add(r);
  }

  const glow = "#ff8a3d";
  const tube = (pts, r = 0.016, color) => {
    const m = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), pts.length * 2, r, 6), new THREE.MeshBasicMaterial());
    m.userData.edges = false; if (color) m.userData.color = color; return m;
  };
  const line = (pts, closed) => new (closed ? THREE.LineLoop : THREE.Line)(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial());
  const onSide = (pts2, side) => pts2.map(([x, y]) => kit.onSurface(g, x, y, side)).filter(Boolean);

  // ---- the C-line: from the roof behind the A-pillar, back around the side intake, forward along the sill ----
  const C = new THREE.CubicBezierCurve(new THREE.Vector2(0.95, 1.06), new THREE.Vector2(-0.95, 1.38), new THREE.Vector2(-1.15, 0.12), new THREE.Vector2(0.78, 0.30));
  for (const side of [1, -1]) {
    g.add(tube(onSide(C.getPoints(70).map((p) => [p.x, p.y]), side), 0.022, glow));
    // the air intake inside the C: vertical slats
    for (const x of [-0.25, -0.38, -0.51]) g.add(line(onSide([[x, 0.42], [x, 0.58], [x, 0.74]], side)));
    // side window: a teardrop inside the C
    const win = [[0.92, 0.86], [0.55, 1.04], [0.12, 1.10], [-0.22, 1.02], [-0.28, 0.90], [0.10, 0.84], [0.6, 0.82]];
    g.add(line(onSide(new THREE.SplineCurve(win.map(([x, y]) => new THREE.Vector2(x, y))).getPoints(50).map((p) => [p.x, p.y]), side), true));
    // mirror on a stalk at the base of the A-pillar
    const a = kit.onSurface(g, 0.98, 0.86, side);
    if (a) { const m = new THREE.Mesh(new THREE.CapsuleGeometry(0.05, 0.12, 4, 10), new THREE.MeshBasicMaterial()); m.rotation.z = Math.PI / 2; m.position.copy(a).add(new THREE.Vector3(-0.05, 0.08, side * 0.16)); g.add(m);
             g.add(line([a, m.position.clone().add(new THREE.Vector3(0.02, -0.03, -side * 0.05))])); }
  }

  // ---- central fin: from the top of the windshield over the roof and down the engine deck ----
  const fin = []; for (let t = .36; t <= .97; t += .01) fin.push(new THREE.Vector3(front - t * L, top(t) + 0.02, 0));
  g.add(tube(fin, 0.018));

  // ---- front: horseshoe grille, quad LED headlights, splitter ----
  const hs = new THREE.Shape(); hs.moveTo(-0.19, 0.47); hs.lineTo(-0.21, 0.26); hs.quadraticCurveTo(-0.21, 0.08, 0, 0.07); hs.quadraticCurveTo(0.21, 0.08, 0.21, 0.26); hs.lineTo(0.19, 0.47); hs.quadraticCurveTo(0, 0.5, -0.19, 0.47);
  const nose = (y, z) => { const p = kit.onSurface(g, front + 0.3, y, 1); return p; };
  const grilleX = front + 0.005;
  g.add(tube(hs.getPoints(30).map((p) => new THREE.Vector3(grilleX - 0.02 * Math.abs(p.x) / 0.21, 0.05 + p.y * 0.95, p.x)), 0.012, glow));
  for (let k = 1; k < 6; k++) g.add(line([new THREE.Vector3(grilleX - 0.01, 0.12 + k * 0.06, -0.16), new THREE.Vector3(grilleX - 0.01, 0.12 + k * 0.06, 0.16)]));
  for (const side of [1, -1]) for (let i = 0; i < 4; i++) {  // four small lamps per side, stepping back along the fender
    const p = kit.onSurface(g, front - 0.10 - i * 0.06, 0.40 + i * 0.022, side);
    if (!p) continue;
    const lamp = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.03, 0.09), new THREE.MeshBasicMaterial());
    lamp.position.copy(p).add(new THREE.Vector3(0, 0, -side * 0.03)); lamp.rotation.y = side * 0.5; g.add(lamp);
  }
  const split = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.02, 1.05), new THREE.MeshBasicMaterial()); split.position.set(front - 0.10, 0.085, 0); g.add(split);

  // ---- rear: full-width light bar, wing, diffuser, four exhausts (longtail) ----
  const back = -front, deck = top(0.97);
  g.add(tube([new THREE.Vector3(back + 0.05, deck - 0.05, -0.88), new THREE.Vector3(back + 0.02, deck - 0.06, 0), new THREE.Vector3(back + 0.05, deck - 0.05, 0.88)], 0.014, glow));
  const wing = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.025, 1.72), new THREE.MeshBasicMaterial()); wing.position.set(back + 0.42, deck + 0.05, 0); wing.rotation.z = 0.04; g.add(wing);
  for (const z of [-0.7, 0.7]) { const post = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.05, 0.02), new THREE.MeshBasicMaterial()); post.position.set(back + 0.42, deck + 0.015, z); g.add(post); }
  for (let k = -3; k <= 3; k++) { const f = new THREE.Mesh(new THREE.BoxGeometry(0.40, 0.09, 0.01), new THREE.MeshBasicMaterial()); f.position.set(back + 0.24, 0.17, k * 0.22); f.rotation.z = 0.12; g.add(f); }
  for (const z of [-0.11, 0.11]) for (const y of [0.36, 0.50]) {
    const p = new THREE.Mesh(new THREE.TorusGeometry(0.055, 0.013, 8, 28), new THREE.MeshBasicMaterial());
    p.rotation.y = Math.PI / 2; p.position.set(back + 0.005, y, z); p.userData.color = glow; g.add(p);
  }
  const name = kit.label("BUGATTI", {size: 0.06}); name.position.set(back - 0.04, deck - 0.14, 0); g.add(name);

  const title = kit.label("BUGATTI CHIRON SUPER SPORT", {size: 0.15}); title.position.set(0, 1.85, 0); g.add(title);
  return g;
}
