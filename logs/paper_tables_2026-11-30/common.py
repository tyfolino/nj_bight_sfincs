"""Shared helpers for the paper tables (logs/paper_tables_2026-11-30). Read-only on every run dir.

Every table script takes RUN DIRS as arguments; the domain is read from the path
(experiments/<domain>/<arm>, or experiments/<domain>/_retired/<arm>), so the same scripts run
unchanged on the final-bed runs once their domains are registered.

The HWM sampler here is a re-implementation of ``validate.metrics.hwm_metrics`` (2026-11-30) on
small windowed reads (``gallery.Rasters``: the gallery tif = the scorer's ``da_hmax``, the
rotated bed nearest-warped through its affine = the scorer's ``da_dep``). It computes every
estimator / radius / ground-cap variant from one window per mark, and SELF-CHECKS the scorer's
own configuration (median, 50 m, cap 0.5 m, q <= 2, dry marks at window ground) against the
run's metrics.csv row: a mismatch beyond 5e-4 m raises.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = HERE / "out"

# The scorer's constants as of 2026-11-30 (validate.metrics / validate.core). Kept literal on
# purpose: the self-check against metrics.csv is what proves they still match.
DEPTH_MIN = 0.15
GROUND_CAP = 0.5
SCORER = ("median", 50.0, True)  # estimator, radius, ground cap on
RADII = (25.0, 50.0, 100.0, 150.0)
ESTIMATORS = ("median", "nearest", "max")


def run_identity(run_dir) -> tuple[Path, str, str]:
    rd = Path(run_dir).resolve()
    arm = rd.name
    dom = rd.parent.name if rd.parent.name != "_retired" else rd.parent.parent.name
    return rd, dom, arm


def activate(run_dir):
    """Set NJ_DOMAIN from the run path BEFORE nj_sfincs is imported; return (rd, domain, arm)."""
    rd, dom, arm = run_identity(run_dir)
    cur = os.environ.get("NJ_DOMAIN")
    if cur and cur != dom and "nj_sfincs" in sys.modules:
        raise RuntimeError(f"nj_sfincs already imported for {cur}, run is on {dom}")
    os.environ["NJ_DOMAIN"] = dom
    sys.path.insert(0, str(ROOT))
    import nj_sfincs  # noqa: F401  (pyproj before hydromt)

    return rd, dom, arm


def metrics_row(run_dir) -> pd.Series | None:
    rd, dom, arm = run_identity(run_dir)
    f = rd.parent / "metrics.csv"
    if rd.parent.name == "_retired":
        f = rd.parent.parent / "metrics.csv"
    if not f.is_file():
        return None
    m = pd.read_csv(f, index_col=0, low_memory=False)
    return m.loc[arm] if arm in m.index else None


def lake_ids(run_dir) -> list[str]:
    """The run's own lake_outlet_blocked ids (validate/lake_flag.py, a rule from the bed)."""
    r = metrics_row(run_dir)
    s = None if r is None else r.get("hwm_lake_outlet_blocked_ids")
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return []
    return [t for t in str(s).strip("[]").replace(",", ";").split(";") if t]


def out_dir(run_dir) -> Path:
    _, dom, arm = run_identity(run_dir)
    d = OUT / f"{dom}__{arm}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def inp_times(run_dir):
    kv = {}
    for line in (Path(run_dir) / "sfincs.inp").read_text().splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            kv[k.strip()] = v.strip()
    f = lambda s: pd.Timestamp(f"{s[:8]}T{s[9:15]}")  # noqa: E731
    return f(kv["tref"]), f(kv["tstart"]), f(kv["tstop"]), kv


def stats(r) -> dict:
    r = np.asarray(r, float)
    r = r[np.isfinite(r)]
    if r.size == 0:
        return dict(n=0, rmse=np.nan, bias=np.nan, medae=np.nan, w25=np.nan, w50=np.nan)
    return dict(
        n=r.size,
        rmse=float(np.sqrt(np.mean(r**2))),
        bias=float(np.mean(r)),
        medae=float(np.median(np.abs(r))),
        w25=float(np.mean(np.abs(r) < 0.25)),
        w50=float(np.mean(np.abs(r) < 0.5)),
    )


# ── the HWM windows ────────────────────────────────────────────────────────────────────────


def _reduce(ws, hh, dd, obs, row_c, col_c, estimator, cap):
    flooded = hh >= DEPTH_MIN
    if cap:
        flooded = flooded & (dd <= obs + GROUND_CAP)
    if not flooded.any():
        return np.nan
    if estimator == "median":
        return float(np.nanmedian(ws[flooded]))
    if estimator == "max":
        return float(np.nanmax(ws[flooded]))
    rr, cc = np.nonzero(flooded)
    j = int(np.argmin((rr - row_c) ** 2 + (cc - col_c) ** 2))
    return float(ws[rr[j], cc[j]])


