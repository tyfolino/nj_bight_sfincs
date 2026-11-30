"""IRENE 2011 river discharge from USGS 15-min INSTANTANEOUS values (user decision 2026-11-27; audit S1).

Replaces the daily-mean product of ``download_usgs_irene_discharge.py`` (kept), which stamped each USGS daily mean
at 00:00 UTC of its date, so every river crest entered the model ~16 h early (AUDIT_fable.md S1). Same 58 gauges,
same station order, same lon/lat/area_scale (read from the daily file), same variable / dims / attribute keys, same
filename — so the catalog entry, ``storm.py`` and the job need no change. Only the flow and the time axis are new.

    flow       USGS 00060 instantaneous values (legacy NWIS ``/nwis/iv``, the service the old builder used; 6-site
               requests), ft3/s -> m3/s, x area_scale. Timestamps carry their own UTC offset and are converted to UTC.
    time step  15 min, 2011-08-23 00:00 -> 2011-09-02 00:00 UTC (2nd build 11-27, for tstop 08-31 00:00: brackets
               storm.py's padded window 08-24 21:00 -> 09-01 00:00; the 1st build ended 08-31 00:00, kept as
               usgs_irene_discharge_nj2_to0831.nc). 15 min is the gauges' native step, so nothing is averaged away
               (Manville's crest is 1.6x its daily mean); SFINCS interpolates linearly between samples.
    local day  a USGS daily mean is the mean over a LOCAL day, and the offices differ: the NJ office's days are EDT
               (04:00-04:00 UTC), the MD-DE-DC office's are EST (05:00-05:00 UTC; e.g. Brandywine, 01484100). Each
               gauge's convention is read off its complete IV days (the offset whose IV day means match the daily
               means best); a gauge with no complete IV day gets EDT. A daily mean is placed at LOCAL NOON
               (16:00 UTC for EDT, 17:00 UTC for EST).
    gaps       a grid time whose bracketing IV samples are <= 2 h apart is linearly interpolated. A LONGER gap is
               filled by ``fill_gap``: piecewise linear through FIXED knots (the IV values where the record stops and
               restarts; and the gauge's USGS annual-peak record, time + discharge, when that peak is Irene's and
               falls inside the gap) and UNKNOWN knots every 3 h, solved (non-negative least squares) so each local
               day keeps its USGS daily-mean volume, as smoothly as possible. So: IV where it exists, the reported
               crest where USGS has one, the daily volumes everywhere. A peak knot that cannot carry the daily
               volumes (a full day off by > 1.33x) would be dropped and listed (none was, 11-27). Peak-file times
               are local STANDARD time (+5 h): 26 of 28 complete-IV NJ/PA crests sit exactly at peak + 5 h.
    fallback   a gauge with NO IV in the window gets its daily means at local noon (16:00 UTC; all three are NJ
               gauges), linear in time. Listed in the NetCDF attribute ``iv_fallback_daily_16utc`` and the README.

The old daily file is moved aside (``os.rename``, same dir) to ``usgs_irene_discharge_nj2_dailymean.nc`` the first
time this writes; the new file is written to a temp name and renamed over the target (never written in place).
Raw downloads (iv, dv, peak) are in ``raw_iv_2026-11-27/`` (untrusted; run this with ``python -I``):

    python -I logs/irene_prep_2026-11-24/rivers/download_usgs_irene_discharge_iv.py            # fetch (if absent) + build
    python -I logs/irene_prep_2026-11-24/rivers/download_usgs_irene_discharge_iv.py --no-write # report only
"""

