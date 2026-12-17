"""pvsc_lines_2026-12-14.csv -> pvsc_floodwall_2026-12-14.weir (SFINCS weir, UTM 18N / EPSG:32618, NAVD88 m, Cd 0.6).
Polylines: pvsc_east_ring_shut, pvsc_west_ring_shut (closed rings, gates drawn at their wall's crest) and
pvsc_{east,west}_open_NN (the ring with its gate segments removed: gates open = no weir across the opening).
Lines are chained by shared endpoints (some were drawn backwards). A vertex shared by two pieces takes the higher crest."""
import csv, collections
from pyproj import Transformer
tr = Transformer.from_crs("EPSG:4326", "EPSG:32618", always_xy=True)
L = collections.OrderedDict()
for r in csv.DictReader(l for l in open("pvsc_lines_2026-12-14.csv") if not l.startswith("#")):
    L.setdefault(r["line"], dict(kind=r["kind"], z=float(r["crest_m"]), pts=[]))["pts"].append((r["lon"], r["lat"]))
def chain(names):
    """order + orient the pieces into one ring; -> list of (name, kind, z, [pts])"""
    rest = [(n, L[n]) for n in names]
    n0, l0 = rest.pop(0); out = [(n0, l0["kind"], l0["z"], list(l0["pts"]))]
    while rest:
        end = out[-1][3][-1]
        for i, (n, l) in enumerate(rest):
            if l["pts"][0] == end: p = list(l["pts"]); break
            if l["pts"][-1] == end: p = l["pts"][::-1]; break
        else: raise SystemExit(f"ring broken after {out[-1][0]}")
        rest.pop(i); out.append((n, l["kind"], l["z"], p))
    assert out[-1][3][-1] == out[0][3][0], "ring not closed"
    return out
def rows(pieces, closed):
    """vertices of consecutive pieces, shared vertex once, z = max of the pieces meeting there"""
    v = []
    for k, (n, kind, z, p) in enumerate(pieces):
        for j, q in enumerate(p):
            if j == 0 and v: v[-1] = (v[-1][0], max(v[-1][1], z)); continue
            v.append((q, z))
    if closed: v[0] = (v[0][0], max(v[0][1], v[-1][1])); v[-1] = v[0]
    out = []
    for (lon, lat), z in v:
        x, y = tr.transform(float(lon), float(lat)); out.append(f"{x:.1f} {y:.1f} {z:.2f} 0.6")
    return out
blocks = []
for ring, tag in (("e", "east"), ("w", "west")):
    pieces = chain([n for n in L if n.startswith(f"pvsc_{ring}_")])
    blocks.append((f"pvsc_{tag}_ring_shut", rows(pieces, True)))
    # open: rotate so the ring starts just after a gate, then split at every gate
    g = [i for i, p in enumerate(pieces) if p[1] == "gate"]
    pieces = pieces[g[0] + 1:] + pieces[:g[0] + 1]
    runs, cur = [], []
    for p in pieces:
        if p[1] == "gate":
            if cur: runs.append(cur); cur = []
        else: cur.append(p)
    if cur: runs.append(cur)
    for k, run in enumerate(runs, 1): blocks.append((f"pvsc_{tag}_open_{k:02d}", rows(run, False)))
open("pvsc_floodwall_2026-12-14.weir", "w").write("".join(f"{n}\n{len(r)} 4\n" + "".join(x + "\n" for x in r) for n, r in blocks))
for n, r in blocks: print(n, len(r), "rows, z", sorted({x.split()[2] for x in r}))
