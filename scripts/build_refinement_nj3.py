#!/usr/bin/env python
"""Write Model 3.0.0's (`nj3`) quadtree refinement polygons: nj2's frozen recipe, unchanged,
plus the A12 river band at level 4 (12.5 m). Read-only on every input.

    PYTHONPATH=$PWD python scripts/build_refinement_nj3.py            # -> data/nj3_design/
    PYTHONPATH=$PWD python scripts/build_refinement_nj3.py --out-dir <dir> --check-only

Writes ``refinement_nj3.geojson`` in ``--out-dir`` (default ``data/nj3_design``).

WHAT IS CARRIED, BY NAME (CLAUDE.md §5 trap #1: a ported recipe silently drops polygons):

* nj2: ``data/nj2_design/refinement_nj2.geojson`` as the frozen nj2 mesh was built from it
  (md5 ``cf1b38cc…`` = ``logs/nj2_freeze_2026-11-14/j2_expected.md5``), every row byte for
  byte in geometry and attributes. A different md5 refuses.
* A12 (user 2026-12-01, ``logs/refine_rivers_2026-12-01/README.md``): every channel that carries
  a modelled river inflow, from its source to open water, at 12.5 m within 25 m of its NHDPlus HR
  centreline wherever narrower than 25 m and no deeper than −4.5 m — 57 channels, 239 km, 51 of 61
  inflows. The source file holds 48 MultiPolygons + 9 Polygons; hydromt's builder reads
  ``polbuf.exterior`` and CRASHES on a MultiPolygon, and a ``geom_type == "Polygon"`` filter would
  silently drop 48 channels. So the rows are EXPLODED (each part keeps its row's name) and the
  NAME SET is checked: all 57 must survive. Interior rings (1 row has a hole) are kept.
  zmin / zmax become −99999 / +99999: the depth rule was applied when the channels were selected,
  and hydromt only skips its per-cell bed min/max for a polygon outside ±20000.

The file is a BUILD input only. The fingerprint is the frozen mesh's, never this file's.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NJ2_FILE = ROOT / "data" / "nj2_design" / "refinement_nj2.geojson"
NJ2_MD5 = "cf1b38ccd531ee7f99c7f8d1fbbd9718"
A12_FILE = ROOT / "logs" / "refine_rivers_2026-12-01" / "refine_rivers_A12.geojson"
A12_MD5 = "af7a0e2d098edb8fe4189908101109db"
A12_N_CHANNELS = 57
A12_LEVEL = 4
UNGATED = 99999.0
EPSG = 32618
COLUMNS = ["name", "refinement_level", "zmin", "zmax", "why", "geometry"]


def _md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def _require(path: Path, md5: str | None) -> None:
    if not path.exists():
        sys.exit(f"missing input: {path}")
    if md5 is not None and _md5(path) != md5:
        sys.exit(f"{path}: md5 {_md5(path)} != pinned {md5} — not the recipe 3.0 is built on")


def a12_band(a12: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """A12 as hydromt-safe level-4 rows: exploded, ungated, in the mesh CRS, name set intact."""
    names_in = set(a12["name"])
    if len(names_in) != len(a12):
        raise ValueError("A12 names are not unique per row")
    out = a12.to_crs(EPSG).explode(index_parts=False).reset_index(drop=True)
    out = out[~out.geometry.is_empty]
    bad = sorted(set(out.geom_type) - {"Polygon"})
    if bad:
        raise ValueError(f"A12 parts of type {bad} after explode")
    lost = names_in - set(out["name"])
    if lost:
        raise ValueError(f"A12 channels lost in the explode: {sorted(lost)}")
    if set(out["refinement_level"]) != {A12_LEVEL}:
        raise ValueError(f"A12 levels {sorted(set(out['refinement_level']))} != {{4}}")
    out["zmin"] = -UNGATED
    out["zmax"] = UNGATED
    return out[COLUMNS]


def build(nj2: gpd.GeoDataFrame, a12: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    if nj2.crs.to_epsg() != EPSG:
        raise ValueError(f"nj2 refinement CRS {nj2.crs} != EPSG:{EPSG}")
    band = a12_band(a12)
    clash = set(nj2["name"]) & set(band["name"])
    if clash:
        raise ValueError(f"A12 names collide with nj2's: {sorted(clash)}")
    merged = pd.concat([nj2[COLUMNS], band], ignore_index=True)
    return gpd.GeoDataFrame(merged, geometry="geometry", crs=f"EPSG:{EPSG}")


def summary(nj2: gpd.GeoDataFrame, out: gpd.GeoDataFrame) -> str:
    lines = [f"rows: nj2 {len(nj2)} + A12 parts {len(out) - len(nj2)} = {len(out)}"]
    lines.append(
        "levels: " + str(out["refinement_level"].value_counts().sort_index().to_dict())
    )
    n2 = set(nj2["name"])
    lines.append(
        f"names: nj2 {len(n2)} kept {len(n2 & set(out['name']))}; "
        f"A12 {len(set(out['name']) - n2)}"
    )
    lines.append("types: " + str(out.geom_type.value_counts().to_dict()))
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out-dir", type=Path, default=ROOT / "data" / "nj3_design")
    ap.add_argument("--check-only", action="store_true", help="build + check, write nothing")
    a = ap.parse_args()
    _require(NJ2_FILE, NJ2_MD5)
    _require(A12_FILE, A12_MD5)
    nj2 = gpd.read_file(NJ2_FILE)
    a12 = gpd.read_file(A12_FILE)
    if a12["name"].nunique() != A12_N_CHANNELS:
        sys.exit(f"A12 has {a12['name'].nunique()} channels, expected {A12_N_CHANNELS}")
    out = build(nj2, a12)
    print(summary(nj2, out))
    if a.check_only:
        return
    a.out_dir.mkdir(parents=True, exist_ok=True)
    dst = a.out_dir / "refinement_nj3.geojson"
    tmp = dst.with_suffix(".tmp.geojson")
    out.to_file(tmp, driver="GeoJSON")
    tmp.replace(dst)  # atomic: a half-written refinement file must never be read
    print(f"wrote {dst}  md5 {_md5(dst)}")


if __name__ == "__main__":
    main()
