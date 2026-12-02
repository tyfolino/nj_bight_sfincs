#!/usr/bin/env python
"""Fetch NHDPlus HR NetworkNHDFlowline (with value-added attributes) over the nj2 ring,
TotDASqKm >= 2, in 0.2-degree tiles, from The National Map REST service (the S3 HU4 GDBs
crawl at ~25 kB/s from Amarel, 2026-12-01). Cache: /scratch/tpj8/nhdplus_hr/tiles/.
    python logs/refine_rivers_2026-12-01/fetch_nhdplus_hr.py
"""
import json, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import geopandas as gpd, shapely

ROOT = Path(__file__).resolve().parents[2]
OUT = Path("/scratch/tpj8/nhdplus_hr/tiles"); OUT.mkdir(parents=True, exist_ok=True)
URL = "https://hydro.nationalmap.gov/arcgis/rest/services/NHDPlus_HR/MapServer/3/query"
FIELDS = ("nhdplusid,gnis_name,ftype,fcode,streamorde,hydroseq,dnhydroseq,levelpathi,"
          "totdasqkm,lengthkm,minelevsmo,maxelevsmo,qema")
T = 0.2
ring = gpd.read_file(ROOT / "data" / "region_nj2.geojson").to_crs(4326).union_all()

def get(params):
    q = URL + "?" + urllib.parse.urlencode(params)
    for k in range(5):
        try:
            with urllib.request.urlopen(q, timeout=300) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            print("retry", k, e, flush=True); time.sleep(10 * (k + 1))
    raise RuntimeError(q)

def tile(x0, y0):
    f = OUT / f"fl_{x0:+.2f}_{y0:+.2f}.geojson"
    if f.exists():
        return f.name, "cached"
    feats, off = [], 0
    while True:
        d = get(dict(where="totdasqkm>=2", geometry=f"{x0},{y0},{x0+T},{y0+T}",
                     geometryType="esriGeometryEnvelope", inSR=4326,
                     spatialRel="esriSpatialRelIntersects", outFields=FIELDS, outSR=4326,
                     resultOffset=off, resultRecordCount=2000, f="geojson"))
        feats += d["features"]
        if not d.get("exceededTransferLimit") and not (d.get("properties") or {}).get("exceededTransferLimit"):
            if len(d["features"]) < 2000:
                break
        off += 2000
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
    tmp.rename(f)
    return f.name, len(feats)

import numpy as np
xs = np.round(np.arange(-75.8, -73.5, T), 2); ys = np.round(np.arange(38.6, 41.0, T), 2)
todo = [(x, y) for x in xs for y in ys if ring.intersects(shapely.box(x, y, x + T, y + T))]
print(len(todo), "tiles", flush=True)
with ThreadPoolExecutor(6) as ex:
    for r in ex.map(lambda a: tile(*a), todo):
        print(*r, flush=True)