import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from scipy.optimize import nnls

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
RAW = HERE / "raw_iv_0903_2026-11-27"  # 11-27 (2nd build, window to 09-02); 1st build: raw_iv_2026-11-27
RAW_PEAK = HERE / "raw_iv_2026-11-27"  # the peak files (unchanged) from the 1st build
OUTD = Path("/scratch/tpj8/nj_bight_sfincs_data/irene_2011/discharge")
OUT = OUTD / "usgs_irene_discharge_nj2.nc"
DAILY = OUTD / "usgs_irene_discharge_nj2_dailymean.nc"
DAILY_MD5 = "515c5ced8c028d0d30d76624d1581c27"  # products.md5 of 2026-11-24
# the 1st IV build (11-27, grid to 08-31 00:00), kept beside the new file when it is replaced
KEEP = {"8eb39b53fcf8a4347341e53493e8e5c0": OUTD / "usgs_irene_discharge_nj2_to0831.nc"}
GRID = pd.date_range("2011-08-23 00:00", "2011-09-02 00:00", freq="15min")  # 11-27: to 09-02 for tstop 08-31 + 1 d pad
IV_BEGIN, IV_END = "2011-08-22T00:00Z", "2011-09-03T00:00Z"  # one day wider: brackets the grid's ends
DV_BEGIN, DV_END = "2011-08-21", "2011-09-03"
MAX_LINEAR_GAP = pd.Timedelta(hours=2)
PEAK_TZ_H = 5  # peak-file times are local STANDARD time: 26 of 28 complete-IV NJ/PA crests sit at peak + 5 h
MASS_W = 30.0  # weight of the daily-volume rows against the smoothness rows
PEAK_TOL = 1.33  # a peak knot is kept only if every full day of its gap keeps its daily mean within 1/1.33..1.33
STEP_S = 900.0
CFS_TO_CMS = 0.0283168466
UA = {"User-Agent": "Mozilla/5.0 (compatible; research-data-client)"}
MODEL = ("2011-08-25 21:00", "2011-08-31 00:00")  # 11-27: the run now stops 08-31 00:00 (was 08-29 12:00)
PADDED = ("2011-08-24 21:00", "2011-09-01 00:00")


def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def fetch(url, dst, as_json=True):
    if not dst.exists():
        for attempt in range(5):  # the historical-IV server resets connections now and then (11-27)
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r:
                    raw = r.read()
                break
            except (ConnectionError, OSError) as e:
                if attempt == 4:
                    raise
                print(f"    ({type(e).__name__}; retry in {30 * (attempt + 1)} s)", flush=True)
                time.sleep(30 * (attempt + 1))
        dst.write_bytes(raw)
    return json.loads(dst.read_text()) if as_json else dst.read_text()


def parse(js):
    """site -> (values Series in UTC, qualifier Series, n series offered). Keeps the series with most values."""
    out = {}
    for ts in js["value"]["timeSeries"]:
        site = ts["sourceInfo"]["siteCode"][0]["value"]
        assert ts["variable"]["unit"]["unitCode"] == "ft3/s", ts["variable"]["unit"]
        vals = [v for blk in ts["values"] for v in blk["value"]]
        if not vals:
            continue
        idx = pd.to_datetime([v["dateTime"] for v in vals], utc=True)
        s = pd.Series([float(v["value"]) for v in vals], index=idx)
        q = pd.Series([",".join(v["qualifiers"]) for v in vals], index=idx)
        keep = (s > -999000).values & ~idx.duplicated()
        s, q = s[keep].sort_index(), q[keep].sort_index()
        n_prev = out[site][2] if site in out else 0
        if site in out and len(s) <= len(out[site][0]):
            out[site] = (*out[site][:2], n_prev + 1)
            continue
        out[site] = (s, q, n_prev + 1)
    return out


def parse_peak(txt):
    """USGS peak RDB -> (local naive Timestamp or None, cfs) of the Aug 26-31 2011 peak, or None."""
    for line in txt.splitlines():
        f = line.split("\t")
        if f[0] == "USGS" and len(f) > 5 and "2011-08-26" <= f[2] <= "2011-08-31" and f[4].strip():
            tm = f[3].strip()
            return (pd.Timestamp(f"{f[2]} {tm}") if tm else None), float(f[4])
    return None


def ns(t):
    return pd.DatetimeIndex(t).values.astype("datetime64[ns]").astype("int64")


def on_grid(s, grid, max_gap):
    """Linear interpolation of an irregular UTC series onto ``grid`` where the bracketing samples are <= max_gap apart."""
    t, g, v = ns(s.index.tz_convert("UTC").tz_localize(None)), ns(grid), s.values
    out = np.full(len(g), np.nan)
    j = np.searchsorted(t, g, side="left")  # t[j-1] < g <= t[j]
    exact = (j < len(t)) & (t[np.minimum(j, len(t) - 1)] == g)
    out[exact] = v[j[exact]]
    inner = ~exact & (j > 0) & (j < len(t))
    jp, jn = j[inner] - 1, j[inner]
    span = t[jn] - t[jp]
    vals = v[jp] + (g[inner] - t[jp]) / span * (v[jn] - v[jp])
    out[inner] = np.where(span <= max_gap.value, vals, np.nan)
    return out


