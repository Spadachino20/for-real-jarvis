// Building blocks for the scenes your agent writes (skills/jarvis-holo): kit.car() for any car with its real
// measurements, kit.loft() for smooth bodies (planes, boats, bottles...), kit.wheel(), kit.label().
// Everything is plain three.js geometry: the Holo view turns it into the hologram.
import * as THREE from "three";

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const smooth = (a, b, v) => { const x = clamp((v - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };

/** A smooth function through [[t, value], ...]: monotone cubic (Fritsch-Carlson), so it never overshoots or wiggles
 *  between your points and a profile bends only where you put a point. Points are sorted by t. */
export function curve(keys) {
  const k = [...keys].sort((a, b) => a[0] - b[0]), n = k.length;
  if (n === 1) return () => k[0][1];
  const x = k.map((p) => p[0]), y = k.map((p) => p[1]), h = [], d = [], m = new Array(n);
  for (let i = 0; i < n - 1; i++) { h[i] = (x[i + 1] - x[i]) || 1e-9; d[i] = (y[i + 1] - y[i]) / h[i]; }
  m[0] = d[0]; m[n - 1] = d[n - 2];
  for (let i = 1; i < n - 1; i++) {
    if (d[i - 1] * d[i] <= 0) m[i] = 0;  // a peak or a valley: flat there, no bump past it
    else { const w1 = 2 * h[i] + h[i - 1], w2 = h[i] + 2 * h[i - 1]; m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i]); }
  }
  return (t) => {
    if (t <= x[0]) return y[0];
    if (t >= x[n - 1]) return y[n - 1];
    let i = 0; while (t > x[i + 1]) i++;
    const s = (t - x[i]) / h[i], s2 = s * s, s3 = s2 * s;
    return (2 * s3 - 3 * s2 + 1) * y[i] + (s3 - 2 * s2 + s) * h[i] * m[i] + (-2 * s3 + 3 * s2) * y[i + 1] + (s3 - s2) * h[i] * m[i + 1];
  };
}

/** One body section: a rounded box (superellipse) from y0 to y1, half width w, narrowing above `belt` by `pinch`. */
function section(s, a) {
  const c = Math.cos(a), si = Math.sin(a), e = 2 / s.round;
  const yc = (s.y0 + s.y1) / 2, hh = (s.y1 - s.y0) / 2;
  const y = yc + hh * Math.sign(si) * Math.abs(si) ** e;
  let z = s.w * Math.sign(c) * Math.abs(c) ** e;
  return [z * squeeze(s, y), y];
}
function squeeze(s, y) {  // the cabin's glass leans in (tumblehome)
  return s.belt == null || y <= s.belt ? 1 : 1 - (1 - s.pinch) * smooth(s.belt, s.y1, y) * (s.cabin ?? 1);
}
/** Half width of section s at height y (on its surface). */
function zAt(s, y) {
  const hh = (s.y1 - s.y0) / 2, k = clamp(Math.abs((y - (s.y0 + s.y1) / 2) / hh), 0, 1);
  return s.w * (1 - k ** s.round) ** (1 / s.round) * squeeze(s, y);
}

