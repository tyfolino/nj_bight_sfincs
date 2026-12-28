"""Extract every weir / drn geometry variant into geometry/ and write variants.csv + lines.geojson.

Read-only on its sources (data/, /scratch side run). Writes only into this directory.

A VARIANT is one way a registry line is written into a weir file: which bed its ground-based crests were read
on (2012 / 2026 / both) and which gate state it represents (shut / open / both). Rows are copied VERBATIM from the
source file (byte-exact), so composing from geometry/ can reproduce today's files byte for byte.

Run:  python logs/structures_registry_2026-12-01/build_registry.py   (light: a few MB of text, < 10 s)
"""

import csv
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
S = REPO / "data" / "nj2_design" / "structures"
V4 = REPO / "data" / "structures_v4"
GEOM = HERE / "geometry"

SRC = {
    "P12": S / "sfincs_overpeck_open_elizabeth_rahway_dikes_levees_cohansey_seabright_nj2.weir",
    "P26": S / "sfincs_overpeck_open_elizabeth_rahway_dikes_levees_cohansey_nwbulkhead_seabright_nj2_bed2026.weir",
    "NW": S / "sfincs_modern_normalweather_dikes_levees_cohansey_nwbulkhead_seabright_nj2.weir",
    "CLUB": S / "sfincs_overpeck_open_elizabeth_rahway_dikes_levees_cohansey_seabright_clubground_nj2.weir",
    "PMRUN": Path("/scratch/tpj8/side_runs/portmonmouth_2026final/sfincs.weir"),
    "K2012": V4 / "sfincs_overpeck_open_elizabeth_rahway_keansburg_2012crest.weir",
    "M26SHUT": V4 / "sfincs_modern_elizabeth_rahway_portmonmouth_ground.weir",
    "PVSC": HERE.parent / "pvsc_picker_2026-12-03" / "pvsc_floodwall_2026-12-14.weir",
    "FAIR": HERE.parent / "fairmount_dam_2026-12-27" / "fairmount_dam.weir",
}
DRN = {
    "cohansey_bacons_neck_gate_checkvalve": S / "cohansey_bacons_neck_gate_checkvalve.drn",
    "portmonmouth_pews_gate_checkvalve": S / "portmonmouth_pews_gate_checkvalve.drn",
    "gloucester_culverts_v11": S / "gloucester_culverts_v11.drn",
}

ER_NLD = ["elizabeth_rb_south_nld4505000007", "elizabeth_lb_south_nld4505000009", "rahway_south_branch_rb_nld4505000027"]
ER_GROUND = [
    "bayway_elizabeth_river_wall_nld1205000013",
    "elizabeth_rb_south_upstream_tie", "elizabeth_lb_south_east_tie", "rahway_sb_rb_upstream_tie",
    "rahway_sb_west_flank_lidar_sill", "elizabeth_rb_south_bayway_gap_lidar_sill",
    "elizabeth_rb_upstream_strip_lidar_sill", "elizabeth_rb_south_rail_corridor_lidar_sill",
    "elizabeth_rb_mesh_guard_1", "elizabeth_rb_mesh_guard_2", "elizabeth_rb_mesh_guard_3",
    "elizabeth_rb_mesh_guard_4", "elizabeth_rb_mesh_guard_5", "rahway_sb_mesh_guard_9", "rahway_sb_mesh_guard_10",
]
ER_2026_ONLY = ["elizabeth_rb_mesh_guard_m1", "elizabeth_rb_mesh_guard_m2", "elizabeth_rb_mesh_guard_a1"]
DIKES = [  # the 2.0 dike set, in file order, identical in every file (checked below)
    "rohm_haas_nld1305000013_00", "chester_nld4805000005_redraw_2026-11-14", "henby_creek_nld1205000139_00",
    "henby_creek_nld1205000140_00", "forsythe_brigantine_r1303_p0_r60_sw_2026-11-14", "tuckahoe_wma_r1283_p0_r60",
    "tuckahoe_wma_r1286_p0_r60_ridge_2026-11-14", "dbay_de_kent_r1148_r1148_p0_r60", "dbay_de_kent_r1150_r1150_p0_r60",
    "dbay_de_newcastle_r1054_r1054_p0_r60_gate_open_2026-11-16_a",
    "dbay_de_newcastle_r1054_r1054_p0_r60_gate_open_2026-11-16_b", "dbay_nj_salem_r1153_r1153_p0_r60",
    "dbay_de_kent_r1157_r1157_p0_r60", "dbay_de_newcastle_r1047_r1047_p0_r60", "dbay_de_kent_r1149_r1149_p0_r60",
    "dbay_nj_salem_r1078_r1078_p0_r60", "dbay_nj_salem_r1069_r1069_p0_r60", "agri_nld_430034000066_0",
    "agri_nld_430034000045_0", "agri_nld_430034000073_0", "agri_nld_430034000050_0", "agri_nwi_E0024_0",
    "agri_nwi_E0025_0", "agri_nwi_E0026_0", "agri_nwi_E0030_0", "cohansey_bacons_neck_rd_gate_nld1205000177",
]
PM = ["portmonmouth_c2_pews_pumpstation_levee", "portmonmouth_c2_pews_tide_gate", "portmonmouth_c2c3_east_wall",
      "portmonmouth_c3_old_pm_rd_closure_gate", "portmonmouth_c3_floodwall_east"]