def local_offset(iv, d):
    """Hours UTC-local of the gauge's daily-mean day (4 = EDT, 5 = EST), from its complete IV days; 4 if none."""
    best, score = 4, None
    for off in (4, 5):
        loc = (iv.index - pd.Timedelta(hours=off)).tz_localize(None)
        x = pd.Series(iv.values, index=loc)
        m, n = x.resample("D").mean(), x.resample("D").count()
        days = [k for k in m.index if n[k] >= 90 and k in d.index and d[k] > 0]
        if len(days) < 2:
            continue
        r = np.median(np.abs(np.log(m[days].values / d[days].values)))
        if score is None or r < score:
            best, score = off, r
    return best


def runs(mask):
    """[(i0, i1)] inclusive index runs where mask is True."""
    m = np.diff(np.r_[0, mask.astype(int), 0])
    return list(zip(np.where(m == 1)[0], np.where(m == -1)[0] - 1))


def fill_gap(g, i0, i1, d, off, peak, day_of, use_peak=True):
    """Fill g[i0..i1] (NaN) in place, mass-conserving: returns (worst full-day mean ratio, peak knot time or None).

    Knots: FIXED = the IV values where the record stops / restarts and (``use_peak``) the USGS peak inside the gap;
    UNKNOWN = every 3 h inside the gap (and at the grid edge when the gap reaches it). The fill is linear in time
    through the knots, so linear in the unknowns, which are solved by non-negative least squares for: each local
    day the gap touches gets its daily-mean volume (day mean x its steps in the grid - the IV already in that day,
    shared by count between gaps of one day; weight MASS_W, effectively hard), and the smoothest such curve
    (second differences along the knot chain, weight 1), with every unknown knot >= half the smallest daily mean
    of its day and its two neighbours.
    """
    t_left = GRID[i0 - 1] if i0 > 0 else None
    t_right = GRID[i1 + 1] if i1 + 1 < len(GRID) else None
    kn = []  # (time, fixed value or None)
    if t_left is not None:
        kn.append((t_left, g[i0 - 1]))
    if t_right is not None:
        kn.append((t_right, g[i1 + 1]))
    used_peak = None
    if use_peak and peak is not None and peak[0] is not None:
        tp = peak[0] + pd.Timedelta(hours=PEAK_TZ_H)
        if GRID[i0] <= tp <= GRID[i1]:
            kn.append((tp, peak[1]))
            used_peak = tp
    lo = GRID[i0] if t_left is None else t_left + pd.Timedelta(hours=1)
    hi = GRID[i1] if t_right is None else t_right - pd.Timedelta(hours=1)
    cand = pd.date_range(lo.ceil("3h"), hi.floor("3h"), freq="3h").append(pd.DatetimeIndex(
        [x for x in (GRID[i0] if t_left is None else None, GRID[i1] if t_right is None else None) if x is not None]))
    for t in cand.unique():
        if all(abs(t - k[0]) >= pd.Timedelta(hours=1) for k in kn):
            kn.append((t, None))
    kn.sort(key=lambda k: k[0])
    kt = ns([k[0] for k in kn])
    uidx = [j for j, k in enumerate(kn) if k[1] is None]
    tg = ns(GRID[i0:i1 + 1])
    fixed_v = np.array([0.0 if k[1] is None else k[1] for k in kn])
    base = np.interp(tg, kt, fixed_v)
    if not uidx:  # a gap of a few hours: straight line between the IV ends
        g[i0:i1 + 1] = base
        return 1.0, used_peak
    B = np.column_stack([np.interp(tg, kt, np.eye(len(kn))[j]) for j in uidx])
    nan = np.isnan(g)
    rows, rhs = [], []
    for k in np.unique(day_of[i0:i1 + 1]):
        in_day, in_gap = day_of == k, day_of[i0:i1 + 1] == k
        need = (d[pd.Timestamp(k)] * in_day.sum() - np.nansum(g[in_day])) * in_gap.sum() / nan[in_day].sum()
        rows.append(MASS_W * B[in_gap].sum(0) / in_day.sum())
        rhs.append(MASS_W * (max(need, 0.0) - base[in_gap].sum()) / in_day.sum())
    col = {j: c for c, j in enumerate(uidx)}
    for j in range(1, len(kn) - 1):  # second difference over the knot chain (fixed knots go to the rhs)
        r, c0 = np.zeros(len(uidx)), 0.0
        for jj, w in ((j - 1, 1.0), (j, -2.0), (j + 1, 1.0)):
            if jj in col:
                r[col[jj]] = w
            else:
                c0 += w * fixed_v[jj]
        rows.append(r)
        rhs.append(-c0)
    # floor: no knot below half the smallest daily mean of its local day and the two around it (a river does not
    # run dry between rain days; without it the solve parks volume in a crest and zeroes the shoulders)
    floor = np.array([0.5 * min(d.get(day + pd.Timedelta(days=o), np.inf) for o in (-1, 0, 1))
                      for day in [(kn[j][0] - pd.Timedelta(hours=off)).floor("D") for j in uidx]])
    A, y = np.vstack(rows), np.array(rhs)
    w, _ = nnls(A, y - A @ floor, maxiter=50 * len(uidx))
    v = floor + w
    g[i0:i1 + 1] = np.maximum(base + B @ v, 0.0)
    worst = 1.0
    for k in np.unique(day_of[i0:i1 + 1]):
        in_day = day_of == k
        if in_day.sum() == 96 and d[pd.Timestamp(k)] > 0:
            r = g[in_day].mean() / d[pd.Timestamp(k)]
            worst = r if abs(np.log(r)) > abs(np.log(worst)) else worst
    return worst, used_peak