/** A smooth closed body along x. at(t) gives the section at t in [0, 1]: {x, y0, y1, w, round, belt?, pinch?}. */
function sweep(at, n = 140, m = 56) {
  const pos = [], idx = [], rings = [];
  for (let i = 0; i <= n; i++) {
    const s = at(i / n); rings.push(s);
    for (let j = 0; j < m; j++) { const [z, y] = section(s, (j / m) * Math.PI * 2); pos.push(s.x, y, z); }
  }
  for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) {
    const a = i * m + j, b = i * m + (j + 1) % m, c = a + m, d = b + m;
    idx.push(a, c, b, b, c, d);
  }
  for (const [i, flip] of [[0, true], [n, false]]) {  // close both ends
    const s = rings[i], mid = pos.length / 3; pos.push(s.x, (s.y0 + s.y1) / 2, 0);
    for (let j = 0; j < m; j++) { const a = i * m + j, b = i * m + (j + 1) % m; flip ? idx.push(mid, a, b) : idx.push(mid, b, a); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  return {geometry: g, rings};
}

const lineMat = (o = 0.9) => new THREE.LineBasicMaterial({transparent: true, opacity: o});
function line(points, o, closed) {
  const g = new THREE.BufferGeometry().setFromPoints(points);
  return new (closed ? THREE.LineLoop : THREE.Line)(g, lineMat(o));
}

/** kit.loft([{x, bottom, top, width, round?, pinch?}, ...]): a smooth body through those sections (x along its length, width = full width). */
export function loft(sections, {round = 3, lines = true} = {}) {
  const S = [...sections].sort((a, b) => a.x - b.x), x0 = S[0].x, x1 = S[S.length - 1].x, L = (x1 - x0) || 1;
  const k = (f) => curve(S.map((s) => [(s.x - x0) / L, f(s)]));
  const y0 = k((s) => s.bottom), y1 = k((s) => s.top), w = k((s) => s.width / 2), r = k((s) => s.round ?? round), p = k((s) => s.pinch ?? 1);
  const at = (t) => ({x: x0 + t * L, y0: y0(t), y1: Math.max(y1(t), y0(t) + 1e-3), w: Math.max(w(t), 1e-3), round: r(t), belt: (y0(t) + y1(t)) / 2, pinch: p(t)});
  const {geometry, rings} = sweep(at);
  const mesh = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({side: THREE.DoubleSide})); mesh.userData.edges = false;
  if (lines) contour(mesh, rings, 14);
  return mesh;
}
function contour(mesh, rings, every) {  // section rings and a few long lines: the technical-drawing look
  for (let i = every; i < rings.length - 1; i += every) {
    const s = rings[i], pts = [];
    for (let j = 0; j < 64; j++) { const [z, y] = section(s, (j / 64) * Math.PI * 2); pts.push(new THREE.Vector3(s.x, y, z)); }
    mesh.add(line(pts, 0.22, true));
  }
  for (const a of [0.35, 0.8, 1.3, 1.84, 2.34, 2.79]) {
    mesh.add(line(rings.map((s) => { const [z, y] = section(s, a); return new THREE.Vector3(s.x, y, z); }), 0.18));
    mesh.add(line(rings.map((s) => { const [z, y] = section(s, Math.PI - a); return new THREE.Vector3(s.x, y, z); }), 0.18));
  }
}

/** kit.onSurface(object, x, y, side): the point where a line across z at (x, y) meets the object's outside,
 *  from the +z side (side = 1) or the -z side (-1). null if it misses. For drawing lines that hug any body. */
export function onSurface(object, x, y, side = 1, lift = 0.006) {
  object.updateMatrixWorld(true);
  const meshes = []; object.traverse((o) => { if (o.isMesh) meshes.push(o); });
  const ray = new THREE.Raycaster(new THREE.Vector3(x, y, side * 50), new THREE.Vector3(0, 0, -side));
  const hit = ray.intersectObjects(meshes, false)[0];
  return hit ? hit.point.clone().add(new THREE.Vector3(0, 0, side * lift)) : null;
}

/** kit.onEnd(object, y, z, end = 1): the point on the front (end 1, from +x) or the back (-1) of what you built, at
    height y and across z: headlights, grilles, intakes, tail lights sit there. */
export function onEnd(object, y, z, end = 1, lift = 0.006) {
  object.updateMatrixWorld(true);
  const meshes = []; object.traverse((o) => { if (o.isMesh) meshes.push(o); });
  const ray = new THREE.Raycaster(new THREE.Vector3(end * 50, y, z), new THREE.Vector3(-end, 0, 0));
  const hit = ray.intersectObjects(meshes, false)[0];
  return hit ? hit.point.clone().add(new THREE.Vector3(end * lift, 0, 0)) : null;
}

