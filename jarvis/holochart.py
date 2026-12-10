"""Charts as holograms without the agent (0 tokens): the numbers come from what he said or from JARVIS's last answer
("las películas más taquilleras" -> a list with amounts), and a fixed three.js scene draws them (bars and/or a pie).

The agent used to write each chart itself: ~140k tokens, and it didn't see the conversation, so it made up sample data.
"""
from __future__ import annotations

import json
import re

_KINDS = {"pie": re.compile(r"circular|torta|pastel|\bpie\b|dona|donut|queso|porcentaje", re.I),
          "bar": re.compile(r"barras?|\bbars?\b|columnas?|columns?", re.I)}
_NUM = re.compile(r"(?<![\w.,])~?\s*(\d{1,3}(?:[.,]\d{3})+(?![.,]?\d)|\d+(?:[.,]\d+)?)\s*(%|[a-záéíóúñ$€]+(?:\s+(?:de\s+)?[a-záéíóúñ$€]+){0,3})?", re.I)
_UNITS = re.compile(r"^(?:mil millones|millones|mil|billones?|billion|million|thousand|k|m|bn|usd|us\$|\$|€|eur|%|"
                    r"puntos|votos|personas|habitantes|km|kg|toneladas|años|horas|veces)\b", re.I)


def kinds(text: str) -> list[str]:
    """Which charts he asked for: "de barras y uno circular" -> both. Neither said -> bars."""
    found = [k for k in ("bar", "pie") if _KINDS[k].search(text)]
    return found or ["bar"]


def _number(s: str) -> float | None:
    s = s.strip()
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", s):  # 1.234.567 or 1,234,567: thousands
        return float(re.sub(r"[.,]", "", s))
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def _label(s: str) -> str:
    s = re.sub(r"\*\*|__|[*_`#>]", "", s)
    s = re.sub(r"^\s*(?:\d+[.)]|[-•·–])\s*", "", s)       # "1." / "- "
    s = re.sub(r"\((?:[^()]*)\)", "", s)                    # "(2009)"
    s = re.sub(r"[\s:=–—-]+$", "", s.strip())
    return " ".join(s.split())[:40]


def parse(text: str) -> tuple[list[tuple[str, float]], str]:
    """[(label, value)] and the unit, from a list ("1. **Avatar** (2009): ~2.92 mil millones USD", one per line) or
    from a sentence ("enero 10, febrero 25, marzo 7"). Fewer than 2 -> []."""
    items: list[tuple[str, float]] = []
    unit = ""
    for line in text.splitlines():
        if not re.search(r"\d", line):
            continue
        clean = re.sub(r"\((?:[^()]*)\)", "", re.sub(r"^\s*(?:\d+[.)]|[-•·–])\s+", "", line))  # "1. " and "(2009)" out
        m = re.match(r"(.*?)(?::|=|\s[–—-]\s)\s*[~≈]?\s*(?=[$€]?\d)", clean)  # "Avengers: Endgame : ~2.80": the separator before a number
        if m:
            head, tail = m.group(1), clean[m.end():].lstrip("$€")
        else:  # "Avatar 2.92": the last number is the value
            nums = list(_NUM.finditer(clean))
            if not nums:
                continue
            head, tail = clean[:nums[-1].start()], clean[nums[-1].start():]
        name = _label(head)
        m = _NUM.search(tail)
        if not name or not m or not re.search(r"[a-záéíóúñ]", name, re.I):
            continue
        value = _number(m.group(1))
        if value is None:
            continue
        u = (m.group(2) or "").strip()
        u = u if _UNITS.match(u) else ""
        unit = unit or u
        items.append((name, value))
    if len(items) < 2:  # "enero 10, febrero 25 y marzo 7"
        items = []
        for name, num in re.findall(r"([a-záéíóúñ][\w .'áéíóúñ-]{0,30}?)\s*[:=]?\s+(\d[\d.,]*)", text, re.I):
            value, name = _number(num.rstrip(".,")), _label(name)
            if value is not None and name and name.lower() not in ("de", "el", "la", "con", "y", "en"):
                items.append((name, value))
    seen, out = set(), []
    for name, value in items:  # the same name twice: keep the first
        if name.lower() not in seen:
            seen.add(name.lower())
            out.append((name, value))
    return (out[:16], unit) if len(out) >= 2 else ([], "")


def title_of(question: str) -> str:
    """'oye dime cuales son las peliculas mas taquilleras de la historia' -> 'Peliculas mas taquilleras de la historia'."""
    t = re.sub(r"[¿?¡!]", "", question or "").strip()
    t = re.sub(r"^(?:\W*(?:jarvis|oye|che|hey|dime|decime|dame|pasame|mostrame|cu[aá]les?\s+(?:son|es)|qu[eé]\s+(?:son|es)|"
               r"what\s+(?:are|is)|tell me|show me|list|lista(?:me)?|las?|los?|el|the)\b[\s,]*)+", "", t, flags=re.I)
    return (t[:1].upper() + t[1:])[:70] if t else "Gráfico"


