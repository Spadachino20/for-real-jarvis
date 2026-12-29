'use strict';
const A = Astronomy, D2R = Math.PI / 180, R2D = 180 / Math.PI;
const $ = id => document.getElementById(id);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

// name, latitude, longitude, IANA time zone
const PLACES = [
  ['Santa Cruz de la Sierra', -17.78, -63.18, 'America/La_Paz'],
  ['La Paz', -16.5, -68.15, 'America/La_Paz'],
  ['Buenos Aires', -34.6, -58.38, 'America/Argentina/Buenos_Aires'],
  ['Santiago', -33.45, -70.67, 'America/Santiago'],
  ['São Paulo', -23.55, -46.63, 'America/Sao_Paulo'],
  ['Lima', -12.05, -77.04, 'America/Lima'],
  ['Bogotá', 4.71, -74.07, 'America/Bogota'],
  ['Mexico City', 19.43, -99.13, 'America/Mexico_City'],
  ['New York', 40.71, -74.01, 'America/New_York'],
  ['Los Angeles', 34.05, -118.24, 'America/Los_Angeles'],
  ['Madrid', 40.42, -3.7, 'Europe/Madrid'],
  ['London', 51.51, -0.13, 'Europe/London'],
  ['Cairo', 30.04, 31.24, 'Africa/Cairo'],
  ['Cape Town', -33.92, 18.42, 'Africa/Johannesburg'],
  ['Delhi', 28.61, 77.21, 'Asia/Kolkata'],
  ['Tokyo', 35.68, 139.69, 'Asia/Tokyo'],
  ['Sydney', -33.87, 151.21, 'Australia/Sydney'],
];

// J2000 right ascension and declination in degrees
const SHOWPIECES = [
  { name: 'Andromeda Galaxy', ra: 10.68, dec: 41.27, text: 'A faint oval smudge. It is a whole galaxy about 2.5 million light-years away, the farthest thing most people can see without a telescope. Binoculars help, and so does looking slightly to one side of it.' },
  { name: 'Pleiades', ra: 56.75, dec: 24.12, text: 'A tight knot of blue stars, also called the Seven Sisters. Count how many you can see; six is typical. They are young stars, about 100 million years old, still travelling together.' },
  { name: 'Orion', ra: 84, dec: -1, text: 'Find the three stars in a row: Orion\'s belt. Orange Betelgeuse sits on one side and blue-white Rigel on the other. South of the equator the hunter appears upside down compared with northern star books.' },
  { name: 'Orion Nebula', ra: 83.82, dec: -5.39, text: 'The fuzzy "star" in the sword hanging from the belt is a cloud of gas where new stars are forming, about 1,300 light-years away. Binoculars show its glow.' },
  { name: 'Sirius', ra: 101.29, dec: -16.72, text: 'The brightest star of the night, only 8.6 light-years away. Follow Orion\'s belt in a line and you land on it. Low down it flashes colours as our air bends its light.' },
  { name: 'Canopus', ra: 95.99, dec: -52.7, text: 'The second brightest star, a supergiant about 300 light-years away. Spacecraft have long used it as a navigation reference. Much of Europe and the United States never sees it.' },
  { name: 'Large Magellanic Cloud', ra: 80.89, dec: -69.76, text: 'A detached-looking patch of Milky Way that is really a neighbouring galaxy, about 160,000 light-years away. It needs a dark sky, and moonlight hides it easily.' },
  { name: 'Praesepe (Beehive)', ra: 130.1, dec: 19.67, text: 'A misty spot in faint Cancer that binoculars turn into a swarm of dozens of stars.' },
  { name: 'Southern Cross', ra: 187, dec: -60, text: 'Four stars in a small kite shape. Extend its long arm about four and a half times and you are near the south celestial pole, which has no bright star to mark it.' },
  { name: 'Vega', ra: 279.23, dec: 38.78, text: 'A sharp blue-white star and one corner of the Summer Triangle of northern skies.' },
  { name: 'Polaris', ra: 37.95, dec: 89.26, text: 'The North Star barely moves all night. Its height above the horizon equals your latitude.' },
  { name: 'Antares', ra: 247.35, dec: -26.43, text: 'The red heart of Scorpius, a supergiant hundreds of times wider than the Sun.' },
];
const PLANETS = {
  Mercury: ['#c9c2b8', 'The closest planet to the Sun, visible only briefly in twilight.'],
  Venus: ['#fff3d6', 'The brightest point of light in the sky after the Moon. A small telescope shows it has phases.'],
  Mars: ['#ff8a5c', 'Its orange colour comes from iron oxide dust. It shines steadily while stars twinkle.'],
  Jupiter: ['#f5dcae', 'The giant of the solar system. Steady binoculars show up to four of its moons as tiny dots in a line.'],
  Saturn: ['#e8d08a', 'A calm yellowish light. Any telescope magnifying about 30 times shows the rings. They are tilted only slightly toward us around now, so they look narrow.'],
};