/** kit.wheel(diameter, width, {spokes, rim}): tire, rim (rim = its diameter in m, 20" = 0.508) with spokes, brake disc. Axis along z, centered. */
export function wheel(d = 0.66, width = 0.22, {spokes = 5, rim = d * 0.66} = {}) {
  // rim = the rim's diameter in metres (a 20" rim is 0.508). The tire's sidewall is only what's left between the two,
  // so low-profile tires look thin, the way they do on the real car (a fat donut made every car look like a toy).
  const g = new THREE.Group(), R = d / 2, wall = Math.max(0.03, R - rim / 2);
  const tire = new THREE.Mesh(new THREE.TorusGeometry(R - wall / 2, wall / 2, 18, 64), new THREE.MeshBasicMaterial());
  tire.scale.z = (width / 2) / (wall / 2); tire.userData.edges = false; g.add(tire);
  const rimR = R - wall, face = width * 0.32;
  const rimM = new THREE.Mesh(new THREE.CylinderGeometry(rimR, rimR, width * 0.9, 48, 1, true), new THREE.MeshBasicMaterial());
  rimM.rotation.x = Math.PI / 2; rimM.userData.edges = false; g.add(rimM);
  const lip = new THREE.Mesh(new THREE.TorusGeometry(rimR, 0.012, 6, 64), new THREE.MeshBasicMaterial()); lip.position.z = face; lip.userData.edges = false; g.add(lip);
  const hub = new THREE.Mesh(new THREE.CylinderGeometry(rimR * 0.2, rimR * 0.24, 0.05, 20), new THREE.MeshBasicMaterial());
  hub.rotation.x = Math.PI / 2; hub.position.z = face; g.add(hub);
  for (let i = 0; i < spokes; i++) {
    const s = new THREE.Mesh(new THREE.BoxGeometry(rimR * 0.82, rimR * 0.13, 0.025), new THREE.MeshBasicMaterial());
    const a = (i / spokes) * Math.PI * 2; s.position.set(Math.cos(a) * rimR * 0.55, Math.sin(a) * rimR * 0.55, face - 0.01); s.rotation.z = a; g.add(s);
  }
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(rimR * 0.78, rimR * 0.78, 0.025, 40), new THREE.MeshBasicMaterial());
  disc.rotation.x = Math.PI / 2; disc.position.z = face - 0.08; disc.userData.edges = false; g.add(disc);
  const caliper = new THREE.Mesh(new THREE.BoxGeometry(rimR * 0.22, rimR * 0.5, 0.06), new THREE.MeshBasicMaterial());
  caliper.position.set(rimR * 0.62, rimR * 0.25, face - 0.08); g.add(caliper);
  return g;
}

/* Side profiles of each body style: top of the body (share of the height) from the front bumper (t=0) to the rear (t=1),
   where the hood meets the windshield (cowl), where the roof starts and ends, and where the cabin's glass ends. */
const STYLES = {
  sedan: {top: [[0, .41], [.012, .50], [.045, .595], [.14, .645], [.28, .685], [.31, .70], [.37, .84], [.44, .975], [.52, 1], [.63, .985], [.71, .92], [.79, .77], [.83, .74], [.95, .735], [.985, .65], [1, .50]],
          belt: [[0, .56], [.3, .665], [.8, .70], [1, .69]], cabin: [.31, .80], round: 3.4, pinch: .74},
  hatchback: {top: [[0, .42], [.02, .55], [.06, .63], [.16, .67], [.30, .70], [.33, .72], [.40, .88], [.47, .985], [.56, 1], [.72, .985], [.82, .93], [.90, .83], [.965, .74], [.99, .64], [1, .52]],
          belt: [[0, .58], [.33, .68], [.85, .72], [1, .70]], cabin: [.33, .93], round: 3.4, pinch: .76},
  suv: {top: [[0, .46], [.02, .60], [.06, .68], [.16, .715], [.28, .74], [.31, .755], [.37, .90], [.43, .985], [.55, 1], [.80, .995], [.90, .975], [.965, .90], [.99, .75], [1, .56]],
          belt: [[0, .62], [.31, .71], [.9, .74], [1, .72]], cabin: [.31, .965], round: 3.6, pinch: .82},
  coupe: {top: [[0, .36], [.015, .46], [.06, .53], [.20, .585], [.32, .63], [.35, .65], [.42, .86], [.50, .985], [.56, 1], [.64, .97], [.74, .86], [.84, .74], [.93, .695], [.985, .60], [1, .46]],
          belt: [[0, .52], [.35, .63], [.85, .68], [1, .66]], cabin: [.35, .86], round: 3.2, pinch: .70},
  pickup: {top: [[0, .46], [.02, .60], [.06, .68], [.17, .715], [.28, .74], [.30, .75], [.35, .90], [.40, .985], [.48, 1], [.55, .99], [.56, .70], [.60, .66], [.97, .665], [.995, .60], [1, .55]],
          belt: [[0, .62], [.30, .71], [.56, .73], [1, .66]], cabin: [.30, .56], round: 3.8, pinch: .84},
};
STYLES.supercar = {  // mid-engine: low nose, cabin forward, long rear deck over the engine
  top: [[0, .30], [.012, .40], [.05, .47], [.14, .52], [.22, .56], [.25, .58], [.33, .86], [.40, .985], [.46, 1], [.53, .97], [.62, .86], [.74, .76], [.86, .72], [.95, .70], [.99, .60], [1, .48]],
  belt: [[0, .45], [.25, .58], [.65, .70], [1, .64]], cabin: [.25, .62], round: 3.0, pinch: .66};
