"""Assemble candidates.csv (PLAN.md schema + ge_link, question) from out/*.csv, with the decisions of REPORT.md.

python -I s8_assemble.py     (login node, light)
"""

import sys

sys.path.insert(
    0, "/cache/home/tpj8/nj_bight_sfincs/logs/bed_sweep_2026-12-18/barriers"
)
import numpy as np
import pandas as pd
from blib import HERE, OUT, TO_LL

COLS = [
    "id",
    "bed",
    "check",
    "rule",
    "lon",
    "lat",
    "what",
    "independent_source",
    "proposed_fix",
    "consequence_km2",
    "level_m",
    "near_sandy_water",
    "near_asset",
    "decision",
    "confidence",
    "evidence",
    "ge_link",
    "question",
]
rows = []


def ge(lat, lon):
    return f"https://earth.google.com/web/@{lat:.5f},{lon:.5f},10a,600d,35y,0h,0t,0r"


def add(**k):
    rows.append({c: k.get(c, "") for c in COLS})


def bank(states, lon=None):
    s = str(states)
    return (
        "DE"
        if "Delaware" in s
        else "PA"
        if "Pennsylvania" in s
        else "StatenIsland"
        if "New York" in s
        else "NJ"
    )


# ---------------------------------------------------------------- S3a: Keansburg (decided pieces)
add(
    id="B001",
    bed="both",
    check="S3a",
    rule="S",
    lon=-74.1130,
    lat=40.4330,
    what="Keansburg levee system: the leveed area is open below the NLD crest through the Pews railroad stop-log "
    "closure, drawn OPEN at the 1.77 m trail floor in every set (user 12-14: closure inoperable)",
    independent_source="NLD route Z (closure crest 4.19-4.43 m); NJDEP 'no longer operable'",
    proposed_fix="none (decided); shut variant exists in the registry (superseded)",
    consequence_km2=1.654,
    level_m=3.61,
    near_sandy_water="yes",
    near_asset="IFF Solar Farm ~3.8 km; HWMs in pocket",
    decision="auto-leave",
    confidence="H",
    evidence="s6_pews_test.log: shutting the stop logs dries 1.654 km2 (2012) / 1.955 km2 (2026) normally-dry at "
    "Sandy, static; the cost of the 12-14 decision, stated so it is known",
)
add(
    id="B002",
    bed="2012",
    check="S3a",
    rule="S",
    lon=-74.1358,
    lat=40.4562,
    what="Keansburg K2 Carr Ave gap at its 2010 crest (2.73-4.64 m) in the 2012 set",
    independent_source="USACE 2010 lidar (pre-fill); keansburg_breach_2026-11-09",
    proposed_fix="none (decided 11-12 / 12-01)",
    consequence_km2=0.446,
    level_m=3.61,
    near_sandy_water="yes",
    near_asset="3 pocket HWMs (leak-noted)",
    decision="auto-leave",
    confidence="H",
    evidence="s6: with the stop logs shut, raising the NLD route adds 0.446 km2 (2012) / 0.033 (2026)",
)

# ---------------------------------------------------------------- S3a: NLD lines not in any set
DEC_SKIP = {"Raritan Bay & Sandy Hook Bay, Keansburg", "Chester", "Gibbstown"}
n = 3
for key, lvl_name in (("2026_inund", "MHHW+0.6"), ("2012_storm", "Sandy")):
    S = pd.read_csv(OUT / f"nld_systems_{key}.csv")
    S26 = (
        pd.read_csv(OUT / "nld_systems_2026_storm.csv").set_index("system_id")
        if key == "2012_storm"
        else None
    )
    for _, r in S[(S.fix_switch_km2 >= 0.05)].iterrows():
        if r.system in DEC_SKIP or r.n_weir >= 0.9 * r.n_cross:
            continue
        lon, lat = TO_LL.transform(r.switch_cx, r.switch_cy)
        if key == "2026_inund":
            dec, fix = (
                "auto-fix",
                "weir line on the NLD route at the NLD crest (closures / pipe gates shut), 2026 inundation set",
            )
            what = (
                f"NLD '{r.system}' ({bank(r.states)}): {'no weir' if r.n_weir == 0 else f'weir on {r.n_weir} of {r.n_cross} crossings'}; model crest p50 {r.model_p50:.2f} vs NLD p10 "
                f"{r.nld_p10:.2f} m; MHHW+0.6 crosses it"
            )
            bed = "2026"
        else:
            c26 = (
                S26.loc[r.system_id, "fix_switch_km2"]
                if r.system_id in S26.index
                else np.nan
            )
            dec = "auto-leave"
            fix = "none in storm sets (decided 11-04: Sandy overtopped / MOTF wet); same line as the inundation row if the user extends the rule"
            what = (
                f"NLD '{r.system}' ({bank(r.states)}): {'no weir' if r.n_weir == 0 else f'weir on {r.n_weir} of {r.n_cross} crossings'}; model crest p50 {r.model_p50:.2f} vs NLD p10 "
                f"{r.nld_p10:.2f} m at Sandy {r.level_p50:.2f} (2026 bed: {c26:.3f} km2)"
            )
            bed = "both"
        add(
            id=f"B{n:03d}",
            bed=bed,
            check="S3a" + ("/S4" if bank(r.states) != "NJ" else ""),
            rule="S",
            lon=round(lon, 5),
            lat=round(lat, 5),
            what=what,
            independent_source="NLD FeatureServer route Z (2026-11-04 pull)",
            proposed_fix=fix,
            consequence_km2=round(r.fix_switch_km2, 3),
            level_m=round(r.level_p50, 2),
            near_sandy_water="yes",
            near_asset="",
            decision=dec,
            confidence="M" if key == "2026_inund" else "H",
            evidence=f"out/nld_systems_{key}.csv (line alone, re-walk: moves {r.fix_move_km2:.3f} km2 > 0.10 m)",
        )
        n += 1
