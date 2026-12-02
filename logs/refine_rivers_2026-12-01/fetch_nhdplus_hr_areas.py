#!/usr/bin/env python
"""Fetch NHDPlus HR NHDArea (layer 8: StreamRiver 460, CanalDitch 336) and NHDWaterbody
(layer 9: Lake/Pond 390, Reservoir 436, SwampMarsh 466, Estuary 493) over the nj2 ring, in the
same 0.2-degree tiles as fetch_nhdplus_hr.py, for channel widths and for telling a lake /
swamp ArtificialPath from a channel. Cache: /scratch/tpj8/nhdplus_hr/tiles/{area,wb}_*.geojson"""
import json, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import geopandas as gpd, numpy as np, shapely

ROOT = Path(__file__).resolve().parents[2]
OUT = Path("/scratch/tpj8/nhdplus_hr/tiles")
URL = "https://hydro.nationalmap.gov/arcgis/rest/services/NHDPlus_HR/MapServer/{}/query"
KINDS = (("area", 8, "ftype IN (460, 336)"), ("wb", 9, "ftype IN (390, 436, 466, 493)"))
T = 0.2
ring = gpd.read_file(ROOT / "data" / "region_nj2.geojson").to_crs(4326).union_all()

def get(layer, params):
    q = URL.format(layer) + "?" + urllib.parse.urlencode(params)
    for k in range(6):
        try:
            with urllib.request.urlopen(q, timeout=300) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            print("retry", k, e, flush=True); time.sleep(10 * (k + 1))
    raise RuntimeError(q)

def tile(kind, layer, where, x0, y0):
    f = OUT / f"{kind}_{x0:+.2f}_{y0:+.2f}.geojson"
    if f.exists():
        return f.name, "cached"
    feats, off = [], 0
    while True:
        d = get(layer, dict(where=where, geometry=f"{x0},{y0},{x0+T},{y0+T}",
                            geometryType="esriGeometryEnvelope", inSR=4326,
                            spatialRel="esriSpatialRelIntersects", outFields="ftype,gnis_name",
                            outSR=4326, maxAllowableOffset=0.00002, resultOffset=off,
                            resultRecordCount=1000, f="geojson"))
        feats += d["features"]
        if len(d["features"]) < 1000:
            break
        off += 1000
    tmp = f.with_suffix(".tmp"); tmp.write_text(json.dumps({"type": "FeatureCollection", "features": feats})); tmp.rename(f)
    return f.name, len(feats)

xs = np.round(np.arange(-75.8, -73.5, T), 2); ys = np.round(np.arange(38.6, 41.0, T), 2)
todo = [(k, l, w, x, y) for (k, l, w) in KINDS for x in xs for y in ys
        if ring.intersects(shapely.box(x, y, x + T, y + T))]
print(len(todo), "tiles", flush=True)
with ThreadPoolExecutor(6) as ex:
    for r in ex.map(lambda a: tile(*a), todo):
        print(*r, flush=True)
