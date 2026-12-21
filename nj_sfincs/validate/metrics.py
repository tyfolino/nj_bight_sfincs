"""The metrics. Registry-driven: what gets scored comes from ``domain.Domain``.

WHY REGISTRY-DRIVEN. The previous version had one function per named place —
``shrewsbury_gauge_peak``, ``sandy_hook_bay_hm0``, an ``INTERIOR_GAUGES`` dict of Barnegat
Bay stations, a ``gauges`` dict inside ``tidal_range_metric``. Every one of them had to be
found and edited to move the model, and any that was missed silently scored nothing (one
of them did exactly that for weeks: the station id was ``None``, so the point was written
into ``sfincs.obs``, appeared on every figure, and was compared against nothing at all).

Now a gauge is an entry in ``Domain.obs_gauges`` and the metric functions loop over it.

🔴 TWO RULES FOR ANY NUMBER OUT OF THIS MODULE
----------------------------------------------
**Never quote an HWM bias without its estimator and radius.** The estimator alone flips the
sign of the bias, and therefore the ranking of every arm. Every row carries
``hwm_estimator`` and ``hwm_radius_m`` so a CSV always says which measurement it is.

**A waves-off extent metric is kept, and flagged.** Waves-off is a legitimate
configuration (Grimley et al. 2025 run it), so the number is computed and the row carries
``extent_admissible=False``. Measured on v1.5: SnapWave moves the median open-coast level
+0.084 m and the CSI 0.018 — against 0.011 between the two waves-on arms (container
engine, waves misdirected: FINDINGS §43). Do not RANK across the pair; reading the
number itself is the reader's call. FINDINGS §4.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import xarray as xr

from .. import domain as _domain
from ..config import DATA
from ..domain import CREEK_NOT_RESOLVED_LABEL
from .core import (
    DEPTH_MIN,
    his_bed,
    his_series,
    peak_after_floor,
    prestorm_window,
    tidal_signal,
    uniform_series,
    wet_channel_cells,
    xcorr_lag_minutes,
    zs_at_faces,
)


def _obs_series(g, data_dir: Path = DATA):
    """(times, values) for a gauge's OBSERVED record, or None."""
    if not g.obs_file or g.obs_station is None:
        return None
    p = Path(data_dir) / g.obs_file
    if not p.is_file():
        return None
    ds = xr.open_dataset(str(p))
    var = g.obs_var or "waterlevel"
    if var not in ds:
        return None
    stations = set(np.asarray(ds["stations"].values).tolist())
    if g.obs_station not in stations:
        return None
    o = ds[var].sel(stations=g.obs_station)
    # a documented correction (ObsGauge.obs_offset_m), applied here so every reader —
    # peaks, tides, gauge_series_frame, plots, gallery — sees the same corrected series
    return o["time"].values, np.asarray(o.values, float).ravel() + g.obs_offset_m


STORMTIDE_WINDOW_MIN = 30


def centred_mean(t, v, minutes: int = STORMTIDE_WINDOW_MIN):
    """``v`` smoothed by a CENTRED ``minutes``-minute mean, on the original times: pandas'
    time-based ``rolling("30min", center=True)`` over the series' own samples (the 10-min
    his series gives a 3-sample mean). NaN where fewer than a full window of samples is
    available (series edges). The USGS storm-tide sensor series is this mean of 30-s data
    (``scripts/download_sandy_storm_tide_sensors.py``), so the model gets it before a peak
    or an error is read (Sea Bright, 2.0 premier: raw 3.65 m, 30-min mean 3.43 m, measured
    3.47 m)."""
    t = np.asarray(t)
    v = np.asarray(v, float).ravel()
    if t.size < 3:
        return t, v.copy()
    dt_s = float(np.median(np.diff(t)) / np.timedelta64(1, "s"))
    need = max(int(round(minutes * 60.0 / dt_s)), 1)
    sm = pd.Series(v, index=pd.DatetimeIndex(t)).rolling(
        f"{minutes}min", center=True, min_periods=need
    )
    return t, sm.mean().to_numpy()


def _match_obs_averaging(g, t, v):
    """The model series put on the observed product's averaging: a storm-tide sensor gets
    the 30-min centred mean; every other gauge is returned untouched."""
    if g.is_stormtide_sensor:
        return centred_mean(t, v)
    return t, v


def _model_series(mod, model_dir: Path, g, dom):
    """(times, values) for a gauge's MODELLED series, per ``ObsGauge.series_source``
    (storm-tide sensors: 30-min centred mean, as their observations are)."""
    if g.series_source == "his":
        # `mod` is optional here, so open the run when the caller only had a path.
        from .core import open_run

        r = his_series(mod if mod is not None else open_run(model_dir), g.name)
        return None if r is None else _match_obs_averaging(g, *r)
    cells = wet_channel_cells(model_dir, g.lon, g.lat, dom.epsg)
    if cells is None:
        return None
    idx, _, _ = cells
    zsw = zs_at_faces(model_dir, idx)
    full = np.isfinite(zsw).all(axis=0)
    if not full.any():
        return None
    from .core import map_times as _mt

    return _mt(model_dir), np.median(zsw[:, full], axis=1)


# ── peaks ────────────────────────────────────────────────────────────────────


def _gap_near_h(ot, ov, t_mid, half_h: float) -> float:
    """Longest stretch (h) without a finite observation in ``[t_mid - half_h, t_mid + half_h]``, edges included."""
    ot = np.asarray(ot)
    t_mid = np.datetime64(t_mid)
    h = np.timedelta64(int(half_h * 3600), "s")
    lo, hi = t_mid - h, t_mid + h
    ts = np.sort(
        ot[np.isfinite(np.asarray(ov, float).ravel()) & (ot >= lo) & (ot <= hi)]
    )
    edges = np.concatenate([[lo], ts, [hi]]).astype("datetime64[s]")
    return float(np.diff(edges).astype(float).max() / 3600.0)


