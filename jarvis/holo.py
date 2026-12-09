"""Holograms: 3D things JARVIS puts in the panel's Holo view (three.js, in your orb's color), that you turn with the mouse.

Two ways to get one, both asked by your agent through pc.ps1 (skills/jarvis-holo):
- find("toyota corolla"): a real, accurate model from Sketchfab's free downloadable ones. Needs a free Sketchfab
  account's API token in data/settings.json ("sketchfab_token"). Downloaded once to data/holo/models/.
- built(path, title): a scene the agent wrote itself as a small JS module (charts, molecules, anything with no
  model out there): `export default function build(THREE, kit) { ...; return group; }`.

The view tells the orb whether it really showed it (or the error), so the agent can fix its code or try the next model.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import threading
import time
import zipfile
from pathlib import Path
from typing import Callable

from . import settings

BASE = settings.DATA / "holo"
INDEX = BASE / "index.json"
API = "https://api.sketchfab.com/v3"
MAX_MB = 120             # bigger downloads are skipped (slow to load, and a hologram doesn't need them)
MAX_FACES = 1_500_000    # same: millions of triangles stutter in the browser
TYPES = {".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".bin": "application/octet-stream",
         ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
         ".ktx2": "image/ktx2", ".js": "text/javascript; charset=utf-8"}

_lock = threading.Lock()
_reports: dict[int, dict] = {}   # what the view said about each hologram: {"ok": True, "tris": n} or {"error": "..."}
_reported = threading.Condition()
_snap = {"n": 0, "files": None}   # a request for pictures of the current hologram (side, front, top, 3/4), and the answer


def _index() -> list[dict]:
    try:
        return json.loads(INDEX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save(items: list[dict]) -> None:
    BASE.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps(items[:60], ensure_ascii=False, indent=1), encoding="utf-8")


def current_id() -> int:
    items = _index()
    return items[0]["n"] if items else 0


def state() -> dict:
    """What the Holo view shows: the newest hologram first, and the last ones for its gallery."""
    items = [i for i in _index() if not i.get("error")]
    return {"current": items[0] if items else None, "list": items[:30], "id": current_id(), "snap": _snap["n"],
            "snapping": _snap["files"] is None and time.time() - _snap.get("at", 0) < 30}


def _norm(q: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", q.lower()))


def _slug(q: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")[:40] or "holo"


def _add(entry: dict) -> dict:
    with _lock:
        items = _index()
        entry.update(n=max([i["n"] for i in items] + [0]) + 1, time=time.strftime("%Y-%m-%d %H:%M"))
        _save([entry] + [i for i in items if i.get("file") != entry["file"]])
    return entry


def newest() -> int:
    """The number of the newest hologram (0 when there's none)."""
    return max([i["n"] for i in _index()] + [0])


def spent(since: int, tokens: dict) -> None:
    """What modeling cost: the tokens go on every hologram made after `since` (the view shows them)."""
    if not tokens:
        return
    with _lock:
        items = _index()
        for i in items:
            if i["n"] > since:
                i["tokens"] = tokens
        _save(items)


def tokens_line(tokens: dict, es: bool) -> str:
    """'Modelado: 182.400 tokens (178.900 de entrada, 3.500 de salida)' or the English one."""
    if not tokens:
        return ""
    f = (lambda n: f"{n:,}".replace(",", ".")) if es else (lambda n: f"{n:,}")
    c = tokens.get("cached") or 0
    return (f"Modelado: {f(tokens['total'])} tokens ({f(tokens['input'])} de entrada, {f(tokens['output'])} de salida"
            + (f"; {f(c)} releídos de caché, que cuestan ~10 %" if c else "") + ")" if es
            else f"Modeling: {f(tokens['total'])} tokens ({f(tokens['input'])} in, {f(tokens['output'])} out"
            + (f"; {f(c)} re-read from cache, ~10 % of the price" if c else "") + ")")


def _token() -> str:
    return str(settings.load().get("sketchfab_token") or "").strip()


def _faces(r: dict) -> int:
    glb = (r.get("archives") or {}).get("glb") or {}
    return int(glb.get("faceCount") or r.get("faceCount") or 0)


def pick(query: str, results: list[dict], bad: set[str]) -> list[dict]:
    """Sketchfab's search results, best first: the name says what was asked, a sane size, liked by people."""
    words = [w for w in _norm(query).split() if len(w) > 1]
    scored = []
    for rank, r in enumerate(results):
        faces = _faces(r)
        if r.get("uid") in bad or r.get("isAgeRestricted") or faces > MAX_FACES:
            continue
        text = _norm(r.get("name", "") + " " + " ".join(t.get("name", "") for t in r.get("tags") or []))
        name = _norm(r.get("name", ""))
        hit = sum(w in text.split() for w in words) / max(1, len(words)) + 0.5 * sum(w in name.split() for w in words) / max(1, len(words))
        score = hit * 10 - rank * 0.25 + 1.5 * math.log10(1 + (r.get("likeCount") or 0)) + (0.6 if r.get("staffpickedAt") else 0)  # the well-known one, not an odd remix
        score -= 2 if faces and faces < 800 else 0  # a few hundred triangles: a low-poly toy, not what he asked for
        score -= 1 if faces > 600_000 else 0
        scored.append((score, r))
    return [r for _, r in sorted(scored, key=lambda x: -x[0])]


def _download(uid: str, token: str) -> Path:
    """The model's glb (or its glTF zip, unpacked) in data/holo/models/<uid>/. Returns the file to load."""
    import httpx
    folder = BASE / "models" / uid
    if (folder / "model.glb").exists():
        return folder / "model.glb"
    old = sorted(folder.rglob("*.gltf"), key=lambda p: len(p.parts)) if folder.exists() else []
    if old:
        return old[0]
    with httpx.Client(timeout=30, follow_redirects=True) as c:
        r = c.get(f"{API}/models/{uid}/download", headers={"Authorization": f"Token {token}"})
        if r.status_code in (401, 403):
            raise RuntimeError("Sketchfab refused the token (check sketchfab_token in data\\settings.json)")
        r.raise_for_status()
        links = r.json()
        kind = "glb" if links.get("glb") else "gltf"
        link = links.get(kind) or {}
        if not link.get("url"):
            raise RuntimeError("Sketchfab gave no glTF for this model")
        if (link.get("size") or 0) > MAX_MB * 1e6:
            raise RuntimeError(f"too big ({link['size'] / 1e6:.0f} MB)")
        tmp = BASE / "models" / f"{uid}.part"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        with c.stream("GET", link["url"], timeout=120) as s, open(tmp, "wb") as f:
            s.raise_for_status()
            for chunk in s.iter_bytes(1 << 16):
                f.write(chunk)
    folder.mkdir(parents=True, exist_ok=True)
    if kind == "glb":
        return tmp.replace(folder / "model.glb")
    try:
        with zipfile.ZipFile(tmp) as z:
            for m in z.infolist():  # never outside the folder (a crafted zip)
                target = (folder / m.filename).resolve()
                if folder.resolve() in target.parents and not m.is_dir():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(z.read(m))
    finally:
        tmp.unlink(missing_ok=True)
    gltf = sorted(folder.rglob("*.gltf"), key=lambda p: len(p.parts))
    if not gltf:
        shutil.rmtree(folder, ignore_errors=True)
        raise RuntimeError("the zip had no .gltf")
    return gltf[0]


def names_all(query: str, r: dict) -> bool:
    """Every word asked for is in the model's name or tags ("audi r8" -> an Audi R8, not any Audi)."""
    one = lambda w: w[:-1] if len(w) > 3 and w.endswith("s") else w  # "jordans" = "jordan"
    text = {one(w) for w in _norm(r.get("name", "") + " " + " ".join(t.get("name", "") for t in r.get("tags") or [])).split()}
    return all(one(w) in text for w in _norm(query).split() if len(w) > 1)


def find(query: str, strict: bool = False) -> dict:
    """A real model of `query` from Sketchfab, shown. {"entry": ...} or {"error": "..."} that tells the agent what to do.
    strict: only a model whose name says every word asked for (the quick path without the agent, who can't check it)."""
    query = query.strip()[:120]
    if not query:
        return {"error": "Say what to show: holo <thing in English>."}
    bad = {i.get("uid") for i in _index() if i.get("error")}
    for i in _index():  # asked before and it worked: show it again at once
        if i.get("query") == _norm(query) and i.get("kind") == "model" and not i.get("error") and (BASE / i["file"]).exists():
            return {"entry": _add(dict(i))}
    token = _token()
    if not token:
        return {"error": "NO_TOKEN"}
    try:
        import httpx  # here, not on top: the self-test runs without the PC's packages
        with httpx.Client(timeout=20) as c:
            r = c.get(f"{API}/search", params={"type": "models", "q": query, "downloadable": "true", "count": 24},
                      headers={"Authorization": f"Token {token}"})
            r.raise_for_status()
            results = r.json().get("results") or []
    except Exception as e:  # noqa: BLE001
        return {"error": f"Sketchfab search failed ({type(e).__name__}: {e})"[:200]}
    tried = []
    for m in [m for m in pick(query, results, bad) if not strict or names_all(query, m)][:3]:
        try:
            file = _download(m["uid"], token)
        except Exception as e:  # noqa: BLE001
            tried.append(f"{m.get('name')}: {e}"[:120])
            continue
        lic = m.get("license") or {}
        user = m.get("user") or {}
        return {"entry": _add({
            "kind": "model", "query": _norm(query), "title": m.get("name") or query, "uid": m["uid"],
            "file": file.relative_to(BASE).as_posix(), "faces": _faces(m),
            "credit": user.get("displayName") or user.get("username") or "",
            "license": lic.get("label") or lic.get("slug") or "", "url": m.get("viewerUrl") or f"https://sketchfab.com/3d-models/{m['uid']}"})}
    return {"error": "NO_MODEL" + (" (" + "; ".join(tried) + ")" if tried else "")}


def built(path: str, title: str) -> dict:
    """The agent's own scene (a JS module), copied into data/holo/built/ and shown."""
    src = Path(path.strip().strip('"'))
    if src.suffix.lower() not in (".js", ".mjs") or not src.is_file():
        return {"error": f"Not a .js file: {path}"}
    code = src.read_text(encoding="utf-8", errors="replace")
    if len(code) > 400_000:
        return {"error": "The file is too big (keep it under 400 KB)."}
    if "export default" not in code and "export function build" not in code:
        return {"error": "The module needs `export default function build(THREE, kit) { ... return group; }`."}
    title = (title or src.stem.replace("-", " ").replace("_", " ")).strip()[:80]
    dest = BASE / "built" / f"{_slug(title)}-{int(time.time())}.js"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(code, encoding="utf-8")
    return {"entry": _add({"kind": "script", "title": title, "file": dest.relative_to(BASE).as_posix(), "credit": "", "license": "", "url": ""})}


def report(n: int, data: dict) -> None:
    """The Holo view says it showed hologram n (triangles) or hit an error. A broken model is never picked again."""
    with _reported:
        _reports[n] = {"ok": not data.get("error"), "tris": int(data.get("tris") or 0), "error": str(data.get("error") or "")[:400]}
        _reported.notify_all()
    if data.get("error"):
        with _lock:
            items = _index()
            for i in items:
                if i["n"] == n:  # never offered again (a model is skipped next time, a scene leaves the gallery)
                    i["error"] = str(data["error"])[:200]
            _save(items)


def snap(open_view: Callable[[], None]) -> dict:
    """Pictures of what the Holo view shows, from the side, front, top (flat, like a blueprint) and 3/4, so the agent
    can lay them next to photos of the real thing and fix what's off."""
    with _reported:
        _snap.update(n=_snap["n"] + 1, files=None, at=time.time())
        n = _snap["n"]
    open_view()
    end = time.time() + 30
    with _reported:
        while _snap["files"] is None and time.time() < end:
            _reported.wait(end - time.time())
        files = _snap["files"] if _snap["n"] == n else None
    if not files:
        return {"ok": False, "error": "no view", "said": "NO pictures: the Holo view didn't answer (is the panel open?)."}
    return {"ok": True, "error": None, "said": "Pictures of the hologram (look at each, compare with the real thing): " + " | ".join(files)}


def snapped(n: int, images: dict) -> dict:
    """The Holo view's pictures: saved as data/holo/snaps/<view>.jpg."""
    import base64
    folder = BASE / "snaps"
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for view, url in list(images.items())[:10]:
        if not re.fullmatch(r"[a-z0-9-]{1,20}", str(view)) or not str(url).startswith("data:image/"):
            continue
        path = folder / f"{view}.jpg"
        path.write_bytes(base64.b64decode(str(url).split(",", 1)[1]))
        files.append(f"{view}: {path}")
    with _reported:
        if n == _snap["n"]:
            _snap["files"] = files
        _reported.notify_all()
    return {"ok": True, "error": None}


def _wait(n: int, timeout: float) -> dict | None:
    end = time.time() + timeout
    with _reported:
        while n not in _reports and time.time() < end:
            _reported.wait(end - time.time())
        return _reports.get(n)


def post(data: dict, open_view: Callable[[], None], lang: str = "en") -> dict:
    """POST /api/holo. {"query": ...} finds a model, {"file": ..., "title": ...} shows the agent's scene,
    {"report": n, ...} is the view answering. The answer's "said" is the one line pc.ps1 prints for the agent."""
    if "report" in data:
        report(int(data["report"]), data)
        return {"ok": True, "error": None}
    if "snapped" in data:
        return snapped(int(data["snapped"]), data.get("images") or {})
    if data.get("snap"):
        return snap(open_view)
    out = built(str(data["file"]), str(data.get("title") or "")) if data.get("file") else find(str(data.get("query") or ""), bool(data.get("strict")))
    err = out.get("error")
    if err == "NO_TOKEN":
        return {"ok": False, "error": "no token", "said": (
            "NO real model: Sketchfab isn't set up (no sketchfab_token in data\\settings.json; he can get a free one at "
            "sketchfab.com > Settings > Password & API). Build it yourself now as a JS scene (jarvis-holo skill) and run holo-file.")}
    if err and err.startswith("NO_MODEL"):
        return {"ok": False, "error": err, "said": f"NO downloadable model found for '{data.get('query')}'{err[8:]}. "
                "Try other English words (brand + model, or a simpler name), or build it yourself as a JS scene (holo-file)."}
    if err:
        return {"ok": False, "error": err, "said": f"NOT shown: {err}"}
    e = out["entry"]
    open_view()
    seen = _wait(e["n"], 25)
    what = f"'{e['title']}'" + (f" by {e['credit']} ({e['license']}, Sketchfab)" if e.get("credit") else "")
    if seen is None:
        return {"ok": True, "error": None, "n": e["n"], "said": f"Sent {what} to the Holo view; it hasn't confirmed yet (still loading?)."}
    if not seen["ok"]:
        fix = (" Fix the file and run holo-file again." if e["kind"] == "script" else
               " That model is marked broken: run the same holo again and the next one is tried.")
        return {"ok": False, "error": seen["error"], "said": f"The Holo view could NOT show {what}: {seen['error']}.{fix}"}
    return {"ok": True, "error": None, "n": e["n"], "said": f"Showing {what} as a hologram ({seen['tris']:,} triangles). He can turn it with the mouse."}


def file(rel: str) -> tuple[bytes, str] | None:
    """A file under data/holo/ for the view (models, textures, scenes); None outside it or missing."""
    target = (BASE / rel).resolve()
    if BASE.resolve() not in target.parents or not target.is_file():
        return None
    return target.read_bytes(), TYPES.get(target.suffix.lower(), "application/octet-stream")


if __name__ == "__main__":  # self-test (no network): picking, paths, scenes
    import base64
    import sys
    import tempfile
    sys.stdout.reconfigure(encoding="utf-8")
    res = [{"uid": "a", "name": "Low poly car", "faceCount": 300, "likeCount": 900},
           {"uid": "b", "name": "Toyota Corolla 2020", "faceCount": 120_000, "likeCount": 40, "tags": [{"name": "toyota"}]},
           {"uid": "c", "name": "Corolla E11 rig", "faceCount": 3_000_000},
           {"uid": "d", "name": "Honda Civic", "faceCount": 90_000, "likeCount": 2000}]
    assert [r["uid"] for r in pick("Toyota Corolla", res, set())][:2] == ["b", "d"], pick("Toyota Corolla", res, set())
    assert pick("toyota corolla", res, {"b"})[0]["uid"] != "b"
    assert names_all("Toyota Corolla", res[1]) and not names_all("Toyota Corolla", res[3]) and not names_all("audi r8", res[1]) and names_all("corollas", res[1])
    with tempfile.TemporaryDirectory() as d:
        BASE = Path(d) / "holo"
        INDEX = BASE / "index.json"
        scene = Path(d) / "chart.js"
        scene.write_text("export default function build(THREE) { return new THREE.Group(); }", encoding="utf-8")
        got = built(str(scene), "Ventas 2026")
        assert got["entry"]["n"] == 1 and got["entry"]["file"].startswith("built/ventas-2026-"), got
        assert file(got["entry"]["file"])[1].startswith("text/javascript")
        assert file("../../etc/passwd") is None and file("built/../../x") is None
        assert "error" in built(str(Path(d) / "nope.txt"), "")
        threading.Timer(0.2, lambda: report(2, {"tris": 12})).start()
        r = post({"file": str(scene), "title": "Otra"}, lambda: None)
        assert r["ok"] and "12 triangles" in r["said"], r
        assert state()["current"]["title"] == "Otra" and current_id() == 2
        settings.load = lambda: {}  # no token: the agent is told to build it
        assert "Build it yourself" in post({"query": "toyota corolla"}, lambda: None)["said"]
        dot = "data:image/jpeg;base64," + base64.b64encode(b"jpg").decode()
        threading.Timer(0.2, lambda: post({"snapped": 1, "images": {"side": dot, "../x": dot}}, lambda: None)).start()
        r = post({"snap": True}, lambda: None)
        assert r["ok"] and "side:" in r["said"] and "x.jpg" not in r["said"], r
        spent(1, {"input": 178900, "output": 3500, "total": 182400})
        assert [i.get("tokens", {}).get("total") for i in _index()] == [182400, None]
        assert tokens_line(_index()[0]["tokens"], True) == "Modelado: 182.400 tokens (178.900 de entrada, 3.500 de salida)"
    print("holo ok")
