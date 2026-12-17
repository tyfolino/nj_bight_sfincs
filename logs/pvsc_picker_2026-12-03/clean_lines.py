"""Raw picker trace (pvsc_lines_2026-12-14_raw.csv) -> final PVSC weir lines (pvsc_lines_2026-12-14.csv).
Rule (design crests have no stations, user-agreed default 12-14): East ring river face 21 ft, its north + south
sides 20 ft (transition), its Doremus side 19 ft; West ring 19 ft. A gate's top = the crest of the wall it sits in
(assumption, as in logs/bed2026_audit_2026-12-01/pvsc/README.md). Names: pvsc_<e|w>_<wall|gate>_NN; duplicate
consecutive vertices dropped; raw gate_03 (kind wall) split at its river corner."""
import csv, collections
FT = 0.3048
raw = collections.OrderedDict()
for r in csv.reader(l for l in open("pvsc_lines_2026-12-14_raw.csv") if not l.startswith("#")):
    if r[0] == "line": continue
    raw.setdefault(r[0], dict(kind=r[1], pts=[]))["pts"].append((r[5], r[6]))
# (raw line, slice, ring, kind, crest_ft) in drawing order around each ring
E = [("pvsc_wall_01", None, "wall", 19), ("pvsc_gate_01", None, "gate", 20), ("pvsc_wall_02", None, "wall", 20),
     ("pvsc_gate_02", None, "gate", 21), ("pvsc_wall_03", None, "wall", 21), ("pvsc_gate_03", slice(0, 4), "wall", 21),
     ("pvsc_gate_03", slice(3, None), "wall", 20), ("pvsc_gate_04", None, "gate", 20), ("pvsc_wall_04", None, "wall", 20),
     ("pvsc_gate_05", None, "gate", 20), ("pvsc_wall_05", None, "wall", 20)]
W = [(f"pvsc_{k}_{i:02d}", None, k, 19) for i in range(6, 14) for k in ("wall", "gate") if f"pvsc_{k}_{i:02d}" in raw]
out = ["# PVSC Newark Bay plant floodwall (Dec 2026 bed), traced by hand by the user on the NJOGIS 2025 6-in ortho, 2026-12-14;"
       " lon/lat WGS84; crest = design (RFP) ft NAVD88 by the rule in clean_lines.py; raw trace pvsc_lines_2026-12-14_raw.csv",
       "line,kind,crest_ft,crest_m,vertex,lon,lat"]
for ring, spec in (("e", E), ("w", W)):
    n = collections.Counter()
    for src, sl, kind, ft in spec:
        pts = raw[src]["pts"][sl] if sl else raw[src]["pts"]
        pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
        n[kind] += 1; name = f"pvsc_{ring}_{kind}_{n[kind]:02d}"
        out += [f"{name},{kind},{ft},{ft*FT:.3f},{name}_{j+1:02d},{lon},{lat}" for j, (lon, lat) in enumerate(pts)]
open("pvsc_lines_2026-12-14.csv", "w").write("\n".join(out) + "\n")