add(
    id=f"B{n:03d}",
    bed="both",
    check="S3a/S4",
    rule="S",
    lon=-75.3660,
    lat=39.8530,
    what="Chester PA: NLD route crossings in Chester Creek read low (weir redrawn off the creek 11-14); raising the "
    "route would dam the creek, not close a gap",
    independent_source="NLD route; chester_nld4805000005_redraw_2026-11-14",
    proposed_fix="none",
    consequence_km2=0.0,
    level_m=4.32,
    near_sandy_water="yes",
    near_asset="Chester Operations 0.17 km",
    decision="auto-leave",
    confidence="H",
    evidence="out/nld_crossings_*.csv cluster 1-6 (model -0.9..0.1 m = channel)",
)
n += 1

# ---------------------------------------------------------------- S3a: registry + pixel + frontage (families)
add(
    id=f"B{n:03d}",
    bed="both",
    check="S3a",
    rule="S",
    lon=-74.150,
    lat=40.449,
    what="Registry lines vs their bed and NLD: the only line held > 0.30 m below both is Keansburg's levee / bayfront "
    "dune (0.5-1.0 m below NLD and the lidar, crest 5.6-5.9 m); every other 'low run' is a building beside the line",
    independent_source="NLD route Z; bed pixel crest",
    proposed_fix="none (crest 2 m above Sandy)",
    consequence_km2=0.0,
    level_m=3.61,
    near_sandy_water="yes",
    near_asset="",
    decision="auto-leave",
    confidence="H",
    evidence="out/registry_*.csv, registry_runs_*.csv",
)
n += 1
add(
    id=f"B{n:03d}",
    bed="2012",
    check="S3a/S4",
    rule="B1",
    lon=-75.30,
    lat=39.36,
    what="Pixel bed misses the NLD crest by > 0.5 m on 22 % of NLD route length on the 2012 bed (11.8 % on 2026): "
    "Delaware dikes in CUDEM (Durham 1.98 vs 1.23, Sheppard Davis 2.73 vs 2.04, Jones Island 2.68 vs 1.99, "
    "Hancocks Bridge, Sayres Neck, Tinicum Darby Ck)",
    independent_source="NLD route Z",
    proposed_fix="none to the bed (narrower than a cell: weir form); any NLD weir "
    "takes the NLD Z, not the 2012 lidar",
    consequence_km2=0.0,
    level_m="",
    near_sandy_water="yes",
    near_asset="",
    decision="auto-leave",
    confidence="M",
    evidence="out/nld_pixel_2012.csv vs nld_pixel_2026.csv",
)
n += 1
for b in ("2012", "2026"):
    D = pd.read_csv(OUT / f"frontage_{b}.csv")
    g = (D.pixel_min - D.graph_sill)[D.graph_sill > 0]
    add(
        id=f"B{n:03d}",
        bed=b,
        check="S3a",
        rule="S",
        lon=-74.40,
        lat=39.50,
        what=(
            f"Ocean frontage on the mesh: graph sill median {g.median():.2f} m below the stretch's lowest pixel crest; "
            f"{int(D.flag.sum())} of {len(D)} 500 m stretches have the Sandy beach level between them"
        ),
        independent_source="the bed's own pixel crest (2010 USACE / modern lidar dune)",
        proposed_fix="none to the bed; a dune-crest weir (Sea Bright form) is a 3.0 step-4 question on the new mesh",
        consequence_km2=round(D.fix_switch_km2.sum(), 3),
        level_m=round(D.beach_level.median(), 2),
        near_sandy_water="yes",
        near_asset="",
        decision="auto-leave",
        confidence="M",
        evidence=(
            f"out/frontage_{b}.csv: static switch per stretch <= {D.fix_switch_km2.max():.3f} km2 (back bay floods "
            "the same land); overwash VOLUME not measured"
        ),
    )
    n += 1