def mark_table(run_dir, refresh=False) -> pd.DataFrame:
    """Per in-ring mark: obs, quality, basin, x/y, and the SCORED model level (wet estimate, else
    the window's lowest ground) for every estimator x radius x cap. Cached per run."""
    rd, dom, arm = activate(run_dir)
    cache = out_dir(rd) / "marks_windows.csv"
    if cache.is_file() and not refresh:
        return pd.read_csv(cache, dtype={"hwm_id": str})
    import geopandas as gpd

    from nj_sfincs import domain as D
    from nj_sfincs import gallery as G
    from nj_sfincs.validate.metrics import _clip_to_region, _hwm_path

    tif = G.gallery_tif(dom, arm)
    if not tif.is_file():
        raise SystemExit(f"no gallery floodmap {tif} (run validate first)")
    R = G.Rasters(rd, tif)
    hwm = _clip_to_region(gpd.read_file(str(_hwm_path(G.DATA))).to_crs(R.crs))
    T = R.T
    H, W = R.shape
    X, Y = hwm.geometry.x.values, hwm.geometry.y.values
    obs = hwm["elev_m"].values.astype(float)
    rows = []
    radmax = int(round(max(RADII) / abs(T.a)))
    for k in range(len(hwm)):
        col, row = int((X[k] - T.c) / T.a), int((Y[k] - T.f) / T.e)
        rec = dict(hwm_id=str(hwm["hwm_id"].iloc[k]), x=X[k], y=Y[k], obs=obs[k],
                   quality=float(hwm["quality"].iloc[k]))
        if not (0 <= row < H and 0 <= col < W):
            rows.append(rec)
            continue
        R0, C0 = max(0, row - radmax), max(0, col - radmax)
        R1, C1 = min(H, row + radmax + 1), min(W, col + radmax + 1)
        hh_all = R.hmax(R0, R1, C0, C1)
        dd_all = R.dep(R0, R1, C0, C1)
        ws_all = dd_all + hh_all
        for rad_m in RADII:
            rad = int(round(rad_m / abs(T.a)))
            r0, c0 = max(0, row - rad), max(0, col - rad)
            r1, c1 = min(H, row + rad + 1), min(W, col + rad + 1)
            sl = (slice(r0 - R0, r1 - R0), slice(c0 - C0, c1 - C0))
            ws, hh, dd = ws_all[sl], hh_all[sl], dd_all[sl]
            ground = float(np.nanmin(dd)) if np.isfinite(dd).any() else np.nan
            rec[f"ground_r{int(rad_m)}"] = ground
            for est in ESTIMATORS:
                for cap in (True, False):
                    v = _reduce(ws, hh, dd, obs[k], row - r0, col - c0, est, cap)
                    key = f"{est}_r{int(rad_m)}_{'cap' if cap else 'nocap'}"
                    rec[f"wet_{key}"] = np.isfinite(v)
                    rec[f"res_{key}"] = (v if np.isfinite(v) else ground) - obs[k]
            # how many wet pixels the cap removed (the observation choosing pixels)
            rec[f"ncap_r{int(rad_m)}"] = int(((hh >= DEPTH_MIN) & (dd > obs[k] + GROUND_CAP)).sum())
            rec[f"nwet_r{int(rad_m)}"] = int((hh >= DEPTH_MIN).sum())
        rows.append(rec)
    R.close()
    df = pd.DataFrame(rows)
    df["basin"] = np.asarray(D.classify_hwm_basin(df.x.values, df.y.values))
    df["note_kind"] = hwm["note_kind"].values if "note_kind" in hwm else None
    lk = set(lake_ids(rd))
    df["lake_blocked"] = df.hwm_id.isin(lk)
    df.to_csv(cache, index=False, float_format="%.5f")
    selfcheck(rd, df)
    return df


def scored(df) -> pd.DataFrame:
    """The scorer's headline set: q <= 2 marks with a finite scored level."""
    k = "res_median_r50_cap"
    return df[(df.quality <= 2) & np.isfinite(df[k])].copy()