def parse(path):
    """-> dict name -> (header_line, [row lines]) and the name order. Rows kept as raw text."""
    lines = Path(path).read_text().split("\n")
    out, order, i = {}, [], 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        name = lines[i].strip()
        hdr = lines[i + 1]
        nr = int(hdr.split()[0])
        out[name] = (hdr, lines[i + 2:i + 2 + nr])
        order.append(name)
        i += 2 + nr
    return out, order


def rows_md5(rows):
    return hashlib.md5("\n".join(rows).encode()).hexdigest()


P = {k: parse(v) for k, v in SRC.items()}

# variant spec: (line_id, variant_id, bed, when_gates, legacy_for, status, [(source, polyline name, out name)], note)
V = []


def add(line, vid, bed, gates, legacy, src, names, status="adopted", note="", rename=None):
    V.append(dict(line_id=line, variant_id=vid, bed=bed, when_gates=gates, legacy_for=legacy, status=status,
                  src=src, names=names, note=note))


# Keansburg / Pews / Overpeck
K = "keansburg_levee_waackaack_gate_fixed"
add(K, "shut_crest2026", "2026", "shut", "P12,P26", "P12", [K],
    note="post-2014-fill crests (CUDEM 2018v2); used by BOTH premiers today")
add(K, "shut_crest2012", "2012", "shut", "", "K2012", [K], status="decided",
    note="12 vertices (71-72, 107-116) set back to the 2010 pre-storm crest (user decision 11-12, never carried into nj2)")
add(K, "open_crest2026", "2026", "open", "NW", "NW", [K + "_west", K + "_east"],
    note="navigation gate open: segments 13-16 removed (gate leaf + abutments; waackaack_gate_check README)")
add(K, "open_crest2012", "2012", "open", "", "DERIVED", [K + "_west", K + "_east"], status="derived",
    note="derived here: the 2012-crest line split exactly as the NW file splits the 2026 line; no run has used it")
for n in ["keansburg_thornes_reach_nld", "keansburg_west_tie"]:
    add(n, "any", "both", "both", "P12,P26,NW", "P12", [n])
EK = "east_keansburg_bayfront_dune"
add(EK, "crest2026", "2026", "both", "P12,P26,NW", "P12", [EK], note="post-2014-fill crests; used by both premiers")
add(EK, "crest2012", "2012", "both", "", "K2012", [EK], status="decided", note="3 vertices (67, 68, 90) set back to the 2010 crest")
PW = "pews_levee_gapclosed"
add(PW, "shut", "both", "shut", "P12,P26", "P12", [PW], status="superseded",
    note="railroad stop logs IN, vertices 137-139 at 4.42-4.43 m; SUPERSEDED user 12-14: closure inoperable (NJDEP), open in every set")