# ---------------------------------------------------------------- S3b: pockets (hand decisions)
P = {
    k: pd.read_csv(OUT / f"pockets_{k}.csv")
    for k in ("2012_storm", "2026_storm", "2026_inund")
}


def prow(key, lon, lat):
    d = P[key]
    i = int(np.argmin(np.hypot(d.lon - lon, d.lat - lat)))
    return d.iloc[i]


S3B = [
    (
        "2012_storm",
        -75.3237,
        39.8028,
        "both",
        "C3/S",
        "Gibbstown / Greenwich Twp valleys held behind US 130 / I-295 embankments (MOTF 100 % wet behind; 2026 "
        "inundation: 1.24 km2 held, lowering the sill switches 2.36 km2)",
        "NJDOT / NBI culvert inventory + the user's 11-09 eye check (open culverts)",
        "registry drn: promote gloucester_culverts_v11 (7 culverts, candidate) to both dated sets; re-place on the 3.0 mesh",
        "auto-fix",
        "H",
        "Mickleton Peaking Plant 3.4 km",
    ),
    (
        "2012_storm",
        -75.2890,
        39.8082,
        "both",
        "C3/S",
        "Greenwich Twp valley (Moss Branch / Still Run) held behind US 130 / I-295",
        "NJDOT culverts 0821154/56/57/58 (gloucester_culverts_v11)",
        "same drn as above",
        "auto-fix",
        "H",
        "",
    ),
    (
        "2026_storm",
        -73.9833,
        40.2758,
        "2026",
        "C3",
        "Lake Takanassee ocean outlet under Ocean Ave closed at a FLAT 3.1 m in the 2026 bed (modern lidar); the 2012 bed, "
        "CUDEM, NJ 10 ft and USACE 2010 all read 0-1 m there (a deck / hydro-flattened surface?)",
        "older lidar (CUDEM, NJ 10 ft, USACE 2010); NBI / imagery to confirm",
        "lower-only to the 2012-bed ground inside the outlet channel (C3), 2026 bed",
        "EYE CHECK",
        "M",
        "2 HWMs within 500 m",
    ),
    (
        "2026_inund",
        -74.3466,
        40.4198,
        "2026",
        "S",
        "Sayreville: 0.32 km2 of ground at ~0.3 m held behind a 4 m, 4.5 m-wide embankment at MHHW+0.6 (all sources "
        "agree on the embankment)",
        "NJDOT culvert inventory / imagery",
        "culvert drn (registry) if a creek passes under; else none",
        "EYE CHECK",
        "M",
        "Sayreville Energy Center 2.1 km",
    ),
    (
        "2026_storm",
        -75.0944,
        39.9008,
        "2026",
        "S",
        "Gloucester City / Brooklawn: 0.11 km2 (Sandy) / 0.23 km2 (MHHW+0.6) at ~0.6 m held behind a 3.4-4 m embankment "
        "(all sources agree); lowering one link frees nothing (a culvert path, not a bed spike)",
        "NJDOT culvert inventory / imagery",
        "culvert drn (registry, Gloucester-culvert form) if a creek passes under",
        "EYE CHECK",
        "M",
        "Gloucester Substation 1.3 km; Covanta Camden 1.3 km",
    ),
    (
        "2026_storm",
        -73.9966,
        40.2307,
        "2026",
        "S",
        "Deal Lake flume: the 2026 bed closes the lake's ocean outlet at ~3.1 m (2012 bed opens at ~2.0-2.3 m); the flume "
        "is a gated culvert",
        "flume tide gates (gated: shut in storms, the lake is a pool)",
        "none to the bed; a gate / drn registry row if the lake's exchange matters",
        "auto-leave",
        "M",
        "1 HWM within 500 m",
    ),
    (
        "2012_storm",
        -74.0259,
        40.1390,
        "2012",
        "S",
        "Wreck Pond / Neptune: held 0.17 km2 by a crest 6 cm above the waves-off Sandy level (MOTF 97 % wet)",
        "all tiers agree (3.0-3.3 m)",
        "none: the level, not the bed (waves-off; setup would top it)",
        "auto-leave",
        "H",
        "",
    ),
    (
        "2012_storm",
        -74.0078,
        40.1978,
        "2012",
        "B2",
        "Spring Lake / Lake Como / Silver Lake: the 2012 bed's 2010 USACE beach tier holds a 4.1-5.2 m dune CUDEM no longer "
        "shows (MOTF wet behind; waves-off level 2.76 below the crest)",
        "USACE 2010 lidar = the pre-Sandy dune (rule B2)",
        "none (the rule; Sandy's overtopping needs waves on)",
        "auto-leave",
        "H",
        "",
    ),
    (
        "2026_storm",
        -74.0371,
        40.7839,
        "2026",
        "S",
        "Secaucus / North Bergen: 0.16 km2 held by a 1.7 m sill 8 cm above Sandy; ridge in every source (1.95-2.02 m); "
        "no single link frees it",
        "all tiers agree",
        "none",
        "auto-leave",
        "M",
        "Homestead Substation 0.7 km",
    ),
    (
        "2026_inund",
        -75.1859,
        39.8966,
        "2026",
        "S",
        "Philadelphia Navy Yard: 0.28 km2 held at MHHW+0.6 behind the yard's 3.8-5.2 m edge (all sources)",
        "all tiers agree",
        "none",
        "auto-leave",
        "M",
        "Navy Yard Peaker 0.75 km",
    ),
    (
        "2026_inund",
        -74.0938,
        40.5689,
        "2026",
        "S",
        "Staten Island New Dorp / Oakwood Beach: 0.31 km2 held at MHHW+0.6 behind a 2.8 m, 21 m-wide berm (all sources); "
        "the NLD Oakwood Creek W Bank levee (2.83 m) is not needed for it",
        "all tiers agree; NLD",
        "none",
        "auto-leave",
        "M",
        "",
    ),
    (
        "2012_storm",
        -74.7592,
        40.1307,
        "both",
        "S",
        "Bordentown: 0.05 km2 at 0.56 m behind a 7 m rail / road fill (MOTF 100 % wet): a culvert the bed cannot hold",
        "all tiers agree on the fill",
        "culvert drn if ever wanted",
        "auto-leave",
        "M",
        "small (0.05 km2)",
    ),
]
for key, lon, lat, bed, rule, what, src, fix, dec, conf, asset in S3B:
    r = prow(key, lon, lat)
    sw = r.lower_switch_km2 if np.isfinite(r.lower_switch_km2) else 0.0
    q = ""
    if dec == "EYE CHECK":
        q = {
            "C3": "Is there an open channel (bridge or culvert) under Ocean Ave at the Lake Takanassee outlet today "
            "(2023-25 imagery), as in 2012? Yes -> lower-only paint to the 2012-bed channel on the 2026 bed. "
            "No (filled / pipe only) -> leave; a small culvert becomes a registry drn.",
        }.get(
            rule,
            "Does a creek or culvert pass under the embankment here (look for a channel either side)? "
            "Yes -> a culvert drn row in the registry (Gloucester form, NJDOT span). No -> leave: the "
            "ground behind is genuinely cut off.",
        )
    add(
        id=f"B{n:03d}",
        bed=bed,
        check="S3b" + ("/S4" if r.bank in ("DE", "PA", "StatenIsland") else ""),
        rule=rule,
        lon=lon,
        lat=lat,
        what=what,
        independent_source=src,
        proposed_fix=fix,
        consequence_km2=round(max(r.held_km2, sw), 3),
        level_m=round(r.level_m, 2),
        near_sandy_water="yes",
        near_asset=asset,
        decision=dec,
        confidence=conf,
        evidence=(
            f"out/pockets_{key}.csv: held {r.held_km2:.3f} km2, sill {r.sill_m:.2f}, ground p50 {r.ground_p50:.2f}, "
            f"pixel ridge {r.pix_sill:.2f} ({r.ridge_width_m:.0f} m wide), lowering switches {sw:.3f} km2"
            + (
                f", MOTF wet {r.motf_wet_share:.2f}"
                if np.isfinite(r.motf_wet_share)
                else ""
            )
            + "; tiers out/ridge_tiers.csv"
        ),
        ge_link=ge(lat, lon) if dec == "EYE CHECK" else "",
        question=q,
    )
    n += 1

C = pd.DataFrame(rows, columns=COLS)
C.to_csv(HERE / "candidates.csv", index=False)
print(C.groupby(["check", "decision"]).size())
print(len(C), "rows;", (C.decision == "EYE CHECK").sum(), "eye checks")