const DIR = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
const dirName = az => DIR[Math.round(az / 45) % 8];

const vec = (ra, dec) => [Math.cos(dec * D2R) * Math.cos(ra * D2R), Math.cos(dec * D2R) * Math.sin(ra * D2R), Math.sin(dec * D2R)];
const stars = SKY.stars.map(([ra, dec, mag, bv, name]) => ({ v: vec(ra, dec), mag, name,
  color: bv < 0 ? '#b8ccff' : bv < 0.4 ? '#e4ebff' : bv < 0.8 ? '#fff6e4' : bv < 1.3 ? '#ffdfae' : '#ffc091' }));
const lines = Object.values(SKY.lines).flat().map(s => s.map(([ra, dec]) => vec(ra, dec)));
const cons = SKY.cons.map(([id, name, ra, dec]) => ({ name, v: vec(ra, dec) }));
// Milky Way: soft patches along the galactic equator (illustrative brightness)
const milky = [];
{
  const rot = A.Rotation_GAL_EQJ();
  for (let l = 0; l < 360; l += 4) for (const b of [-4, 3]) {
    const c = Math.cos(b * D2R), g = new A.Vector(c * Math.cos(l * D2R), c * Math.sin(l * D2R), Math.sin(b * D2R), A.MakeTime(new Date()));
    const e = A.RotateVector(rot, g);
    milky.push({ v: [e.x, e.y, e.z], size: 7 + 5 * Math.max(0, Math.cos(l * D2R)), a: 0.022 + 0.03 * Math.max(0, Math.cos(l * D2R)) });
  }
}

const S = { place: 0, lat: 0, lon: 0, tz: 'UTC', start: 0, end: 0, time: 0, az: 0, alt: 35, fov: 110, lines: true,
  tour: [], at: -1, mark: null, playing: false, voice: false };
let observer, rot, hits = [], anim = null;

/* ---------- time and place ---------- */
function zoneOffset(ms, tz) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', second: 'numeric' })
    .formatToParts(ms).map(x => [x.type, +x.value]));
  return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - Math.floor(ms / 1000) * 1000;
}
// UTC instant of local noon on a yyyy-mm-dd date
function noon(date) {
  const guess = Date.parse(date + 'T12:00:00Z');
  if (S.tz === null) return guess - S.lon / 15 * 3600e3;
  return guess - zoneOffset(guess - zoneOffset(guess, S.tz), S.tz);
}
function localDate(ms) {
  const off = S.tz === null ? S.lon / 15 * 3600e3 : zoneOffset(ms, S.tz);
  return new Date(ms + off).toISOString();
}
// Before 6 a.m. we are still in the previous evening's night
const tonight = () => localDate(Date.now() - 6 * 3600e3).slice(0, 10);
const clock = ms => localDate(ms).slice(11, 16);

