"""Scoring protocol **p26** (frozen 2026-11-30, user decision D4): the paper's headline keys.

WHAT IT IS. The simple protocol of ``logs/paper_audit_fable_2026-11-30/a4_validation/REPORT.md`` §C,
frozen as id lists in ``data/validation_nj2/protocol_2026-11-30/`` BEFORE the final runs were
scored (README there: the rule behind each list, how it was derived — by rule, never by residual).

* **High-water marks** — every USGS STN Sandy mark inside the model ring rated Excellent / Good
  (``hwm_marks.csv``, 163 ids). Same per-mark reading as ``hwm_metrics`` (median of wet pixels in
  the ±16-pixel window = a ~100 m square on the native 3.125 m map; a dry mark scored at the lowest
  ground in the window). Reported: n, RMSE, bias, mean and median |error|, share within ±0.25 /
  ±0.5 m, and a basin-block bootstrap interval for RMSE and bias. ONE subset beside the total: the
  ``lake_outlet_blocked`` marks of the bed (``lake_flag.csv``, a fixed list per bed). No other
  exclusion: the "noted" marks are not a p26 score.
* **Gauges** — every gauge whose record, or USGS's published crest, holds the Sandy crest
  (``gauges.csv``, 47 names, each with the ONE error key it is scored on). Distance to the forced
  boundary is a column there, never an exclusion.
* **FEMA MOTF** — on NORMALLY-DRY land (``normal_surface.normally_dry``), simulated faces, where
  the NJ validity raster says the sheet has data (NJ land, the Salem holes out). The four Newark
  Bay / Arthur Kill boxes (``Domain.motf_exclude_boxes_ll``) are NOT applied.

HOW IT SITS BESIDE THE OLD KEYS. Additive only: every existing key keeps its name and meaning, so
old ``metrics.csv`` rows stay readable and comparable; the p26 keys are new columns
(``p26_*``). Computed only on domains that score the nj2 mark file (``applies``) and only for a
Sandy row (a storm row is scored through its own view).

Choices this module does NOT make (open questions for the user, README):
``GROUND_CAP`` (pixels admitted only if ground <= observed + 0.5 m) is kept, as in ``hwm_metrics``;
the same keys without it are emitted as ``p26_hwm_nocap_*`` for the decision. No bathtub row yet
(specified in the README).
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from .. import domain as _domain
from ..config import DATA

PROTOCOL = "p26"
PROTOCOL_DATE = "2026-11-30"
PROTOCOL_DIR = DATA / "validation_nj2" / "protocol_2026-11-30"

MARKS_CSV = "hwm_marks.csv"
LAKE_CSV = "lake_flag.csv"
GAUGES_CSV = "gauges.csv"
MOTF_JSON = "motf_mask.json"

#: the mark file the frozen ids belong to; the protocol applies to a domain scoring it
HWM_FILE = "sandy_hwms_nj2.geojson"

#: |error| thresholds (m) for the "share within" keys; strict ``<``, as ``hwm_within0.5_scored``
WITHIN_M = (0.25, 0.5)

#: basin-block bootstrap: replicates and a fixed seed (a row must reproduce)
BOOT_B = 4000
BOOT_SEED = 20261130

#: gauge timing: |model - observed crest time| within this counts as "on time"
LAG_OK_MIN = 60.0

LABEL = f"{PROTOCOL} {PROTOCOL_DATE}"


# ── applicability + the frozen lists ─────────────────────────────────────────


def applies(dom=None) -> bool:
    """True when the (active) domain scores the nj2 mark file the frozen ids belong to."""
    dom = dom or _domain.active()
    f = getattr(dom, "hwm_geojson", None)
    return f is not None and Path(f).name == HWM_FILE


def bed_of(domain_name: str) -> str | None:
    """The bed epoch whose frozen lake list a domain uses: ``"2012"`` / ``"2026"`` from the
    domain name (``nj2w_bed2012``, ``nj2w_bed2012_final`` …), None when the name says neither."""
    if "bed2026" in domain_name:
        return "2026"
    if "bed2012" in domain_name:
        return "2012"
    return None


@lru_cache(maxsize=4)
def marks(protocol_dir: Path = PROTOCOL_DIR) -> pd.DataFrame:
    """The frozen scored marks (``hwm_id`` as str, ``basin`` = the block for the bootstrap)."""
    df = pd.read_csv(Path(protocol_dir) / MARKS_CSV, dtype={"hwm_id": str})
    return df


@lru_cache(maxsize=4)
def lake_table(protocol_dir: Path = PROTOCOL_DIR) -> pd.DataFrame:
    return pd.read_csv(Path(protocol_dir) / LAKE_CSV, dtype={"hwm_id": str, "bed": str})


def lake_ids(bed: str | None, protocol_dir: Path = PROTOCOL_DIR) -> list[str] | None:
    """The frozen ``lake_outlet_blocked`` ids of a bed, or None when no list is frozen for it."""
    if bed is None:
        return None
    t = lake_table(protocol_dir)
    t = t[t["bed"] == str(bed)]
    if t.empty:
        return None
    return sorted(t["hwm_id"].astype(str).tolist())


@lru_cache(maxsize=4)
def gauges(protocol_dir: Path = PROTOCOL_DIR) -> pd.DataFrame:
    """The frozen gauge list: ``name``, ``comparison``, ``error_key``, ``lag_key`` …"""
    return pd.read_csv(Path(protocol_dir) / GAUGES_CSV, keep_default_na=False)


def motf_spec(protocol_dir: Path = PROTOCOL_DIR) -> dict:
    return json.loads((Path(protocol_dir) / MOTF_JSON).read_text())


# ── statistics ───────────────────────────────────────────────────────────────


def err_stats(prefix: str, errs) -> dict:
    """n, RMSE, bias, mean / median |error|, share within ``WITHIN_M`` of an error vector."""
    a = np.asarray(errs, float)
    a = a[np.isfinite(a)]
    nan = float("nan")
    out = {
        f"{prefix}_n": int(a.size),
        f"{prefix}_rmse_m": float(np.sqrt((a**2).mean())) if a.size else nan,
        f"{prefix}_bias_m": float(a.mean()) if a.size else nan,
        f"{prefix}_mae_m": float(np.abs(a).mean()) if a.size else nan,
        f"{prefix}_medae_m": float(np.median(np.abs(a))) if a.size else nan,
    }
    for w in WITHIN_M:
        out[f"{prefix}_within{w:g}"] = float(np.mean(np.abs(a) < w)) if a.size else nan
    return out


def block_bootstrap_ci(
    errs, blocks, b: int = BOOT_B, seed: int = BOOT_SEED, level: float = 0.95
) -> dict:
    """Percentile interval of RMSE and bias, resampling whole BLOCKS (basins) with replacement.

    Residuals are correlated within a basin (and a waves-on noise draw moves a whole bay), so
    resampling marks independently is optimistic (a4 §11). Returns lo / hi for both."""
    e = np.asarray(errs, float)
    blk = np.asarray(blocks).astype(str)
    ok = np.isfinite(e)
    e, blk = e[ok], blk[ok]
    nan = float("nan")
    if e.size == 0:
        return {"rmse_lo": nan, "rmse_hi": nan, "bias_lo": nan, "bias_hi": nan, "k": 0}
    names, inv = np.unique(blk, return_inverse=True)
    k = len(names)
    n_b = np.bincount(inv, minlength=k).astype(float)
    s_b = np.bincount(inv, weights=e, minlength=k)
    ss_b = np.bincount(inv, weights=e**2, minlength=k)
    rng = np.random.default_rng(seed)
    draw = rng.integers(0, k, size=(b, k))
    mult = np.zeros((b, k))
    np.add.at(mult, (np.repeat(np.arange(b), k), draw.ravel()), 1.0)
    n = mult @ n_b
    rmse = np.sqrt((mult @ ss_b) / n)
    bias = (mult @ s_b) / n
    q = [(1 - level) / 2 * 100, (1 + level) / 2 * 100]
    r_lo, r_hi = np.percentile(rmse, q)
    b_lo, b_hi = np.percentile(bias, q)
    return {
        "rmse_lo": float(r_lo),
        "rmse_hi": float(r_hi),
        "bias_lo": float(b_lo),
        "bias_hi": float(b_hi),
        "k": int(k),
    }


def _bracket(ids) -> str:
    # bracketed: "" reads back from metrics.csv as NaN and a lone "6122" as 6122.0
    return "[" + ";".join(str(i) for i in ids) + "]"


def _parse_bracket(s) -> list[str]:
    if not isinstance(s, str):
        return []
    s = s.strip().strip("[]")
    return [t for t in s.split(";") if t]


# ── HWM keys ─────────────────────────────────────────────────────────────────


def hwm_keys(
    ids,
    resid,
    wet,
    *,
    domain_name: str | None = None,
    live_lake_ids: str | list | None = None,
    resid_nocap=None,
    protocol_dir: Path = PROTOCOL_DIR,
) -> dict:
    """The p26 HWM keys from ``hwm_metrics``' per-mark arrays.

    ``ids`` / ``resid`` (scored residual, model − observed, NaN off-grid) / ``wet`` are aligned
    over the scorer's frame (every in-ring mark of any quality); only the frozen ids are used.
    ``live_lake_ids`` = the lake rule as computed on THIS run (``hwm_lake_outlet_blocked_ids``),
    a diagnostic beside the frozen list. ``resid_nocap`` = the same residuals without
    ``GROUND_CAP`` (the open question), or None.
    """
    domain_name = domain_name or _domain.active().name
    m = marks(protocol_dir)
    frozen = m["hwm_id"].astype(str).to_numpy()
    ids = np.asarray(ids).astype(str)
    resid = np.asarray(resid, float)
    wet = np.asarray(wet, bool)
    pos = {i: k for k, i in enumerate(ids)}
    idx = np.array([pos.get(i, -1) for i in frozen])
    have = idx >= 0
    r = np.full(len(frozen), np.nan)
    w = np.zeros(len(frozen), bool)
    r[have] = resid[idx[have]]
    w[have] = wet[idx[have]]
    missing = frozen[~np.isfinite(r)]

    out: dict = {
        "p26_protocol": LABEL,
        "p26_hwm_n_frozen": int(len(frozen)),
        "p26_hwm_n_missing": int(len(missing)),
    }
    if len(missing):
        out["p26_hwm_missing_ids"] = _bracket(missing)
    out.update(err_stats("p26_hwm", r))
    out["p26_hwm_n_dry"] = int((np.isfinite(r) & ~w).sum())
    ci = block_bootstrap_ci(r, m["basin"].to_numpy())
    out.update(
        {
            "p26_hwm_rmse_ci95_lo_m": ci["rmse_lo"],
            "p26_hwm_rmse_ci95_hi_m": ci["rmse_hi"],
            "p26_hwm_bias_ci95_lo_m": ci["bias_lo"],
            "p26_hwm_bias_ci95_hi_m": ci["bias_hi"],
            "p26_hwm_ci_blocks": int(ci["k"]),
        }
    )

    # the ONE flagged subset: the bed's frozen lake list (the live rule beside it)
    bed = bed_of(domain_name)
    live = (
        _parse_bracket(live_lake_ids)
        if isinstance(live_lake_ids, str)
        else ([str(i) for i in live_lake_ids] if live_lake_ids is not None else None)
    )
    lake = lake_ids(bed, protocol_dir)
    if lake is not None:
        out["p26_hwm_lake_list"] = f"frozen:bed{bed}"
    elif live is not None:
        lake = sorted(live)
        out["p26_hwm_lake_list"] = "live-rule (no frozen list for this bed)"
    else:
        lake = []
        out["p26_hwm_lake_list"] = "none"
    out["p26_hwm_lake_ids"] = _bracket(lake)
    if live is not None:
        out["p26_hwm_lake_live_ids"] = _bracket(sorted(live))
        out["p26_hwm_lake_live_agrees"] = bool(set(live) == set(lake))
    keep = ~np.isin(frozen, lake)
    out.update(err_stats("p26_hwm_excl_lake", r[keep]))
    out["p26_hwm_excl_lake_n_dry"] = int((np.isfinite(r) & ~w & keep).sum())

    if resid_nocap is not None:
        rn = np.full(len(frozen), np.nan)
        rn[have] = np.asarray(resid_nocap, float)[idx[have]]
        st = err_stats("p26_hwm_nocap", rn)
        out.update(
            {
                k: st[k]
                for k in (
                    "p26_hwm_nocap_rmse_m",
                    "p26_hwm_nocap_bias_m",
                    "p26_hwm_nocap_medae_m",
                )
            }
        )
        both = np.isfinite(r) & np.isfinite(rn)
        out["p26_hwm_nocap_n_changed"] = int((both & (np.abs(r - rn) > 1e-9)).sum())
    return out


# ── gauge keys ───────────────────────────────────────────────────────────────


def gauge_keys(row: dict, protocol_dir: Path = PROTOCOL_DIR) -> dict:
    """The p26 gauge keys from a row that already holds ``gauge_peak_metrics``' keys.

    Each frozen gauge is scored on the ONE key ``gauges.csv`` names for it (whole record →
    ``peak_err_*``; record ends after the crest → ``peak_err_prefail_*``; served record misses the
    crest → ``peak_err_pub_*``). Timing: whole-record gauges only (``lag_key``)."""
    g = gauges(protocol_dir)
    errs, missing, lags = [], [], []
    for _, x in g.iterrows():
        e = row.get(x["error_key"])
        try:
            e = float(e)
        except (TypeError, ValueError):
            e = float("nan")
        if np.isfinite(e):
            errs.append(e)
        else:
            missing.append(x["name"])
        if x["lag_key"]:
            lg = row.get(x["lag_key"])
            try:
                lg = float(lg)
            except (TypeError, ValueError):
                lg = float("nan")
            if np.isfinite(lg):
                lags.append(lg)
    out = {"p26_gauge_n_frozen": int(len(g)), "p26_gauge_n_missing": len(missing)}
    if missing:
        out["p26_gauge_missing"] = _bracket(missing)
    out.update(err_stats("p26_gauge", errs))
    lags = np.asarray(lags, float)
    out["p26_gauge_n_timed"] = int(lags.size)
    out["p26_gauge_n_lag_within60"] = int((np.abs(lags) <= LAG_OK_MIN).sum())
    out["p26_gauge_lag_median_abs_min"] = (
        float(np.median(np.abs(lags))) if lags.size else float("nan")
    )
    return out


# ── MOTF keys ────────────────────────────────────────────────────────────────


def _csi(motf_wet, mod_wet, land, km2) -> tuple:
    nh = int((motf_wet & mod_wet & land).sum())
    nm = int((motf_wet & ~mod_wet & land).sum())
    nf = int((~motf_wet & mod_wet & land).sum())
    nan = float("nan")
    return (
        nh / (nh + nm + nf) if (nh + nm + nf) else nan,
        nh / (nh + nm) if (nh + nm) else nan,
        nf / (nh + nf) if (nh + nf) else nan,
        nh * km2,
        nm * km2,
        nf * km2,
    )


def motf_keys(
    motf_wet, mod_wet, dep_at, base, transform, domain_name: str | None = None
) -> dict:
    """The p26 MOTF keys on the MOTF grid (all arrays that grid's shape).

    ``base`` = MOTF has a value & simulated face & valid sheet (NJ, Salem holes out) — NOT the
    exclude boxes. ``dep_at`` = the scoring bed's pixel ground under each MOTF cell. Scored land
    = ``base`` & finite ground & ``normal_surface.normally_dry``."""
    from .. import normal_surface as ns

    base = base & np.isfinite(dep_at)
    rows, cols = np.nonzero(base)
    x = transform.c + (cols + 0.5) * transform.a
    y = transform.f + (rows + 0.5) * transform.e
    dry = ns.normally_dry(x, y, dep_at[rows, cols], domain_name)
    land = np.zeros(base.shape, bool)
    land[rows[dry], cols[dry]] = True
    del x, y, rows, cols, dry
    km2 = abs(transform.a * transform.e) / 1e6
    csi, pod, far, h, m, f = _csi(motf_wet, mod_wet, land, km2)
    allland = base & (dep_at > 0.0)
    a_csi, a_pod, a_far, *_ = _csi(motf_wet, mod_wet, allland, km2)
    return {
        "p26_motf_csi": csi,
        "p26_motf_pod": pod,
        "p26_motf_far": far,
        "p26_motf_hit_km2": h,
        "p26_motf_miss_km2": m,
        "p26_motf_fa_km2": f,
        "p26_motf_km2_scored": float(int(land.sum()) * km2),
        # what the normally-dry rule took out of the ground > 0 m land (same screens)
        "p26_motf_km2_normally_wet": float(int((allland & ~land).sum()) * km2),
        # the same screens on the old land definition (ground > 0 m), no boxes: the land
        # definition's effect alone, beside the headline
        "p26_motf_csi_allland": a_csi,
        "p26_motf_pod_allland": a_pod,
        "p26_motf_far_allland": a_far,
    }
