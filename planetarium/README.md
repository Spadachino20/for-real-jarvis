# Tonight's sky

An interactive planetarium with a guided tour of the night. Open `index.html` in a browser; there is no build step or server.

- Drag to look around, scroll or pinch to zoom, tap a star or planet. Arrow keys and `+`/`-` work too.
- The tour is computed for the chosen place and date: each stop moves the clock to when the object is well placed.
- "Red light" preserves night vision. "Read aloud" uses the browser's speech voice.

Planet, Moon and Sun positions come from [Astronomy Engine](https://github.com/cosinekitty/astronomy); stars and constellations from [d3-celestial](https://github.com/ofrohn/d3-celestial). Licences are in `NOTICE.md`. The Milky Way glow is illustrative, and atmospheric refraction is ignored for stars.
