"""Met à jour les données camptocamp de RandoAlpes (bibliothèque standard Python uniquement).

1. Liste toutes les courses dans l'emprise des Alpes françaises (+ versant italien).
2. Télécharge le détail (trace GPS, accès, refuges) des courses nouvelles ou modifiées,
   au plus MAX_DETAILS par passage pour rester raisonnable avec les serveurs de camptocamp.
3. Écrit data/routes.json, data/waypoints.json et data/tracks/NN.json.

Si une étape échoue, le script s'arrête avant d'écrire : les données précédentes restent en place.
Données camptocamp.org sous licence CC BY-SA 3.0.
"""
import json, math, os, re, sys, time, urllib.request, datetime
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
API = "https://api.camptocamp.org"
UA = {"User-Agent": "RandoAlpes/1.0 (carte 3D entre amis; github.com/Wagido/RandoAlpes)"}
BBOX = (5.25, 43.85, 7.75, 46.45)          # lon/lat
COUNTRIES = {14274: "fr", 14270: "it"}     # France, Italie
SHARDS = 16
MAX_DETAILS = int(os.environ.get("MAX_DETAILS", "3000"))
R = 6378137.0
ACTS = ['skitouring', 'snow_ice_mixed', 'mountain_climbing', 'rock_climbing', 'ice_climbing',
        'hiking', 'snowshoeing', 'via_ferrata', 'mountain_biking', 'other']
ORI = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']
GLOBAL = ['F', 'F+', 'PD-', 'PD', 'PD+', 'AD-', 'AD', 'AD+', 'D-', 'D', 'D+', 'TD-', 'TD', 'TD+',
          'ED-', 'ED', 'ED+', 'ED4', 'ED5', 'ED6', 'ED7']


def get(url, tries=5):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return json.load(r)
        except Exception as e:
            if k == tries - 1:
                raise RuntimeError(f"{url}: {e}")
            time.sleep(3 + 5 * k)


def merc(lon, lat):
    return R * math.radians(lon), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def ll(c):
    return [round(math.degrees(c[0] / R), 5),
            round(math.degrees(2 * math.atan(math.exp(c[1] / R)) - math.pi / 2), 5)]


def rdp(pts, eps=0.00005):
    """Simplification Douglas-Peucker (itérative)."""
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1; n = math.hypot(dx, dy) or 1e-12
        best, idx = 0, -1
        for i in range(a + 1, b):
            d = abs(dy * (pts[i][0] - x1) - dx * (pts[i][1] - y1)) / n
            if d > best:
                best, idx = d, i
        if best > eps:
            keep[idx] = True; stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]


# ---------- 1. liste des courses ----------
def crawl():
    docs = {}
    def cell(x0, y0, x1, y1):
        B = f"{x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}"
        d = get(f"{API}/routes?bbox={B}&limit=100&offset=0&pl=fr")
        if d["total"] > 9500:  # l'API plafonne l'offset à 10 000 : on découpe
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            for c in ((x0, y0, mx, my), (mx, y0, x1, my), (x0, my, mx, y1), (mx, my, x1, y1)):
                cell(*c)
            return
        for r in d["documents"]:
            docs[r["document_id"]] = r
        for off in range(100, d["total"], 100):
            time.sleep(0.3)
            for r in get(f"{API}/routes?bbox={B}&limit=100&offset={off}&pl=fr")["documents"]:
                docs[r["document_id"]] = r
        print(f"  zone {d['total']} courses, cumul {len(docs)}", flush=True)
    a, b = merc(*BBOX[:2]), merc(*BBOX[2:])
    cell(a[0], a[1], b[0], b[1])
    return [r for r in docs.values() if any(x["document_id"] in COUNTRIES for x in r.get("areas", []))]


# ---------- 2. détails ----------
def detail(i):
    time.sleep(0.3)
    try:
        d = get(f"{API}/routes/{i}?cook=fr", tries=4)
    except RuntimeError as e:
        print("  échec", e, flush=True); return i, None
    t = None
    g = (d.get("geometry") or {}).get("geom_detail")
    if g:
        g = json.loads(g)
        lines = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
        t = [rdp([ll(c) for c in ln]) for ln in lines if len(ln) > 1] or None
    wps = []
    for w in d.get("associations", {}).get("waypoints", []):
        geom = (w.get("geometry") or {}).get("geom")
        if w.get("waypoint_type") in ("access", "hut", "gite") and geom:
            loc = (w.get("locales") or [{}])[0]
            wps.append([w["document_id"], *ll(json.loads(geom)["coordinates"]), loc.get("title", ""),
                        w["waypoint_type"], w.get("elevation") or 0])
    return i, {"t": t, "w": wps}


