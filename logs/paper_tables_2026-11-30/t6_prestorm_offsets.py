"""Table 6: pre-storm and peak offsets at the NOAA gauges (A2 F3, A4 #6). Read-only.

usage: python t6_prestorm_offsets.py <run_dir> [--pre 2012-10-28T12:00,2012-10-29T12:00]

Gauges: every NOAA CO-OPS gauge in the domain's gauge list (obs file noaa_*6min / bergen point),
observed series as the scorer reads it (validate.metrics._obs_series, documented offsets applied).
Three series, all m NAVD88, compared with the observation on the observation's own 6-min times
(the others linearly interpolated onto them, obs gaps skipped):
  MODEL    the run's his point (10-min);
  BND      the nearest FORCED boundary point of the staged run (sfincs_netbndbzsbzifile.nc,
           15-min, NAVD88 as forced) = what the boundary carries;
  NACCS    the nearest always-valid NACCS save point of the archive (Table 1's definition,
           LMSL -> NAVD88 by the VDatum TSS grids) = the product at the gauge.
Pre-storm = mean(series - obs) over the --pre window (default 10-28 12:00 -> 10-29 12:00 UTC, two
tidal cycles), reported where the observed record covers >= 90 % of it.
Peak = series maximum - observed maximum, both after the scorer's peak floor, only at gauges whose
record holds the crest (common.gauge_errors basis full / caught); the MODEL value is the scorer's
own peak error (metrics.csv).
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import common as C  # noqa: E402


def interp(t_src, v_src, t_dst):
    ts = t_src.astype("datetime64[s]").astype("int64").astype(float)
    td = t_dst.astype("datetime64[s]").astype("int64").astype(float)
    ok = np.isfinite(v_src)
    out = np.interp(td, ts[ok], v_src[ok], left=np.nan, right=np.nan)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--pre", default="2012-10-28T12:00,2012-10-29T12:00")
    a = ap.parse_args()
    from scipy.spatial import cKDTree

    rd, dom, arm = C.activate(a.run_dir)
    import t1_forcing_baseline as T1
    from nj_sfincs import domain as D
    from nj_sfincs.validate.core import PEAK_FLOOR, his_series, open_run
    from nj_sfincs.validate.metrics import _obs_series

    Dm = D.active()
    tref, t0, t1, _ = C.inp_times(rd)
    p0, p1 = (np.datetime64(s) for s in a.pre.split(","))
    floor = np.datetime64(PEAK_FLOOR)
    mod = open_run(rd)
    row = C.metrics_row(rd)
    ge = C.gauge_errors(row, Dm).set_index("name")
    import xarray as xr

    b = xr.open_dataset(rd / "sfincs_netbndbzsbzifile.nc")
    bt, bz = b["time"].values, b["zs"].values  # (time, stations)
    bx, by = b["x"].values, b["y"].values
    sp = T1.naccs_points(T1.NPZ, T1.OFFS, t0, t1, Dm.epsg)
    spa = sp[sp.allv].reset_index(drop=True)
    zz = np.load(T1.NPZ, allow_pickle=True)
    nt = pd.to_datetime(zz["times"], format="%Y%m%d%H%M").values
    wl = zz["wl"].astype(float)
    wl[wl < -9000] = np.nan
    sp_row = {int(s): i for i, s in enumerate(zz["sp"])}
    import pyproj

    tf = pyproj.Transformer.from_crs(4326, Dm.epsg, always_xy=True)
    rows = []
    for g in Dm.obs_gauges:
        if not g.obs_file or not (("noaa" in g.obs_file) or g.name.startswith("noaa_")):
            continue
        obs = _obs_series(g, C.ROOT / "data")
        ms = his_series(mod, g.name)
        if obs is None or ms is None:
            continue
        ot, ov = np.asarray(obs[0]).astype("datetime64[s]"), np.asarray(obs[1], float)
        mt, mv = np.asarray(ms[0]).astype("datetime64[s]"), np.asarray(ms[1], float).ravel()
        gx, gy = tf.transform(g.lon, g.lat)
        db = np.hypot(bx - gx, by - gy)
        jb = int(np.argmin(db))
        ds_, js = cKDTree(np.c_[spa.x, spa.y]).query([gx, gy])
        spi = sp_row[int(spa.sp.iloc[js])]
        sv = wl[spi] + spa.offset.iloc[js]
        series = {"model": (mt, mv), "bnd": (bt.astype("datetime64[s]"), bz[:, jb]), "naccs": (nt.astype("datetime64[s]"), sv)}
        w = (ot >= p0) & (ot < p1)
        exp_n = int((p1 - p0) / np.timedelta64(6, "m"))
        cover = np.isfinite(ov[w]).sum() / exp_n
        rec = dict(gauge=g.name, d_bnd_km=db[jb] / 1e3, d_naccs_km=ds_ / 1e3, pre_cover=cover,
                   obs_pre=np.nanmean(ov[w]) if cover > 0 else np.nan)
        for k, (st, sv_) in series.items():
            v = interp(st, sv_, ot[w])
            ok = np.isfinite(v) & np.isfinite(ov[w])
            rec[f"{k}_minus_obs_pre"] = float(np.mean(v[ok] - ov[w][ok])) if (cover >= 0.9 and ok.any()) else np.nan
        basis = ge.basis.get(g.name, "died") if g.name in ge.index else "died"
        rec["peak_basis"] = basis
        if basis in ("full", "caught"):
            ow = (ot >= floor) & np.isfinite(ov)
            if g.record_ends:
                ow &= ot <= np.datetime64(pd.Timestamp(g.record_ends))
            opk = float(np.max(ov[ow]))
            rec["obs_peak"] = opk
            rec["model_minus_obs_peak"] = float(ge.err[g.name])
            for k in ("bnd", "naccs"):
                st, sv_ = series[k]
                ww = (st >= floor) & (st <= np.datetime64(t1))
                if g.record_ends:
                    ww &= st <= np.datetime64(pd.Timestamp(g.record_ends))
                rec[f"{k}_minus_obs_peak"] = float(np.nanmax(sv_[ww])) - opk
        rows.append(rec)
    t = pd.DataFrame(rows)
    od = C.out_dir(rd)
    t.to_csv(od / "t6_prestorm_offsets.csv", index=False, float_format="%.4f")
    L = [f"Table 6 - {arm} ({dom}); pre-storm window {p0} -> {p1}; peak after {PEAK_FLOOR}",
         "m; series - observed. BND = nearest forced boundary point, NACCS = nearest always-valid save point",
         f"{'gauge':24s} {'dBND':>5s} {'dSP':>5s} | {'pre: model':>10s} {'BND':>6s} {'NACCS':>6s} | {'peak: model':>11s} {'BND':>6s} {'NACCS':>6s}  basis"]
    for _, r in t.iterrows():
        L.append(f"{r.gauge:24s} {r.d_bnd_km:5.1f} {r.d_naccs_km:5.1f} | {r.model_minus_obs_pre:+10.3f} {r.bnd_minus_obs_pre:+6.3f} "
                 f"{r.naccs_minus_obs_pre:+6.3f} | {r.get('model_minus_obs_peak', np.nan):+11.3f} {r.get('bnd_minus_obs_peak', np.nan):+6.3f} "
                 f"{r.get('naccs_minus_obs_peak', np.nan):+6.3f}  {r.peak_basis}")
    pre = t.dropna(subset=["model_minus_obs_pre"])
    pk = t.dropna(subset=["model_minus_obs_peak"])
    L.append(f"\nmean over {len(pre)} gauges with the pre-storm window: model {pre.model_minus_obs_pre.mean():+.3f}  "
             f"BND {pre.bnd_minus_obs_pre.mean():+.3f}  NACCS {pre.naccs_minus_obs_pre.mean():+.3f}")
    near = pre[pre.d_bnd_km <= 5]
    L.append(f"  of which within 5 km of a boundary point ({len(near)}): model {near.model_minus_obs_pre.mean():+.3f}  "
             f"BND {near.bnd_minus_obs_pre.mean():+.3f}  NACCS {near.naccs_minus_obs_pre.mean():+.3f}")
    L.append(f"mean over {len(pk)} gauges whose record holds the crest: model {pk.model_minus_obs_peak.mean():+.3f}  "
             f"BND {pk.bnd_minus_obs_peak.mean():+.3f}  NACCS {pk.naccs_minus_obs_peak.mean():+.3f}")
    L.append(f"  pre-storm low (model - obs < -0.10 m) at {int((pre.model_minus_obs_pre < -0.10).sum())} of {len(pre)}; "
             f"NACCS save point < -0.10 m at {int((pre.naccs_minus_obs_pre < -0.10).sum())} of {len(pre)}")
    (od / "t6_prestorm_offsets.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
