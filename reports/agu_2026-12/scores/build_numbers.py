"""Collect the poster's validation numbers into ``numbers.json`` (each with its conditions + source).

python reports/agu_2026-12/scores/build_numbers.py     (light; reads the JSONs beside it)
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REL = "reports/agu_2026-12/scores/"
RUN = "experiments/nj2w_bed2012/"
ARM_ON = "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
ARM_OFF = (
    "p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
)


def r(x, n=3):
    return round(float(x), n)


def load(name):
    return json.loads((HERE / name).read_text())


def main():
    hon, hoff = load("hwm_rainon.json"), load("hwm_rainoff.json")
    gon, goff, gnw = (
        load("gauges_rainon.json"),
        load("gauges_rainoff.json"),
        load("gauges_nowaves.json"),
    )
    mon, moff = load("motf_rainon.json"), load("motf_rainoff.json")

    def hwm_block(h, arm):
        a, x, lk = h["all"], h["excl_lake_outlet_blocked"], h["lake_outlet_blocked"]
        return {
            "run": RUN + arm,
            "conditions": h["rule"],
            "n": a["n"],
            "n_dry": h["n_dry_scored"],
            "rmse_m": r(a["rmse_m"]),
            "bias_m": r(a["bias_m"]),
            "median_abs_err_m": r(a["median_abs_err_m"]),
            "within_0.25m_pct": r(100 * a["within_0.25m"], 1),
            "within_0.5m_pct": r(100 * a["within_0.5m"], 1),
            "excl_5_lake_outlet_blocked": {
                "ids": h["lake_ids"],
                "n": x["n"],
                "rmse_m": r(x["rmse_m"]),
                "bias_m": r(x["bias_m"]),
                "median_abs_err_m": r(x["median_abs_err_m"]),
                "within_0.5m_pct": r(100 * x["within_0.5m"], 1),
            },
            "the_5_lake_marks": {"rmse_m": r(lk["rmse_m"]), "bias_m": r(lk["bias_m"])},
            "by_region": {
                k: {
                    "n": v["n"],
                    "rmse_m": r(v["rmse_m"]),
                    "bias_m": r(v["bias_m"]),
                    "median_abs_err_m": r(v["median_abs_err_m"]),
                }
                for k, v in h["by_region"].items()
            },
            "selfcheck_vs_metrics_csv": h["selfcheck"],
            "source": REL
            + ("hwm_rainon.json" if "rain-off" not in arm else "hwm_rainoff.json")
            + " (per mark: hwm_per_mark_*.csv)",
        }

    def g_block(g):
        a = g["all"]
        return {
            "run": RUN + g["arm"],
            "n": a["n"],
            "by_basis": g["by_basis"],
            "rmse_m": r(a["rmse_m"]),
            "bias_m": r(a["bias_m"]),
            "median_abs_err_m": r(a["median_abs_err_m"]),
            "within_0.25m_pct": r(100 * a["within_0.25m"], 1),
            "within_0.5m_pct": r(100 * a["within_0.5m"], 1),
            "timing_within_60min": f"{g['timing_within_60min']} of {g['timing_n']} "
            "full-record gauges",
            "other_tide_peaks_gt180min": g["timing_other_tide_gt180min"],
        }

    def m_block(m):
        def s(k):
            v = m[k]
            return {
                "csi": r(v["csi"]),
                "pod": r(v["pod"]),
                "far": r(v["far"]),
                "hit_km2": r(v["hit_km2"], 1),
                "miss_km2": r(v["miss_km2"], 1),
                "false_alarm_km2": r(v["fa_km2"], 1),
                "scored_km2": r(v["scored_km2"], 1),
            }

        return {
            "run": m["run_dir"],
            "conditions": f"{m['lattice']}; model wet = {m['model_wet_rule']}; FEMA wet = "
            f"{m['motf_wet_rule']}; scored only on simulated faces, NJ "
            f"validity raster + exclude boxes ({r(m['km2_excluded_boxes'], 1)} "
            "km2 removed, as the scorer)",
            "normally_dry_land": {
                **s("dry_rule"),
                "definition": m["dry_rule"]["definition"],
            },
            "all_land_gt0m_current_keys": s("all_land_gt0"),
            "selfcheck_vs_metrics_csv": m["selfcheck"],
            "normally_wet_part_removed": s("wet_part_rule"),
            "ground_ge_mhhw_only_a4_definition": s("dry_mhhw"),
            "ground_ge_mhhw_plus_0.3m": s("dry_mhhw_plus0.3"),
            "normally_dry_model_wet_ge_0.05m": s("dry_rule_wet0.05"),
            "source": REL
            + ("motf_rainoff.json" if "rain-off" in m["arm"] else "motf_rainon.json"),
        }

    out = {
        "model": "2.0.1, 2012 bed (domain nj2w_bed2012), production engine, both runs "
        "uninterrupted (restart_history: segments 0)",
        "storm": "Hurricane Sandy, 28-31 Oct 2012",
        "hwm": {
            "premier_rain_on": hwm_block(hon, ARM_ON),
            "rain_off_twin": hwm_block(hoff, ARM_OFF),
        },
        "gauges_peak": {
            "conditions": gon["rule"],
            "premier_rain_on": g_block(gon),
            "rain_off_twin": g_block(goff),
            "waves_off_twin": g_block(gnw),
            "source": REL
            + "gauges_*.json (per gauge: gauge_per_gauge_*.csv); values are "
            "the metrics.csv peak_err_* keys",
        },
        "fema_motf_extent": {
            "premier_rain_on": m_block(mon),
            "rain_off_twin": m_block(moff),
        },
        # the poster strip value (coordinator 11-30): POD on normally-dry NJ land, PREMIER
        # (rain on) -- the same run as the marks, gauges and power-site counts
        "fema_pod": f"{round(100 * mon['dry_rule']['pod'])} %",
        "fema_pod_note": "POD on normally-dry NJ land, Model 2.0.1 premier (rain on), 15 m "
        "MOTF cells, model wet >= 0.15 m; rain-off twin "
        f"{round(100 * moff['dry_rule']['pod'])} %; all land > 0 m "
        f"{round(100 * mon['all_land_gt0']['pod'])} %",
    }
    (HERE / "numbers.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(
        json.dumps(
            {
                k: out["fema_motf_extent"][k]["normally_dry_land"]
                for k in out["fema_motf_extent"]
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