def load(path, default):
    try:
        with open(path) as f: return json.load(f)
    except FileNotFoundError:
        return default


def dump(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def scale_key(f, v):
    if f == "global_rating":
        return GLOBAL.index(v) if v in GLOBAL else 99
    if f == "rock_free_rating":
        m = re.match(r"(\d)([abc]?)(\+?)", v); return (int(m[1]), m[2], m[3]) if m else (99, "", "")
    if f == "ski_rating":
        try: return float(v)
        except ValueError: return 99
    return v


def main():
    print("Liste des courses…", flush=True)
    L = crawl()
    if len(L) < 10000:
        sys.exit(f"Seulement {len(L)} courses reçues : anomalie, on garde les anciennes données.")
    print(len(L), "courses FR/IT", flush=True)

    shards = [load(f"{ROOT}/tracks/{k:02d}.json", {}) for k in range(SHARDS)]
    WP = load(f"{ROOT}/waypoints.json", {})
    have = {int(i): s[i].get("v") for s in shards for i in s}
    ver = {r["document_id"]: r["version"] for r in L}
    changed = [i for i in ver if i in have and have[i] != ver[i]]
    new = [i for i in ver if i not in have]
    todo = (changed + new)[:MAX_DETAILS]
    print(f"Détails : {len(changed)} modifiées, {len(new)} sans détail, {len(todo)} téléchargées ce passage", flush=True)
    done = 0
    with ThreadPoolExecutor(2) as ex:
        for i, v in ex.map(detail, todo):
            done += 1
            if done % 250 == 0: print(" ", done, flush=True)
            if v is None: continue
            e = {"v": ver[i]}
            if v["t"]: e["t"] = v["t"]
            if v["w"]:
                e["a"] = [w[0] for w in v["w"]]
                for w in v["w"]: WP[str(w[0])] = w[1:]
            shards[i % SHARDS][str(i)] = e
    # supprimer les courses disparues
    for s in shards:
        for k in [k for k in s if int(k) not in ver]: del s[k]
    used = {str(w) for s in shards for e in s.values() for w in e.get("a", [])}
    WP = {k: v for k, v in WP.items() if k in used}

    SC = {}
    for f in ("global_rating", "rock_free_rating", "ski_rating", "hiking_rating"):
        SC[f] = sorted({r.get(f) for r in L if r.get(f)}, key=lambda v: scale_key(f, v))
    def sc(f, r):
        v = r.get(f); return SC[f].index(v) if v in SC[f] else -1
    def act(a):
        for k in ACTS[:-1]:
            if k in a: return ACTS.index(k)
        return ACTS.index("other")
    def rating(r):
        for k in ("global_rating", "ski_rating", "labande_global_rating", "hiking_rating", "rock_free_rating", "snowshoe_rating"):
            if r.get(k): return r[k]
        return ""
    rows = []
    for r in sorted(L, key=lambda r: r["document_id"]):
        loc = r["locales"][0]; p = ll(json.loads(r["geometry"]["geom"])["coordinates"])
        o = 0
        for k in r.get("orientations") or []:
            if k in ORI: o |= 1 << ORI.index(k)
        rows.append([p[0], p[1], r["document_id"], act(r["activities"]), loc["title"].strip(),
                     (loc.get("title_prefix") or "").strip(), rating(r), r.get("elevation_max") or 0,
                     r.get("height_diff_up") or 0, sc("global_rating", r), sc("rock_free_rating", r),
                     sc("ski_rating", r), sc("hiking_rating", r), o])
    today = datetime.date.today().isoformat()
    for k, s in enumerate(shards): dump(f"{ROOT}/tracks/{k:02d}.json", dict(sorted(s.items(), key=lambda kv: int(kv[0]))))
    dump(f"{ROOT}/waypoints.json", dict(sorted(WP.items(), key=lambda kv: int(kv[0]))))
    dump(f"{ROOT}/routes.json", {"updated": today, "shards": SHARDS, "scales": SC, "ori": ORI, "acts": ACTS, "routes": rows})
    missing = sum(1 for i in ver if not any(str(i) in s for s in shards))
    print(f"OK {today} : {len(rows)} courses, {sum(len(s) for s in shards)} détails, {missing} encore à compléter", flush=True)


if __name__ == "__main__":
    main()
