export default function build(THREE, kit) {
  // Bugatti Chiron Super Sport: 4.79 m long (longtail), 2.04 m wide, 1.21 m high, 2.71 m wheelbase,
  // 285/30 R20 front, 355/25 R21 rear (~0.70 m), 10-spoke wheels
  const L = 4.79, W = 2.04, H = 1.21;
  const g = new THREE.Group();
  const car = kit.car({style: "supercar", length: L, width: W, height: H, wheelbase: 2.71, wheel: 0.70, ground: 0.11, front: 1.02, tire: 0.30, spokes: 10});
  g.add(car);
  // the C-line: the big curve around the side window, Bugatti's signature, drawn on the body
  const c2 = new THREE.CubicBezierCurve(new THREE.Vector2(0.55, 1.05), new THREE.Vector2(-0.55, 1.30), new THREE.Vector2(-1.05, 0.35), new THREE.Vector2(0.05, 0.25));
  for (const side of [1, -1]) {
    const pts = c2.getPoints(80).map((p) => car.userData.onBody(p.x, p.y, side).add(new THREE.Vector3(0, 0, side * 0.01)));
    const tube = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 120, 0.02, 6), new THREE.MeshBasicMaterial());
    tube.userData.color = "#ff8a3d"; tube.userData.edges = false; g.add(tube);
  }
  // horseshoe grille on the nose
  const hs = new THREE.Shape();
  hs.moveTo(-0.17, 0.42); hs.lineTo(-0.2, 0.25); hs.quadraticCurveTo(-0.2, 0.05, 0, 0.03); hs.quadraticCurveTo(0.2, 0.05, 0.2, 0.25); hs.lineTo(0.17, 0.42); hs.closePath();
  const grille = new THREE.Line(new THREE.BufferGeometry().setFromPoints(hs.getPoints(24).map((p) => new THREE.Vector3(L / 2 + 0.02, 0.18 + p.y, p.x))), new THREE.LineBasicMaterial());
  g.add(grille);
  // rear wing (folded down) and the four-pipe exhaust
  const wing = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.03, 1.55), new THREE.MeshBasicMaterial()); wing.position.set(-L / 2 + 0.42, 0.835, 0); g.add(wing);
  for (const z of [-0.12, 0.12]) for (const y of [0.33, 0.45]) {
    const p = new THREE.Mesh(new THREE.TorusGeometry(0.055, 0.012, 8, 24), new THREE.MeshBasicMaterial());
    p.rotation.y = Math.PI / 2; p.position.set(-L / 2 - 0.01, y, z); p.userData.color = "#ff8a3d"; g.add(p);
  }
  const label = kit.label("BUGATTI CHIRON SUPER SPORT", {size: 0.16}); label.position.set(0, 1.75, 0); g.add(label);
  return g;
}