add(PW, "open", "both", "both", "NW", "NW", [PW],
    note="stop logs OUT: vertices 137-139 at 1.77 m (trail floor, 2023-25 lidar); user 12-14: used for storm AND inundation sets, both beds")
add("overpeck_tidal_dam_NJ00799", "shut", "both", "open", "NW", "NW", ["overpeck_tidal_dam_NJ00799"],
    note="present ONLY for gates=open runs (it holds the daily tide); storm runs omit it (MODEL.md section 5 exception)")
add("overpeck_bypass_sill_turnpike_east_toe", "any", "both", "both", "P12,P26,NW", "P12",
    ["overpeck_bypass_sill_turnpike_east_toe"])
# Elizabeth / Rahway
for n in ER_NLD:
    add(n, "shut", "both", "shut", "P12,P26", "P12", [n], note="8 NLD closures shut (G-1 a); NLD crest, bed-independent")
    add(n, "open_ground2026", "2026", "open", "NW", "NW", [n],
        note="vertices within 6 m of an NLD closure lowered to the 2023-25 lidar ground under it")
for n in ER_GROUND:
    add(n, "ground2012", "2012", "both", "P12,P26", "P12", [n], note="crest = NJ 10 ft / 1.0.0-bed lidar ridge (no gate on it)")
    add(n, "ground2026", "2026", "both", "NW", "NW", [n], note="re-crested on modern_land_2026 (NE6County 2023-25)")
for n in ER_2026_ONLY:
    add(n, "ground2026", "2026", "both", "NW", "NW", [n], note="mesh guard fitted on the 2026 bed only")
# Port Monmouth (built 2019-20): gate-shut lines from the 12-01 side run; the non-gate lines are in NW too
for n in PM:
    gates = "shut" if ("tide_gate" in n or "closure_gate" in n) else "both"
    legacy = "NW" if gates == "both" else ""
    add(n, "any", "2026", gates, legacy, "PMRUN", [n], status="decided" if gates == "shut" else "adopted")
# PVSC Newark Bay plant floodwall (May 2026): traced by the user 12-14 (logs/pvsc_picker_2026-12-03/README.md)
PV = "pvsc_newark_bay_plant_perimeter_floodwall"
add(PV, "shut", "2026", "shut", "", "PVSC", ["pvsc_east_ring_shut", "pvsc_west_ring_shut"], status="decided",
    note="two closed rings at the design crests (E river face 21 ft, E N/S sides 20, E Doremus side 19, W 19); 11 gates drawn at their wall crest")
add(PV, "open", "2026", "open", "", "PVSC", [f"pvsc_east_open_{i:02d}" for i in range(1, 5)] + [f"pvsc_west_open_{i:02d}" for i in range(1, 8)],
    status="decided", note="gates open: the 11 gate segments removed (sills unknown -> flow at bed level)")
# dike set
for n in DIKES:
    add(n, "any", "both", "both", "P12,P26,NW", "P12", [n], note="crest from 1.1.0's 2012 bed (v1.1c), used on both beds")
for n in ["seabright_seawall_south_monmouth_beach", "seabright_seawall_north_sea_bright"]:
    add(n, "crest2012", "both", "both", "P12,P26,NW", "P12", [n], note="2012 bed transect crest; club gap open")
add("seabright_seawall_club_frontage_ground", "any", "both", "both", "", "CLUB", ["seabright_seawall_club_frontage_ground"],
    status="rejected", note="variant built 11-23; user 11-24 kept the club gap OPEN")
NWB = "north_wildwood_beachfront_bulkhead_2nd_16th_ave_2026bed"
add(NWB, "any", "2026", "both", "P26,NW", "P26", [NWB])
# Fairmount Dam (user 12-27); its rows in registry.csv / variants.csv / lines.geojson were appended by hand on 12-28
add("fairmount_dam_PA00897", "any", "both", "both", "", "FAIR", ["fairmount_dam_PA00897"], note="coefficient 1.2, not 0.6")