const sunAlt = ms => horizontalBody('Sun', ms).alt;
function horizontalBody(body, ms) {
  const t = A.MakeTime(new Date(ms));
  const e = A.Equator(body, t, observer, true, true);
  const h = A.Horizon(t, observer, e.ra, e.dec);
  return { alt: h.altitude, az: h.azimuth };
}
function horizontalVec(v, ms) {
  const t = A.MakeTime(new Date(ms));
  const h = A.RotateVector(A.Rotation_EQJ_HOR(t, observer), new A.Vector(v[0], v[1], v[2], t));
  return { alt: Math.asin(clamp(h.z, -1, 1)) * R2D, az: (Math.atan2(-h.y, h.x) * R2D + 360) % 360 };
}
const where = (target, ms) => target.body ? horizontalBody(target.body, ms) : horizontalVec(target.v, ms);

function setNight(date) {
  observer = new A.Observer(S.lat, S.lon, 0);
  $('date').value = date;
  const from = new Date(noon(date));
  const set = A.SearchRiseSet('Sun', observer, -1, from, 1);
  const rise = set && A.SearchRiseSet('Sun', observer, +1, set, 1);
  // Polar day or night: fall back to 18:00 to 06:00
  S.polar = !(set && rise);
  S.start = set && rise ? +set.date : +from + 6 * 3600e3;
  S.end = set && rise ? +rise.date : +from + 18 * 3600e3;
  const now = Date.now();
  S.time = now > S.start && now < S.end ? now : Math.min(S.start + 2 * 3600e3, (S.start + S.end) / 2);
  S.at = -1; S.mark = null;
  buildTour();
  showStop();
  update();
}

function setPlace(i) {
  S.place = i;
  const p = PLACES[i];
  $('custom').hidden = !!p;
  if (p) [, S.lat, S.lon, S.tz] = p;
  else { S.lat = clamp(+$('lat').value || 0, -89, 89); S.lon = clamp(+$('lon').value || 0, -180, 180); S.tz = null; }
  $('place').value = i;
}

/* ---------- tour ---------- */
function moonPhase(ms) {
  const d = new Date(ms), angle = A.MoonPhase(d), lit = A.Illumination('Moon', d).phase_fraction;
  const name = lit > 0.985 ? 'full' : lit < 0.02 ? 'new' : Math.abs(angle - 90) < 8 ? 'at first quarter' : Math.abs(angle - 270) < 8 ? 'at last quarter'
    : (angle < 180 ? 'a waxing ' : 'a waning ') + (lit > 0.5 ? 'gibbous' : 'crescent');
  return { lit, name };
}