def gauge_peak_metrics(
    mod, model_dir: Path, data_dir: Path = DATA, peak_floor=None
) -> dict:
    """Modelled vs observed peak level and timing at every scoreable gauge.

    ``peak_floor``: peaks are taken at/after it (default ``core.PEAK_FLOOR``, Sandy's). A storm run passes its
    own (``storm.peak_floor``), and its rows add ``peak_obs_gap_{n}_h``: the longest hole in the OBSERVED record
    within ±3 h of the MODEL's crest (the sampling step when continuous). The Sandy facts (``record_ends``, ``published_peak``) that
    handle a dead gauge are cleared for another storm, and a gauge that missed the crest reads low, so its error
    reads high; a flag, never a filter.

    Replaces the per-place ``gauge_peak_error`` / ``shrewsbury_gauge_peak`` /
    ``interior_gauge_metrics`` peak block.

    ⚠️ A GAUGE THAT DIED GETS A PRE-FAILURE COMPARISON. ``ObsGauge.record_ends`` truncates
    BOTH sides to the gauge's last good instant. Comparing a full model peak against a
    truncated observed one understates the model by exactly whatever the gauge missed, and
    then reads as a model error. The model's true full-window peak is reported separately
    (``*_mod_peak_full_m``) and must never be differenced against the truncated observation.

    ⚠️ NEVER RANK A TIMING-SHIFTED ARM ON A PRE-FAILURE PEAK. An arm that crests earlier
    lands more of its crest before the gauge died, so it scores better on this number while
    having the LOWEST true peak of the set. That has happened, and it made the worst arm in
    a campaign look like the best on one column.

    Peaks come from the his point even where the tide does not: at the crest the water
    surface is locally continuous, so a bank cell and the channel beside it share a ``zs``,
    and his is 10-min where the map would alias.
    """
    dom = _domain.active()
    out: dict = {}
    for g in dom.obs_gauges:
        obs = _obs_series(g, data_dir)
        if obs is None:
            continue
        ot, ov = obs
        mser = his_series(mod, g.name)
        if mser is None:
            continue
        mt, mv = mser[0], np.asarray(mser[1], float).ravel()

        n = g.name
        # A storm run scores peaks inside the MODEL window only: [peak_floor, last model
        # time]. An observed record that runs past tstop must not hand the scorer a
        # "peak" the model never had the chance to make (Irene audit S2, 2026-11-28).
        # Sandy rows (peak_floor None) keep their uncapped behaviour, so they reproduce.
        t_end = mt[-1] if (peak_floor is not None and len(mt)) else None
        out[f"peak_zb_{n}_m"] = his_bed(mod, g.name)
        if g.is_stormtide_sensor:
            # the observation is a 30-min centred mean: give the model the same mean, and
            # keep the raw model peak beside it (flag, never delete a computed number).
            # The floor is the storm's: Sandy's default left every Irene sample out (S3).
            out[f"peak_mod_raw_{n}_m"] = peak_after_floor(mt, mv, peak_floor, t_end)[0]
            mt, mv = _match_obs_averaging(g, mt, mv)
        if g.creek_unresolved:
            out[f"gauge_flag_{n}"] = CREEK_NOT_RESOLVED_LABEL

        # ⚠️ NOTHING HERE IS ROUNDED, deliberately. Rounding inside a metric is a silent
        # lossy step that makes a CSV non-reproducible — the port gate caught exactly that
        # (a `round(..., 6)` here differed from the archive at 1e-7 and read as a port
        # bug). Round for display, in the report, not in the emitter.
        o_peak, o_time = peak_after_floor(ot, ov, peak_floor, t_end)
        m_full, m_full_t = peak_after_floor(mt, mv, peak_floor, t_end)
        if peak_floor is not None and m_full_t is not None:
            out[f"peak_obs_gap_{n}_h"] = _gap_near_h(ot, ov, m_full_t, 3.0)
        if t_end is not None:
            # the record's own maximum after the floor, uncapped, and whether it lies
            # after the model window (then the scored obs peak is the in-window maximum)
            o_all, o_all_t = peak_after_floor(ot, ov, peak_floor)
            out[f"peak_obs_record_{n}_m"] = o_all
            out[f"peak_obs_record_time_{n}"] = (
                str(o_all_t)[:16] if o_all_t is not None else ""
            )
            out[f"peak_obs_after_window_{n}"] = bool(
                o_all_t is not None and o_all_t > np.datetime64(t_end)
            )
        out[f"peak_obs_{n}_m"] = o_peak
        out[f"peak_obs_time_{n}"] = str(o_time)[:16] if o_time is not None else ""
        out[f"peak_mod_full_{n}_m"] = m_full
        out[f"peak_mod_full_time_{n}"] = (
            str(m_full_t)[:16] if m_full_t is not None else ""
        )
        if g.obs_offset_m:  # the row says it was scored corrected (absent = raw)
            out[f"obs_offset_{n}_m"] = g.obs_offset_m
        if g.published_peak is not None:
            # the PUBLISHED crest of a gauge whose served record misses it: against the
            # model's FULL-window peak (both are the true crest), beside the prefail pair
            p_m, p_t, _src = g.published_peak
            out[f"peak_pub_{n}_m"] = p_m
            out[f"peak_pub_time_{n}"] = p_t
            out[f"peak_err_pub_{n}_m"] = m_full - p_m
            if m_full_t is not None:
                out[f"peak_lag_pub_{n}_min"] = float(
                    (m_full_t - np.datetime64(pd.Timestamp(p_t)))
                    / np.timedelta64(1, "m")
                )

        if g.record_ends:
            end = np.datetime64(pd.Timestamp(g.record_ends))
            o_cmp = (
                float(np.nanmax(ov[np.isfinite(ov) & (ot <= end)]))
                if ov.size
                else np.nan
            )
            m_cmp = (
                float(np.nanmax(mv[np.isfinite(mv) & (mt <= end)]))
                if mv.size
                else np.nan
            )
            out[f"peak_mod_prefail_{n}_m"] = m_cmp
            out[f"peak_err_prefail_{n}_m"] = m_cmp - o_cmp
            out[f"peak_record_ends_{n}"] = g.record_ends
        else:
            out[f"peak_err_{n}_m"] = m_full - o_peak
            if m_full_t is not None and o_time is not None:
                out[f"peak_lag_{n}_min"] = float(
                    (m_full_t - o_time) / np.timedelta64(1, "m")
                )
    out.update(gauge_peak_summary(out, dom))
    return out


def gauge_peak_summary(row: dict, dom) -> dict:
    """Summary of the per-gauge peak errors in ``row`` (``peak_err_<n>_m``, whole-record
    gauges only), EXCLUDING ``CREEK_NOT_RESOLVED_GAUGES`` (user 2026-11-24). Those gauges keep
    their own ``peak_err_*`` row and plot; ``gauge_peak_n_excluded`` says how many were
    left out of the statistics.

    A storm row (one with ``peak_obs_gap_*_h`` keys) adds a second set, ``gauge_peak_gapfree_*``:
    the same statistics over the gauges whose observed record has no hole longer than
    ``GAPFREE_MAX_H`` within ±3 h of the model crest (a gauge that missed the crest reads low, so
    its error reads high). The full set stays; this one is beside it (Irene audit S2). It also
    lists the gauges whose record's maximum lies after the model window
    (``gauge_peak_obs_after_window``): their scored obs peak is the in-window maximum."""
    errs, gapfree, excluded = [], [], 0
    after = []
    storm_row = any(k.startswith("peak_obs_gap_") for k in row)
    for g in dom.obs_gauges:
        if row.get(f"peak_obs_after_window_{g.name}"):
            after.append(g.name)
        e = row.get(f"peak_err_{g.name}_m")
        if e is None or not np.isfinite(e):
            continue
        if g.creek_unresolved:
            excluded += 1
        else:
            errs.append(float(e))
            gap = row.get(f"peak_obs_gap_{g.name}_h")
            if gap is not None and np.isfinite(gap) and gap <= GAPFREE_MAX_H:
                gapfree.append(float(e))
    out = {
        "gauge_peak_n": len(errs),
        "gauge_peak_n_excluded": excluded,
        **_err_stats("gauge_peak_err", errs),
    }
    if storm_row:
        out["gauge_peak_gapfree_n"] = len(gapfree)
        out["gauge_peak_gapfree_max_gap_h"] = GAPFREE_MAX_H
        out.update(_err_stats("gauge_peak_gapfree_err", gapfree))
        out["gauge_peak_obs_after_window_n"] = len(after)
        out["gauge_peak_obs_after_window"] = ";".join(after)
    return out


#: h; the irene_summary.txt cut: a hole ≤ 30 min at the crest counts as "continuous"
GAPFREE_MAX_H = 0.5


def _err_stats(prefix: str, errs) -> dict:
    a = np.asarray(errs, float)
    nan = float("nan")
    return {
        f"{prefix}_mean_m": float(a.mean()) if a.size else nan,
        f"{prefix}_median_m": float(np.median(a)) if a.size else nan,
        f"{prefix}_mae_m": float(np.abs(a).mean()) if a.size else nan,
        f"{prefix}_rmse_m": float(np.sqrt((a**2).mean())) if a.size else nan,
    }


# ── pre-storm tide: range and phase ──────────────────────────────────────────


def tide_metrics(
    mod, model_dir: Path, data_dir: Path = DATA, hours: float = 24.0
) -> dict:
    """Pre-storm tidal RANGE and PHASE LAG per gauge (minutes, + = model LATE).

    Both are measured over the same clean window (see ``core.prestorm_window``), on the
    DETRENDED series, and a range is refused outright for a series that never turns
    around — that is a drain, or a dead basin, not a tide. ``*_is_tidal`` says so
    explicitly rather than leaving a fabricated number to be read as one.

    The modelled series comes from ``ObsGauge.series_source``: his where the obs point is
    wet, the map at wet channel cells where it snapped to a bank.
    """
    dom = _domain.active()
    from .core import map_times as _mt

    mt_all = _mt(model_dir)
    t0, t1 = prestorm_window(mt_all, hours)
    out: dict = {}

    for g in dom.obs_gauges:
        obs = _obs_series(g, data_dir)
        if obs is None:
            continue
        ot, ov = obs
        n = g.name

        ow = ov[(ot >= t0) & (ot <= t1)]
        ow = ow[np.isfinite(ow)]
        obs_range = float(ow.max() - ow.min()) if ow.size else float("nan")
        out[f"tide_obs_range_{n}_m"] = round(obs_range, 3)

        mser = _model_series(mod, model_dir, g, dom)
        mod_range, drift, frac, is_tidal, lag = (
            float("nan"),
            float("nan"),
            float("nan"),
            False,
            float("nan"),
        )
        if mser is not None:
            mt, mv = mser
            sel = (mt >= t0) & (mt <= t1)
            series = np.asarray(mv, float).ravel()[sel]
            if series.size >= 4:
                sig = tidal_signal(series)
                drift, frac, is_tidal = (
                    sig["drift_m"],
                    sig["frac_rising"],
                    sig["is_tidal"],
                )
                mod_range = sig["range_m"] if is_tidal else float("nan")
                if is_tidal:
                    # dt matched to the source's own cadence: his is 10-min, the map hourly.
                    dt_s = 600.0 if g.series_source == "his" else 3600.0
                    m = uniform_series(mt[sel], series, t0, t1, dt_s)
                    o = uniform_series(ot, ov, t0, t1, dt_s)
                    if m is not None and o is not None:
                        lag = xcorr_lag_minutes(m, o, dt_s)

        out[f"tide_mod_range_{n}_m"] = round(mod_range, 3)
        out[f"tide_mod_drift_{n}_m"] = round(drift, 3)
        out[f"tide_mod_frac_rising_{n}"] = round(frac, 3)
        out[f"tide_mod_is_tidal_{n}"] = is_tidal
        out[f"tide_range_damping_{n}_m"] = round(obs_range - mod_range, 3)
        out[f"phase_lag_{n}_min"] = round(lag, 1)
    return out


