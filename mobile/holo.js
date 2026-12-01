// The hologram from the PC panel (jarvis/panel.html): nested shells of broken arcs, cyan at rest, orange speaking.
// It draws on whichever canvas.holo is on screen and follows the header orb's state (thinking / listening / speaking).
(function holo() {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let seed = 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const norm = (v) => { const l = Math.hypot(...v); return v.map((x) => x / l); };
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const SH = [0.3, 0.5, 0.68, 0.84, 1, 1.18];
  const arcs = Array.from({ length: 150 }, (_, i) => {
    const ax = norm(i < 90 ? [rnd() * .4 - .2, 1, rnd() * .4 - .2] : [rnd() - .5, rnd() - .5, rnd() - .5]);
    const u = norm(cross(ax, Math.abs(ax[0]) < .9 ? [1, 0, 0] : [0, 1, 0]));
    return { u, v: cross(ax, u), r: SH[Math.floor(rnd() * 6)], s: rnd() * 6.28, len: .3 + rnd() * 2.3,
             sp: (rnd() < .5 ? -1 : 1) * (.2 + rnd()), a: .7 + rnd() * .3, w: [1, 1, 1, 2, 3][Math.floor(rnd() * 5)] };
  });
  const sparks = Array.from({ length: 50 }, () => { const p = norm([rnd() - .5, rnd() - .5, rnd() - .5]), k = .3 + rnd() * .9; return p.map((x) => x * k); });
  let t = 0, lvl = 0, last = 0;
  function frame(now = 0) {
    if (document.hidden) return setTimeout(frame, 500);
    requestAnimationFrame(frame);
    if (now - last < 33) return;  // 30 fps
    const c = [...document.querySelectorAll("canvas.holo")].findLast((x) => x.offsetParent);  // the boot screen sits on top of the chat
    if (!c) return;  // nothing on screen: no drawing, no battery
    last = now;
    const g = c.getContext("2d"), W = c.width, C = W / 2, thick = Math.min(3, Math.max(1, 200 / c.clientWidth));  // small on screen: thicker lines
    const st = (document.getElementById("orb")?.className || "").replace("orb", "").trim() || "idle";
    const alive = st === "speaking" || st === "listening";
    lvl += ((alive ? .55 + .35 * Math.sin(t * 2.2) : st === "thinking" ? .25 : 0) - lvl) * .06;
    t += still ? 0 : .033;
    const col = getComputedStyle(document.documentElement).getPropertyValue(st === "speaking" ? "--speak" : "--cyan").trim() || "#38e1ff";
    const R = W * .3 * (1 + .08 * lvl), ay = t * .35, tx = .38 + .1 * Math.sin(t * .2), cy = Math.cos(ay), sy = Math.sin(ay), cx = Math.cos(tx), sx = Math.sin(tx);
    const view = (p) => { const x = p[0] * cy + p[2] * sy, z0 = -p[0] * sy + p[2] * cy; return [C + R * x, C + R * (p[1] * cx - z0 * sx), Math.min(1, Math.max(0, ((p[1] * sx + z0 * cx) / 1.2 + 1) / 2))]; };
    g.clearRect(0, 0, W, W);
    const core = g.createRadialGradient(C, C, 0, C, C, R * (.45 + .15 * lvl));
    core.addColorStop(0, col); core.addColorStop(.35, col + "66"); core.addColorStop(1, col + "00");
    g.globalCompositeOperation = "lighter"; g.fillStyle = core; g.beginPath(); g.arc(C, C, R * (.45 + .15 * lvl), 0, 7); g.fill();
    g.strokeStyle = col; g.fillStyle = col; g.lineCap = "round";  // glow from a wide faint stroke under each line (shadowBlur is too heavy)
    for (const a of arcs) {
      const grow = a.r * (1 + lvl * .12 * Math.sin(a.s * 5 + t * 1.5));
      let d = 0; g.beginPath();
      for (let k = 0; k <= 12; k++) {
        const ang = a.s + a.sp * t * 1.2 + a.len * k / 12, cs = Math.cos(ang), sn = Math.sin(ang);
        const [x, y, z] = view([0, 1, 2].map((j) => grow * (cs * a.u[j] + sn * a.v[j])));
        k ? g.lineTo(x, y) : g.moveTo(x, y); d += z;
      }
      const alpha = a.a * (.08 + .92 * Math.pow(d / 13, 1.3));
      g.globalAlpha = alpha * .18; g.lineWidth = (a.w * 1.2 + 6) * thick; g.stroke();
      g.globalAlpha = alpha; g.lineWidth = a.w * 1.2 * thick; g.stroke();
    }
    for (const p of sparks) { const [x, y, z] = view(p.map((v) => v * (1 + lvl * .2))); g.globalAlpha = .2 + .8 * z; g.fillRect(x - 1.2 * thick, y - 1.2 * thick, 2.4 * thick, 2.4 * thick); }
    g.globalAlpha = 1; g.globalCompositeOperation = "source-over";
  }
  requestAnimationFrame(frame);
})();