function buildTour() {
  const candidates = [
    { name: 'The Moon', body: 'Moon', sunLimit: -3 },
    ...Object.keys(PLANETS).map(n => ({ name: n, body: n, sunLimit: n === 'Mercury' || n === 'Venus' ? -5 : -8, text: PLANETS[n][1] })),
    ...SHOWPIECES.map(s => ({ ...s, v: vec(s.ra, s.dec), sunLimit: -12 })),
  ];
  const found = [];
  for (const c of candidates) {
    const samples = [];
    for (let t = S.start; t <= S.end; t += 10 * 60e3) if (sunAlt(t) < c.sunLimit) samples.push({ t, ...where(c, t) });
    const best = Math.max(...samples.map(s => s.alt));
    const min = c.body === 'Mercury' ? 7 : 15;
    if (!(best >= min)) continue;
    // Visit each target the first time it is comfortably high
    found.push({ ...c, time: samples.find(s => s.alt >= Math.max(min, Math.min(28, best * 0.75))).t });
  }
  found.sort((a, b) => a.time - b.time);
  const moon = moonPhase(S.start + 4 * 3600e3);
  for (const f of found) if (f.body === 'Moon') {
    const p = moonPhase(f.time);
    f.text = `The Moon is ${p.name}, ${Math.round(p.lit * 100)}% lit. ` + (p.lit > 0.9
      ? 'The dark patches are old lava plains, and the long bright rays spread from the crater Tycho near its southern edge. Its glare will wash out faint galaxies and the Milky Way tonight.'
      : 'Look along the line between day and night, where long shadows make craters stand out in binoculars.');
  }
  const meteors = (() => { const md = $('date').value.slice(5); return S.lat > 20 && md >= '12-17' && md <= '12-26'
    ? ' The Ursid meteor shower is also active, radiating from near the Little Dipper.' : ''; })();
  for (const f of found) if (/Galaxy|Nebula|Cloud|Beehive/.test(f.name) && A.Illumination('Moon', new Date(f.time)).phase_fraction > 0.6 && where({ body: 'Moon' }, f.time).alt > 0)
    f.text += ' The bright Moon makes it harder to see right now.';
  S.tour = [{ name: 'Your night', time: S.start + 50 * 60e3, overview: true,
    text: `${S.polar ? 'The Sun does not set and rise here on this date, so this covers 18:00 to 06:00.' : `Sunset is at ${clock(S.start)} and sunrise at ${clock(S.end)}.`} The Moon is ${moon.name}. This tour has ${found.length} stops in the order they are best placed, moving the clock forward as it goes. Give your eyes 15 minutes away from screens, or switch on Red light.${meteors}` },
    ...found];
}

function describe(stop) {
  if (stop.overview) return `${localDate(stop.time).slice(0, 10)}, ${clock(stop.time)}`;
  const h = where(stop, stop.time);
  const height = h.alt > 65 ? 'almost overhead' : h.alt > 35 ? 'high' : 'fairly low';
  let extra = '';
  if (stop.body && stop.body !== 'Moon') extra = `, magnitude ${A.Illumination(stop.body, new Date(stop.time)).mag.toFixed(1)}`;
  return `${clock(stop.time)}: look ${dirName(h.az)}, ${height} (${Math.round(h.alt)}° up${extra})`;
}

function showStop() {
  const i = S.at, stop = S.tour[Math.max(i, 0)];
  $('step').textContent = i < 1 ? 'Guided tour' : `Stop ${i} of ${S.tour.length - 1}`;
  $('title').textContent = stop.name;
  $('where').textContent = describe(stop);
  $('text').textContent = stop.text;
  $('next').textContent = i < 1 ? 'Start tour' : i === S.tour.length - 1 ? 'Start again' : 'Next stop';
  $('prev').disabled = i <= 0;
  $('next').disabled = S.tour.length < 2;
}

function goto(i) {
  S.at = i; S.playing = false; $('play').setAttribute('aria-pressed', false);
  const stop = S.tour[i];
  showStop();
  S.mark = stop.overview ? null : stop;
  const h = stop.overview ? { az: S.lat < 0 ? 0 : 180, alt: 35 } : where(stop, stop.time);
  fly(h.az, stop.overview ? 35 : clamp(h.alt, 8, 80), stop.overview ? 115 : 70, stop.time);
  speak();
}

function speak() {
  if (!window.speechSynthesis) return;
  speechSynthesis.cancel();
  if (S.voice) speechSynthesis.speak(new SpeechSynthesisUtterance(`${$('title').textContent}. ${$('text').textContent}`));
}

function fly(az, alt, fov, time) {
  const from = { az: S.az, alt: S.alt, fov: S.fov, time: S.time };
  const turn = ((az - from.az + 540) % 360) - 180, t0 = performance.now(), ms = still ? 1 : 1800;
  anim = now => {
    const k = clamp((now - t0) / ms, 0, 1), e = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
    S.az = (from.az + turn * e + 360) % 360;
    S.alt = from.alt + (alt - from.alt) * e;
    S.fov = from.fov + (fov - from.fov) * e;
    S.time = from.time + (time - from.time) * e;
    if (k === 1) anim = null;
    update();
  };
  requestAnimationFrame(frame);
}

