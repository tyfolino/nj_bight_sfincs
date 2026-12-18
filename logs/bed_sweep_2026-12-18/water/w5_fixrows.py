"""W5: fix-table rows (logs/docs_2026-11-30/bed_fix_table.csv schema) for the step-3 merge script, + the A12 depth
table. Read-only on everything outside this folder. Writes fix_rows.csv and out/a12_depth_rule.csv."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

W = Path("/cache/home/tpj8/nj_bight_sfincs/logs/bed_sweep_2026-12-18/water")
EV = "logs/bed_sweep_2026-12-18/water/ (REPORT.md, candidates.csv)"


def main():
    c = pd.read_csv(W / "candidates.csv")
    f = c[c.decision == "auto-fix"].copy()
    f["carried"] = f.evidence.str.contains("decided earlier")
    rows = []

    def add(key, sub, rule, what, src, vint, assumed):
        for bed in ["2012", "2026"]:
            s = sub[sub.bed.astype(str) == bed]
            if s.empty:
                continue
            rows.append(
                dict(
                    key=f"{key}_{bed}",
                    beds=bed,
                    rule=rule,
                    what_was_done=what,
                    how_found="pixel-level connection sweep from the forced boundary (6.25 m min-pooled bed; "
                    "plateau spill on mapped water), 2026-12-18",
                    independent_source=src,
                    data_vintage=vint,
                    assumed=assumed,
                    size=f"{len(s)} sites; deep normally-dry ground below the Sandy peak behind them "
                    f"{s.consequence_km2.sum():.2f} km2 (sum, sites overlap little)",
                    sandy_hwm_effect="not measured",
                    tide_effect="not measured",
                    evidence=EV
                    + f" ids {', '.join(s.id.head(6))}{' ...' if len(s) > 6 else ''}",
                )
            )

    add(
        "water_decks_1218",
        f[(f.stype == "DECK") & ~f.carried],
        "C3",
        "lower-only to the lower side level along the mapped line (never below the downstream connection level), "
        "crest zone +-20 m along the line, width max(NHD width, 6 m)",
        "OSM bridges (Geofabrik 2026-12-18); FHWA NBI 2025",
        "OSM 2026; NBI 2025",
        "no (levels from the bed either side)",
    )
    add(
        "water_culvert_open_1218",
        f[(f.stype == "CULVERT") & ~f.carried],
        "S",
        "road / rail over a mapped stream where an independent DEM (or NBI box span >= 3 m) shows the opening: "
        "lower-only slot, 6 m (or the NBI span) wide, to that DEM's sill along the line",
        "2015-24 lidar / NJ 10 ft DEM / CUDEM / other bed along-line sill; NBI items 43B, 48",
        "2010s lidar; NBI 2025",
        "slot width assumed (6 m) unless NBI",
    )
    add(
        "water_ridge_open_1218",
        f[f.stype.isin(["NONE", "FLAT"]) & ~f.carried],
        "X",
        "ridge / water-surface sill on a mapped channel with no structure, where an independent DEM reads >= 0.5 m "
        "lower along the line: lower-only to that DEM's sill inside the mapped line",
        "independent DEM along-line sill",
        "2010s lidar",
        "no",
    )
    add(
        "water_carry_decided_1218",
        f[f.carried],
        "C3",
        "an earlier pass decided OPEN / PAINT here (decks 11-04, modern decks 11-05, underpass 11-05) but this bed "
        "still holds the crest: carry the decided paint into the merge",
        "the earlier decision's sources",
        "-",
        "no",
    )

    # A12 depth rule
    S = pd.read_parquet(W / "out/s5b_tiers.parquet")
    g = pd.read_csv(W / "out/a12_gauge_depths.csv", dtype={"site": str})
    S["site"] = S.site.astype(str).str.zfill(8)
    a = S[S.above_tide]
    t = (
        a.groupby(["channel", "site"])
        .agg(
            km_above_tide=("s", lambda v: len(v) * 0.025),
            lidar2012_frac=("cls2012", lambda v: (v == "LIDAR").mean()),
            lidar2026_frac=("cls2026", lambda v: (v == "LIDAR").mean()),
            width_med_m=("width", "median"),
            d_bf_med_m=("d_bf", "median"),
        )
        .reset_index()
    )
    t = t.merge(
        g[["site", "depth_med_m", "depth_q25_m", "depth_q75_m", "n"]],
        on="site",
        how="left",
    )
    t.to_csv(W / "out/a12_depth_rule.csv", index=False, float_format="%.3f")
    rows.append(
        dict(
            key="a12_gauge_depth_v1",
            beds="2012, 2026",
            rule="C1",
            what_was_done="above-tide A12 inflow channels (bed above MHHW) whose bed is a topographic-lidar surface: "
            "lower-only by the source gauge's measured mean channel depth (median of USGS discharge "
            "measurements since 1990 at ordinary flow, 25-75th pct of measured Q), across the NHD channel "
            "width, source to head of tide (the riverbeds_v4 method)",
            how_found="S5 thalweg profiles + tier attribution on the 57 A12 channels (2026-12-18)",
            independent_source="USGS channel measurements (api.waterdata.usgs.gov channel-measurements), 51 gauges",
            data_vintage="1990-2026 measurements",
            assumed="depth measured at the gauge, assumed uniform along the reach",
            size=f"{t.km_above_tide.sum():.0f} km of channel; median depth {g.depth_med_m.median():.2f} m "
            f"(range {g.depth_med_m.min():.2f}-{g.depth_med_m.max():.2f})",
            sandy_hwm_effect="not measured",
            tide_effect="none (above tide)",
            evidence="logs/bed_sweep_2026-12-18/water/out/a12_depth_rule.csv, a12_gauge_depths.csv",
        )
    )
    e = c[c.decision == "EYE CHECK"]
    rows.append(
        dict(
            key="water_eyecheck_1218",
            beds="2012, 2026",
            rule="S / X",
            what_was_done="PENDING the user's imagery reads W1-W8 (REPORT.md); each answer sets one row",
            how_found="pixel connection sweep",
            independent_source="the user's eye on historical imagery",
            data_vintage="-",
            assumed="-",
            size=f"{e.eye_id.nunique()} sites",
            sandy_hwm_effect="-",
            tide_effect="-",
            evidence=EV,
        )
    )
    pd.DataFrame(rows).to_csv(W / "fix_rows.csv", index=False)
    print(pd.DataFrame(rows)[["key", "rule", "size"]].to_string())


if __name__ == "__main__":
    main()
