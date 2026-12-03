"""Per-mark Sandy high-water-mark table for Model 2.0.1 (2012 bed), premier + rain-off twin.

    NJ_DOMAIN=nj2w_bed2012 python reports/agu_2026-12/scores/hwm_table.py

The scorer's own sampler (``plots._sample_hwm``: median of flooded pixels in the "50 m"
window, which is a +-16 pixel square ~100 m on the native 3.125 m floodmap; pixels admitted
only where ground <= obs + 0.5 m; a dry mark is scored at the lowest ground in the window),
run on windowed reads of the gallery tif + the nearest-warped bed (``gallery.Rasters``), the
method of ``logs/paper_audit_fable_2026-11-30/a4_validation/a7_all_quality.py``.

``scored`` = the ``_scored`` rule: quality <= 2 (USGS Excellent / Good), inside the region,
on the grid. Self-check: n / RMSE / bias of the scored set must reproduce the metrics.csv
row (``hwm_n_scored`` / ``hwm_rmse_scored_m`` / ``hwm_bias_scored_m``).

``lake_outlet_blocked`` = the ids in the row's ``hwm_lake_outlet_blocked_ids`` (the rule of
``validate/lake_flag.py``, computed from the bed; not re-derived here).

Writes ``hwm_per_mark_<tag>.csv`` and ``hwm_<tag>.json`` beside this script.
"""

import json
import os
from pathlib import Path

os.environ.setdefault("NJ_DOMAIN", "nj2w_bed2012")

import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import nj_sfincs  # noqa: E402,F401
from nj_sfincs import domain as D  # noqa: E402
from nj_sfincs import gallery as G  # noqa: E402
from nj_sfincs.plots import _hwm_path, _sample_hwm  # noqa: E402
from nj_sfincs.validate import HWM_RADIUS_M  # noqa: E402
from nj_sfincs.validate.metrics import _clip_to_region  # noqa: E402

HERE = Path(__file__).resolve().parent
DOMAIN = os.environ["NJ_DOMAIN"]
ARMS = {
    "rainon": "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
    "rainoff": "p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
}

#: scorer basins -> six poster regions (south to north). The basin boxes misplace a few
#: marks (a4 audit §10): fixed below by position, never by residual.
REGION = {
    "delaware_river": "Delaware Bay & River",
    "delaware_river_upper": "Delaware Bay & River",
    "delaware_bay_de": "Delaware Bay & River",
    "delaware_bay_nj_upper": "Delaware Bay & River",
    "delaware_bay_shore": "Delaware Bay & River",
    "cape_may": "Cape May to Barnegat Bay",
    "cape_may_back_bays": "Cape May to Barnegat Bay",
    "great_egg": "Cape May to Barnegat Bay",
    "absecon_atlantic_city": "Cape May to Barnegat Bay",
    "great_bay_mullica": "Cape May to Barnegat Bay",
    "lbi_barrier": "Cape May to Barnegat Bay",
    "barnegat_barrier": "Cape May to Barnegat Bay",
    "barnegat_bay": "Cape May to Barnegat Bay",
    "manasquan": "Monmouth shore",
    "shark_river": "Monmouth shore",
    "south_coast": "Monmouth shore",
    "atlantic_oceanfront": "Monmouth shore",
    "shrewsbury_navesink": "Monmouth shore",
    "sandy_hook_bay": "Raritan & Lower Bay",
    "raritan_bay": "Raritan & Lower Bay",
    "raritan_river": "Raritan & Lower Bay",
    "lower_bay_si_shore": "Raritan & Lower Bay",
    "brooklyn_breezy": "Raritan & Lower Bay",
    "arthur_kill_nj": "Newark Bay & Arthur Kill",
    "newark_bay": "Newark Bay & Arthur Kill",
    "upper_bay_ny": "New York Harbor",
    "upper_bay_islands": "New York Harbor",
    "hudson_nj": "New York Harbor",
    "east_river": "New York Harbor",
}


