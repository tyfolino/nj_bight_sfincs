"""Flag gauges whose modelled tidal range falls well short of the observed one (a WARNING, never a gate).

    NJ_DOMAIN=<domain> python scripts/tide_range_flags.py <arm> [--min-ratio 0.7] [--vs <domain>/<arm> ...]

Reads ``experiments/<domain>/metrics.csv`` (the scorer's own ``tide_mod_range_<g>_m`` / ``tide_obs_range_<g>_m``,
the pre-storm window) and prints every gauge with mod / obs < ``--min-ratio``, worst first, plus the same ratio in
each ``--vs`` row for comparison. A choked inlet or a paved channel shows here first: the 2012 rule bed's Shark
River throat read 0.18 (logs/shark_river_2026-12-21/README.md); the Fable review of 12-21 proposed the check
(logs/shark_rule_review_2026-12-21/REPORT.md). Writes nothing.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PAT = re.compile(r"^tide_mod_range_(.+)_m$")


def ratios(row: pd.Series) -> pd.DataFrame:
    out = []
    for c in row.index:
        m = PAT.match(c)
        if not m:
            continue
        g = m.group(1)
        mod, obs = row.get(c), row.get(f"tide_obs_range_{g}_m")
        try:
            mod, obs = float(mod), float(obs)
        except (TypeError, ValueError):
            continue
        if obs > 0 and pd.notna(mod):
            out.append((g, obs, mod, mod / obs))
    return pd.DataFrame(out, columns=["gauge", "obs_m", "mod_m", "ratio"]).set_index(
        "gauge"
    )


def row_of(domain: str, arm: str) -> pd.Series:
    df = pd.read_csv(ROOT / "experiments" / domain / "metrics.csv", index_col=0)
    if arm not in df.index:
        raise SystemExit(f"{domain}/metrics.csv has no row {arm!r}")
    r = df.loc[arm]
    return r.iloc[-1] if isinstance(r, pd.DataFrame) else r


def main(argv=None) -> int:
    import os

    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("arm")
    ap.add_argument("--domain", default=os.environ.get("NJ_DOMAIN"))
    ap.add_argument("--min-ratio", type=float, default=0.7)
    ap.add_argument("--vs", nargs="*", default=[], metavar="DOMAIN/ARM")
    a = ap.parse_args(argv)
    if not a.domain:
        raise SystemExit("set NJ_DOMAIN or --domain")
    t = ratios(row_of(a.domain, a.arm))
    for v in a.vs:
        d, arm = v.split("/", 1)
        t[f"ratio {d}"] = ratios(row_of(d, arm))["ratio"]
    low = t[t["ratio"] < a.min_ratio].sort_values("ratio")
    print(f"[tide-range] {a.domain}/{a.arm}: {len(t)} gauges with an observed range; "
          f"{len(low)} below {a.min_ratio} (mod / obs, pre-storm window)")  # fmt: skip
    if len(low):
        print(low.round(2).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