# ── paired interior gauges: volume vs tilt ───────────────────────────────────


def _obs_gap_tol_s(xs: np.ndarray) -> float:
    """Longest spacing between finite samples still read as continuous: 3x the gauge's
    median spacing (6-min NOAA → 18 min, 15-min USGS → 45 min), never under 30 min."""
    d = np.diff(xs)
    return max(3.0 * float(np.median(d)), 1800.0) if d.size else 1800.0


def _in_obs_gap(xt: np.ndarray, xs: np.ndarray) -> np.ndarray:
    """True where a target time falls strictly inside a gap between finite samples
    ``xs`` (sorted, seconds) wider than ``_obs_gap_tol_s``; a time ON a sample is kept."""
    tol = _obs_gap_tol_s(xs)
    j = np.searchsorted(xs, xt, side="right")  # xs[j-1] <= xt < xs[j]
    inside = (j > 0) & (j < xs.size)
    jj = np.clip(j, 1, max(xs.size - 1, 1))
    gap = xs[jj] - xs[jj - 1]
    on_sample = np.isclose(xt, xs[jj - 1])
    return inside & (gap > tol) & ~on_sample


def gauge_series_frame(
    model_dir: Path, gauge_name: str, mod=None, data_dir: Path = DATA
) -> pd.DataFrame:
    """Observed + modelled level and error at one gauge, on ONE clock.

    Indexed by the MODEL clock with columns ``obs``, ``mod``, ``err`` (= mod − obs).
    Observations are interpolated onto that clock and are NaN outside their own coverage —
    never extrapolated, and never bridged across a GAP in the record.

    🔴 GAPS (2026-09-29, user: "the observations do a linear jump until the gauge is
    working again"). ``np.interp`` over the finite samples draws a straight line through
    every outage — hours of invented water level beside a model that keeps tiding. A model
    time whose bracketing finite samples are further apart than ``_obs_gap_tol_s`` is NaN.
    The peak / tide metrics read the raw series, not this frame, so no score moved.
    """
    dom = _domain.active()
    g = next((x for x in dom.obs_gauges if x.name == gauge_name), None)
    if g is None:
        raise KeyError(
            f"unknown gauge {gauge_name!r} on domain {dom.name!r}; known: "
            f"{[x.name for x in dom.obs_gauges]}"
        )
    mser = _model_series(mod, Path(model_dir), g, dom)
    if mser is None:
        return pd.DataFrame(columns=["obs", "mod", "err"])
    mt, mv = mser[0], np.asarray(mser[1], float).ravel()

    obs = np.full(mt.shape, np.nan)
    o = _obs_series(g, data_dir)
    if o is not None:
        ot, ov = o
        ok = np.isfinite(ov)
        if ok.sum() >= 2:
            t0 = ot[ok][0]
            xs = (ot[ok] - t0) / np.timedelta64(1, "s")
            xt = (mt - t0) / np.timedelta64(1, "s")
            obs = np.interp(xt, xs, ov[ok], left=np.nan, right=np.nan)
            obs[_in_obs_gap(xt, xs)] = np.nan

    df = pd.DataFrame({"obs": obs, "mod": mv}, index=pd.to_datetime(mt))
    df["err"] = df["mod"] - df["obs"]
    return df


def basin_error_decomposition(
    model_dir: Path, north: str, south: str, window, mod=None, data_dir: Path = DATA
) -> dict:
    """Split a basin's error into a VOLUME term and a TILT term.

        volume = mean(err_north, err_south)   -> exchange / connection / boundary
        tilt   = err_north - err_south        -> wind stress / friction / conveyance

    ⚠️ WHY THIS EXISTS, AND THE MISTAKE IT REPLACES. The obvious statistic — the along-basin
    gradient as peak-minus-peak — compares the two gauges AT DIFFERENT INSTANTS. On a basin
    whose ends peak ~6 h apart it therefore reported an INVERTED gradient and sent a whole
    day's diagnosis after a "conveyance defect" that does not exist. At MATCHED instants the
    model reproduced the gradient's sign, its sign-flip time, and ~61% of its magnitude; the
    real defect was a cumulative VOLUME deficit. ``alongbasin_matched_m`` here is the
    matched-instant quantity and must NEVER be reported under the same name as a
    peak-to-peak one.

    THIS COSTS NO SOLVER TIME and is the intended gate on the expensive arms:
      * a TILT-dominated error whose sign flip tracks a wind reversal points at the WIND
        forcing;
      * a VOLUME-dominated error with no wind-reversal signature points at a missing water
        source — a connection walled off by the domain edge.
    """
    a = gauge_series_frame(model_dir, north, mod, data_dir)
    b = gauge_series_frame(model_dir, south, mod, data_dir)
    if a.empty or b.empty:
        return {}

    t0, t1 = np.datetime64(window[0]), np.datetime64(window[1])
    j = a.join(b, lsuffix="_n", rsuffix="_s").loc[str(t0) : str(t1)]
    j = j[np.isfinite(j[["obs_n", "obs_s", "mod_n", "mod_s"]]).all(axis=1)]
    if len(j) < 3:
        return {}

    err_n, err_s = j["err_n"].to_numpy(), j["err_s"].to_numpy()
    volume = 0.5 * (err_n + err_s)
    tilt = err_n - err_s
    obs_tilt = (j["obs_n"] - j["obs_s"]).to_numpy()
    mod_tilt = (j["mod_n"] - j["mod_s"]).to_numpy()
    times = j.index.to_numpy()

    def _cross(v):
        """First time the series changes sign (or "") — the discriminator."""
        s = np.sign(v)
        k = np.where(np.diff(s) != 0)[0]
        return str(times[k[0] + 1])[:16] if k.size else ""

    i = int(np.argmax(obs_tilt))  # evaluate where the OBSERVED tilt is largest
    return {
        "basin_n_gauge": north,
        "basin_s_gauge": south,
        "basin_n": len(j),
        "basin_window": f"{str(t0)[:16]}..{str(t1)[:16]}",
        "basin_volume_err_mean_m": round(float(volume.mean()), 3),
        "basin_volume_err_final_m": round(float(volume[-1]), 3),
        "basin_volume_err_absmax_m": round(float(volume[np.argmax(np.abs(volume))]), 3),
        "basin_tilt_err_mean_m": round(float(tilt.mean()), 3),
        "basin_tilt_err_final_m": round(float(tilt[-1]), 3),
        "basin_tilt_err_absmax_m": round(float(tilt[np.argmax(np.abs(tilt))]), 3),
        "basin_dominant_term": (
            "tilt" if np.abs(tilt).mean() > np.abs(volume).mean() else "volume"
        ),
        "basin_tilt_over_volume": round(
            float(np.abs(tilt).mean() / max(np.abs(volume).mean(), 1e-9)), 2
        ),
        "alongbasin_obs_max_m": round(float(obs_tilt[i]), 3),
        "alongbasin_matched_m": round(float(mod_tilt[i]), 3),
        "alongbasin_matched_ratio": (
            round(float(mod_tilt[i] / obs_tilt[i]), 3)
            if abs(obs_tilt[i]) > 1e-9
            else float("nan")
        ),
        "alongbasin_at": str(times[i])[:16],
        "alongbasin_obs_flip": _cross(obs_tilt),
        "alongbasin_mod_flip": _cross(mod_tilt),
        "basin_err_n_flip": _cross(err_n),
    }