def sample(arm):
    rd = G.ROOT / "experiments" / DOMAIN / arm
    tif = G.gallery_tif(DOMAIN, arm)
    assert G.gallery_tif_fresh(rd, tif), tif
    R = G.Rasters(rd, tif)
    hwm = _clip_to_region(gpd.read_file(str(_hwm_path(G.DATA))).to_crs(R.crs))
    n = len(hwm)
    T = R.T
    H, W = R.shape
    rad = int(round(HWM_RADIUS_M / abs(T.a)))
    margin, tp = rad + 4, 640
    col = ((hwm.geometry.x.values - T.c) / T.a).astype(int)
    row = ((hwm.geometry.y.values - T.f) / T.e).astype(int)
    mod = np.full(n, np.nan)
    ground = np.full(n, np.nan)
    tiles = {}
    for k in range(n):
        if 0 <= row[k] < H and 0 <= col[k] < W:
            tiles.setdefault((row[k] // tp, col[k] // tp), []).append(k)
    for (tr, tc), ks in tiles.items():
        r0, c0 = max(0, tr * tp - margin), max(0, tc * tp - margin)
        r1, c1 = min(H, (tr + 1) * tp + margin), min(W, (tc + 1) * tp + margin)
        da_h, da_d = R.tile(r0, r1, c0, c1)
        out = _sample_hwm(da_h, da_d, G.DATA, scored_only=False, return_ground=True)
        mod[ks], ground[ks] = out[2][ks], out[6][ks]
    R.close()
    wet = np.isfinite(mod)
    lvl = np.where(wet, mod, ground)
    ll = hwm.to_crs(4326)
    x, y = hwm.geometry.x.values, hwm.geometry.y.values
    df = pd.DataFrame(
        dict(
            hwm_id=hwm.hwm_id.astype(str).values,
            lon=ll.geometry.x.values.round(5),
            lat=ll.geometry.y.values.round(5),
            x_utm18n=x.round(1),
            y_utm18n=y.round(1),
            state=hwm.state.values,
            quality=hwm.quality.astype(int).values,
            environment=hwm.environment.values,
            obs_m=hwm.elev_m.values,
            model_m=lvl,
            wet=wet,
            ground_min_m=ground,
            resid_m=lvl - hwm.elev_m.values,
            basin=np.asarray(D.classify_hwm_basin(x, y)),
            note_kind=hwm.note_kind.values,
            v2_status=hwm.v2_status.values,
        )
    )
    df["scored"] = np.isfinite(df.model_m) & (df.quality <= 2)
    df["region"] = df.basin.map(REGION)
    # 6130 Wreck Pond sits in the barnegat_bay box (v1 inheritance): it is on the Monmouth shore
    df.loc[(df.basin == "barnegat_bay") & (df.lat > 40.1), "region"] = "Monmouth shore"
    return df


def stats(r):
    r = np.asarray(r, float)
    a = np.abs(r)
    return {
        "n": int(r.size),
        "rmse_m": float(np.sqrt(np.mean(r**2))),
        "bias_m": float(np.mean(r)),
        "median_resid_m": float(np.median(r)),
        "median_abs_err_m": float(np.median(a)),
        "mae_m": float(np.mean(a)),
        "within_0.25m": float(np.mean(a <= 0.25)),
        "within_0.5m": float(np.mean(a <= 0.5)),
        "within_0.5m_strict": float(np.mean(a < 0.5)),
    }


def main():
    rows = pd.read_csv(G.ROOT / "experiments" / DOMAIN / "metrics.csv", index_col=0)
    for tag, arm in ARMS.items():
        df = sample(arm)
        row = rows.loc[arm]
        lake = row["hwm_lake_outlet_blocked_ids"].strip("[]").split(";")
        df["lake_outlet_blocked"] = df.hwm_id.isin(lake)
        assert df.region[df.scored].notna().all(), df[df.scored & df.region.isna()]
        df.to_csv(HERE / f"hwm_per_mark_{tag}.csv", index=False, float_format="%.4f")
        s = df[df.scored]
        out = {
            "arm": arm,
            "domain": DOMAIN,
            "rule": "median of flooded pixels (depth >= 0.15 m, ground <= obs + 0.5 m) in the "
            "scorer's '50 m' window (a +-16 px square, ~100 x 100 m) on the native "
            "3.125 m floodmap; dry mark -> lowest ground in the window; quality <= 2; "
            "model - observed, m NAVD88",
            "all": stats(s.resid_m),
            "excl_lake_outlet_blocked": stats(s.resid_m[~s.lake_outlet_blocked]),
            "lake_outlet_blocked": stats(s.resid_m[s.lake_outlet_blocked]),
            "lake_ids": sorted(s.hwm_id[s.lake_outlet_blocked]),
            "n_dry_scored": int((~s.wet).sum()),
            "by_region": {g: stats(v.resid_m) for g, v in s.groupby("region")},
            "row": {
                k: float(row[k])
                for k in (
                    "hwm_n_scored",
                    "hwm_rmse_scored_m",
                    "hwm_bias_scored_m",
                    "hwm_within0.5_scored",
                )
            },
        }
        out["selfcheck"] = {
            "n": out["all"]["n"] == int(row["hwm_n_scored"]),
            "d_rmse": out["all"]["rmse_m"] - float(row["hwm_rmse_scored_m"]),
            "d_bias": out["all"]["bias_m"] - float(row["hwm_bias_scored_m"]),
            "d_within0.5": out["all"]["within_0.5m_strict"]
            - float(row["hwm_within0.5_scored"]),
        }
        (HERE / f"hwm_{tag}.json").write_text(json.dumps(out, indent=1))
        print(
            tag,
            json.dumps(
                {
                    k: out[k]
                    for k in (
                        "all",
                        "excl_lake_outlet_blocked",
                        "selfcheck",
                        "lake_ids",
                    )
                },
                indent=1,
            ),
        )
        print(pd.DataFrame(out["by_region"]).T.round(3).to_string())


if __name__ == "__main__":
    main()
