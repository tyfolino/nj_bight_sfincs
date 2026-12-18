"""S2 / S5: measured channel depth at each A12 inflow gauge (USGS channel measurements, api.waterdata.usgs.gov).

Mean depth = channel_area / channel_width of each discharge measurement (the riverbeds_v4 method, which took the
Delaware / Raritan depths from the same USGS channel measurements). Kept: measurements since 1990 with width and
area, flow between the 25th and 75th percentile of that site's measured flows (ordinary flow: what a lidar flight
sees). Reported: median mean depth, its IQR, median width, n. Raw JSON in cache/nwis_meas/ (one file per site).
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

import geopandas as gpd
import pandas as pd

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
W = REPO / "logs/bed_sweep_2026-12-18/water"
CACHE = W / "cache/nwis_meas"
URL = (
    "https://api.waterdata.usgs.gov/ogcapi/v0/collections/channel-measurements/items"
    "?monitoring_location_id=USGS-{s}&limit=10000&f=json"
)
FT = 0.3048


def fetch(site):
    p = CACHE / f"{site}.json"
    if not p.exists():
        req = urllib.request.Request(
            URL.format(s=site), headers={"User-Agent": "bed-sweep-client/1.0"}
        )
        with urllib.request.urlopen(req, timeout=120) as r:
            p.write_bytes(r.read())
        time.sleep(0.5)
    return json.loads(p.read_text())


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    a12 = gpd.read_file(
        REPO / "logs/refine_rivers_2026-12-01/refine_rivers_A12.geojson"
    )
    sites = sorted({s for v in a12.sources for s in str(v).split()})
    rows = []
    for s in sites:
        try:
            d = fetch(s)
        except Exception as e:  # noqa: BLE001
            rows.append(dict(site=s, n=0, note=f"fetch failed: {e}"))
            continue
        P = pd.DataFrame([f["properties"] for f in d.get("features", [])])
        if P.empty:
            rows.append(dict(site=s, n=0, note="no channel measurements"))
            continue
        for c in ["channel_flow", "channel_width", "channel_area"]:
            P[c] = pd.to_numeric(P[c], errors="coerce")
        P["year"] = pd.to_datetime(P.time, utc=True, errors="coerce").dt.year
        P = P[
            (P.year >= 1990)
            & (P.channel_width > 0)
            & (P.channel_area > 0)
            & (P.channel_flow > 0)
        ]
        P = P[P.channel_width_unit.eq("ft") & P.channel_area_unit.eq("ft^2")]
        if len(P) < 3:
            rows.append(dict(site=s, n=len(P), note="too few measurements since 1990"))
            continue
        q25, q75 = P.channel_flow.quantile([0.25, 0.75])
        Q = P[(P.channel_flow >= q25) & (P.channel_flow <= q75)]
        dep = Q.channel_area / Q.channel_width * FT
        rows.append(
            dict(
                site=s,
                n=len(Q),
                n_all=len(P),
                depth_med_m=float(dep.median()),
                depth_q25_m=float(dep.quantile(0.25)),
                depth_q75_m=float(dep.quantile(0.75)),
                width_med_m=float((Q.channel_width * FT).median()),
                flow_med_m3s=float((Q.channel_flow * FT**3).median()),
                years=f"{int(P.year.min())}-{int(P.year.max())}",
                note="",
            )
        )
        print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(
        W / "out/a12_gauge_depths.csv", index=False, float_format="%.3f"
    )


if __name__ == "__main__":
    main()