# ── high-water marks ─────────────────────────────────────────────────────────

#: How a mark's modelled water level is reduced from the cells in its search window.
#: This is a load-bearing PHYSICAL choice, not a formatting one — see ``hwm_metrics``.
HWM_ESTIMATORS = ("median", "max", "nearest")
HWM_ESTIMATOR_DEFAULT = "median"
HWM_RADIUS_M = 50.0


def _hwm_path(data_dir):
    """The HWM file for the ACTIVE domain, under `data_dir`.

    🔴 Domain-dependent on purpose. `v1_monmouth` scores against the archived 95-mark
    file (38 scored) and the port fixture is pinned to it; `v1_5_raritan` reaches into
    Raritan Bay and is entitled to the marks there. Resolving by name alone would have
    silently rescored the port fixture the moment a bigger file appeared.

    `data_dir` is honoured so a run dir carrying its own copy still works; only the
    filename comes from the registry.
    """
    from pathlib import Path

    from .. import domain as _domain  # noqa: PLC0415

    rel = Path(_domain.active().hwm_geojson)
    # A file deeper under data/ (a storm's, data/irene_2011/validation/…) keeps its whole relative path; the
    # domains' own files are one level down, where both spellings agree.
    try:
        sub = rel.relative_to(DATA)
    except ValueError:
        sub = Path(rel.parent.name) / rel.name
    return Path(data_dir) / sub


def motf_path(data_dir):
    """The MOTF extent raster for the ACTIVE domain, under `data_dir`.

    Same pattern and same reason as ``_hwm_path``: the raster is rendered over a
    domain's bbox, so which file a domain scores against is a registry fact.
    ``v1_monmouth`` resolves the archived sheet the port fixture is pinned to;
    ``v1_5_raritan`` gets its own render covering the northern 9 km the archived
    sheet stops short of.
    """
    from pathlib import Path

    from .. import domain as _domain  # noqa: PLC0415

    rel = _domain.active().motf_tif
    return Path(data_dir) / rel.parent.name / rel.name


def motf_invalid_mask(shape, transform):
    """True where the domain's MOTF VALIDITY raster says the sheet cannot adjudicate
    (``Domain.motf_valid_tif`` != 1), or None when the domain declares none.

    v4 (2026-09-29): the far banks are COMPUTED, so ~2,100 km² of DE / PA land sits in
    the ring on a sheet that renders it confidently dry; the river border is diagonal and
    boxes cannot follow it. The raster is NJ land = where the NJ-only 10 ft DEM has data
    (``scripts/build_motf_valid_mask.py``) — the discriminator v1.5's boxes were validated
    with, used directly. It must be ON the MOTF grid: a shifted mask would silently move
    the scored footprint, so a mismatch raises.
    """
    import rasterio  # noqa: PLC0415

    from .. import domain as _domain  # noqa: PLC0415

    f = _domain.active().motf_valid_tif
    if f is None:
        return None
    with rasterio.open(str(f)) as r:
        if r.shape != tuple(shape) or not r.transform.almost_equals(transform):
            raise ValueError(
                f"{f} is not on the MOTF grid ({r.shape} {r.transform} vs {shape} "
                f"{transform}) — rebuild it with scripts/build_motf_valid_mask.py"
            )
        return r.read(1) != 1


def motf_gap_mask(shape, transform, boxes) -> np.ndarray:
    """True on MOTF cells whose CENTRE lies in a ``Domain.motf_gap_boxes_xy`` box.

    ``boxes`` are in the raster's own CRS, so this is pure index arithmetic on
    ``transform`` (north-up, as every MOTF render is)."""
    h, w = shape
    xc = transform.c + (np.arange(w) + 0.5) * transform.a
    yc = transform.f + (np.arange(h) + 0.5) * transform.e
    out = np.zeros(shape, dtype=bool)
    for _name, (x0, y0, x1, y1), _why in boxes:
        cols = (xc >= x0) & (xc <= x1)
        rows = (yc >= y0) & (yc <= y1)
        out[np.ix_(rows, cols)] = True
    return out


def motf_exclude_mask(shape, transform, crs_epsg: int | None = None):
    """Boolean mask over a MOTF-grid raster: True where the sheet is invalid — inside a
    domain exclude box (``Domain.motf_exclude_boxes_ll``) OR off the domain's validity
    raster (``Domain.motf_valid_tif``, see ``motf_invalid_mask``).

    Boxes are lon/lat; the raster is projected, so cell centres are transformed
    exactly rather than approximating the box as a projected rectangle. Returns None
    when the active domain declares neither, so callers can skip the work.
    """
    from pyproj import Transformer  # noqa: PLC0415

    from .. import domain as _domain  # noqa: PLC0415

    invalid = motf_invalid_mask(shape, transform)
    boxes = _domain.active().motf_exclude_boxes_ll
    if not boxes:
        return invalid
    epsg = crs_epsg or _domain.active().epsg
    h, w = shape
    Xc = transform.c + (np.arange(w) + 0.5) * transform.a
    Yc = transform.f + (np.arange(h) + 0.5) * transform.e
    XX, YY = np.meshgrid(Xc, Yc)
    lon, lat = Transformer.from_crs(epsg, 4326, always_xy=True).transform(XX, YY)
    excl = np.zeros(shape, dtype=bool)
    for _name, (w0, s0, e0, n0), _why in boxes:
        excl |= (lon >= w0) & (lon <= e0) & (lat >= s0) & (lat <= n0)
    return excl if invalid is None else excl | invalid


def _clip_to_region(hwm):
    """Drop marks outside the ACTIVE domain's region polygon.

    🔴 WITHOUT THIS, A MARK THE MODEL NEVER SIMULATED SCORES AS "DRY", NOT AS ABSENT.
    The dry-mark path is deliberately generous: a mark the model leaves dry is scored
    against ``nanmin`` of the nearby BED rather than dropped, so "the model says water
    never got above this ground" still counts against it. That is right for a mark inside
    the domain and catastrophic for one outside it, because ``da_dep`` is the downscaled
    subgrid DEM — it carries valid bed values across the whole grid RECTANGLE, including
    every cell the region clip made inactive. So an out-of-domain mark finds finite ground,
    never finds water, and books a residual of (bare earth − observed flood elevation).

    Measured on ``v1_5_raritan`` when this was found (2026-08-17): 7 of 53 scored marks sat
    outside the region, ALL 7 dry, ALL 7 of the domain's dry marks. They carried bias
    −2.788 m / RMSE 3.165 m and dragged the headline from 0.402 m to 1.210 m — a number
    that was three quarters an artefact of scoring Staten Island against a model that
    never included it.

    ⚠️ This is the SAME confusion as ``_fill_inactive_holes`` (STATUS, 2026-08-14): once a
    region clip has run, "outside the domain" and "inside the domain" are indistinguishable
    to anything reading only a raster. Every piece of code that reasons about cells beyond
    the mask has to be told which is which.

    ⭐ Safe for the port fixture BY MEASUREMENT, not by argument: ``v1_monmouth`` has 0
    scored marks outside its region and 0 dry marks, so ``hwm_n_scored`` stays 38 and
    ``scripts/verify_port.py`` still passes bit-for-bit. ``tests/test_hwm_region_clip.py``
    pins both that and the v1.5 drop.
    """
    import geopandas as _gpd  # noqa: PLC0415

    from .. import domain as _domain  # noqa: PLC0415

    region = _domain.active().region
    if region is None:
        return hwm
    reg = _gpd.read_file(str(region)).to_crs(hwm.crs)
    geom = reg.union_all() if hasattr(reg, "union_all") else reg.unary_union
    keep = hwm.geometry.within(geom).values
    if not keep.all():
        print(
            f"[hwm] region clip: {len(hwm) - int(keep.sum())} of {len(hwm)} marks are "
            "outside the domain region and are NOT scored (they would otherwise score "
            "as dry against bare earth)"
        )
    return hwm[keep].reset_index(drop=True)