/* ---------- drawing ---------- */
const canvas = $('sky'), ctx = canvas.getContext('2d');
let W, H, F, cx, cy, basis;

function resize() {
  const dpr = devicePixelRatio || 1;
  W = innerWidth; H = innerHeight;
  canvas.width = W * dpr; canvas.height = H * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  update();
}

// horizontal coordinates: x north, y west, z up
const hvec = (az, alt) => [Math.cos(alt * D2R) * Math.cos(az * D2R), -Math.cos(alt * D2R) * Math.sin(az * D2R), Math.sin(alt * D2R)];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
function project(h) {
  const z = dot(h, basis.fwd);
  if (z < -0.6) return null; // far behind the viewer
  const k = 2 * F / (1 + z);
  return [cx + k * dot(h, basis.right), cy - k * dot(h, basis.up)];
}
function toHor(v) {
  const m = rot.rot;
  return [m[0][0] * v[0] + m[1][0] * v[1] + m[2][0] * v[2], m[0][1] * v[0] + m[1][1] * v[1] + m[2][1] * v[2], m[0][2] * v[0] + m[1][2] * v[1] + m[2][2] * v[2]];
}
const onScreen = p => p && p[0] > -40 && p[0] < W + 40 && p[1] > -40 && p[1] < H + 40;
const mix = (a, b, k) => `rgb(${a.map((x, i) => Math.round(x + (b[i] - x) * k))})`;

function label(text, x, y, color, size = 12) {
  ctx.font = `${size}px 'Atkinson Hyperlegible', sans-serif`;
  ctx.fillStyle = color;
  ctx.fillText(text, x, y);
}
function disc(x, y, r, color) {
  ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.fillStyle = color; ctx.fill();
}

function drawMoon(p, ms) {
  const r = Math.max(9, F * 0.013), lit = A.Illumination('Moon', new Date(ms)).phase_fraction;
  // point the bright limb towards the Sun along the great circle
  const unit = body => { const h = horizontalBody(body, ms); return hvec(h.az, h.alt); };
  const m = unit('Moon'), s = unit('Sun'), k = dot(m, s);
  const near = m.map((x, i) => x + 0.01 * (s[i] - k * x)), len = Math.hypot(...near);
  const q = project(near.map(x => x / len)) || [p[0] + 1, p[1]];
  const glow = ctx.createRadialGradient(p[0], p[1], r, p[0], p[1], r * 6);
  glow.addColorStop(0, `rgba(220,228,255,${0.35 * lit})`); glow.addColorStop(1, 'rgba(220,228,255,0)');
  disc(p[0], p[1], r * 6, glow);
  ctx.save(); ctx.translate(...p); ctx.rotate(Math.atan2(q[1] - p[1], q[0] - p[0]));
  disc(0, 0, r, '#3a3f52');
  ctx.beginPath();
  ctx.arc(0, 0, r, -Math.PI / 2, Math.PI / 2);
  ctx.ellipse(0, 0, r * Math.abs(2 * lit - 1), r, 0, Math.PI / 2, -Math.PI / 2, lit < 0.5);
  ctx.fillStyle = '#f4f1e6'; ctx.fill();
  ctx.restore();
}

