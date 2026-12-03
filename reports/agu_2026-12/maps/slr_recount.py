"""Re-count the no-storm sea-level sites on the SAME basis as the Sandy power counts (AGU poster, 2026-11-30).

    NJ_DOMAIN=nj2w_bed2026 python reports/agu_2026-12/maps/slr_recount.py      (via srun; ~10 min, < 10 G)

Why: ``logs/slr_2_0_2026-11-22/results/nj2bed2026_plus{2,4}ft_still_summary.txt`` count against "the 182" =
the sites Model 1.1.0's 2026-ground Sandy run computed, and read the de-rotated depth PRODUCT, whose north edge
(y 4,531,247) stops ~200 m short of the New Milford substation. The poster's Sandy counts (62 / 52) are "of 186",
the sites Model 2.0.1 computes (``reports/poster_2026-11-13/exposure/v201_*_assets.csv``).

This script applies ``reports/poster_2026-11-13/exposure_poster.py``'s reader UNCHANGED (``Faces``, ``read_one``:
the per-footprint 3.125 m lattice, the bed's base band through its rotated affine, the face must be active,
``normal_surface.normally_wet`` = not land, wet = any land pixel >= 0.15 m above its ground,
``power_exposure.asset_state``), with the still-water level in place of the storm's zsmax:

* level per face = the arm's staged connected start (``sfincs_ini_sealevel.bin``) where it equals VDatum MHHW +
  offset (``calm.mhhw_at``; = ``logs/mhhw_v2_2026-11-12/mhhw_maps.py`` ``still_levels``: the sea reached the face
  through the sills and weirs); unreached faces and pools paint nothing.

Outputs (beside this script): ``slr_<tag>_assets.csv`` (the NJ records, every state), ``slr_recount.txt``.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import netCDF4
import numpy as np
import pandas as pd
import rasterio
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
POSTER = ROOT / "reports/poster_2026-11-13"
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(POSTER)]

import exposure_poster as ep  # noqa: E402  (unchanged reader)
import power_exposure as pe  # noqa: E402

import nj_sfincs  # noqa: E402,F401
from nj_sfincs import calm, sea_level  # noqa: E402

DOM = "nj2w_bed2026"
EXP = ROOT / "experiments" / DOM
RUNS = {  # tag: (arm, offset above VDatum MHHW, m)
    "plus2ft_still": ("still-2ft+weir-normalweather", 0.61),
    "plus4ft_still": ("still-4ft+weir-normalweather", 1.22),
}
SANDY = {
    "sandy_2012ground": POSTER / "exposure/v201_2012bed_assets.csv",
    "sandy_2026ground": POSTER / "exposure/v201_2026bed_assets.csv",
}
OLD = ROOT / "logs/slr_2_0_2026-11-22/results"
COMPUTED = ("wet", "dry", "on_water")


def still_tab(run: Path, s: float, faces: ep.Faces) -> dict:
    with netCDF4.Dataset(run / "sfincs.nc") as d:
        act = np.asarray(np.ma.filled(d["mask"][:], 0)) > 0
    ini = sea_level.read_ini(run)
    assert ini.size == act.sum(), (ini.size, act.sum())
    z = np.full(act.shape, sea_level.DRY, "f8")
    z[act] = ini
    lev, off = calm.mhhw_at(faces.fx[act], faces.fy[act])
    full = np.full(act.shape, np.nan)
    full[act] = lev + s
    reached = act & (np.abs(z - full) < 1e-3)
    print(
        f"  {run.name}: active {act.sum()}, reached {reached.sum()} (mhhw off-raster {off})",
        flush=True,
    )
    return dict(zs=np.where(reached, full, np.nan), active=act, facewet=reached)


def main() -> None:
    if os.environ.get("NJ_DOMAIN") != DOM:
        raise SystemExit(f"set NJ_DOMAIN={DOM}")
    t0 = time.time()
    lst = pd.read_csv(SANDY["sandy_2026ground"], index_col="asset")
    lst = lst[(lst.us_state == "NJ") & (lst.state != "out_of_model")]
    s12 = pd.read_csv(SANDY["sandy_2012ground"], index_col="asset").loc[
        lst.index, "state"
    ]
    assert (s12.isin(COMPUTED) == lst.state.isin(COMPUTED)).all(), (
        "the 186 differ between the two Sandy runs"
    )
    u186 = lst.index[lst.state.isin(COMPUTED)]
    assets = pe.load_assets().set_index("asset").loc[lst.index]
    out = [
        "SLR site re-count on the 186 basis (reports/agu_2026-12/maps/slr_recount.py)",
        "",
    ]
    out.append(
        f"universe: {len(lst)} NJ records not out_of_model; the 186 = Sandy 2.0.1 wet/dry/on_water "
        f"(identical set on both beds): {len(u186)}"
    )
    table = {}
    for tag, (arm, s) in RUNS.items():
        run = EXP / arm
        faces = ep.Faces(run / "sfincs.nc")
        tab = still_tab(run, s, faces)
        a = np.flatnonzero(tab["active"])
        tree = cKDTree(np.c_[faces.fx[a], faces.fy[a]])
        c = assets.representative_point()
        dist_km = tree.query(np.c_[c.x.values, c.y.values])[0] / 1e3
        rows = []
        with rasterio.open(run / "subgrid" / "dep_subgrid_merged.tif") as bed:
            for i, (aid, g) in enumerate(assets.geometry.items()):
                r = ep.read_one(g, faces, tab, bed, DOM)
                r["state"] = pe.asset_state(r, dist_km[i])
                rows.append(
                    dict(asset=aid, dist_to_model_km=round(float(dist_km[i]), 2)) | r
                )
        df = pd.DataFrame(rows).set_index("asset")
        df = (
            lst[["klass", "name", "county", "kv_max", "mw", "x", "y"]]
            .join(lst.state.rename("sandy2026_state"))
            .join(s12.rename("sandy2012_state"))
            .join(df)
        )
        df.to_csv(HERE / f"slr_{tag}_assets.csv")
        u = df.loc[u186]
        wet = u[u.state == "wet"]
        old = pd.read_csv(OLD / f"nj2bed2026_{tag}_assets.csv", index_col="asset")
        old182 = old[old.sandy2026_state.isin(COMPUTED)]
        old_wet = set(old182.index[old182.state == "wet"])
        new_wet = set(wet.index)
        old_wet_all = set(old.index[old.state == "wet"])
        table[tag] = len(wet)
        out += [
            "",
            f"== {tag}: still water at VDatum MHHW + {s} m, no storm; arm {arm}",
            f"  WET: {len(wet)} of {len(u186)}  ({(wet.klass == 'plant').sum()} plants, "
            f"{(wet.klass == 'substation').sum()} substations); >= half their land wet: "
            f"{(wet.wet_share >= 0.5).sum()}",
            f"  states of the 186: {u.state.value_counts().to_dict()}",
            f"  states of all {len(df)}: {df.state.value_counts().to_dict()}",
            f"  old count (product read, 1.1.0's 182): {len(old_wet)} of {len(old182)}",
            f"  wet here, not in the old 182-count: {sorted(new_wet - old_wet)}",
            f"  wet in the old 182-count, not here: {sorted(old_wet - new_wet)}",
            f"  old product read, any of the 253 wet: {len(old_wet_all)}; differs from here on "
            f"{sorted(old_wet_all ^ new_wet)}",
        ]
        cmp = df[["state"]].join(old[["state", "n_wet", "n_land"]], rsuffix="_product")
        dif = cmp[cmp.state != cmp.state_product]
        if len(dif):
            out.append("  per-site state differences vs the product read (all 253):")
            for aid, r in dif.iterrows():
                out.append(
                    f"    {aid:7s} here {r.state:13s} product {r.state_product:13s} "
                    f"({df.loc[aid, 'name']}, {df.loc[aid, 'county']})"
                )
        nwet_px = df.n_wet.fillna(0) - old.n_wet.reindex(df.index).fillna(0)
        out.append(
            f"  wet-pixel count vs product read: identical at {(nwet_px == 0).sum()} of {len(df)}"
        )
    for k, p in SANDY.items():
        d = pd.read_csv(p, index_col="asset").loc[u186]
        table[k] = int((d.state == "wet").sum())
    out += [
        "",
        "SUMMARY (wet of 186): " + ", ".join(f"{k} {v}" for k, v in table.items()),
        f"seconds {time.time() - t0:.0f}",
    ]
    txt = "\n".join(out) + "\n"
    (HERE / "slr_recount.txt").write_text(txt)
    print(txt)


if __name__ == "__main__":
    main()
