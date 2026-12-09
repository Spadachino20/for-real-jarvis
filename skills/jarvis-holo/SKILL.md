---
name: jarvis-holo
description: >
  Use when the user asks to SEE something in 3D: a hologram, projection, 3D model, 3D drawing or 3D chart, Iron Man
  style. Examples: "make me a hologram of a Toyota Corolla", "hacé una proyección de un Corolla", "mostrame en 3D
  el motor de un auto", "dibujame un átomo en 3D", "un gráfico 3D de mis gastos", "show me the solar system in 3D".
  It appears in the panel's Holo view, glowing in the orb's color, and he turns it with the mouse.
---

# Holograms (For Real J.A.R.V.I.S.)

Two ways. Both open the panel's Holo tab by themselves and answer in one line with what the view REALLY showed.

```
powershell -NoProfile -ExecutionPolicy Bypass -File "{{JARVIS_HOME}}\skills\jarvis-pc\pc.ps1" holo '<thing in English>'
powershell -NoProfile -ExecutionPolicy Bypass -File "{{JARVIS_HOME}}\skills\jarvis-pc\pc.ps1" holo-file '<path\scene.js>' '<Title>'
```

## 1. A real object (cars, planes, phones, animals, buildings, Iron Man suit...): `holo`

`holo 'toyota corolla 2020'` searches Sketchfab's free downloadable models, picks the best match and shows it. This is
the accurate way: always try it first for anything that exists in the real world.

- The query goes in English, brand + model (+ year or generation if he said one): "toyota corolla e210",
  "boeing 747", "iphone 15 pro", "human heart anatomy". Not "un auto de toyota".
- A few seconds the first time (it downloads), instant the next.
- "NO downloadable model found": try once more with other words (simpler, or the generation's name); then build it (2).
- "could NOT show ... marked broken": run the same `holo` again, the next model is tried.
- "Sketchfab isn't set up": tell him in one line he can paste a free Sketchfab API token (sketchfab.com > Settings >
  Password & API) and you'll save it as `"sketchfab_token"` in `{{JARVIS_HOME}}\data\settings.json`. Meanwhile build it (2).
- Say who made it when the output names an author (e.g. "Model by X on Sketchfab").

## 2. Something you build: `holo-file` (charts, molecules, diagrams, the solar system, or a model nobody made)

Write ONE JavaScript module to `{{JARVIS_HOME}}\data\holo\drafts\<name>.js`, then `holo-file` it:

```js
export default function build(THREE, kit) {
  const g = new THREE.Group();
  const body = new THREE.Mesh(new THREE.BoxGeometry(4.4, 1, 1.8), new THREE.MeshBasicMaterial());
  body.position.y = 0.8; g.add(body);
  const label = kit.label("Toyota Corolla", { size: 0.25 }); label.position.set(0, 2.2, 0); g.add(label);
  g.userData.update = (t) => {};   // optional: called every frame with the time in seconds (orbits, spinning parts)
  return g;
}
```

- Only shapes matter: every mesh is drawn as a glowing hologram (edges + see-through skin) in the orb's color, so
  don't bother with materials or lights. `mesh.userData.color = "#ff8a3d"` tints one part (highlight, second series);
  `mesh.userData.edges = false` drops its outlines (spheres and dense curves look cleaner without them).
- Any size or units: it is centered, scaled to fit and stood on the pedestal for you (y is up).
- Good shapes: `BoxGeometry`, `CylinderGeometry`, `SphereGeometry`, `TorusGeometry`, `CapsuleGeometry`,
  `LatheGeometry` (bottles, wheels' rims), and `ExtrudeGeometry` of a `THREE.Shape` for side profiles (a car's
  silhouette extruded to its width, then bevelled, looks far better than stacked boxes).
- Lines and points work too (`THREE.Line`, `THREE.Points`): orbits, axes, function graphs.
- `kit.label(text, {size, color})` gives a text sprite (axis names, values, parts).
- Charts: bars as boxes on a floor grid of lines, a label per bar and per axis, real numbers from what he gave you.
- No `import` lines are needed (THREE comes as the argument). No fetch, no DOM.
- The output tells you if the view threw an error: fix the file and run `holo-file` again (it never shows a broken one).

## Rules

- When he asks by voice, run it and answer in one short line ("Ahí lo tiene, señor"); the view speaks for itself.
- Never say it's on screen unless the output says "Showing".
- He moves it with the mouse: drag to turn, wheel to zoom, double-click to center; "Rayos X" shows the inside.
