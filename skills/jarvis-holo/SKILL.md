---
name: jarvis-holo
description: >
  Use when the user asks to SEE something in 3D: a hologram, projection, 3D model, 3D drawing or 3D chart, Iron Man
  style, in Spanish or English. Examples: "haceme un holograma de un Toyota Corolla", "hacé una proyección de un
  Corolla", "mostrame en 3D el motor de un auto", "dibujame un átomo en 3D", "un gráfico 3D de mis gastos",
  "hacé el modelo del DeLorean", "modelame un Ferrari", "una maqueta de la torre Eiffel",
  "make me a hologram of a Boeing 747", "show me the solar system in 3D". It appears in the panel's Holo view,
  glowing in the orb's color, and he turns it with the mouse.
---

# Holograms (For Real J.A.R.V.I.S.)

```
powershell -NoProfile -ExecutionPolicy Bypass -File "{{JARVIS_HOME}}\skills\jarvis-pc\pc.ps1" holo '<thing in English>'
powershell -NoProfile -ExecutionPolicy Bypass -File "{{JARVIS_HOME}}\skills\jarvis-pc\pc.ps1" holo-file '<path\scene.js>' '<Title>'
```

Both open the panel's Holo tab by themselves and answer in one line with what the view REALLY showed.

## The steps (always all of them, in this order)

When the orb hands you a `[HOLOGRAM TASK]` it already told him "I'll let you know when it's ready" and he is doing
something else: take the time to get it right. If he asked you directly (chat, WhatsApp) and you see it will take
more than a few seconds, tell him first in one line, in his language: "Empiezo el modelado, señor. Le aviso cuando
esté listo." / "Starting the model, sir. I'll let you know when it's ready."