def hwm_metrics(
    da_hmax,
    da_dep,
    data_dir: Path = DATA,
    hwm_ids: "set | list | None" = None,
    estimator: str = HWM_ESTIMATOR_DEFAULT,
    radius_m: float = HWM_RADIUS_M,
    model_dir: Path | None = None,
) -> dict:
    """USGS High Water Mark residuals: RMSE / bias / within-0.5 m (headline q<=2).

    Two families of keys are returned, and the difference between them matters:

    ``*_scored`` (USE THESE)
        Every q<=2 mark is scored. A mark the model leaves DRY is not dropped — it is
        scored against the model's GROUND elevation there, i.e. "the model says the water
        never got above this bed". That is the most generous reading available (an upper
        bound on the model's skill at that mark), and it is still a large negative residual
        whenever the observations say metres of water stood there.

    ``hwm_bias_m`` / ``hwm_rmse_m`` (LEGACY, wet-only)
        The historical definition: ``wet & (qual <= 2)``. Kept so old numbers stay
        comparable — NOT to be led with.

    WHY. The wet-only metric **structurally rewards failing to flood**: the worse the model
    under-floods, the more marks fall out of the average, and the better the remaining
    average looks. It hid a real defect for months — an inlet was dammed shut in the DEM,
    so marks sat in water the model never wetted, silently vanished, and their basin
    reported a near-perfect −0.055 m bias while the river behind it was bone dry.

    This is the mirror image of the FEMA-MOTF POD flaw (which rewards OVER-flooding). Never
    lead with either alone. Always read ``hwm_n_dry`` alongside any bias, and treat a
    CHANGE in the scored-mark count between two runs as invalidating the comparison.

    ``hwm_ids`` — THE BRIDGE RESCORE. Restrict scoring to these ``hwm_id`` values. A number
    computed over a different mark set is not the same measurement, however similar the
    model; going from one domain's marks to another's is that, at the largest scale it
    happens. A partial bridge is refused outright — it would be a third mark set,
    comparable to neither side.

    ``estimator`` — HOW THE WINDOW IS REDUCED. 🔴 THIS DECIDES THE SIGN OF THE BIAS.
        A mark is scored against the cells within ``radius_m``, because the mark's
        COORDINATE is uncertain: 94 of 95 Sandy marks (and all 64 q<=2 ones) were located
        by *"Map (digital or paper)"*, the lowest-accuracy horizontal method USGS STN
        records. (``quality`` is the VERTICAL accuracy, ±0.05 ft at q=1; it says nothing
        about where the mark is.) So a window is justified.

        What is NOT justified is reducing that window with ``max``, which was the default
        until it was measured. A maximum is one-sided: adding candidates can only push it
        up, so it is **unbounded in the radius** and has no converged value. On 19 q<=2
        marks::

            radius   0 m   12.5    25     50     75    100    150
            max    -0.134 +0.007 +0.09  +0.318 +0.51 +0.69  +1.09
            median -0.134 -0.147 -0.147 -0.214 -0.21 -0.21  -0.20

        50 m was simply where the loop stopped, and the argmax sat on the window's OUTER
        RING for essentially every mark — it was finding a ditch 50 m away, not the wall
        the mud line is on. Worse, ``max`` makes worse positional accuracy produce a
        WETTER-looking model, which is backwards.

        Given "the mark is somewhere in this box", the defensible reduction is a CENTRAL
        statistic: ``median``. It is radius-stable (≤0.07 m of swing vs ``max``'s 1.10 m)
        and it makes the mark types cohere physically — mud lines −0.19, seed −0.20, debris
        −0.46, the last carrying the wave runup a stillwater ``zsmax`` cannot reproduce.
        Under ``max`` even mud lines, the cleanest stillwater indicator, read +0.59 m.

        ``nearest`` is offered for diagnosis but is NOT defensible: it trusts the coordinate
        to one 6.25 m cell, which the survey method says you cannot do.

        ⚠️ Every level arm removes water, so the SIGN of the bias decides the ranking
        outright. Under ``max`` one reference arm is +0.32 (too wet) and arms that remove
        water win; under ``median`` it is −0.21 (slightly dry) and the same arms lose. The
        ranking inverts exactly. The emitted ``hwm_estimator`` / ``hwm_radius_m`` keys exist
        so a CSV always says which.

    ``model_dir`` — THE LAKE FLAG (2026-10-15). When given, every mark also gets
        ``lake_outlet_blocked`` (``validate/lake_flag.py``: the bed holds the mark's basin
        shut above the local sea-side peak — Deal Lake, Wreck Pond), and the headline
        ``*_scored`` keys are repeated as ``*_scored_excl_lake_blocked`` beside
        ``hwm_n_lake_outlet_blocked`` / ``hwm_lake_outlet_blocked_ids`` /
        ``hwm_lake_flag_rule``. Additive only: no existing key changes, no mark is
        dropped from them. A failure costs the extra keys (``hwm_lake_flag_error``),
        never the row.
    """
    if estimator not in HWM_ESTIMATORS:
        raise ValueError(
            f"unknown HWM estimator {estimator!r}; expected one of {HWM_ESTIMATORS}. "
            "This is not a cosmetic argument — it decides the SIGN of the bias."
        )
    GROUND_CAP = 0.5
    hwm = gpd.read_file(str(_hwm_path(data_dir))).to_crs(da_dep.rio.crs)
    hwm = _clip_to_region(hwm)
    if hwm_ids is not None:
        want = {str(i) for i in hwm_ids}
        before = len(hwm)
        hwm = hwm[hwm["hwm_id"].astype(str).isin(want)].reset_index(drop=True)
        missing = want - set(hwm["hwm_id"].astype(str))
        if missing:
            raise ValueError(
                f"bridge rescore asked for {len(want)} hwm_ids but "
                f"{len(missing)} are absent from this domain's mark file: "
                f"{sorted(missing)[:10]}. A partial bridge is not a bridge — it is a "
                "third mark set, comparable to neither side."
            )
        print(f"[hwm] BRIDGE RESCORE: restricted {before} -> {len(hwm)} marks")

    depth, dep_arr, wse = da_hmax.values, da_dep.values, (da_dep + da_hmax).values
    if depth.ndim == 3:
        depth, wse, dep_arr = depth[0], wse[0], dep_arr[0]
    T = da_dep.rio.transform()
    ny, nx = wse.shape
    rad = int(round(radius_m / abs(T.a)))

    obs = hwm["elev_m"].values
    qual = hwm["quality"].values.astype(float)
    mod_wse = np.full(len(obs), np.nan)  # wet-only (NaN where the model is dry)
    mod_ground = np.full(
        len(obs), np.nan
    )  # lowest ground in the window -> dry-mark score
    # the same reading WITHOUT GROUND_CAP (p26 diagnostic, an open question: the cap lets
    # the observation choose which model pixels are compared with it; a4 finding 9)
    mod_wse_nocap = np.full(len(obs), np.nan)
    for k, (X, Y) in enumerate(zip(hwm.geometry.x.values, hwm.geometry.y.values)):
        col, row = int((X - T.c) / T.a), int((Y - T.f) / T.e)
        if 0 <= row < ny and 0 <= col < nx:
            r0, c0 = max(0, row - rad), max(0, col - rad)
            sl = (slice(r0, row + rad + 1), slice(c0, col + rad + 1))
            ws, hh, dd = wse[sl], depth[sl], dep_arr[sl]
            if np.isfinite(dd).any():
                mod_ground[k] = np.nanmin(dd)  # most generous: the lowest bed nearby
            wet_px = hh >= DEPTH_MIN
            if estimator == "median" and wet_px.any():
                mod_wse_nocap[k] = np.nanmedian(ws[wet_px])
            flooded = wet_px & (dd <= obs[k] + GROUND_CAP)
            if flooded.any():
                vals = ws[flooded]
                if estimator == "median":
                    mod_wse[k] = np.nanmedian(vals)
                elif estimator == "max":
                    mod_wse[k] = np.nanmax(vals)
                else:  # "nearest" — the wet cell closest to the mark's own pixel
                    rr, cc = np.nonzero(flooded)
                    j = int(np.argmin((rr - (row - r0)) ** 2 + (cc - (col - c0)) ** 2))
                    mod_wse[k] = ws[rr[j], cc[j]]

    wet = np.isfinite(mod_wse)
    resid = mod_wse - obs
    head = wet & (qual <= 2)
    r = resid[head]

    # --- the honest metric: dry marks scored at ground level, never dropped ----
    mod_scored = np.where(wet, mod_wse, mod_ground)
    resid_s = mod_scored - obs
    head_s = np.isfinite(mod_scored) & (qual <= 2)  # only truly off-grid marks drop out
    rs = resid_s[head_s]

    result = {
        # WHICH measurement this row is. Never compare a bias across differing values of
        # these two — the estimator alone flips the sign.
        "hwm_estimator": estimator,
        "hwm_radius_m": float(radius_m),
        # headline (scored): every q<=2 mark on the grid counts
        "hwm_n_scored": int(head_s.sum()),
        "hwm_n_dry_scored": int((head_s & ~wet).sum()),
        "hwm_rmse_scored_m": float(np.sqrt((rs**2).mean()))
        if head_s.any()
        else float("nan"),
        "hwm_bias_scored_m": float(rs.mean()) if head_s.any() else float("nan"),
        "hwm_within0.5_scored": (
            float(np.mean(np.abs(rs) < 0.5)) if head_s.any() else float("nan")
        ),
        # legacy (wet-only) — kept for continuity with existing reports
        "hwm_n_wet": int(wet.sum()),
        "hwm_n_dry": int((~wet).sum()),
        "hwm_rmse_m": float(np.sqrt((r**2).mean())) if head.any() else float("nan"),
        "hwm_bias_m": float(r.mean()) if head.any() else float("nan"),
        "hwm_within0.5": float(np.mean(np.abs(r) < 0.5))
        if head.any()
        else float("nan"),
    }

    # Per-basin residuals. A pooled bias near zero hides that the ocean-front basin
    # validates while a behind-barrier basin under-fills; this partition is the real
    # conveyance verdict. ⚠️ Depends on first-match-wins over Domain.hwm_rules IN ORDER.
    basin = _domain.classify_hwm_basin(hwm.geometry.x.values, hwm.geometry.y.values)
    for b in _domain.hwm_basin_names():
        m = head & (basin == b)
        rb = resid[m]
        result[f"hwm_n_{b}"] = int(m.sum())
        result[f"hwm_bias_{b}_m"] = float(rb.mean()) if m.any() else float("nan")
        result[f"hwm_rmse_{b}_m"] = (
            float(np.sqrt((rb**2).mean())) if m.any() else float("nan")
        )

        ms = head_s & (basin == b)
        rbs = resid_s[ms]
        result[f"hwm_n_scored_{b}"] = int(ms.sum())
        result[f"hwm_n_dry_{b}"] = int((ms & ~wet).sum())
        result[f"hwm_bias_scored_{b}_m"] = (
            float(rbs.mean()) if ms.any() else float("nan")
        )
        result[f"hwm_rmse_scored_{b}_m"] = (
            float(np.sqrt((rbs**2).mean())) if ms.any() else float("nan")
        )
    n_unassigned = int((basin == "unassigned").sum())
    if n_unassigned:
        result["hwm_n_unassigned"] = n_unassigned
    result.update(noted_keys(hwm, resid_s, head_s, wet))
    if model_dir is not None:
        try:
            result.update(
                lake_blocked_keys(model_dir, hwm, resid_s, head_s, wet, radius_m)
            )
        except Exception as e:  # noqa: BLE001 — the extra keys, never the row
            result["hwm_lake_flag_error"] = str(e)
    # Scoring protocol p26 (2026-11-30, D4): the frozen headline keys, BESIDE these.
    from . import protocol as _p26

    if _p26.applies():
        try:
            wet_nc = np.isfinite(mod_wse_nocap)
            result.update(
                _p26.hwm_keys(
                    hwm["hwm_id"].astype(str).to_numpy(),
                    resid_s,
                    wet,
                    live_lake_ids=result.get("hwm_lake_outlet_blocked_ids"),
                    resid_nocap=(
                        np.where(wet_nc, mod_wse_nocap, mod_ground) - obs
                        if estimator == "median"
                        else None
                    ),
                )
            )
        except Exception as e:  # noqa: BLE001 — the extra keys, never the row
            result["p26_hwm_error"] = str(e)
    return result


