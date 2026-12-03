"""Geoid model separations at the sample areas (PROJ CDN grids, read over the network).

NAVD88 height H = h_ellipsoid - N.  The same ground processed with geoid A and geoid B differs by
H_A - H_B = N_B - N_A.  To move a GEOID03 / GEOID09 product onto GEOID12B, ADD (N_old - N_12B).

Run:  source /scratch/tpj8/ncei_tools_scratch/env.sh; PROJ_NETWORK=ON python -I geoid_offsets.py
"""

import csv
import sys

import pyproj
from pyproj.transformer import Transformer

pyproj.network.set_network_enabled(True)

PTS = {
    "Newark/Elizabeth": (40.68, -74.15),
    "Jersey City": (40.72, -74.06),
    "Meadowlands": (40.80, -74.08),
    "Seaside/Toms River": (39.95, -74.12),
    "Mantoloking": (40.04, -74.05),
    "Lakewood": (40.08, -74.21),
    "Villas (Cape May bay side)": (39.10, -74.90),
    "Fortescue/Port Norris": (39.25, -75.05),
}
GRIDS = {
    "GEOID03": "us_noaa_geoid03_conus.tif",
    "GEOID09": "us_noaa_geoid09_conus.tif",
    "GEOID12B": "us_noaa_g2012bu0.tif",
    "GEOID18": "us_noaa_g2018u0.tif",
}


def geoid_n(grid, lat, lon):
    t = Transformer.from_pipeline(
        "+proj=pipeline +step +proj=axisswap +order=2,1 "
        "+step +proj=unitconvert +xy_in=deg +xy_out=rad "
        f"+step +proj=vgridshift +grids={grid} +multiplier=1 "
        "+step +proj=unitconvert +xy_in=rad +xy_out=deg +step +proj=axisswap +order=2,1"
    )
    return t.transform(lat, lon, 0.0)[2]


def main(out):
    rows = []
    for name, (lat, lon) in PTS.items():
        n = {g: geoid_n(f, lat, lon) for g, f in GRIDS.items()}
        rows.append(
            {
                "site": name,
                "lat": lat,
                "lon": lon,
                **{f"N_{g}": round(v, 4) for g, v in n.items()},
                # shift to ADD to a product so it reads on GEOID12B
                "add_03_to_12B_m": round(n["GEOID03"] - n["GEOID12B"], 4),
                "add_09_to_12B_m": round(n["GEOID09"] - n["GEOID12B"], 4),
                "add_12B_to_18_m": round(n["GEOID12B"] - n["GEOID18"], 4),
            }
        )
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "geoid_offsets.csv")
