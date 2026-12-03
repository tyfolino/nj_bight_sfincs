"""Markdown tables from compare_tile.py's *_stats.json (raw, geoid shift 0) + the geoid shift per tile.

A constant shift moves median / p5 / p95 / mean by exactly that constant, so it is added here; the
|d| > x fractions are quoted RAW (the shift is 0-3.5 cm, small against 0.5 m).

python -I summarize.py <work_dir> > tables.md
"""

import json
import sys
from pathlib import Path

# tile: (label, pre-Sandy project, assumed geoid, add-to-GEOID12B in m from geoid_offsets.csv)
TILES = {
    "n40x75_w074x25": (
        "NE NJ waterfront (Newark, Elizabeth, Bayonne, Jersey City, Linden)",
        "nj_northeast_2007",
        "GEOID03",
        0.025,
    ),
    "n40x25_w074x25": (
        "Ocean Co. north (Mantoloking, Brick, Pt Pleasant, Lakewood)",
        "nj_3coastalcounties_2011",
        "GEOID09",
        0.000,
    ),
    "n40x00_w074x25": (
        "Ocean Co. (Seaside, Toms River, Island Beach)",
        "nj_3coastalcounties_2011",
        "GEOID09",
        0.000,
    ),
    "n39x25_w075x00": (
        "Cape May bay shore (Villas, Reeds Beach, Cape May CH)",
        "nj_south_2008",
        "GEOID03",
        0.035,
    ),
}


def row(label, s, g):
    if not s.get("n"):
        return f"| {label} | 0 | | | | | | |"
    return (
        f"| {label} | {s['km2']:.1f} | {s['median']:+.3f} | {s['median'] + g:+.3f} | {s['p5'] + g:+.2f} | "
        f"{s['p95'] + g:+.2f} | {s['nmad']:.3f} | {100 * s['frac_abs_gt_0.5']:.1f} % |"
    )


def main(work):
    hdr = (
        "| area / subset | km² | median raw | median geoid-corr. | p5 | p95 | NMAD | abs Δ > 0.5 m |\n"
        "|---|---|---|---|---|---|---|---|"
    )
    print(hdr)
    for tile, (label, proj, geo, g) in TILES.items():
        f = Path(work) / f"{tile}_stats.json"
        if not f.exists():
            continue
        r = json.loads(f.read_text())
        print(
            row(
                f"**{label}** ({proj}, {geo} +{g * 100:.1f} cm) — all land > MHHW",
                r["all_land"],
                g,
            )
        )
        print(row("&nbsp;&nbsp;land < 5 m NAVD88", r["low_land_lt5m"], g))
        print(
            row(
                "&nbsp;&nbsp;outside building footprints",
                r["land_outside_buildings"],
                g,
            )
        )
        for src, s in r["by_source"].items():
            if s.get("n"):
                sk = dict(s, km2=s["n"] * r["px_km2"])
                print(row(f"&nbsp;&nbsp;today's source = {src}", sk, g))
    print()
    print(
        "| tile | pre-Sandy nodata (tile) | land compared km² | land today only (pre < MHHW) km² | land pre only km² | flat share in mapped water: pre / CUDEM |"
    )
    print("|---|---|---|---|---|---|")
    for tile in TILES:
        f = Path(work) / f"{tile}_stats.json"
        if not f.exists():
            continue
        r = json.loads(f.read_text())
        print(
            f"| {tile} | {100 * r['pre_nodata_frac_tile']:.0f} % | {r['land_km2']} | {r['land_cur_only_km2']} | "
            f"{r['land_pre_only_km2']} | {r['flat_frac_pre_in_water_mask']} / {r['flat_frac_cudem_in_water_mask']} |"
        )


if __name__ == "__main__":
    main(sys.argv[1])
