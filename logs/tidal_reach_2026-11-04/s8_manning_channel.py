#!/usr/bin/env python
"""manning_channel_v4e: Manning n 0.02 on every hierarchy-painted channel pixel of riverbeds_hierarchy_v4e. 2026-11-04.

    python s8_manning_channel.py          -> /scratch/.../elevation_v4/riverbeds/manning_channel_v4e/*.tif + .vrt,
                                             out/manning_channel_v4e.csv (per reach: pixels, km2, how many change)

WHY (decision 4, user 11-04): manning_water_v4 keeps the marsh n where NLCD 90 / 95 lies inside a tidal-looking
polygon, and on narrow reaches that polygon IS the channel: 1.0.0's uv tables carry n 0.03-0.14 on channel at the
reach heads (upper Christina, Cohansey, Mullica, Wading, the whole tidal Bass). The hierarchy paints a reach's
channel only BELOW MLLW (tier 2) or as the shaped section from MLLW at the bank to d_c on the axis (tiers 1, 3, 4),
so every painted pixel is tidal channel bed: n 0.02, the manning_water_v4 value for open water.

Coverage = the tier rasters of riverbeds_hierarchy_tier_v4e.vrt (40 members), tier > 0 -> 0.02, else NoData (-9999,
as manning_water_v4). Same 5 m grids as the members, EPSG:32618; one tif per member + a VRT.
⚠️ "Painted" = where the hierarchy value differed from the merge by > 0.10 m (TOL_M). Channel pixels where the merge
already followed the hierarchy (real CUDEM / a survey overlay, tier 0) are NOT covered: they keep their n.
Painted with rebuild_subgrid.py --manning-overlay manning_water_v4 --manning-overlay manning_channel_v4e (later wins).

"Change": the n 1.0.0's subgrid holds at that pixel (_subgrid_p4_hierv4d/subgrid/manning_subgrid_lev{0..3}.tif =
the v1.1 bed's roughness; ROTATED, so each level is warped NEAREST onto the member grid through its own affine and
self-checked against rasterio.sample) vs 0.02. A pixel takes the finest level that is finite there.
"""
import os

os.environ.setdefault("PROJ_DATA", "/home/tpj8/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj")
import xml.etree.ElementTree as ET  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rasterio  # noqa: E402
from rasterio.warp import Resampling, reproject  # noqa: E402

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
RB = ROOT / "data/elevation_v4/riverbeds"  # -> /scratch/tpj8/nj_bight_sfincs_data/elevation_v4/riverbeds
TIER_VRT = RB / "riverbeds_hierarchy_tier_v4e.vrt"
OUT = RB / "manning_channel_v4e"
VRT = RB / "manning_channel_v4e.vrt"
N = 0.02
NODATA = -9999.0
MAN = [ROOT / f"experiments/v4_refreeze_swz/_subgrid_p4_hierv4d/subgrid/manning_subgrid_lev{i}.tif" for i in (3, 2, 1, 0)]


def members(vrt):
    root = ET.parse(vrt).getroot()
    return [(vrt.parent / e.text) if e.get("relativeToVRT") == "1" else Path(e.text) for e in root.iter("SourceFilename")]