1. **Understand it.** What exactly (brand, model, generation, year; or the data for a chart) and its real size:
   length, width, height (a car's wheelbase and tire sizes too). Look them up; don't guess.
2. **Real model first** (anything that exists: cars, planes, phones, buildings, animals, organs, the Iron Man suit):
   `holo '<english words>'`. Brand + model + generation: "toyota corolla e210", "boeing 747", "iphone 15 pro",
   "human heart anatomy". Never Spanish words in the query.
3. **Check it is the right thing.** Read the name in the output: "Toyota Corolla 2020" for a Corolla is right; a
   Camry, a low-poly toy, or another generation than the one he named is not. Then run `holo` again with other
   words (the generation's code, the year, "realistic"), up to 3 tries in total.
   - "could NOT show ... marked broken": run the same `holo` again, the next model is tried.
   - "Sketchfab isn't set up" or nothing right after 3 tries: build it (steps 4 to 7).
4. **Get references before building (never from memory alone).** Search the web for photos of the exact thing:
   a side view, front, rear, top and a 3/4 view, plus a blueprint or dimension drawing if there is one. Download
   them to `{{JARVIS_HOME}}\data\holo\refs\<name>\` (`Invoke-WebRequest <url> -OutFile <file>`) and LOOK at each one.
   Write down, in meters from the real size: where each axle/part sits along the length, the height of the
   silhouette at ~15 points front to back (nose, hood, windshield base, roof peak, where the roof ends, deck, tail),
   the width seen from above, and its signature details (for a car: grille shape, lights, the lines on the side,
   intakes, wing, exhausts; for a plane: wings, engines, tail).
5. **Build it from those numbers** with the kit (below), write it to `{{JARVIS_HOME}}\data\holo\drafts\<name>.js`
   and run `holo-file`. Shape first: one smooth main body (`kit.loft` with your silhouette heights, or `kit.car` for an
   ordinary car), then the big volumes that stick out (fenders, haunches, engine pods, wings) as their own lofts,
   then the signature details drawn ON the body with `kit.onSurface`. Never a pile of boxes.
6. **Compare and fix: at least 2 rounds, up to 4.** Run `holo-snap`: it saves flat side, front, rear and top
   pictures (like a blueprint), a 3/4 one, and photo-like ones taken from where a person would stand
   (`photo-front`, `photo-front34`, `photo-rear34`, `photo-side`). Get real photos from those same angles (front,
   front 3/4, rear 3/4, side) and look at each pair: every angle shows mistakes the others hide (the side shows the
   silhouette, the front shows widths and where the lights sit, the rear 3/4 shows the tail). List what is
   off (a roof too high, the cabin too far back, wheels too small, a missing intake, a part floating or below the
   ground). Fix those numbers, `holo-file` again, `holo-snap` again. Stop when the side and top views match the
   photos' proportions and every signature detail is there.
   If `holo-file` says the view had an error, fix the file and run it again.
7. **Tell him**, in the language he asked in, in ONE short sentence: "Listo, señor: el Toyota Corolla ya está en el
   holograma." / "Done, sir: the Toyota Corolla hologram is ready." Name the author when it is a Sketchfab model.
   Never say it's on screen unless an output said "Showing". If nothing worked, say so in one line and why.

Worked example of steps 4 to 6 (a hypercar from its real silhouette, fenders, C-line, grille, lights, longtail):
`{{JARVIS_HOME}}\skills\jarvis-holo\examples\bugatti-chiron-super-sport.js`. Read it before your first build.

## The kit (for `holo-file`)

```js
export default function build(THREE, kit) {
  const g = new THREE.Group();
  // Toyota Corolla sedan (E210): real measurements in meters
  g.add(kit.car({ style: "sedan", length: 4.63, width: 1.78, height: 1.435, wheelbase: 2.70, wheel: 0.66 }));
  const label = kit.label("Toyota Corolla", { size: 0.25 }); label.position.set(0, 1.9, 0); g.add(label);
  return g;
}
```

- `kit.car({style, length, width, height, wheelbase, wheel, ground, front, tire, spokes, rim})`: a whole car with a
  smooth body, windows, doors, lights, grille, mirrors and wheels with rims and brakes. style: `sedan`,
  `hatchback`, `suv`, `coupe` (`sports`, front engine), `supercar` (`hypercar`, mid engine: Ferrari, Lamborghini,
  Bugatti), `pickup`, `wagon`, `van`. Add the car's signature lines yourself: `car.userData.onBody(x, y, side)`
  gives the point on the body there, so a `THREE.Line` through those points hugs it (a Bugatti's C-line, stripes, vents). `wheel` = tire diameter (a 205/55 R16 is 0.63 m),
  `ground` = clearance, `front` = bumper to front axle. Front is +x, y is up.
- `kit.loft([{x, bottom, top, width, round, pinch}, ...])`: a smooth body through cross-sections along x (a plane's
  fuselage, a boat, a rocket, a bottle). `round` 2 = oval, 4+ = boxy; `pinch` < 1 narrows the top.
- `kit.wheel(diameter, width, {spokes, rim})` (rim = the real rim diameter in metres: 20" = 0.508), `kit.curve([[t, v], ...])` (a smooth function for your own shapes),
  `kit.label(text, {size, color})` (text for axes, values, parts).
- Only shapes matter: every mesh glows as a hologram in the orb's color, so skip materials and lights.
  `mesh.userData.color = "#ff8a3d"` tints a part (highlight, a second series); `mesh.userData.edges = false` drops
  its outlines (curved surfaces look cleaner without them). Lines and points glow too (orbits, axes, graphs).
- Any units: it is centered, scaled and stood on the pedestal for you. `g.userData.update = (t) => {...}` runs
  every frame (planets orbiting, a rotor spinning). No `import` lines, no fetch, no DOM.
- `kit.onSurface(group, x, y, side)`: the point on the outside of what you built at (x, y), seen from +z (side 1) or
  -z (-1). Put lines, tubes and small parts there so they hug the body (`THREE.TubeGeometry` for a glowing line).
- `kit.onEnd(group, y, z, end)`: the same from the front (end 1, +x) or the back (-1): headlights, grille, intakes,
  tail lights.
- Charts: bars as boxes on a floor grid of lines, a label per bar and per axis, real numbers from what he gave you.

## Modeling rules (what makes it look real instead of a toy)

- Few points, well spread: 5 to 8 keys per profile, never two keys closer than ~5 % of the length with a big
  height jump between them. `kit.curve` is a monotone spline: it never overshoots, so a bend appears only where
  you put a key; a sudden drop means your keys are too close or too far apart in height.
- Curves change gently: the nose of a car falls in a soft arc over its first ~15 % (front edge ~0.35-0.45 m up),
  never a cliff. Big volumes (fenders, haunches) grow out of the body and melt back into it: their profile starts
  at the height of the surface they come from, not from zero.
- One smooth main body plus overlapping volumes beats many small parts. Model a volume a bit beyond where it
  shows and let the main body hide the rest.
- Keep it symmetric: build one side's details and mirror them with `side = 1 / -1`.
- Check the flat side and top `holo-snap` pictures first: if the silhouette is right, the rest follows.
- Compare the side picture with a real side photo at the same scale: line up both wheel centers and the ground,
  then check, from front to back, nose height, hood/fender line, windshield base, roof peak, deck or haunches,
  tail. Measure heights in wheel diameters (it works on any photo). A 3/4 photo makes the near end and the roof
  look bigger: trust the wheel centers, the sills and the arches more than the far edges.
- A volume shows only where it pokes out of the body: if a fender or haunch is lower than the body around it, the
  side view never sees it. Give it real heights (in meters) above the body where the real car has a shoulder.
- Ends of overlapping volumes: taper them (narrower and lower) inside the body, or their flat end shows as a box.
- Wheels: use the real rim size (`rim`); a thick tire with a small rim is what makes a car look like a toy.

## Rules

- ONLY the Holo view, through `pc.ps1 holo` / `holo-file`. Never write an HTML page, a three.js file of your own
  or anything else, and never open the browser for it: that is not a hologram and he can't keep it.
- Tokens cost him: a real Sketchfab model is the cheap path (one `holo`, no pictures, no compare rounds). Build and
  compare only when no real model fits, and stop at 2 rounds.
- When he asks by voice, run it and answer in one short line; the view speaks for itself.
- `holo-snap` pictures are for you to look at; never send them to him unless he asks.
- He moves it with the mouse: drag to turn, wheel to zoom, double-click to center; "Rayos X" shows the inside.
- The Sketchfab token goes in `{{JARVIS_HOME}}\data\settings.json` as `"sketchfab_token"` (free: sketchfab.com >
  Settings > Password & API). If it's missing, tell him once in a line, and build it meanwhile.