#: USGS marks read against their STN records (2026-10-20, logs/stn_marks_2026-10-20/; FINDINGS
#: part 4 (h); user: keep them, mark them, report a score without them BESIDE the headline).
#: "questioned" = the mark's level is doubtful on the evidence (an inference — USGS rates both
#: Good / Excellent); "runup" = wave run-up / splash / overwash, an UPPER bound a still-water
#: model should not reach; "leak" = a sound mark behind a structure the model holds WATERTIGHT
#: when reality leaked (path unknown) — a fact about the MODEL, on the domains with that
#: structure only (user 2026-10-23/24). Never drops a mark.
HWM_MARK_NOTES: dict[str, tuple[str, str]] = {
    "6169": (
        "questioned",
        "Manasquan: clear seed line ~1.0-1.3 m above a patio at ground "
        "~1.5 m (photo) -> ~2.6-2.9 m like its neighbours, vs the stored 3.658",
    ),
    "6202": (
        "questioned",
        "West Creek: a faint smudge ~0.5 m up a foundation wall; open "
        "marsh to the bay at 0.8 m, neighbours 2.38-2.44 vs 1.494",
    ),
    "6121": (
        "runup",
        "Long Branch: debris line on a lawn across Ocean Ave from the beach",
    ),
    "6398": (
        "runup",
        "Breezy Point: pen line atop debris spatter on house trim; indoor "
        "6397 (3.26 m) is the still-water value",
    ),
    "6188": (
        "runup",
        "Ortley Beach: mid-island, 450 m behind the dune (overwash); no photos",
    ),
    # the Keansburg pocket behind the full NLD levee system (adopted 10-24,
    # logs/thornes_creek_2026-10-23/): watertight as drawn, fills by rain only; observed
    # ~1.55 m — reality leaked ~1 m (press: dunes breached; dune erosion not modelled)
    "6155": (
        "leak",
        "Keansburg pocket: behind the NLD levee system, leak path unknown",
    ),
    "6156": (
        "leak",
        "Keansburg pocket: behind the NLD levee system, leak path unknown",
    ),
    "6133": (
        "leak",
        "Keansburg pocket: behind the NLD levee system, leak path unknown",
    ),
}


def mark_note_kinds(hwm) -> np.ndarray:
    """Each mark's note kind ("" = none): ``HWM_MARK_NOTES`` first, then the mark file's own
    ``note_kind`` column where it has one (the nj2 file carries 10 notes, 2 of them, 6415 and
    6081, not in ``HWM_MARK_NOTES``; the 2.0 audit, 2026-11-18)."""
    ids = hwm["hwm_id"].astype(str).to_numpy()
    kind = np.array([HWM_MARK_NOTES.get(i, ("", ""))[0] for i in ids], dtype=object)
    if "note_kind" in hwm.columns:
        col = hwm["note_kind"].to_numpy()
        for k, v in enumerate(col):
            if not kind[k] and isinstance(v, str) and v.strip():
                kind[k] = v.strip()
    return kind.astype(str)


def noted_keys(hwm, resid_s, head_s, wet) -> dict:
    """The headline ``*_scored`` keys again WITHOUT the noted marks (``mark_note_kinds``:
    ``HWM_MARK_NOTES`` + the mark file's ``note_kind``) — beside the headline, never instead
    of it (the lake flag's pattern)."""
    ids = hwm["hwm_id"].astype(str).to_numpy()
    noted = mark_note_kinds(hwm) != ""
    keep = head_s & ~noted
    rk = resid_s[keep]
    return {
        "hwm_noted_ids": "[" + ";".join(ids[head_s & noted]) + "]",
        "hwm_n_scored_excl_noted": int(keep.sum()),
        "hwm_n_dry_scored_excl_noted": int((keep & ~wet).sum()),
        "hwm_rmse_scored_excl_noted_m": (
            float(np.sqrt((rk**2).mean())) if keep.any() else float("nan")
        ),
        "hwm_bias_scored_excl_noted_m": float(rk.mean())
        if keep.any()
        else float("nan"),
        "hwm_within0.5_scored_excl_noted": (
            float(np.mean(np.abs(rk) < 0.5)) if keep.any() else float("nan")
        ),
    }


