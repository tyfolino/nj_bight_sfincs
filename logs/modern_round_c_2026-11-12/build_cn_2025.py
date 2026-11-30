"""Curve numbers from NLCD 2025 with scripts/build_cn_nj.py's rule, unchanged (2026-11-12, round c).

    NJ_DOMAIN=v4 PYTHONPATH=$PWD python logs/modern_round_c_2026-11-12/build_cn_2025.py

build_cn_nj.py is IMPORTED, not edited (job 63843110 runs on the repo): its module globals NLCD / OUT /
OUT_DIR are redirected to round_c, and its SSURGO fetch is wrapped by a parquet cache so both years use
ONE fetch. Run under NJ_DOMAIN=v4 because cn_v4 (the 1.1.0 CN) was built under v4 (region_v4 bbox).

Writes, in /scratch/.../modern_2026/derived/round_c/:
  ssurgo_hsg_v4_<date>.parquet   the SDA polygons (HSG code), fetched today
  cn_2012check_v4.nc             NLCD 2012 C1V2 x today's SSURGO: the reproduction check against cn_v4
  cn_2025_v4.nc                  NLCD 2025 C1V2 x today's SSURGO (the round-c product)
"""

import sys
from pathlib import Path

import geopandas as gpd

REPO = Path("/cache/home/tpj8/nj_bight_sfincs")
sys.path.insert(0, str(REPO / "scripts"))
import build_cn_nj as b  # noqa: E402

RC = Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026/derived/round_c")
NL = Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026/nlcd")
CACHE = RC / "ssurgo_hsg_v4_2026-11-12.parquet"

_fetch = b.fetch_hsg_polygons


def cached(bbox, tile_deg=0.25, tile_fn=None):
    if tile_fn is None and CACHE.exists():
        print(f"  SSURGO from cache {CACHE}", flush=True)
        return gpd.read_parquet(CACHE)
    g = _fetch(bbox, tile_deg=tile_deg, tile_fn=tile_fn)
    if tile_fn is None:
        g.to_parquet(CACHE)
    return g


b.fetch_hsg_polygons = cached
b.OUT_DIR = RC
for year in sys.argv[1:] or ("2012", "2025"):
    b.NLCD = NL / f"nlcd_{year}_C1V2_v4.tif"
    b.OUT = RC / ("cn_2012check_v4.nc" if year == "2012" else f"cn_{year}_v4.nc")
    print(f"== {year}: {b.NLCD} -> {b.OUT}", flush=True)
    b.main()
