#!/usr/bin/env python
"""riverbeds_hierarchy_v4e = v4d + the Christina's Wilmington plug, built through the ONE hierarchy builder. 2026-11-04.

    NJ_DOMAIN=v4_refreeze_swz python logs/tidal_reach_2026-11-04/build_v4e.py fetch   # network: the new reach's sources
    NJ_DOMAIN=v4_refreeze_swz python logs/tidal_reach_2026-11-04/build_v4e.py build   # ~1 min

WHY A WRAPPER: scripts/ is under a queued job's EXPECT_MD5 (2026-11-04), so the new reach cannot go into
scripts/build_riverbeds_hierarchy_v4.py yet. This file imports the builder UNCHANGED, appends the reach(es) below
to its REACHES (last, so every earlier reach keeps its pixels), and calls its own ``build --version v4e --base v4d``.
Once the queue allows, move NEW_REACHES into the builder's REACHES (after ``salem``) and delete this wrapper: the
outputs are the same (the builder reads REACHES / BY_NAME as module globals at call time).

Outputs (the builder's own conventions, NEW FILES ONLY; v4 / v4c / v4d refused by FROZEN_VERSIONS):
  data/elevation_v4/riverbeds/riverbed_hier_<reach>_v4e.tif, ..._tier_v4e.tif      (scratch, via the symlink)
  data/elevation_v4/riverbeds/riverbeds_hierarchy_v4e.vrt, riverbeds_hierarchy_tier_v4e.vrt   (v4d's 39 + new)
  logs/tidal_reach_2026-11-04/bed_hierarchy/{reaches,stations}_subset_v4e.csv, notes_subset_v4e.md
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_riverbeds_hierarchy_v4 as hb  # noqa: E402

E, N, T, H = hb.Ehydro, hb.Nos, hb.TBranch, hb.HReach

NEW_REACHES = (
    # ── 2026-11-04 (v4e, logs/tidal_reach_2026-11-04/): the Christina's tidal choke. Model 1.0.0's bed holds a
    # ~50 m plug at -0.3..-1.3 m (5 m bed) across the channel at (-75.560, 39.724), between CUDEM's -3..-4.5 m
    # channel below and the 10-05 reach's NOS H10042 channel (-2..-3.5 m) above: the seam where eHydro CR_02_UPR's
    # coverage ends and the 10-05 reach begins, painted by neither. On the 50 m faces it is a uv sill at -0.90 m
    # (= MLLW) that every route upstream must cross; Newport carries 0.52-0.60 of the observed tide above it,
    # Wilmington below it 0.85-1.05. Tier 1 = CR_02_UPR_20150807_CS (CENAP, nearest Sandy of the four), tier 3 = NOS
    # H10042 (1982, bank to bank, MLLW); the gap between the two measured stretches is linear (the builder's rule).
    H(
        "christina_cr02",
        "Christina River, Wilmington: eHydro CR_02_UPR's upstream end -> the 10-05 reach (the -0.9 m plug)",
        box=(-75.5700, 39.7140, -75.5440, 39.7400),
        branches=(
            T(
                "Christina River",
                (-75.5530, 39.7360),  # km ~5 of the reach line: CUDEM's real channel, -8 m
                (-75.5650, 39.7185),  # km ~7.9: inside the 10-05 reach (its pixels are protected)
                head_of_tide=False,  # the 10-05 reach continues upstream
            ),
        ),
        halfwidth_m=100.0,
        ehydro=(E("CR_02_UPR_20150807_CS", "CENAP"),),
        nos=(N("H10042", "H10001-H12000", 1982, "MLLW"),),
        survey_over_cudem_m=1.0,
    ),
)


def fetch_new() -> None:
    """Only the new reaches' eHydro zips and NOS surveys (the builder's fetch walks every reach)."""
    for r in NEW_REACHES:
        for e in r.ehydro:
            z = hb.SRC / "ehydro" / f"{e.sid}.ZIP"
            if not z.exists():
                print("  eHydro", e.sid)
                hb._atomic_bytes(z, hb._get(hb.EHYDRO_URL.format(d=e.district, sid=e.sid), 1800))
        for s in r.nos:
            gz = hb.SRC / "nos" / f"{s.sid}.a93.gz"
            if not gz.exists():
                print("  NOS", s.sid)
                hb._atomic_bytes(gz, hb._get(hb.nos.A93.format(blk=s.block, sid=s.sid)))


def main() -> int:
    hb.REACHES = hb.REACHES + NEW_REACHES
    hb.BY_NAME = {r.name: r for r in hb.REACHES}
    hb.FROZEN_VERSIONS = (*hb.FROZEN_VERSIONS, "v4d")  # the v4d test's bed read it
    hb.LOG_DIR = HERE / "bed_hierarchy"
    if sys.argv[1:] == ["fetch"]:
        fetch_new()
        return 0
    if sys.argv[1:] == ["build"]:
        sys.argv = [sys.argv[0], "build", "--version", "v4e", "--base", "v4d"] + sum(
            (["--reach", r.name] for r in NEW_REACHES), []
        )
        return hb.main()
    raise SystemExit(__doc__)


if __name__ == "__main__":
    raise SystemExit(main())