function draw() {
  const ms = S.time, t = A.MakeTime(new Date(ms));
  rot = A.Rotation_EQJ_HOR(t, observer);
  const view = Math.abs(S.alt) < 0.5 ? 0.5 : S.alt;
  const fwd = hvec(S.az, view), right = hvec(S.az + 90, 0), up = hvec(S.az, view + 90);
  basis = { fwd, right, up };
  cx = W / 2; cy = W <= 820 && !$('tour').hidden ? H * 0.27 : H / 2; // keep the target above the phone tour card
  F = Math.max(W, H) / (4 * Math.tan(S.fov * D2R / 4));
  hits = [];

  const sun = horizontalBody('Sun', ms), moon = horizontalBody('Moon', ms);
  // Red light mode never paints a bright daytime sky
  const day = document.documentElement.classList.contains('red') ? 0 : clamp((sun.alt + 14) / 14, 0, 1);
  const wash = moon.alt > 0 ? A.Illumination('Moon', new Date(ms)).phase_fraction * clamp(moon.alt / 30, 0, 1) : 0;
  ctx.fillStyle = mix([7 + 11 * wash, 11 + 16 * wash, 24 + 28 * wash], [96, 142, 200], day);
  ctx.fillRect(0, 0, W, H);
  const limit = (S.fov < 50 ? 5.3 : 5) - 5 * day - 0.8 * wash;

  const faint = (1 - day) * (1 - 0.75 * wash);
  for (const m of milky) {
    const p = project(toHor(m.v)), r = m.size * D2R * F;
    if (!p || p[0] < -r || p[0] > W + r || p[1] < -r || p[1] > H + r) continue;
    const g = ctx.createRadialGradient(p[0], p[1], 0, p[0], p[1], r);
    g.addColorStop(0, `rgba(150,170,230,${m.a * faint * 2})`); g.addColorStop(1, 'rgba(150,170,230,0)');
    disc(p[0], p[1], r, g);
  }

  if (S.lines) {
    ctx.strokeStyle = `rgba(130,160,230,${0.35 * (1 - day)})`; ctx.lineWidth = 1;
    ctx.beginPath();
    for (const line of lines) {
      let prev = null;
      for (const v of line) {
        const p = project(toHor(v));
        if (p && prev && Math.hypot(p[0] - prev[0], p[1] - prev[1]) < W) { ctx.moveTo(...prev); ctx.lineTo(...p); }
        prev = p;
      }
    }
    ctx.stroke();
    ctx.textAlign = 'center';
    for (const c of cons) {
      const p = project(toHor(c.v));
      if (onScreen(p) && day < 0.5) label(c.name, p[0], p[1], 'rgba(150,170,220,.6)', 11);
    }
    ctx.textAlign = 'left';
  }

  const scale = clamp(Math.sqrt(100 / S.fov), 0.8, 1.6);
  for (const s of stars) {
    if (s.mag > limit) continue;
    const h = toHor(s.v), p = project(h);
    if (!onScreen(p)) continue;
    disc(p[0], p[1], Math.max(0.6, (5.6 - s.mag) * 0.56) * scale, s.color);
    if (s.name && h[2] > 0) {
      hits.push({ p, name: s.name, v: s.v, text: `Star, magnitude ${s.mag}.` });
      if (s.mag < 1.6) label(s.name, p[0] + 7, p[1] + 4, '#cdd6f2');
    }
  }

  for (const s of SHOWPIECES) {
    const v = vec(s.ra, s.dec), h = toHor(v), p = project(h);
    if (!onScreen(p) || h[2] < 0 || day > 0.5) continue;
    if (/Galaxy|Nebula|Cloud|Beehive|Pleiades/.test(s.name)) {
      ctx.beginPath(); ctx.ellipse(p[0], p[1], 8, 5, -0.5, 0, 7); ctx.strokeStyle = 'rgba(190,205,255,.75)'; ctx.stroke();
      label(s.name, p[0] + 11, p[1] - 6, '#aebbe6', 11);
    }
    hits.push({ p, name: s.name, v, text: s.text });
  }

  for (const [name, [color, text]] of Object.entries(PLANETS)) {
    const h = horizontalBody(name, ms), p = project(hvec(h.az, h.alt));
    if (!onScreen(p)) continue;
    const mag = A.Illumination(name, new Date(ms)).mag;
    disc(p[0], p[1], clamp(4.5 - mag * 0.7, 3, 7) * scale, color);
    label(name, p[0] + 10, p[1] + 4, color, 14);
    if (h.alt > 0) hits.push({ p, name, body: name, text });
  }

  const mp = project(hvec(moon.az, moon.alt));
  if (onScreen(mp)) {
    drawMoon(mp, ms);
    label('Moon', mp[0] + Math.max(9, F * 0.013) + 6, mp[1] + 4, '#f4f1e6', 14);
    if (moon.alt > 0) hits.push({ p: mp, name: 'The Moon', body: 'Moon', text: `The Moon is ${moonPhase(ms).name}.` });
  }

  // Ground: in stereographic projection the horizon is a circle of radius 2F/sin(alt)
  const a = view * D2R, R = 2 * F / Math.abs(Math.sin(a)), yc = cy - 2 * F / Math.tan(a);
  ctx.beginPath();
  if (a > 0) ctx.rect(-10, -10, W + 20, H + 20);
  ctx.arc(cx, yc, R, 0, Math.PI * 2);
  ctx.fillStyle = mix([13, 16, 20], [58, 66, 52], day);
  ctx.globalAlpha = 0.95; ctx.fill('evenodd'); ctx.globalAlpha = 1;
  ctx.beginPath(); ctx.arc(cx, yc, R, 0, Math.PI * 2); ctx.strokeStyle = '#4b5878'; ctx.stroke();
  ctx.textAlign = 'center';
  ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'].forEach((d, i) => {
    const p = project(hvec(i * 45, 0));
    if (onScreen(p)) label(d, p[0], p[1] + 20, '#f2b866', i % 2 ? 12 : 17);
  });
  ctx.textAlign = 'left';

  if (S.mark) {
    const h = where(S.mark, ms), p = project(hvec(h.az, h.alt));
    if (p) { ctx.beginPath(); ctx.arc(p[0], p[1], S.mark.name === 'Orion' || S.mark.name === 'Southern Cross' ? Math.max(30, F * 0.17) : 26, 0, 7);
      ctx.strokeStyle = '#f2b866'; ctx.lineWidth = 2; ctx.setLineDash([6, 5]); ctx.stroke(); ctx.setLineDash([]); ctx.lineWidth = 1; }
  }
}