_JS = r"""// Built by JARVIS from the numbers in the conversation (jarvis/holochart.py): no agent, no tokens.
export default function build(THREE, kit) {
  const D = __DATA__;
  const g = new THREE.Group(), max = Math.max(...D.items.map((i) => i[1])) || 1, sum = D.items.reduce((a, i) => a + i[1], 0) || 1;
  const fmt = (v) => (Math.abs(v) >= 100 ? Math.round(v).toLocaleString() : (+v.toFixed(2)).toLocaleString());  // the unit goes once, by the axis
  const short = (s) => (s.length > 18 ? s.slice(0, 17) + "…" : s);
  const parts = [];
  if (D.kinds.includes("bar")) {
    const bars = new THREE.Group(), n = D.items.length, w = 0.2, gap = 0.16, H = 1.6, total = n * (w + gap) - gap;
    D.items.forEach(([name, v], i) => {
      const h = Math.max(0.015, (v / max) * H), x = -total / 2 + w / 2 + i * (w + gap);
      const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, w), new THREE.MeshStandardMaterial());
      m.position.set(x, h / 2, 0); bars.add(m);
      const val = kit.label(fmt(v), {size: 0.065}); val.position.set(x, h + 0.07, 0); bars.add(val);
      const lab = kit.label(short(name), {size: 0.06}); lab.position.set(x, -0.07, w * 0.8 + (i % 2) * 0.09); bars.add(lab);
    });
    const pts = [];
    for (let k = 0; k <= 4; k++) { const y = (k / 4) * H; pts.push(new THREE.Vector3(-total / 2 - 0.08, y, -w), new THREE.Vector3(total / 2 + 0.08, y, -w)); }
    pts.push(new THREE.Vector3(-total / 2 - 0.08, 0, -w), new THREE.Vector3(-total / 2 - 0.08, 0, w * 1.5), new THREE.Vector3(total / 2 + 0.08, 0, -w), new THREE.Vector3(total / 2 + 0.08, 0, w * 1.5));
    bars.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial()));
    if (D.unit) { const u = kit.label(D.unit, {size: 0.06}); u.position.set(-total / 2 - 0.1, H + 0.12, -w); bars.add(u); }
    parts.push([bars, total + 0.3]);
  }
  if (D.kinds.includes("pie")) {
    const pie = new THREE.Group(), r = 0.75;
    let a = 0;
    D.items.forEach(([name, v], i) => {
      const len = (v / sum) * Math.PI * 2, mid = a + len / 2, h = 0.1 + 0.06 * (i % 3);
      const s = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, Math.max(3, Math.ceil(len * 24)), 1, false, a, len), new THREE.MeshStandardMaterial());
      s.position.set(Math.sin(mid) * 0.035, h / 2, Math.cos(mid) * 0.035); pie.add(s);
      if (v / sum >= 0.025) {
        const lab = kit.label(`${short(name)} ${Math.round((v / sum) * 100)}%`, {size: 0.06});
        lab.position.set(Math.sin(mid) * (r + 0.32), 0.12 + (i % 2) * 0.08, Math.cos(mid) * (r + 0.32)); pie.add(lab);
      }
      a += len;
    });
    parts.push([pie, 2 * r + 0.9]);
  }
  const width = parts.reduce((s, p) => s + p[1], 0) + 0.4 * (parts.length - 1);
  let x = -width / 2;
  for (const [obj, w] of parts) { obj.position.x = x + w / 2; g.add(obj); x += w + 0.4; }
  const t = kit.label(D.title, {size: 0.1}); t.position.set(0, 1.95, 0); g.add(t);
  return g;
}
"""


def scene(title: str, items: list[tuple[str, float]], unit: str, which: list[str]) -> str:
    data = {"title": title, "unit": unit, "kinds": which, "items": [[n, v] for n, v in items]}
    return _JS.replace("__DATA__", json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":  # self-test
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    answer = """Según cifras aproximadas de taquilla mundial sin ajustar por inflación (pueden haber cambiado):

1. **Avatar** (2009): ~2.92 mil millones USD
2. **Avengers: Endgame** (2019): ~2.80 mil millones
3. **Avatar: El camino del agua** (2022): ~2.32 mil millones
4. **Titanic** (1997): ~2.26 mil millones
5. **Ne Zha 2** (2025): ~2.2 mil millones
8. **Spider-Man: Sin camino a casa** (2021): ~1.92 mil millones

Si se ajusta por inflación, el primer puesto es *Lo que el viento se llevó* (1939). 🦾"""
    items, unit = parse(answer)
    assert [n for n, _ in items][:2] == ["Avatar", "Avengers: Endgame"], items
    assert items[0][1] == 2.92 and len(items) == 6 and unit.startswith("mil millones"), (items, unit)
    items, unit = parse("haceme un grafico de barras: enero 10, febrero 25, marzo 7")
    assert items == [("enero", 10.0), ("febrero", 25.0), ("marzo", 7.0)], items
    assert parse("podes hacerme un grafico de barras y uno circular en la vista holo?")[0] == []
    assert parse("- Ventas: 1.234.567\n- Gastos: 800.000")[0] == [("Ventas", 1234567.0), ("Gastos", 800000.0)]
    assert kinds("un grafico de barras y uno circular") == ["bar", "pie"] and kinds("un gráfico") == ["bar"]
    assert title_of("oye dime cuales son las peliculas mas taquilleras de la historia") == "Peliculas mas taquilleras de la historia"
    js = scene("T", [("a", 1), ("b", 2)], "", ["bar", "pie"])
    assert "export default function build" in js and '"items": [["a", 1], ["b", 2]]' in js
    print("holochart ok")