def main(write=True):
    RAW.mkdir(exist_ok=True)
    ref = DAILY if DAILY.exists() else OUT
    assert md5(ref) == DAILY_MD5, f"{ref} is not the 11-24 daily file ({md5(ref)})"
    old = xr.load_dataset(ref)
    sites = [f"{int(i):08d}" for i in old["index"].values]
    assert len(sites) == 58

    iv, dv = {}, {}
    for k in range(0, len(sites), 6):  # one 58-site iv call stalled > 25 min on 11-27
        ch = ",".join(sites[k:k + 6])
        iv_url = (f"https://waterservices.usgs.gov/nwis/iv/?format=json&sites={ch}"
                  f"&startDT={IV_BEGIN}&endDT={IV_END}&parameterCd=00060&siteStatus=all")
        iv.update(parse(fetch(iv_url, RAW / f"nwis_iv_irene_2011-08-22_09-03_{k // 6:02d}.json")))
    dv_url = (f"https://waterservices.usgs.gov/nwis/dv/?format=json&sites={','.join(sites)}"
              f"&startDT={DV_BEGIN}&endDT={DV_END}&parameterCd=00060&statCd=00003&siteStatus=all")
    dv = parse(fetch(dv_url, RAW / "nwis_dv_irene_2011-08-21_09-03.json"))
    peaks = {s: parse_peak(fetch(f"https://nwis.waterdata.usgs.gov/nwis/peak?site_no={s}&agency_cd=USGS&format=rdb",
                                 RAW_PEAK / f"peak_{s}.rdb", as_json=False)) for s in sites}

    cols, rows, fallback, filled = [], [], [], []
    for s in sites:
        scale = float(old["area_scale"].sel(index=int(s)))
        d = dv[s][0].copy()
        d.index = d.index.tz_localize(None)  # NWIS dv dates: local calendar dates
        has_iv = s in iv and len(iv[s][0].loc["2011-08-23":"2011-08-31"]) > 0
        off = local_offset(iv[s][0], d) if has_iv else 4
        loc_day = (GRID - pd.Timedelta(hours=off)).floor("D")
        day_of = np.array(loc_day.values)
        pk = peaks[s]
        row = dict(site=s, area_scale=scale, local_day_utc_offset_h=off)
        if has_iv:
            raw = iv[s][0]
            g = on_grid(raw, GRID, MAX_LINEAR_GAP)
            n_exact = int(np.isin(ns(GRID), ns(raw.index.tz_convert("UTC").tz_localize(None))).sum())
            row.update(kind="iv", iv_step_min=raw.index.to_series().diff().median().total_seconds() / 60,
                       n_series=iv[s][2], n_linear_interp=int(np.isfinite(g).sum()) - n_exact,
                       provisional=int(iv[s][1].str.contains("P").sum()))
            gaps = runs(np.isnan(g))
            fs, used = [], []
            dropped_pk = []
            for i0, i1 in gaps:
                keep = g.copy()
                f, up = fill_gap(g, i0, i1, d, off, pk, day_of)
                if up is not None and not (1 / PEAK_TOL < f < PEAK_TOL):  # the reported crest cannot carry the
                    g[:] = keep                                           # daily volumes: drop it, say so
                    dropped_pk.append(f"{up:%m-%d %H:%M}(day ratio {f:.2f})")
                    f, up = fill_gap(g, i0, i1, d, off, pk, day_of, use_peak=False)
                fs.append(f)
                if up is not None:
                    used.append(f"{up:%m-%d %H:%M}")
            row.update(peak_anchor_dropped=";".join(dropped_pk))
            if gaps:
                row.update(kind="iv+daily_fill")
                filled.append(f"{s}:{sum(i1 - i0 + 1 for i0, i1 in gaps) * 0.25:g}h")
            row.update(n_long_gap_filled=sum(i1 - i0 + 1 for i0, i1 in gaps),
                       gap_runs_utc=";".join(f"{GRID[a]:%m-%d %H:%M}..{GRID[b]:%m-%d %H:%M}" for a, b in gaps),
                       gap_worst_day_ratio=";".join(f"{f:.2f}" for f in fs), peak_anchor_utc=";".join(used))
            q = g
        else:
            st = pd.Series(d.values, index=(d.index + pd.Timedelta(hours=12 + off)).tz_localize("UTC"))
            q = on_grid(st, GRID, pd.Timedelta(days=1, hours=1))
            fallback.append(s)
            row.update(kind="daily16utc_fallback", n_long_gap_filled=len(GRID))
        assert np.isfinite(q).all() and (q >= 0).all(), s
        cols.append(q * CFS_TO_CMS * scale)
        qc = q * CFS_TO_CMS
        i_pk = int(np.argmax(qc))
        dw = d.loc["2011-08-23":"2011-08-30"]
        oldv = old["discharge"].sel(index=int(s)).values
        row.update(peak_m3s_unscaled=qc[i_pk], peak_utc=f"{GRID[i_pk]:%Y-%m-%d %H:%M}",
                   peak_daily_m3s_unscaled=float(dw.max() * CFS_TO_CMS), peak_daily_date=f"{dw.idxmax():%Y-%m-%d}",
                   old_file_peak_stamp_utc=f"{pd.Timestamp(old.time.values[int(np.argmax(oldv))]):%Y-%m-%d %H:%M}",
                   usgs_peak_m3s=(pk[1] * CFS_TO_CMS if pk else np.nan),
                   usgs_peak_utc=(f"{pk[0] + pd.Timedelta(hours=PEAK_TZ_H):%Y-%m-%d %H:%M}" if pk and pk[0] is not None
                                  else (f"{pk[0]}" if pk else "")))
        # day means of the new series vs the USGS daily means (local days fully inside the grid)
        x = pd.Series(qc, index=loc_day)
        m, n = x.groupby(level=0).mean(), x.groupby(level=0).size()
        r = [m[k] / (d[k] * CFS_TO_CMS) for k in m.index if n[k] == 96 and d.get(k, 0) > 0]
        row.update(daymean_ratio_min=min(r), daymean_ratio_max=max(r),
                   vol_ratio_full_days=float(sum(m[k] for k in m.index if n[k] == 96) /
                                             sum(d[k] * CFS_TO_CMS for k in m.index if n[k] == 96)))
        rows.append(row)
    Q = np.array(cols).T
    rep = pd.DataFrame(rows)

    # volume: the new file vs (a) the old file as the engine reads it, (b) the daily means at local noon
    oldq = old["discharge"].to_pandas()
    oldg = oldq.reindex(oldq.index.union(GRID)).interpolate("time").reindex(GRID).values
    noon = []
    for s in sites:
        d = dv[s][0].copy()
        d.index = d.index.tz_localize(None)
        off = int(rep.set_index("site").loc[s, "local_day_utc_offset_h"])
        st = pd.Series(d.values, index=(d.index + pd.Timedelta(hours=12 + off)).tz_localize("UTC"))
        noon.append(on_grid(st, GRID, pd.Timedelta(days=1, hours=1)) * CFS_TO_CMS
                    * float(old["area_scale"].sel(index=int(s))))
    noon = np.array(noon).T
    vol_lines = []
    for lab, (a, b) in {"model": MODEL, "padded": PADDED, "old file span": (GRID[0], pd.Timestamp("2011-08-31 00:00"))}.items():
        msk = (GRID >= a) & (GRID <= b)
        vn, vo, vd = (np.trapezoid(x[msk], dx=STEP_S, axis=0) for x in (Q, oldg, noon))
        rep[f"vol_new_over_old_{lab}"] = vn / vo
        rep[f"vol_new_over_noon_{lab}"] = vn / vd
        vol_lines.append(f"volume {lab:6s} {pd.Timestamp(a):%m-%d %H:%M} -> {pd.Timestamp(b):%m-%d %H:%M}: new "
                         f"{vn.sum() / 1e6:7.1f} Mm3; old file as read {vo.sum() / 1e6:7.1f} ({vn.sum() / vo.sum():.3f}); "
                         f"daily means at local noon {vd.sum() / 1e6:7.1f} ({vn.sum() / vd.sum():.3f})")
    rep.to_csv(HERE / "irene_discharge_iv_gauges.csv", index=False, float_format="%.3f")
    pd.set_option("display.width", 250)
    print(rep[["site", "kind", "local_day_utc_offset_h", "n_long_gap_filled", "gap_worst_day_ratio", "peak_anchor_utc", "peak_anchor_dropped",
               "peak_m3s_unscaled", "peak_utc", "usgs_peak_m3s", "usgs_peak_utc", "peak_daily_m3s_unscaled",
               "peak_daily_date", "daymean_ratio_min", "daymean_ratio_max", "vol_ratio_full_days"]].to_string())
    print("\n".join(vol_lines))
    print(f"IV: {sum(rep.kind != 'daily16utc_fallback')} of 58; daily fallback: {fallback}; gaps > 2 h filled: {filled}")
    if not write:
        return

    if OUT.exists() and md5(OUT) in KEEP and not KEEP[md5(OUT)].exists():
        os.link(OUT, KEEP[md5(OUT)])  # keep the replaced build under its own name (same inode)
        print(f"kept {OUT.name} as {KEEP[md5(OUT)].name}")
    if not DAILY.exists():
        os.rename(OUT, DAILY)  # same dir, same file system: the inode (and any hard link) moves intact
        print(f"moved {OUT.name} -> {DAILY.name}")
    assert md5(DAILY) == DAILY_MD5
    ds = xr.Dataset(
        {"discharge": (("time", "index"), Q.astype("float64"))},
        coords={"time": GRID.values, "index": old["index"].values, "lon": ("index", old.lon.values),
                "lat": ("index", old.lat.values), "area_scale": ("index", old.area_scale.values)},
        attrs={"title": "USGS 15-min instantaneous river discharge at the 2.0 premier's inflow points — "
                        "Hurricane Irene 2011",
               "source": "https://waterservices.usgs.gov/nwis/iv/ (00060); gaps and fallback from "
                         "https://waterservices.usgs.gov/nwis/dv/ (00060/00003) and nwis/peak",
               "units": "m3/s", "storm": "irene2011",
               "points": old.attrs["points"] + "; via usgs_irene_discharge_nj2_dailymean.nc (same 58, same order)",
               "dropped_no_record": old.attrs["dropped_no_record"],
               "note": ("discharge = gauge flow x area_scale (AREA_SCALE_V4). Gauges with no record in the window are "
                        "dropped, not synthesised (the Sandy rule). Times UTC, 15 min. IV gaps <= 2 h interpolated "
                        "linearly; longer gaps filled through the IV ends, the USGS annual-peak record where it falls "
                        "in the gap, and the daily means at local noon scaled to the daily volume. Replaces the 11-24 "
                        "daily-mean file (stamped 00:00 UTC = ~16 h early; AUDIT_fable S1), kept as "
                        "usgs_irene_discharge_nj2_dailymean.nc."),
               "built_by": "logs/irene_prep_2026-11-24/rivers/download_usgs_irene_discharge_iv.py",
               "time_step": "15 min (native IV step)",
               "iv_fallback_daily_16utc": ",".join(fallback),
               "iv_gaps_over_2h_filled": ",".join(filled),
               "per_gauge_table": "logs/irene_prep_2026-11-24/rivers/irene_discharge_iv_gauges.csv"})
    ds["discharge"].attrs.update(units="m3/s", long_name="river discharge")
    enc = {"time": {"units": "minutes since 2011-08-23 00:00:00", "dtype": "int64"}}
    tmp = OUT.with_name(OUT.name + ".tmp")
    ds.to_netcdf(tmp, encoding=enc)
    os.replace(tmp, OUT)
    print(f"wrote {OUT}: {Q.shape}, md5 {md5(OUT)}, sum of peaks {Q.max(0).sum():.0f} m3/s")


if __name__ == "__main__":
    main(write="--no-write" not in sys.argv[1:])