def before_n(prof, shape):
    """1.0.0 / v4d subgrid n on this 5 m grid: finest finite level, nearest, through each raster's affine."""
    out = np.full(shape, np.nan, "f4")
    for p in MAN:
        with rasterio.open(p) as s:
            dst = np.full(shape, np.nan, "f4")
            reproject(rasterio.band(s, 1), dst, dst_transform=prof["transform"], dst_crs=prof["crs"],
                      resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
        out = np.where(np.isfinite(out), out, dst)
    return out


def selfcheck(prof, nb, rr, cc):
    """warp vs rasterio.sample at up to 200 painted pixels: must agree exactly."""
    if len(rr) == 0:
        return 1.0
    k = np.linspace(0, len(rr) - 1, min(200, len(rr))).astype(int)
    xs, ys = rasterio.transform.xy(prof["transform"], rr[k], cc[k])
    v = np.full(len(k), np.nan)
    for p in MAN:
        with rasterio.open(p) as s:
            w = np.array([x[0] for x in s.sample(list(zip(xs, ys)))], "f8")
        v = np.where(np.isfinite(v), v, w)
    a = nb[rr[k], cc[k]].astype("f8")
    ok = (np.isnan(a) & np.isnan(v)) | (np.abs(a - v) < 1e-6)
    return float(ok.mean())


def main():
    OUT.mkdir(exist_ok=True)
    rows, written = [], []
    for t in members(TIER_VRT):
        with rasterio.open(t) as s:
            tier = s.read(1)
            prof = s.profile
        paint = tier > 0
        reach = t.name.replace("riverbed_hier_", "").replace("_tier", "").rsplit("_v4", 1)[0]
        nb = before_n(prof, tier.shape)
        rr, cc = np.nonzero(paint)
        sc = selfcheck(prof, nb, rr, cc)
        b = nb[paint]
        fin = np.isfinite(b)
        ch = fin & (np.abs(b - N) > 1e-4)
        rows.append(dict(reach=reach, member=t.name, px=int(paint.sum()), km2=round(paint.sum() * 25e-6, 4),
                         n_known=int(fin.sum()), changed=int(ch.sum()), changed_km2=round(ch.sum() * 25e-6, 4),
                         raised=int((fin & (b < N - 1e-4)).sum()),
                         n_before_p50=float(np.nanmedian(b)) if fin.any() else np.nan,
                         n_before_p95=float(np.nanpercentile(b, 95)) if fin.any() else np.nan,
                         n_ge_0p03=int((fin & (b >= 0.03 - 1e-6)).sum()), selfcheck=sc))
        prof.update(dtype="float32", nodata=NODATA, compress="deflate", count=1)
        dst = OUT / f"manning_channel_{reach}_v4e.tif"
        arr = np.where(paint, N, NODATA).astype("f4")
        if dst.exists():  # a re-run: the file must already hold exactly this (new files only, never rewritten)
            with rasterio.open(dst) as d:
                if not np.array_equal(d.read(1), arr):
                    raise SystemExit(f"🔴 {dst} exists with different content: new files only")
            written.append(dst)
            continue
        with rasterio.open(dst, "w", **prof) as d:
            d.write(arr, 1)
            d.update_tags(rule=f"n {N} where riverbeds_hierarchy_tier_v4e > 0 (hierarchy-painted channel)",
                          source=t.name, built_by="logs/tidal_reach_2026-11-04/s8_manning_channel.py")
        written.append(dst)
        print(f"{reach:22s} {rows[-1]['px']:>9,} px, changed {rows[-1]['changed']:>9,}, n p50 {rows[-1]['n_before_p50']:.3f}, selfcheck {sc:.3f}", flush=True)
    import subprocess
    import sys

    gbv = Path(sys.executable).parent / "gdalbuildvrt"
    env = dict(os.environ, PROJ_DATA="/home/tpj8/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj")
    tmp = VRT.with_suffix(".vrt.tmp")
    # run from the riverbeds dir with relative member paths -> relativeToVRT="1", as the hierarchy's VRTs
    subprocess.run([str(gbv), "-overwrite", "-srcnodata", str(NODATA), "-vrtnodata", str(NODATA), tmp.name]
                   + [f"manning_channel_v4e/{p.name}" for p in written], cwd=RB.resolve(), env=env, check=True)
    os.replace(RB.resolve() / tmp.name, VRT)
    df = pd.DataFrame(rows)
    tot = df[["px", "km2", "n_known", "changed", "changed_km2", "raised", "n_ge_0p03"]].sum()
    df.loc[len(df)] = dict(reach="ALL", member="", **tot.to_dict(), n_before_p50=np.nan, n_before_p95=np.nan,
                           selfcheck=df.selfcheck.min())
    df.to_csv(HERE / "out" / "manning_channel_v4e.csv", index=False)
    pd.set_option("display.width", 220, "display.max_rows", 100)
    print(df.drop(columns="member").round(4).to_string(index=False))


if __name__ == "__main__":
    main()