def selfcheck(run_dir, df) -> str:
    r = metrics_row(run_dir)
    s = scored(df)
    st = stats(s.res_median_r50_cap)
    msg = f"self-check {Path(run_dir).name}: n {st['n']} RMSE {st['rmse']:.4f} bias {st['bias']:+.4f}"
    if r is None or not np.isfinite(r.get("hwm_rmse_scored_m", np.nan)):
        return msg + " (no metrics.csv row to check against)"
    ok = (
        int(r["hwm_n_scored"]) == st["n"]
        and abs(float(r["hwm_rmse_scored_m"]) - st["rmse"]) < 5e-4
        and abs(float(r["hwm_bias_scored_m"]) - st["bias"]) < 5e-4
    )
    msg += f" | metrics.csv n {int(r['hwm_n_scored'])} RMSE {float(r['hwm_rmse_scored_m']):.4f} bias {float(r['hwm_bias_scored_m']):+.4f}"
    if not ok:
        raise SystemExit("SELF-CHECK FAILED: " + msg)
    return msg + " -> OK"


# ── SnapWave log ───────────────────────────────────────────────────────────────────────────


def snapwave_calls(run_dir) -> pd.DataFrame:
    """One row per SnapWave call: model time (h), capped?, final iteration, error, %ok."""
    import re

    log = Path(run_dir) / "sfincs.log"
    calls, cur = [], None
    it_re = re.compile(r"^\s*(ended|converged) at iteration\s+(\d+)\s+error =\s*(\S+)\s+%ok =\s*(\S+)")
    t_re = re.compile(r"Computing SnapWave at t =\s*(\S+) s")
    for line in log.read_text(errors="replace").splitlines():
        m = it_re.match(line)
        if m:
            cur = dict(capped=m.group(1) == "ended", iters=int(m.group(2)),
                       error=float(m.group(3)), pct_ok=float(m.group(4)))
            continue
        m = t_re.search(line)
        if m and cur is not None:
            cur["t_s"] = float(m.group(1))
            calls.append(cur)
            cur = None
    df = pd.DataFrame(calls)
    if len(df):
        df["hour"] = np.round(df.t_s / 3600.0).astype(int)
    return df


# ── gauges ─────────────────────────────────────────────────────────────────────────────────


def gauge_errors(row, dom=None) -> pd.DataFrame:
    """Per-gauge peak error from a metrics.csv row, with the poster-diagnostics basis rule
    (logs/poster_diagnostics_2026-11-13/gauge_peaks.py; A4 section C "all gauges with an observed
    or published crest"): full record -> peak_err_*; USGS archive hole with a PUBLISHED crest ->
    peak_err_pub_* (model full-window peak - published); record ends >= 2 h after its observed
    crest and after the model crest ("caught") -> peak_err_prefail_*; otherwise "died" (no error).
    Nothing is recomputed: every value is the scorer's. Gauge time = modelled crest time."""
    import pyproj

    from nj_sfincs import domain as D

    dom = dom or D.active()
    tf = pyproj.Transformer.from_crs(4326, dom.epsg, always_xy=True)

    def f(k):
        v = row.get(k, np.nan)
        try:
            return float(v)
        except (TypeError, ValueError):
            return np.nan

    out = []
    for g in dom.obs_gauges:
        n = g.name
        if not np.isfinite(f(f"peak_obs_{n}_m")):
            continue
        x, y = tf.transform(g.lon, g.lat)
        mt = row.get(f"peak_mod_full_time_{n}", "")
        rec = dict(name=n, x=x, y=y, creek_unresolved=bool(g.creek_unresolved),
                   t_mod=pd.Timestamp(mt) if isinstance(mt, str) and mt else pd.NaT)
        if np.isfinite(f(f"peak_err_{n}_m")):
            rec.update(basis="full", err=f(f"peak_err_{n}_m"), obs=f(f"peak_obs_{n}_m"),
                       lag=f(f"peak_lag_{n}_min"))
        elif np.isfinite(f(f"peak_err_pub_{n}_m")):
            rec.update(basis="pub", err=f(f"peak_err_pub_{n}_m"), obs=f(f"peak_pub_{n}_m"),
                       lag=f(f"peak_lag_pub_{n}_min"))
        else:
            end = pd.Timestamp(row[f"peak_record_ends_{n}"])
            ot = pd.Timestamp(row[f"peak_obs_time_{n}"])
            if ot <= end - pd.Timedelta(hours=2) and rec["t_mod"] <= end:
                rec.update(basis="caught", err=f(f"peak_err_prefail_{n}_m"), obs=f(f"peak_obs_{n}_m"),
                           lag=(rec["t_mod"] - ot) / pd.Timedelta(minutes=1))
            else:
                rec.update(basis="died", err=np.nan, obs=np.nan, lag=np.nan)
        out.append(rec)
    return pd.DataFrame(out)