STYLES.hypercar = STYLES.supercar;
STYLES.sports = STYLES.coupe; STYLES.van = STYLES.suv; STYLES.wagon = STYLES.hatchback;

/**
 * kit.car({style, length, width, height, wheelbase, wheel, ground, front}): a car with its real measurements (meters).
 * style: sedan | hatchback | suv | coupe | supercar | pickup (sports, hypercar, wagon, van map to the closest one).
 * front: front overhang (bumper to front axle); default 22% of the length.
 * Returns a Group: body (smooth, with windows, doors, lights, grille, mirrors drawn as lines) and four wheels.
 * group.userData.onBody(x, y, side) gives the point on the body's surface there, to draw the car's own lines on it.
 */
export function car(o = {}) {
  const st = STYLES[o.style] || STYLES.sedan;
  const L = o.length ?? 4.63, W = o.width ?? 1.78, H = o.height ?? 1.435, WB = o.wheelbase ?? 2.70;
  const D = o.wheel ?? 0.66, R = D / 2, ground = o.ground ?? 0.14, FO = o.front ?? Math.max(R * 1.6, (L - WB) * 0.47);
  const tf = FO / L, tr = (FO + WB) / L, xOf = (t) => L / 2 - t * L, Ra = R * 1.14;
  const top = curve(st.top.map(([t, v]) => [t, v * H])), belt = curve(st.belt.map(([t, v]) => [t, v * H]));
  const width = curve([[0, .79], [.03, .925], [.10, .99], [.5, 1], [.9, .99], [.97, .925], [1, .80]].map(([t, v]) => [t, v * W / 2]));
  const base = curve([[0, H * .19], [.025, ground + .06], [.08, ground], [.92, ground], [.975, ground + .06], [1, H * .22]]);
  const bottom = (t) => {  // wheel arches cut up into the body
    let y = base(t);
    for (const tw of [tf, tr]) { const dx = (t - tw) * L; if (Math.abs(dx) < Ra) y = Math.max(y, R + Math.sqrt(Ra * Ra - dx * dx) * 0.98); }
    return Math.min(y, top(t) - 0.12);
  };
  const cabin = (t) => smooth(st.cabin[0] - .02, st.cabin[0] + .05, t) * (1 - smooth(st.cabin[1] - .04, st.cabin[1] + .02, t));
  const at = (t) => ({x: xOf(t), y0: bottom(t), y1: top(t), w: width(t), round: st.round, belt: belt(t), pinch: st.pinch, cabin: cabin(t)});
  const {geometry, rings} = sweep(at, 180, 64);
  const g = new THREE.Group(), body = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial());
  body.userData.edges = false; g.add(body);
  contour(body, rings, 18);
  const P = (t, y, side) => { const s = at(t); return new THREE.Vector3(s.x, y, side * (zAt(s, y) + 0.004)); };
  const both = (f) => { for (const side of [1, -1]) f(side); };
  const span = (a, b, n = 40) => Array.from({length: n + 1}, (_, i) => a + (b - a) * i / n);

  // side windows (daylight opening), B and C pillars, the cabin's top arcs (windshield and rear glass)
  const c0 = st.cabin[0] + .035, c1 = st.cabin[1] - .03, glassTop = (t) => top(t) - Math.max(.05, (top(t) - belt(t)) * .14);
  const winLo = (t) => belt(t) + .025;
  const win = span(c0, c1, 60).filter((t) => glassTop(t) - winLo(t) > .06);
  if (win.length > 2) both((side) => {
    body.add(line([...win.map((t) => P(t, winLo(t), side)), ...win.slice().reverse().map((t) => P(t, glassTop(t), side))], .95, true));
    const bp = (win[0] + win[win.length - 1]) / 2 + .02;
    body.add(line(span(winLo(bp), glassTop(bp), 8).map((y) => P(bp, y, side)), .8));
    body.add(line(span(winLo(bp + .02), glassTop(bp + .02), 8).map((y) => P(bp + .02, y, side)), .8));
  });
  for (const t of [st.cabin[0] + .015, st.cabin[1] - .01]) {  // where the glass meets the hood and the trunk
    const s = at(t), pts = [];
    for (let j = 0; j <= 48; j++) { const [z, y] = section(s, Math.PI * (j / 48)); if (y > s.belt) pts.push(new THREE.Vector3(s.x, y, z)); }
    if (pts.length > 2) body.add(line(pts, .9));
  }
  // doors, the shoulder line and the sill
  const two = ["coupe", "sports", "supercar", "hypercar"].includes(o.style);
  const d0 = tf + Ra / L + .015, d2 = two ? (d0 + tr) / 2 + .03 : tr - Ra / L - .01, d1 = (d0 + d2) / 2 + .015;
  both((side) => {
    for (const t of two ? [d0, d2] : [d0, d1, d2]) body.add(line(span(bottom(t) + .1, belt(t) - .01, 10).map((y) => P(t, y, side)), .75));
    body.add(line(span(.02, .98, 90).map((t) => P(t, belt(t) - H * .1, side)), .45));
    body.add(line(span(tf + Ra / L + .01, tr - Ra / L - .01, 40).map((t) => P(t, bottom(t) + .1, side)), .5));
    // mirror
    const tm = st.cabin[0] + .055, m = new THREE.Mesh(new THREE.BoxGeometry(.16, .09, .17), new THREE.MeshBasicMaterial());
    m.position.copy(P(tm, belt(tm) + .035, side)).add(new THREE.Vector3(0, 0, side * .07)); g.add(m);
  });
  // headlights and taillights wrap around the corners; the grille and plates sit on the nose and the tail
  const lamp = (t0, t1, yLo, yHi, side) => {
    const ts = span(t0, t1, 14);
    return line([...ts.map((t, i) => P(t, yHi - (yHi - yLo) * .3 * i / 14, side)), ...ts.slice().reverse().map((t) => P(t, yLo, side))], 1, true);
  };
  both((side) => {
    body.add(lamp(.008, .06, top(.03) - H * .12, top(.03) - H * .045, side));
    body.add(lamp(.94, .992, top(.97) - H * .11, top(.97) - H * .04, side));
  });
  const face = (t, yLo, yHi, half) => {
    const s = at(t), x = s.x + (t < .5 ? .01 : -.01), r = Math.min(.04, (yHi - yLo) / 3);
    const sh = new THREE.Shape(); sh.moveTo(-half + r, yLo); sh.lineTo(half - r, yLo); sh.quadraticCurveTo(half, yLo, half, yLo + r);
    sh.lineTo(half, yHi - r); sh.quadraticCurveTo(half, yHi, half - r, yHi); sh.lineTo(-half + r, yHi); sh.quadraticCurveTo(-half, yHi, -half, yHi - r);
    sh.lineTo(-half, yLo + r); sh.quadraticCurveTo(-half, yLo, -half + r, yLo);
    return line(sh.getPoints(8).map((p) => new THREE.Vector3(x, p.y, p.x)), .9, true);
  };
  const gy = top(0) - H * .02;
  body.add(face(0, gy - H * .17, gy, W * .27));
  for (let k = 1; k < 4; k++) body.add(line([new THREE.Vector3(L / 2 + .012, gy - H * .17 * k / 4, -W * .25), new THREE.Vector3(L / 2 + .012, gy - H * .17 * k / 4, W * .25)], .5));
  body.add(face(0, gy - H * .3, gy - H * .22, W * .13));
  body.add(face(1, top(1) - H * .14, top(1) - H * .04, W * .14));

  for (const tw of [tf, tr]) both((side) => {
    const w = wheel(D, o.tire ?? Math.max(.19, D * .33), {spokes: o.spokes ?? 5, rim: o.rim ?? D * .66});
    w.position.set(xOf(tw), R, side * (W / 2 - (o.tire ?? D * .33) / 2 - .03));
    if (side < 0) w.rotation.y = Math.PI;
    g.add(w);
  });
  g.userData.car = {length: L, width: W, height: H, wheelbase: WB};
  // a point ON the body at (x, y) on one side (+1 / -1): for drawing the car's own lines (Bugatti's C-line, stripes, vents)
  g.userData.onBody = (x, y, side = 1) => { const t = clamp((L / 2 - x) / L, 0, 1); return P(t, clamp(y, bottom(t), top(t)), side); };
  return g;
}
