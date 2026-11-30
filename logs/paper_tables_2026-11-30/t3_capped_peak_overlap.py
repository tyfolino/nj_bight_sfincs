"""Table 3: do the unconverged SnapWave hours touch the scored data? (A3 F1 step 2, A2 F1 step 1)
Read-only.

usage: python t3_capped_peak_overlap.py <run_dir> [--proxy-hours 44,45,48,49]

Which hours are capped: the run's sfincs.log (Table 2's parser). A call at model hour h sets the
wave forcing for [h, h+1) (dtwave 3600).

Time of peak. The map stores no time-of-maximum, so per face: the 6-h zsmax block holding the
face's overall maximum, then the hourly zs snapshot with the highest level inside that block
(snapshot H). The true peak lies within (H-1, H+1), forced by the wave fields of calls H-1 and H:
  "both capped"   = calls H-1 and H both capped  (the peak is certainly in a capped hour),
  "either capped" = at least one capped           (it may be).
The truth for each face lies between the two shares. Gauges use the scorer's own modelled peak
time from the 10-min his series (metrics.csv peak_mod_full_time_<gauge>; 30-min mean at the
storm-tide sensors), so the hour is exact: call floor(t).

Scored data:
  marks  = the scorer's q <= 2 marks (n 163 on 2.0.1), each read at the nearest WET active face
           (zsmax >= face lowest bed + 0.05 m) within 150 m, else the nearest active face;
  gauges = every gauge with an observed, published or caught crest (n 47 on 2.0.1; common.gauge_errors);
  MOTF area = active faces whose centre lies on New Jersey MOTF-valid land outside the gap and
           exclude boxes, with mean ground > 0 m NAVD88 (the scorer's land rule at face level)
           and wet in the model (zsmax - mean ground >= 0.15 m) or in MOTF; area-weighted by
           face size (level 1..4 = 200/100/50/25 m). A face-level proxy of the 15 m scoring.

Unconverged-node proxies at the listed hours (SnapWave faces; the engine does not store which
nodes failed): (a) peak period at the 1.0 s floor with hm0 > 0.1 m; (b) hm0 > local depth
(depth > 0.1 m). Distances from every scored mark / gauge to the nearest proxy face are given.
These proxies are NOT the unconverged set (11 % of 3.39 M nodes at hour 48 is ~370,000 nodes).
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import common as C  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--proxy-hours", default="44,45,48,49")
    a = ap.parse_args()
    import netCDF4 as nc
    import rasterio
    from scipy.spatial import cKDTree

    df = C.mark_table(a.run_dir)
    rd, dom, arm = C.activate(a.run_dir)
    from nj_sfincs import domain as D
    from nj_sfincs.validate.metrics import motf_exclude_mask, motf_gap_mask

    Dm = D.active()
    tref, t0, t1, kv = C.inp_times(rd)
    calls = C.snapwave_calls(rd)
    capped = set(calls.hour[calls.capped].tolist())
    od = C.out_dir(rd)
    L = [f"Table 3 - {arm} ({dom})", C.selfcheck(rd, df),
         f"capped hours ({len(capped)} of {len(calls)}): {sorted(capped)}"]

    # ---- mesh + map -----------------------------------------------------------------------
    g = nc.Dataset(rd / "sfincs.nc")
    g.set_auto_mask(False)
    fx, fy = g["mesh2d_face_x"][:], g["mesh2d_face_y"][:]
    zmean = g["z"][:].astype("float64")
    level = g["level"][:]
    g.close()
    area = (200.0 / 2.0 ** (level - 1)) ** 2
    m = nc.Dataset(rd / "sfincs_map.nc")
    m.set_auto_mask(False)
    msk = m["msk"][:]
    zbm = m["zb"][:]
    act = msk > 0
    tmax_h = m["timemax"][:] / 3600.0
    t_h = m["time"][:] / 3600.0
    zsmax = m["zsmax"][:]  # (12, nf)
    zsmax = np.where(np.abs(zsmax) > 1e3, np.nan, zsmax)
    fmax = np.nanmax(np.where(np.isfinite(zsmax), zsmax, -np.inf), axis=0)
    kblk = np.argmax(np.where(np.isfinite(zsmax), zsmax, -np.inf), axis=0)
    del zsmax
    # hourly snapshot argmax inside the block: blocks end at tmax_h[k], start 6 h earlier
    H = np.full(fx.size, -1, int)
    best = np.full(fx.size, -np.inf)
    for it, th in enumerate(t_h):
        zs = m["zs"][it]
        zs = np.where(np.abs(zs) > 1e3, -np.inf, zs)
        k_of_t = np.searchsorted(tmax_h, th - 1e-6)  # block whose window (t_k-6, t_k] holds th
        # the snapshot AT a block end also opens the next block
        inblk = (kblk == k_of_t) | ((kblk == k_of_t + 1) & np.isclose(th, tmax_h[min(k_of_t, len(tmax_h) - 1)]))
        upd = inblk & (zs > best)
        best[upd] = zs[upd]
        H[upd] = int(round(th))
    m.close()
    wet_face = act & np.isfinite(fmax) & (fmax >= zbm + 0.05)

    def classify(h):
        h = np.asarray(h)
        prev = np.array([(x - 1) in capped for x in h])
        cur = np.array([x in capped for x in h])
        return prev & cur, prev | cur

    # ---- marks ----------------------------------------------------------------------------
    s = C.scored(df).reset_index(drop=True)
    xy = np.c_[s.x, s.y]
    wi = np.flatnonzero(wet_face)
    dw, jw = cKDTree(np.c_[fx[wi], fy[wi]]).query(xy)
    ai = np.flatnonzero(act)
    da, ja = cKDTree(np.c_[fx[ai], fy[ai]]).query(xy)
    face = np.where(dw <= 150, wi[jw], ai[ja])
    s["face"] = face
    s["face_d_m"] = np.where(dw <= 150, dw, da)
    s["peak_hour"] = H[face]
    both, either = classify(s.peak_hour)
    s["capped_both"], s["capped_either"] = both, either
    s["res"] = s.res_median_r50_cap

    def share(tag, mm, b, e, extra=""):
        L.append(f"  {tag:40s} n {int(mm.sum()):5d}  both capped {b[mm].mean():6.1%}  either capped {e[mm].mean():6.1%}{extra}")

    L.append("\nMARKS (peak hour of the mark's face; 'both' = lower bound, 'either' = upper bound)")
    lake = s.lake_blocked.values
    share("all scored marks", np.ones(len(s), bool), both, either)
    share("without lake marks", ~lake, both, either)
    hist = s.peak_hour.value_counts().sort_index()
    L.append("  mark peak-hour histogram: " + ", ".join(f"h{int(k)}:{v}" for k, v in hist.items()))
    for flag, lab in ((both, "both"), (either, "either")):
        r_in, r_out = s.res[flag], s.res[~flag]
        L.append(f"  residual of marks peaking in a capped hour ({lab}): n {len(r_in)} "
                 f"RMSE {C.stats(r_in)['rmse']:.3f} bias {C.stats(r_in)['bias']:+.3f} med|e| {C.stats(r_in)['medae']:.3f}"
                 f" | others n {len(r_out)} RMSE {C.stats(r_out)['rmse']:.3f} bias {C.stats(r_out)['bias']:+.3f} med|e| {C.stats(r_out)['medae']:.3f}")

    # ---- gauges ---------------------------------------------------------------------------
    row = C.metrics_row(rd)
    gp = C.gauge_errors(row, Dm)
    gp = gp[np.isfinite(gp.err)].reset_index(drop=True)
    gp["hour_f"] = (gp.t_mod - tref) / pd.Timedelta(hours=1)
    gp["call"] = np.floor(gp.hour_f).astype("Int64")
    gp["capped"] = gp.call.map(lambda c: (int(c) in capped) if pd.notna(c) else False)
    L.append(f"\nGAUGES with an observed / published crest: n {len(gp)}; modelled peak in a capped hour "
             f"(exact, 10-min his): {int(gp.capped.sum())} ({gp.capped.mean():.1%})")
    L.append("  gauge peak-hour histogram: " + ", ".join(f"h{int(k)}:{v}" for k, v in gp.call.value_counts().sort_index().items()))
    st_in, st_out = C.stats(gp.err[gp.capped]), C.stats(gp.err[~gp.capped])
    L.append(f"  peak error, capped-hour gauges: n {st_in['n']} RMSE {st_in['rmse']:.3f} bias {st_in['bias']:+.3f}; "
             f"others: n {st_out['n']} RMSE {st_out['rmse']:.3f} bias {st_out['bias']:+.3f}")

    # ---- MOTF-scored area -----------------------------------------------------------------
    with rasterio.open(Dm.motf_tif) as r:
        motf = r.read(1)
        T = r.transform
        shape = r.shape
    bad = motf_exclude_mask(shape, T, Dm.epsg)
    if Dm.motf_gap_boxes_xy:
        gap = motf_gap_mask(shape, T, Dm.motf_gap_boxes_xy)
        bad = gap if bad is None else (bad | gap)
    col = np.floor((fx - T.c) / T.a).astype(int)
    rw = np.floor((fy - T.f) / T.e).astype(int)
    inr = (col >= 0) & (col < shape[1]) & (rw >= 0) & (rw < shape[0])
    valid = np.zeros(fx.size, bool)
    mwet = np.zeros(fx.size, bool)
    valid[inr] = (motf[rw[inr], col[inr]] != 255) & ~(bad[rw[inr], col[inr]] if bad is not None else False)
    mwet[inr] = motf[rw[inr], col[inr]] == 1
    del motf, bad
    mod_wet = np.isfinite(fmax) & (fmax - zmean >= C.DEPTH_MIN)
    land = act & valid & (zmean > 0)
    scored_area = land & (mod_wet | mwet)
    fb, fe = classify(H[scored_area])
    w = area[scored_area]
    L.append(f"\nMOTF-SCORED AREA (face level): {w.sum() / 1e6:.0f} km2 on {int(scored_area.sum())} faces "
             f"(model-wet {area[land & mod_wet].sum() / 1e6:.0f} km2, MOTF-wet {area[land & mwet].sum() / 1e6:.0f} km2)")
    L.append(f"  area whose peak is in a capped hour: both {np.sum(w[fb]) / w.sum():.1%}, either {np.sum(w[fe]) / w.sum():.1%}")
    hh = pd.Series(w, index=H[scored_area]).groupby(level=0).sum() / w.sum()
    L.append("  area share by peak hour (>= 1 %): " + ", ".join(f"h{int(k)}:{v:.0%}" for k, v in hh.items() if v >= 0.01))
    hit = scored_area & mod_wet & mwet
    fb2, fe2 = classify(H[hit])
    L.append(f"  hits only (model and MOTF wet, {area[hit].sum() / 1e6:.0f} km2): both {np.sum(area[hit][fb2]) / area[hit].sum():.1%}, "
             f"either {np.sum(area[hit][fe2]) / area[hit].sum():.1%}")

    # ---- unconverged-node proxies -----------------------------------------------------------
    m = nc.Dataset(rd / "sfincs_map.nc")
    m.set_auto_mask(False)
    sw = m["snapwavemsk"][:] > 0
    L.append("\nUNCONVERGED-NODE PROXIES (SnapWave faces); distances from scored marks / gauges")
    prox_rows = []
    gxy = np.c_[gp.x, gp.y]
    for hr in [int(h) for h in a.proxy_hours.split(",")]:
        it = int(np.argmin(np.abs(t_h - hr)))
        hm0, tp, dep = m["hm0"][it], m["tp"][it], m["snapwavedepth"][it]
        ok = sw & np.isfinite(hm0) & (hm0 > 0) & (hm0 < 1e3) & np.isfinite(dep)
        pa = ok & (tp <= 1.001) & (hm0 > 0.1)
        pb = ok & (dep > 0.1) & (hm0 > dep)
        cap_s = "capped" if hr in capped else "converged"
        for lab, p in (("tp at 1 s floor & hm0>0.1", pa), ("hm0 > depth", pb), ("either proxy", pa | pb)):
            idx = np.flatnonzero(p)
            if idx.size == 0:
                continue
            tr = cKDTree(np.c_[fx[idx], fy[idx]])
            dm, _ = tr.query(xy)
            dg, _ = tr.query(gxy)
            on_area = p & scored_area
            rec = dict(hour=hr, call=cap_s, proxy=lab, n_faces=idx.size,
                       marks_within_100m=int((dm <= 100).sum()), marks_within_500m=int((dm <= 500).sum()),
                       marks_within_1km=int((dm <= 1000).sum()), marks_median_km=float(np.median(dm) / 1e3),
                       gauges_within_500m=int((dg <= 500).sum()), gauges_within_1km=int((dg <= 1000).sum()),
                       on_motf_scored_km2=float(area[on_area].sum() / 1e6))
            prox_rows.append(rec)
            if lab == "either proxy":
                s[f"d_proxy_h{hr}_km"] = dm / 1e3
                gp[f"d_proxy_h{hr}_km"] = dg / 1e3
            L.append(f"  h{hr} ({cap_s}) {lab:26s} faces {idx.size:7d} | marks <=100 m {rec['marks_within_100m']:3d} "
                     f"<=500 m {rec['marks_within_500m']:3d} <=1 km {rec['marks_within_1km']:3d} (median {rec['marks_median_km']:.1f} km) | "
                     f"gauges <=500 m {rec['gauges_within_500m']:2d} <=1 km {rec['gauges_within_1km']:2d} | on MOTF-scored area {rec['on_motf_scored_km2']:.2f} km2")
    m.close()
    pd.DataFrame(prox_rows).to_csv(od / "t3_proxies.csv", index=False, float_format="%.3f")
    s.drop(columns=[c for c in s.columns if c.startswith(("res_", "wet_", "ncap", "nwet", "ground_r"))]).to_csv(
        od / "t3_marks.csv", index=False, float_format="%.4f")
    gp.to_csv(od / "t3_gauges.csv", index=False, float_format="%.4f")
    (od / "t3_capped_peak_overlap.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