let queued = false;
function update() {
  if (!observer || queued) return;
  queued = true;
  requestAnimationFrame(() => {
    queued = false;
    draw();
    const name = PLACES[S.place] ? PLACES[S.place][0] : `${S.lat.toFixed(2)}°, ${S.lon.toFixed(2)}°`;
    const sun = sunAlt(S.time);
    $('when').textContent = `${name}, ${localDate(S.time).slice(0, 10)} ${clock(S.time)}${S.tz === null ? ' (approx. local time)' : ''}. ${sun > 0 ? 'Daytime' : sun > -12 ? 'Twilight' : 'Night'}, facing ${dirName(S.az)}.`;
    $('time').value = Math.round((S.time - S.start) / (S.end - S.start) * 1000);
  });
}

let last = 0;
function frame(now) {
  if (anim) anim(now);
  if (S.playing) {
    S.time += (now - (last || now)) * 900; // 15 minutes of sky per second
    if (S.time > S.end) S.time = S.start;
    update();
  }
  last = now;
  if (anim || S.playing) requestAnimationFrame(frame); else last = 0;
}

/* ---------- input ---------- */
const pointers = new Map();
let moved = 0;
function look(dx, dy) {
  anim = null;
  S.az = (S.az - dx + 360) % 360;
  S.alt = clamp(S.alt + dy, -10, 89);
  update();
}
function zoom(k) { anim = null; S.fov = clamp(S.fov * k, 30, 140); update(); }

