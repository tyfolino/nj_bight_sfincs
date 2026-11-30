"""SANDY 2012 river discharge from USGS 15-min INSTANTANEOUS values (paper audit A2 F5, 2026-11-30).

The 2.0.x Sandy template carries USGS DAILY means stamped at 00:00 UTC of their date
(``sfincs_netsrcdisfile.nc``: 4 steps, 10-28 .. 10-31; = ``data/discharge_v4/usgs_sandy_discharge_v4_refreeze.nc``
bit for bit), so each day's mean enters the model ~16 h before the middle of its local day (EDT: local noon =
16:00 UTC). FINDINGS §53 (c) says no finer record exists for 2012; this script asks NWIS for it.

Method = the Irene IV builder's (``logs/irene_prep_2026-11-24/rivers/download_usgs_irene_discharge_iv.py``, user
11-27), helper functions copied verbatim (``parse_peak``'s date window made a constant):

    flow       USGS 00060 instantaneous values, legacy NWIS ``/nwis/iv`` (6-site requests), ft3/s -> m3/s,
               x the template's ``area_scale``; timestamps carry their own UTC offset -> UTC.
    grid       15 min, 2012-10-26 00:00 -> 2012-11-02 00:00 UTC.
    local day  a USGS daily mean is a LOCAL-day mean; each gauge's offset (EDT 4 h / EST 5 h) is read off its
               complete IV days.
    gaps       <= 2 h: linear. Longer: ``fill_gap`` (IV ends + the USGS annual-peak record when Sandy's crest falls
               in the gap + daily volumes, NNLS, smooth).
    fallback   no IV in the window: daily means at local noon, linear in time.

Writes (``data/nj2_design/discharge/``, never in place: temp + rename):
    usgs_sandy_discharge_nj2_iv.nc            GeoDataset (time, index), the v4_refreeze file's 61 gauges / order /
                                              lon / lat / area_scale; 15 min, 10-26 -> 11-02.
    sfincs_netsrcdisfile_sandy_iv_nj2.nc      ENGINE format, a copy of the template's file (stations, x, y,
                                              area_scale, spatial_ref, encodings) with only time + discharge new:
                                              15 min, 10-28 00:00 -> 10-31 06:00, "minutes since 2012-10-28".
    sfincs_netsrcdisfile_sandy_zero_nj2.nc    the same file with discharge = 0 at every source (the rivers-off arm).
Per-gauge table: ``sandy_discharge_iv_gauges.csv`` beside this script. Raw downloads: ``raw_iv_2026-11-30/``
(untrusted; run with ``python -I``):

    python -I logs/paper_runs_2026-11-30/rivers/build_usgs_sandy_discharge_iv.py             # fetch + build
    python -I logs/paper_runs_2026-11-30/rivers/build_usgs_sandy_discharge_iv.py --no-write  # report only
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RAW = HERE / "raw_iv_2026-11-30"
DAILY = ROOT / "data" / "discharge_v4" / "usgs_sandy_discharge_v4_refreeze.nc"
TEMPLATE_SRC = ROOT / "experiments" / "nj2w_bed2012" / "_template_sealed" / "sfincs_netsrcdisfile.nc"
TEMPLATE_SRC_MD5 = "dfe3df95b509c3f1389416e66fecce3c"  # nj2w_bed2012 = nj2w_bed2026 = the 2.0.1 premier's (11-30)
OUTD = ROOT / "data" / "nj2_design" / "discharge"
OUT_GEO = OUTD / "usgs_sandy_discharge_nj2_iv.nc"
OUT_ENG = OUTD / "sfincs_netsrcdisfile_sandy_iv_nj2.nc"
OUT_ZERO = OUTD / "sfincs_netsrcdisfile_sandy_zero_nj2.nc"
GRID = pd.date_range("2012-10-26 00:00", "2012-11-02 00:00", freq="15min")
ENG_GRID = pd.date_range("2012-10-28 00:00", "2012-10-31 06:00", freq="15min")
TREF = pd.Timestamp("2012-10-28 00:00")
IV_BEGIN, IV_END = "2012-10-25T00:00Z", "2012-11-03T00:00Z"
DV_BEGIN, DV_END = "2012-10-24", "2012-11-03"
PEAK_DATES = ("2012-10-28", "2012-11-02")
MAX_LINEAR_GAP = pd.Timedelta(hours=2)
PEAK_TZ_H = 5  # peak-file times are local STANDARD time (the Irene builder's check, 26 of 28 crests)
MASS_W = 30.0
PEAK_TOL = 1.33
STEP_S = 900.0
CFS_TO_CMS = 0.0283168466
UA = {"User-Agent": "Mozilla/5.0 (compatible; research-data-client)"}
MODEL = ("2012-10-28 00:00", "2012-10-31 00:00")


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
    """USGS peak RDB -> (local naive Timestamp or None, cfs) of the peak inside PEAK_DATES, or None."""
    for line in txt.splitlines():
        f = line.split("\t")
        if f[0] == "USGS" and len(f) > 5 and PEAK_DATES[0] <= f[2] <= PEAK_DATES[1] and f[4].strip():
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


def daily_noon(d, off, scale):
    """The daily means at LOCAL noon (UTC = 12 h + off), linear in time, on GRID, m3/s x scale."""
    st = pd.Series(d.values, index=(d.index + pd.Timedelta(hours=12 + off)).tz_localize("UTC"))
    return on_grid(st, GRID, pd.Timedelta(days=1, hours=1)) * CFS_TO_CMS * scale


def main(write=True):
    RAW.mkdir(exist_ok=True)
    old = xr.load_dataset(DAILY)
    sites = [f"{int(i):08d}" for i in old["index"].values]
    assert len(sites) == 61, len(sites)
    assert md5(TEMPLATE_SRC) == TEMPLATE_SRC_MD5, f"{TEMPLATE_SRC} changed ({md5(TEMPLATE_SRC)})"
    tpl = xr.load_dataset(TEMPLATE_SRC)
    assert np.array_equal(tpl.area_scale.values, old.area_scale.values)
    # the template's 4 steps ARE the daily file at 00:00 UTC (checked 11-30: max |diff| 0.0)
    assert np.array_equal(tpl.discharge.values, old.discharge.sel(time=tpl.time.values).values)

    iv = {}
    for k in range(0, len(sites), 6):
        ch = ",".join(sites[k:k + 6])
        iv_url = (f"https://waterservices.usgs.gov/nwis/iv/?format=json&sites={ch}"
                  f"&startDT={IV_BEGIN}&endDT={IV_END}&parameterCd=00060&siteStatus=all")
        iv.update(parse(fetch(iv_url, RAW / f"nwis_iv_sandy_2012-10-25_11-03_{k // 6:02d}.json")))
    dv_url = (f"https://waterservices.usgs.gov/nwis/dv/?format=json&sites={','.join(sites)}"
              f"&startDT={DV_BEGIN}&endDT={DV_END}&parameterCd=00060&statCd=00003&siteStatus=all")
    dv = parse(fetch(dv_url, RAW / "nwis_dv_sandy_2012-10-24_11-03.json"))
    peaks = {s: parse_peak(fetch(f"https://nwis.waterdata.usgs.gov/nwis/peak?site_no={s}&agency_cd=USGS&format=rdb",
                                 RAW / f"peak_{s}.rdb", as_json=False)) for s in sites}

    cols, rows, fallback, filled, missing = [], [], [], [], []
    for s in sites:
        scale = float(old["area_scale"].sel(index=int(s)))
        row = dict(site=s, area_scale=scale)
        if s not in dv:
            missing.append(s)
            row.update(kind="NO_DAILY_RECORD")
            rows.append(row)
            cols.append(old["discharge"].sel(index=int(s)).interp(time=GRID).values)  # placeholder, reported
            continue
        d = dv[s][0].copy()
        d.index = d.index.tz_localize(None)
        has_iv = s in iv and len(iv[s][0].loc["2012-10-26":"2012-11-01"]) > 0
        off = local_offset(iv[s][0], d) if has_iv else 4
        loc_day = (GRID - pd.Timedelta(hours=off)).floor("D")
        day_of = np.array(loc_day.values)
        pk = peaks[s]
        row.update(local_day_utc_offset_h=off)
        if has_iv:
            raw = iv[s][0]
            g = on_grid(raw, GRID, MAX_LINEAR_GAP)
            n_exact = int(np.isin(ns(GRID), ns(raw.index.tz_convert("UTC").tz_localize(None))).sum())
            row.update(kind="iv", iv_step_min=raw.index.to_series().diff().median().total_seconds() / 60,
                       n_series=iv[s][2], n_linear_interp=int(np.isfinite(g).sum()) - n_exact,
                       provisional=int(iv[s][1].str.contains("P").sum()))
            gaps = runs(np.isnan(g))
            fs, used, dropped_pk = [], [], []
            for i0, i1 in gaps:
                keep = g.copy()
                f, up = fill_gap(g, i0, i1, d, off, pk, day_of)
                if up is not None and not (1 / PEAK_TOL < f < PEAK_TOL):
                    g[:] = keep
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
            q = daily_noon(d, off, 1.0) / CFS_TO_CMS
            fallback.append(s)
            row.update(kind="daily_localnoon_fallback", n_long_gap_filled=len(GRID))
        assert np.isfinite(q).all() and (q >= 0).all(), s
        cols.append(q * CFS_TO_CMS * scale)
        qc = q * CFS_TO_CMS
        msk = (GRID >= MODEL[0]) & (GRID <= MODEL[1])
        i_pk = int(np.argmax(np.where(msk, qc, -1)))
        dw = d.loc["2012-10-27":"2012-11-01"]
        oldv = old["discharge"].sel(index=int(s)).sel(time=slice(*MODEL))
        row.update(peak_m3s_unscaled=qc[i_pk], peak_utc=f"{GRID[i_pk]:%Y-%m-%d %H:%M}",
                   peak_daily_m3s_unscaled=float(dw.max() * CFS_TO_CMS), peak_daily_date=f"{dw.idxmax():%Y-%m-%d}",
                   template_peak_stamp_utc=f"{pd.Timestamp(oldv.time.values[int(np.argmax(oldv.values))]):%Y-%m-%d %H:%M}",
                   usgs_peak_m3s=(pk[1] * CFS_TO_CMS if pk else np.nan),
                   usgs_peak_utc=(f"{pk[0] + pd.Timedelta(hours=PEAK_TZ_H):%Y-%m-%d %H:%M}" if pk and pk[0] is not None
                                  else (f"{pk[0]}" if pk else "")))
        x = pd.Series(qc, index=loc_day)
        m, n = x.groupby(level=0).mean(), x.groupby(level=0).size()
        r = [m[k] / (d[k] * CFS_TO_CMS) for k in m.index if n[k] == 96 and d.get(k, 0) > 0]
        row.update(daymean_ratio_min=min(r) if r else np.nan, daymean_ratio_max=max(r) if r else np.nan)
        rows.append(row)
    Q = np.array(cols).T
    rep = pd.DataFrame(rows)

    # what the engine reads today (template: daily means at 00:00 UTC, linear) vs the new series, model window
    oldq = old["discharge"].to_pandas()
    oldg = oldq.reindex(oldq.index.union(GRID)).interpolate("time").reindex(GRID).values
    msk = (GRID >= MODEL[0]) & (GRID <= MODEL[1])
    vn, vo = (np.trapezoid(a[msk], dx=STEP_S, axis=0) for a in (Q, oldg))
    rep["vol_new_over_template_model_window"] = vn / np.where(vo > 0, vo, np.nan)
    tot_new, tot_old = Q[msk].sum(1), oldg[msk].sum(1)
    gm = GRID[msk]
    lines = [
        f"volume 10-28 00:00 -> 10-31 00:00: new {vn.sum() / 1e6:.1f} Mm3; template as read {vo.sum() / 1e6:.1f} "
        f"({vn.sum() / vo.sum():.3f})",
        f"total inflow peak: new {tot_new.max():.0f} m3/s at {gm[tot_new.argmax()]:%m-%d %H:%M}; "
        f"template as read {tot_old.max():.0f} m3/s at {gm[tot_old.argmax()]:%m-%d %H:%M}",
        f"total inflow at 10-30 00:00 (Sandy's NY-bight peak ~01:00): new "
        f"{Q[GRID.get_loc(pd.Timestamp('2012-10-30 00:00'))].sum():.0f}; template "
        f"{oldg[GRID.get_loc(pd.Timestamp('2012-10-30 00:00'))].sum():.0f} m3/s",
    ]
    rep.to_csv(HERE / "sandy_discharge_iv_gauges.csv", index=False, float_format="%.3f")
    pd.set_option("display.width", 250)
    show = [c for c in ("site", "kind", "local_day_utc_offset_h", "n_long_gap_filled", "gap_worst_day_ratio",
                        "peak_anchor_utc", "peak_m3s_unscaled", "peak_utc", "template_peak_stamp_utc", "usgs_peak_m3s",
                        "usgs_peak_utc", "peak_daily_m3s_unscaled", "peak_daily_date", "daymean_ratio_min",
                        "daymean_ratio_max", "vol_new_over_template_model_window") if c in rep]
    print(rep[show].to_string())
    print("\n".join(lines))
    n_iv = int(rep.kind.isin(["iv", "iv+daily_fill"]).sum())
    print(f"IV: {n_iv} of 61 ({int((rep.kind == 'iv').sum())} complete); daily fallback: {fallback}; "
          f"gaps > 2 h filled: {filled}; no daily record: {missing}")
    if not write:
        return
    assert not missing, f"no daily record at {missing}: decide before writing"

    OUTD.mkdir(parents=True, exist_ok=True)
    geo = xr.Dataset(
        {"discharge": (("time", "index"), Q.astype("float64"))},
        coords={"time": GRID.values, "index": old["index"].values, "lon": ("index", old.lon.values),
                "lat": ("index", old.lat.values), "area_scale": ("index", old.area_scale.values)},
        attrs={"title": "USGS 15-min instantaneous river discharge at the 2.0 inflow points — Hurricane Sandy 2012",
               "source": "https://waterservices.usgs.gov/nwis/iv/ (00060); gaps and fallback from "
                         "https://waterservices.usgs.gov/nwis/dv/ (00060/00003) and nwis/peak",
               "units": "m3/s",
               "points": "usgs_sandy_discharge_v4_refreeze.nc's 61 points, order, lon / lat, area_scale",
               "note": "discharge = gauge flow x area_scale. Times UTC, 15 min. Replaces the daily means stamped "
                       "00:00 UTC (paper audit A2 F5).",
               "built_by": "logs/paper_runs_2026-11-30/rivers/build_usgs_sandy_discharge_iv.py",
               "iv_fallback_daily_localnoon": ",".join(fallback),
               "iv_gaps_over_2h_filled": ",".join(filled),
               "per_gauge_table": "logs/paper_runs_2026-11-30/rivers/sandy_discharge_iv_gauges.csv"})
    geo["discharge"].attrs.update(units="m3/s", long_name="river discharge")
    tmp = OUT_GEO.with_name(OUT_GEO.name + ".tmp")
    geo.to_netcdf(tmp, encoding={"time": {"units": "minutes since 2012-10-26 00:00:00", "dtype": "int64"}})
    os.replace(tmp, OUT_GEO)

    sel = np.isin(GRID, ENG_GRID)
    assert sel.sum() == len(ENG_GRID)
    for out, data, what in ((OUT_ENG, Q[sel], "USGS 15-min IV"), (OUT_ZERO, np.zeros_like(Q[sel]), "ZERO (rivers off)")):
        eng = xr.Dataset(
            {"discharge": (("time", "stations"), data.astype("float64"))},
            coords={"time": ENG_GRID.values, "stations": tpl.stations.values, "area_scale": tpl.area_scale,
                    "x": tpl.x, "y": tpl.y, "spatial_ref": tpl.spatial_ref},
            attrs={"title": f"Sandy river discharge, engine format, {what}", "built_by": geo.attrs["built_by"],
                   "template": str(TEMPLATE_SRC.relative_to(ROOT)), "template_md5": TEMPLATE_SRC_MD5})
        eng["discharge"].attrs.update(tpl.discharge.attrs)
        enc = {"time": {"units": "minutes since 2012-10-28", "calendar": "proleptic_gregorian", "dtype": "float64",
                        "_FillValue": np.nan},
               "discharge": {"_FillValue": np.nan}}
        tmp = out.with_name(out.name + ".tmp")
        eng.to_netcdf(tmp, encoding=enc)
        os.replace(tmp, out)
        chk = xr.load_dataset(out)
        assert np.array_equal(chk.x.values, tpl.x.values) and np.array_equal(chk.y.values, tpl.y.values)
        assert pd.Timestamp(chk.time.values[0]) == TREF
        print(f"wrote {out}: {data.shape}, md5 {md5(out)}")
    print(f"wrote {OUT_GEO}: md5 {md5(OUT_GEO)}")


if __name__ == "__main__":
    main(write="--no-write" not in sys.argv[1:])