def write_variant(v):
    blocks = []
    if v["src"] == "DERIVED":
        hdr, rows = P["K2012"][0][K]
        base_hdr, base_rows = P["P12"][0][K]
        nw = P["NW"][0]
        w_hdr, w_rows = nw[K + "_west"]
        e_hdr, e_rows = nw[K + "_east"]
        # the NW pieces are vertices 0..13 and 16..171 of the 2026-crest line (checked here)
        assert w_rows == base_rows[0:14] and e_rows == base_rows[16:172], "NW split != P12 vertices 0-13 / 16-171"
        for nm, r in [(K + "_west", rows[0:14]), (K + "_east", rows[16:172])]:
            blocks.append((nm, f"{len(r)} 4", r))
    else:
        d = P[v["src"]][0]
        for nm in v["names"]:
            hdr, rows = d[nm]
            blocks.append((nm, hdr, rows))
    fn = f"{v['line_id']}__{v['variant_id']}.weir"
    text = "".join(f"{nm}\n{hdr}\n" + "".join(r + "\n" for r in rows) for nm, hdr, rows in blocks)
    (GEOM / fn).write_text(text)
    allrows = [r for _, _, rs in blocks for r in rs]
    xyz = [tuple(float(t) for t in r.split()[:3]) for r in allrows]
    length = sum(math.dist(a[:2], b[:2]) for _, _, rs in blocks
                 for a, b in zip([tuple(map(float, r.split()[:2])) for r in rs[:-1]],
                                 [tuple(map(float, r.split()[:2])) for r in rs[1:]]))
    z = sorted(p[2] for p in xyz)
    return fn, blocks, dict(n_polylines=len(blocks), n_rows=len(allrows), length_m=round(length, 1),
                            crest_min=z[0], crest_med=z[len(z) // 2], crest_max=z[-1],
                            rows_md5=rows_md5(["\n".join(rs) for _, _, rs in blocks]))


def utm18_to_ll(x, y):
    """UTM zone 18N (WGS84) -> lon, lat. Standard series (Snyder 1987), ~mm accuracy; no pyproj in this python."""
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    x -= 500000.0
    m = y / k0
    mu = m / (a * (1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    p1 = (mu + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu) + (21 * e1**2 / 16 - 55 * e1**4 / 32) * math.sin(4 * mu)
          + (151 * e1**3 / 96) * math.sin(6 * mu) + (1097 * e1**4 / 512) * math.sin(8 * mu))
    c1, t1 = ep2 * math.cos(p1) ** 2, math.tan(p1) ** 2
    n1 = a / math.sqrt(1 - e2 * math.sin(p1) ** 2)
    r1 = a * (1 - e2) / (1 - e2 * math.sin(p1) ** 2) ** 1.5
    d = x / (n1 * k0)
    lat = p1 - (n1 * math.tan(p1) / r1) * (d**2 / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1**2 - 9 * ep2) * d**4 / 24
                                           + (61 + 90 * t1 + 298 * c1 + 45 * t1**2 - 252 * ep2 - 3 * c1**2) * d**6 / 720)
    lon = (d - (1 + 2 * t1 + c1) * d**3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1**2 + 8 * ep2 + 24 * t1**2) * d**5 / 120) / math.cos(p1)
    return round(-75.0 + math.degrees(lon), 7), round(math.degrees(lat), 7)