def lake_blocked_keys(model_dir, hwm, resid_s, head_s, wet, radius_m) -> dict:
    """The headline ``*_scored`` keys again WITHOUT the ``lake_outlet_blocked`` marks.

    Never instead of the headline — beside it. ``hwm`` is the scored frame (any CRS; it is
    taken to the run's own ``epsg``), the arrays are ``hwm_metrics``' per-mark ones.
    """
    from .core import inp_value
    from .lake_flag import lake_outlet_blocked, rule_label

    try:
        epsg = int(float(inp_value(Path(model_dir) / "sfincs.inp", "epsg")))
    except (KeyError, ValueError):
        epsg = _domain.active().epsg
    xy = hwm.to_crs(epsg).geometry
    df = lake_outlet_blocked(model_dir, xy.x.values, xy.y.values, radius_m)
    blk = df["lake_outlet_blocked"].to_numpy(bool)
    keep = head_s & ~blk
    rk = resid_s[keep]
    ids = hwm["hwm_id"].astype(str).to_numpy()[head_s & blk]
    return {
        "hwm_lake_flag_rule": rule_label(radius_m),
        "hwm_n_lake_outlet_blocked": int((head_s & blk).sum()),
        # bracketed: "" reads back from metrics.csv as NaN and a lone "6122" as 6122.0
        "hwm_lake_outlet_blocked_ids": "[" + ";".join(ids) + "]",
        "hwm_n_scored_excl_lake_blocked": int(keep.sum()),
        "hwm_n_dry_scored_excl_lake_blocked": int((keep & ~wet).sum()),
        "hwm_rmse_scored_excl_lake_blocked_m": (
            float(np.sqrt((rk**2).mean())) if keep.any() else float("nan")
        ),
        "hwm_bias_scored_excl_lake_blocked_m": (
            float(rk.mean()) if keep.any() else float("nan")
        ),
        "hwm_within0.5_scored_excl_lake_blocked": (
            float(np.mean(np.abs(rk) < 0.5)) if keep.any() else float("nan")
        ),
    }


def motf_gather_index(mtf, motf_shape, mod_t, mod_shape):
    """The ONE rule for reading a north-up model raster at MOTF cell centres (2026-12-21).

    Returns ``(mr, mc, on_map)``: clipped row / column indices into the model raster (1-D, for
    ``a[np.ix_(mr, mc)]`` or a meshgrid) and the 2-D ``on_map`` mask. A MOTF cell whose centre
    falls outside the model map is NOT scored — the indices are clipped only so the gather is
    safe; every caller ANDs ``on_map`` into its footprint. Floor, not ``int()`` truncation (the
    two differ left of / above the origin). Used by ``motf_metrics``, ``fa_decomposition``, the
    MOTF panels (``plots``) and the gallery, so a panel can never disagree with the CSV.
    """
    mh, mw = motf_shape
    Xc = mtf.c + (np.arange(mw) + 0.5) * mtf.a
    Yc = mtf.f + (np.arange(mh) + 0.5) * mtf.e
    return motf_gather_index_xy(Xc, Yc, mod_t, mod_shape)


def motf_gather_index_xy(Xc, Yc, mod_t, mod_shape):
    """``motf_gather_index`` from the MOTF cell-centre coordinates (1-D ``Xc``, ``Yc``)."""
    H, W = mod_shape[-2], mod_shape[-1]
    ci = np.floor((Xc - mod_t.c) / mod_t.a).astype(np.int64)
    ri = np.floor((Yc - mod_t.f) / mod_t.e).astype(np.int64)
    on_map = np.outer((ri >= 0) & (ri < H), (ci >= 0) & (ci < W))
    return np.clip(ri, 0, H - 1), np.clip(ci, 0, W - 1), on_map


def motf_metrics(da_hmax, da_dep, model_dir: Path, data_dir: Path = DATA) -> dict:
    """FEMA MOTF extent: CSI / POD / FAR from hits / miss / false-alarm pixels.

    ⚠️ ON A WAVES-OFF ARM these are a different measurement, not a weaker one — wetting
    is threshold-nonlinear, and on v1.5 SnapWave is worth ΔCSI 0.018 (2.24 km² of open
    coast changes wet/dry state; measured with misdirected waves, FINDINGS §43). The number is still computed and still meaningful on its
    own terms; the row's ``extent_admissible`` flag is what says not to rank across the
    pair. FINDINGS §4.

    ⚠️ POD rewards OVER-flooding, exactly as the wet-only HWM metric rewards under-flooding.
    Read CSI, and read it beside the HWM residuals rather than instead of them.

    🔴 SCORED ONLY WHERE THE SOLVER ACTUALLY RAN (2026-08-20). ``land_in`` used to be
    ``MOTF valid AND dep > 0``, and ``da_dep`` is the subgrid DEM — valid bed across the
    whole grid RECTANGLE, including every cell the mask left inactive. So the comparison
    ran on ground the model never simulated, in BOTH directions:

    * MOTF wet where the domain does not reach → a MISS the model could not have hit.
      ``v1_5_raritan``: 2.56 km², POD 0.789 → 0.821 with FAR unmoved to 4 places.
    * ``downscale_floodmap`` bleeds zsmax onto low ground under INACTIVE faces → a FALSE
      ALARM the solver never computed. (The 08-20 ``v1_monmouth`` figure, 3.15 km² up to
      1.45 km outside the mask, was nearly all the edge-clip defect fixed 2026-12-21: 0.003 km²
      on the native map. ``motf_km2_unsimulated`` now counts only unsimulated ground INSIDE the
      map, i.e. the active faces + ``core.NORTH_UP_PAD_M``: not comparable across that date.)

    ``simulated_mask`` reads the run's own ``msk`` and is the only screen that is right
    on both — see its docstring for why neither region polygon is.
    ``motf_km2_unsimulated`` reports what the screen removed, so a clipped CSI is never
    quoted without it.

    ⚠️ AND ONLY WHERE THE MOTF SHEET IS VALID (2026-08-20). The sheet is an NJ-statewide
    render whose pixels are only {0, 1} — nodata never occurs — so New York ground it
    does not cover reads as confidently DRY, and every model-wet Staten Island pixel
    booked a false alarm the sheet cannot adjudicate. ``Domain.motf_exclude_boxes_ll``
    declares that ground; ``motf_km2_excluded_boxes`` reports what the screen removed.
    Which raster is scored is also a domain fact now (``Domain.motf_tif``): the archived
    sheet was rendered on the v1_monmouth bbox and stops at lat 40.5283.
    """
    with rasterio.open(str(motf_path(data_dir))) as r:
        motf, mtf, m_nd = r.read(1), r.transform, r.nodata
    mod_t = da_dep.rio.transform()
    mh, mw = motf.shape

    # 🔴 A MOTF pixel OFF the model map is NOT SCORED (2026-12-21; motf_gather_index). The
    # old edge clip let such a pixel read the map's EDGE pixel: with rioxarray's
    # rotation-blind north-up grid (validate.core.north_up_grid) that was 5.4 km² of
    # SCORED pixels on v1_monmouth and 3.57 of its 3.57 km² "unsimulated, model wet"
    # (edge values, not downscale bleed: 0.003 km² on the fixed grid, Fable review
    # logs/fable_review_2026-12-21/scorer/REPORT.md A3). ``motf_km2_off_map`` reports
    # what the rule removes; on the fixed grid it is 0 unless the bed misses active faces.
    mr, mc, on_map = motf_gather_index(mtf, motf.shape, mod_t, da_dep.shape)
    rr, cc = np.meshgrid(mr, mc, indexing="ij")

    def _2d(a):
        return a[0] if a.ndim == 3 else a

    dep_at, h_at = _2d(da_dep.values)[rr, cc], _2d(da_hmax.values)[rr, cc]

    from .core import simulated_mask  # noqa: PLC0415

    motf_wet = motf == 1
    mod_wet = (h_at >= DEPTH_MIN) & np.isfinite(h_at)
    footprint = (motf != m_nd) & (dep_at > 0.0) & on_map
    sim = simulated_mask(model_dir, motf.shape, mtf)
    excl = motf_exclude_mask(motf.shape, mtf)
    invalid = motf_invalid_mask(motf.shape, mtf)
    land_in = footprint & sim
    km2 = abs(mtf.a * mtf.e) / 1e6
    km2_invalid = (
        0.0 if invalid is None else float(int((land_in & invalid).sum()) * km2)
    )
    if excl is None:
        km2_excluded = 0.0
    else:
        # what the screen (boxes + validity raster) removed FROM THE SCORED SET —
        # ground that passed every other screen and would have entered the counts
        km2_excluded = float(int((land_in & excl).sum()) * km2)
        land_in = land_in & ~excl
    nh = int((motf_wet & mod_wet & land_in).sum())
    nm = int((motf_wet & ~mod_wet & land_in).sum())
    nf = int((~motf_wet & mod_wet & land_in).sum())
    p26: dict = {}
    from . import protocol as _p26

    if _p26.applies():
        # p26 (2026-11-30): normally-dry land, validity raster only (no exclude boxes)
        try:
            base = (motf != m_nd) & sim & on_map
            if invalid is not None:
                base &= ~invalid
            p26 = _p26.motf_keys(motf_wet, mod_wet, dep_at, base, mtf)
        except Exception as e:  # noqa: BLE001 — the extra keys, never the row
            p26 = {"p26_motf_error": str(e)}
    return p26 | {
        "motf_csi": nh / (nh + nm + nf) if (nh + nm + nf) else float("nan"),
        "motf_pod": nh / (nh + nm) if (nh + nm) else float("nan"),
        "motf_far": nf / (nh + nf) if (nh + nf) else float("nan"),
        # What the mask screen removed, split by which way it would have scored. Quote
        # these beside the CSI: they are the size of the correction, and a domain whose
        # mask does not cover the MOTF sheet will show it here rather than in a silently
        # flattering score.
        "motf_km2_unsimulated": float(int((footprint & ~sim).sum()) * km2),
        # simulated MOTF ground the model map does not cover (not scored; see on_map)
        "motf_km2_off_map": float(int(((motf != m_nd) & sim & ~on_map).sum()) * km2),
        "motf_km2_unsim_motfwet": float(int((footprint & ~sim & motf_wet).sum()) * km2),
        "motf_km2_unsim_modwet": float(int((footprint & ~sim & mod_wet).sum()) * km2),
        # What the sheet-validity screen removed (0.0 when the domain declares none):
        # boxes AND validity raster together (the name predates the raster, 09-29) …
        "motf_km2_excluded_boxes": km2_excluded,
        # … and the validity raster's share of it (v4: the non-NJ land).
        "motf_km2_excluded_invalid": km2_invalid,
    }