canvas.addEventListener('pointerdown', e => { canvas.setPointerCapture(e.pointerId); pointers.set(e.pointerId, [e.clientX, e.clientY]); moved = 0; });
canvas.addEventListener('pointermove', e => {
  const old = pointers.get(e.pointerId);
  if (!old) return;
  const cur = [e.clientX, e.clientY];
  moved += Math.hypot(cur[0] - old[0], cur[1] - old[1]);
  if (pointers.size === 2) {
    const other = [...pointers].find(([id]) => id !== e.pointerId)[1];
    zoom(Math.hypot(old[0] - other[0], old[1] - other[1]) / Math.max(1, Math.hypot(cur[0] - other[0], cur[1] - other[1])));
  } else look((cur[0] - old[0]) * R2D / F, (cur[1] - old[1]) * R2D / F);
  pointers.set(e.pointerId, cur);
});
canvas.addEventListener('pointercancel', e => pointers.delete(e.pointerId));
canvas.addEventListener('pointerup', e => {
  pointers.delete(e.pointerId);
  if (moved > 8) return;
  const near = hits.map(h => [Math.hypot(h.p[0] - e.clientX, h.p[1] - e.clientY), h]).filter(x => x[0] < 22).sort((a, b) => a[0] - b[0])[0];
  if (!near) return;
  const h = near[1];
  S.mark = h;
  const pos = where(h, S.time);
  $('step').textContent = 'You picked';
  $('title').textContent = h.name;
  $('where').textContent = `${clock(S.time)}: ${dirName(pos.az)}, ${Math.round(pos.alt)}° up`;
  $('text').textContent = h.text;
  openTour(true);
  update();
});
canvas.addEventListener('wheel', e => { e.preventDefault(); zoom(Math.exp(e.deltaY * 0.001)); }, { passive: false });
canvas.addEventListener('keydown', e => {
  const k = { ArrowLeft: () => look(8, 0), ArrowRight: () => look(-8, 0), ArrowUp: () => look(0, 6), ArrowDown: () => look(0, -6), '+': () => zoom(0.85), '=': () => zoom(0.85), '-': () => zoom(1.18) }[e.key];
  if (k) { e.preventDefault(); k(); }
});

const toggle = (id, on) => $(id).setAttribute('aria-pressed', on);
function openTour(open) { $('tour').hidden = !open; $('reopen').hidden = open; update(); }
$('controls').onsubmit = e => e.preventDefault();
$('place').onchange = () => { setPlace(+$('place').value); setNight($('date').value || tonight()); };
$('lat').onchange = $('lon').onchange = $('place').onchange;
$('date').onchange = () => setNight($('date').value || tonight());
$('time').oninput = () => { anim = null; S.time = S.start + $('time').value / 1000 * (S.end - S.start); update(); };
$('play').onclick = () => { anim = null; S.playing = !S.playing; toggle('play', S.playing); requestAnimationFrame(frame); };
$('now').onclick = () => {
  S.playing = false; toggle('play', false);
  setNight(tonight()); S.time = Date.now(); update();
};
$('lines').onclick = () => { S.lines = !S.lines; toggle('lines', S.lines); update(); };
$('red').onclick = () => { toggle('red', document.documentElement.classList.toggle('red')); update(); };
$('next').onclick = () => goto(S.at < 1 || S.at >= S.tour.length - 1 ? 1 : S.at + 1);
$('prev').onclick = () => goto(Math.max(0, S.at - 1));
$('voice').hidden = !window.speechSynthesis;
$('voice').onclick = () => { S.voice = !S.voice; toggle('voice', S.voice); speak(); };
$('close').onclick = () => { openTour(false); if (window.speechSynthesis) speechSynthesis.cancel(); };
$('reopen').onclick = () => openTour(true);

PLACES.map(p => p[0]).concat('Custom location').forEach((n, i) => $('place').add(new Option(n, i)));
const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
const match = PLACES.findIndex(p => p[3] === zone);
setPlace(match >= 0 ? match : 0);
setNight(tonight());
S.az = S.lat < 0 ? 0 : 180;
addEventListener('resize', resize);
resize();
document.fonts.ready.then(update);