def main():
    GEOM.mkdir(exist_ok=True)
    checks = []
    # 1. the dike set and the shared lines are identical across P12 / P26 / NW (the composer relies on it)
    for n in DIKES + ["keansburg_thornes_reach_nld", "keansburg_west_tie", "overpeck_bypass_sill_turnpike_east_toe",
                      "seabright_seawall_south_monmouth_beach", "seabright_seawall_north_sea_bright"]:
        ref = P["P12"][0][n]
        for k in ["P26", "NW"]:
            assert P[k][0][n] == ref, f"{n} differs between P12 and {k}"
    checks.append("shared lines (26 dike-set + 5 others) byte-identical in P12 / P26 / NW: OK")
    # 2. K2012 differs from P12 only in the crest column, on the two Keansburg lines
    nchg = {}
    for n in P["K2012"][1]:
        a, b = P["K2012"][0][n], P["P12"][0].get(n)
        if b is None:
            continue
        if a == b:
            continue
        assert a[0] == b[0]
        ch = 0
        for ra, rb in zip(a[1], b[1]):
            ta, tb = ra.split(), rb.split()
            assert ta[0] == tb[0] and ta[1] == tb[1] and ta[3] == tb[3], n
            if ta[2] != tb[2]:
                ch += 1
                assert float(ta[2]) < float(tb[2]), n
        nchg[n] = ch
    checks.append(f"2012-crest file vs P12: only crests lowered, per line {nchg}")
    # 3. modern storm-shut file's E/R ground lines == NW's ground lines (closures are only on the NLD routes)
    for n in ER_GROUND + ER_2026_ONLY:
        assert P["M26SHUT"][0][n] == P["NW"][0][n], n
    for n in ER_NLD:
        assert P["M26SHUT"][0][n] == P["P12"][0][n], n
    checks.append("2026-ground E/R lines: storm-shut file (structures_v4) == NW file; NLD routes shut == P12: OK")
    # 4. PM non-gate lines in the side run == NW
    for n in PM:
        if n in P["NW"][0]:
            assert P["PMRUN"][0][n] == P["NW"][0][n], n
    checks.append("Port Monmouth non-gate lines: side run == NW: OK")

    feats, out = [], []
    for v in V:
        fn, blocks, st = write_variant(v)
        out.append(dict(line_id=v["line_id"], variant_id=v["variant_id"], bed=v["bed"], when_gates=v["when_gates"],
                        legacy_for=v["legacy_for"], status=v["status"], geometry=f"geometry/{fn}",
                        source=("derived from K2012 + NW split" if v["src"] == "DERIVED" else
                                str(SRC[v["src"]]).replace(str(REPO) + "/", "")),
                        polylines=";".join(nm for nm, _, _ in blocks), **st, note=v["note"]))
        for nm, _, rows in blocks:
            coords = [list(utm18_to_ll(float(r.split()[0]), float(r.split()[1]))) + [float(r.split()[2])] for r in rows]
            feats.append(dict(type="Feature", geometry=dict(type="LineString", coordinates=coords),
                              properties=dict(line_id=v["line_id"], variant_id=v["variant_id"], polyline=nm,
                                              bed=v["bed"], when_gates=v["when_gates"], status=v["status"],
                                              legacy_for=v["legacy_for"])))
    for name, p in DRN.items():
        txt = p.read_text()
        (GEOM / f"{name}__any.drn").write_text(txt)
        n = len([ln for ln in txt.split("\n") if ln.strip()])
        out.append(dict(line_id=name, variant_id="any", bed="both" if name != "portmonmouth_pews_gate_checkvalve" else "2026",
                        when_gates="shut" if name == "portmonmouth_pews_gate_checkvalve" else "both",
                        legacy_for="P12,P26,NW" if name.startswith("cohansey") else "",
                        status="candidate" if name.startswith("gloucester") else ("decided" if name.startswith("portmonmouth") else "adopted"),
                        geometry=f"geometry/{name}__any.drn", source=str(p).replace(str(REPO) + "/", ""),
                        polylines="", n_polylines=n, n_rows=n, length_m="", crest_min="", crest_med="", crest_max="",
                        rows_md5=hashlib.md5(txt.encode()).hexdigest(), note="drainage structures (drnfile)"))
    with open(HERE / "variants.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    (HERE / "lines.geojson").write_text(json.dumps(dict(type="FeatureCollection", name="nj_structures_registry_2026-12-01",
                                                         features=feats)))
    (HERE / "build_checks.txt").write_text("\n".join(checks) + f"\n{len(out)} variants written\n")
    print("\n".join(checks))
    print(len(out), "variants")


if __name__ == "__main__":
    main()