# ── forcing-product diagnostics (no run needed) ──────────────────────────────


def source_phase_lag(
    geodataset: str,
    ref_lonlat: tuple[float, float],
    ref_obs: tuple[str, int],
    data_dir: Path = DATA,
    hours: float = 24.0,
) -> float:
    """Phase lag (minutes, + = source later) of a FORCING SOURCE vs an observed tide.

    No SFINCS run needed — the cheap offshore-phase ranking that lets candidate boundary
    products be compared before deciding what to run. The source's station nearest
    ``ref_lonlat`` is compared against ``ref_obs`` = (file relative to data/, station id).

    ⚠️ THIS COMPARES A PRODUCT TO A GAUGE, NOT A MODEL TO A GAUGE. The flanking gauges used
    for it usually sit OUTSIDE the model domain, so it is never a model diagnostic. Report
    it alongside the incumbent interpolant and argue relative to that, rather than against
    invented thresholds.
    """
    import yaml

    cat = yaml.safe_load((Path(data_dir) / "data_catalog.yml").read_text()) or {}
    entry = cat.get(geodataset)
    if not entry or "uri" not in entry:
        return float("nan")
    uri = Path(data_dir) / entry["uri"]
    if not uri.exists():
        return float("nan")
    ds = xr.open_dataset(str(uri))
    if "waterlevel" not in ds:
        return float("nan")
    wl = ds["waterlevel"]
    if "stations" in wl.dims and "lon" in ds and "lat" in ds:
        d = np.hypot(ds["lon"].values - ref_lonlat[0], ds["lat"].values - ref_lonlat[1])
        wl = wl.isel(stations=int(np.argmin(d)))
    elif "stations" in wl.dims:
        wl = wl.isel(stations=0)

    obs_file, obs_station = ref_obs
    obs = xr.open_dataset(str(Path(data_dir) / obs_file))
    o = obs["waterlevel"].sel(stations=obs_station)

    t0 = np.datetime64(pd.Timestamp("2012-10-28"))
    t1 = t0 + np.timedelta64(int(hours * 3600), "s")
    dt_s = 600.0
    a = uniform_series(wl["time"].values, wl.values, t0, t1, dt_s)
    b = uniform_series(o["time"].values, o.values, t0, t1, dt_s)
    if a is None or b is None:
        return float("nan")
    return round(xcorr_lag_minutes(a, b, dt_s), 1)


# ── the row ──────────────────────────────────────────────────────────────────


def evaluate(
    model_dir: Path,
    data_dir: Path = DATA,
    gallery_tif: Path | None = None,
    hwm_ids: "set | list | None" = None,
    hwm_estimator: str = HWM_ESTIMATOR_DEFAULT,
    floodmap_fn: Path | None = None,
) -> dict:
    """Full metric row for one run. Robust: a failing metric yields an ``*_error`` key
    rather than aborting the row.

    ``floodmap_fn`` — where ``load_floodmap`` caches the native-resolution downscale; the
    default is the run dir's ``floodmap_hmax_lev3.tif``. A re-score that must leave the
    run dir's published floodmap alone passes a path elsewhere.

    If ``gallery_tif`` is given, the *masked* (permanent water dropped, north-up)
    ``da_hmax`` is written there — so the figure shows flooding on land, not the full water
    column of the bay/ocean. The raw ``floodmap_hmax_lev3.tif`` in the run dir stays
    unmasked.
    """
    from .core import load_floodmap

    row: dict = {}
    mod, da_hmax, da_dep = load_floodmap(
        model_dir, data_dir=data_dir, floodmap_fn=floodmap_fn
    )
    # Which floodmap the spatial keys were read off ("native 3.125 m" on v4). Rows
    # without this column predate 2026-11-12 and were scored on the dep's FIRST
    # OVERVIEW (6.25 m on v4): never compare the two kinds of row unknowingly.
    row["floodmap"] = da_hmax.attrs.get("floodmap", "unknown")

    if gallery_tif is not None:
        Path(gallery_tif).parent.mkdir(parents=True, exist_ok=True)
        # Compressed like the run dir's native map (core.py): uncompressed, the
        # native 3.125 m v4 map is 18 G per arm against ~2.3 G (scratch, 2026-11-13).
        da_hmax.rio.to_raster(
            gallery_tif,
            tiled=True,
            blockxsize=256,
            blockysize=256,
            compress="deflate",
            predictor=2,
            BIGTIFF="YES",
        )

    from contextlib import nullcontext

    from .. import storm as _storm
    from .fa_decomp import fa_decomposition

    # ANOTHER STORM (a storm-* arm's storm.json, 2026-11-24): the domain's gauges, marks and MOTF are Sandy's.
    # Score through the storm's view instead — its records, its marks, its peak floor — and skip what it has no
    # reference for (no MOTF-like extent exists for any other storm yet).
    st = _storm.storm_of(model_dir)
    view = (
        _domain.scoring_view(_storm.scoring_domain(st))
        if st is not None
        else nullcontext()
    )
    floor = _storm.peak_floor(st) if st is not None else None
    hwm_args = (
        da_hmax,
        da_dep,
        data_dir,
        hwm_ids,
        hwm_estimator,
        HWM_RADIUS_M,
        model_dir,
    )
    from . import protocol as _p26
    from .snapwave_log import convergence_keys

    steps = [
        (convergence_keys, (model_dir,)),
        (gauge_peak_metrics, (mod, model_dir, data_dir, floor)),
        (tide_metrics, (mod, model_dir, data_dir)),
    ]
    if st is None or st.validation.hwm_geojson is not None:
        steps.append((hwm_metrics, hwm_args))
    if st is None or st.validation.extent:
        steps += [
            (motf_metrics, (da_hmax, da_dep, model_dir, data_dir)),
            (fa_decomposition, (da_hmax, da_dep, model_dir, data_dir)),
        ]
    if st is not None:
        row["extent_scored"] = bool(st.validation.extent)
        row["peak_floor"] = st.validation.peak_floor
    with view:
        for fn, args in steps:
            try:
                row.update(fn(*args))
            except Exception as e:  # noqa: BLE001 — keep the row, note the failure
                row[f"{fn.__name__}_error"] = str(e)
        # p26 gauges: off the gauge keys just written (a Sandy row on an nj2 mark file)
        if st is None and _p26.applies():
            try:
                row.update(_p26.gauge_keys(row))
            except Exception as e:  # noqa: BLE001
                row["p26_gauge_error"] = str(e)
    return row
