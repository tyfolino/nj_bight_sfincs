"""Per-gauge Sandy peak table for Model 2.0.1 (2012 bed), from the metrics.csv rows (no run read).

    NJ_DOMAIN=nj2w_bed2012 python reports/agu_2026-12/scores/gauge_table.py

The a4 audit's "simple gauge protocol" (``a4_validation/REPORT.md`` §7 / §C): every gauge in
the domain whose observed record, or USGS's published crest, contains the peak. Per gauge,
the first that applies:

1. ``full``      — the record holds the crest: ``peak_err_<g>_m`` (model full-window peak
                   minus observed peak; storm-tide sensors on a 30-min centred mean, Great
                   Kills observed series -0.34 m: the scorer's rules);
2. ``published`` — the served record has a hole at the crest, USGS published the crest
                   (OFR 2013-1043): ``peak_err_pub_<g>_m``;
3. ``prefail``   — the record ends AFTER the crest (``survives_crest``): ``peak_err_prefail``.

Gauges whose record ends before the crest with no published value are listed, not scored.
Nothing is excluded for its error (Atlantic City and the two "creek not resolved" gauges stay
in). Writes ``gauge_per_gauge_<tag>.csv`` and ``gauges_<tag>.json``.
"""

import json
import os
from pathlib import Path

os.environ.setdefault("NJ_DOMAIN", "nj2w_bed2012")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import nj_sfincs  # noqa: E402,F401
from nj_sfincs import domain as D  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DOMAIN = os.environ["NJ_DOMAIN"]
ARMS = {
    "rainon": "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
    "rainoff": "p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
    "nowaves": "p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
}


def f(row, k):
    v = row.get(k)
    try:
        v = float(v)
    except (TypeError, ValueError):
        return np.nan
    return v


def table(row, dom):
    out = []
    for g in dom.obs_gauges:
        n = g.name
        rec = dict(
            gauge=n,
            label=getattr(g, "label", "") or "",
            lon=g.lon,
            lat=g.lat,
            stormtide_sensor=bool(g.is_stormtide_sensor),
            creek_unresolved=bool(g.creek_unresolved),
            obs_offset_m=g.obs_offset_m or 0.0,
            record_ends=g.record_ends or "",
            survives_crest=bool(g.survives_crest),
        )
        e_full, e_pub, e_pre = (
            f(row, f"peak_err_{n}_m"),
            f(row, f"peak_err_pub_{n}_m"),
            f(row, f"peak_err_prefail_{n}_m"),
        )
        if np.isfinite(e_full):
            basis, err = "full", e_full
            obs, mod = f(row, f"peak_obs_{n}_m"), f(row, f"peak_mod_full_{n}_m")
            lag = f(row, f"peak_lag_{n}_min")
        elif np.isfinite(e_pub):
            basis, err = "published", e_pub
            obs, mod = f(row, f"peak_pub_{n}_m"), f(row, f"peak_mod_full_{n}_m")
            lag = f(row, f"peak_lag_pub_{n}_min")
        elif np.isfinite(e_pre) and g.survives_crest:
            basis, err = "prefail", e_pre
            mod = f(row, f"peak_mod_prefail_{n}_m")
            obs, lag = mod - e_pre, np.nan
        else:
            basis, err, obs, mod, lag = (
                "not_scored",
                np.nan,
                f(row, f"peak_obs_{n}_m"),
                f(row, f"peak_mod_full_{n}_m"),
                np.nan,
            )
        rec.update(
            basis=basis,
            obs_peak_m=obs,
            model_peak_m=mod,
            peak_err_m=err,
            peak_lag_min=lag,
        )
        out.append(rec)
    return pd.DataFrame(out)


def stats(e):
    e = np.asarray(e, float)
    a = np.abs(e)
    return {
        "n": int(e.size),
        "rmse_m": float(np.sqrt(np.mean(e**2))),
        "bias_m": float(np.mean(e)),
        "median_err_m": float(np.median(e)),
        "median_abs_err_m": float(np.median(a)),
        "within_0.25m": float(np.mean(a <= 0.25)),
        "within_0.5m": float(np.mean(a <= 0.5)),
    }


def main():
    dom = D.active()
    rows = pd.read_csv(ROOT / "experiments" / DOMAIN / "metrics.csv", index_col=0)
    for tag, arm in ARMS.items():
        row = rows.loc[arm].to_dict()
        df = table(row, dom)
        df.to_csv(HERE / f"gauge_per_gauge_{tag}.csv", index=False, float_format="%.4f")
        s = df[df.basis != "not_scored"]
        lagd = s.peak_lag_min[s.basis == "full"].dropna()
        lagp = s.peak_lag_min[s.basis == "published"].dropna()
        out = {
            "arm": arm,
            "domain": DOMAIN,
            "rule": __doc__.split("\n\n")[1].strip(),
            "all": stats(s.peak_err_m),
            "by_basis": {b: int(v) for b, v in s.basis.value_counts().items()},
            "not_scored": list(df.gauge[df.basis == "not_scored"]),
            "timing_n": int(lagd.size),
            "timing_within_60min": int((lagd.abs() <= 60).sum()),
            "timing_basis": "full-record gauges (observed crest time); published crests separately",
            "timing_published_n": int(lagp.size),
            "timing_published_within_60min": int((lagp.abs() <= 60).sum()),
            "timing_other_tide_gt180min": list(s.gauge[s.peak_lag_min.abs() > 180]),
        }
        (HERE / f"gauges_{tag}.json").write_text(json.dumps(out, indent=1))
        print(
            tag,
            json.dumps(out["all"]),
            out["by_basis"],
            "timing",
            out["timing_within_60min"],
            "/",
            out["timing_n"],
        )


if __name__ == "__main__":
    main()
