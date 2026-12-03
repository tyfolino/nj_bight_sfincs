"""Model 2.0.1, Sandy: which NJ power sites change state between the 2012 ground and today's (2026) ground.

    python reports/agu_2026-12/maps/power_changes.py   -> maps/power_changes.{csv,txt}   (seconds; CSV reads only)

Inputs: reports/poster_2026-11-13/exposure/v201_{2012,2026}bed_assets.csv (exposure_poster.py on the two 2.0.1 runs),
and v11_modernb_2026bed_assets.csv (Model 1.1.0's 2026-ground read) for the 182 -> 186 explanation.
"on_water" counts with "dry" (a footprint mostly on normally-wet ground, nothing on land floods), as the 11-13 poster.
"""

from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[2] / "reports/poster_2026-11-13/exposure"
COMPUTED = ("wet", "dry", "on_water")
COLS = ["klass", "name", "county", "kv_max", "mw", "x", "y"]


def load(tag):
    a = pd.read_csv(EXP / f"{tag}_assets.csv", index_col="asset")
    return a[(a.us_state == "NJ") & (a.state != "out_of_model")]


def main():
    a12, a26, v11 = (
        load("v201_2012bed"),
        load("v201_2026bed"),
        load("v11_modernb_2026bed"),
    )
    out = []
    for lab, a in (
        ("2.0.1, 2012 ground", a12),
        ("2.0.1, 2026 ground", a26),
        ("1.1.0, 2026 ground", v11),
    ):
        c = a.state.value_counts()
        comp = a.state.isin(COMPUTED)
        w = a[a.state == "wet"]
        out.append(
            f"{lab}: of {len(a)} NJ records near the model, computed {int(comp.sum())}: wet {c.get('wet', 0)} "
            f"({(w.klass == 'plant').sum()} plants, {(w.klass == 'substation').sum()} substations), dry "
            f"{c.get('dry', 0)}, on_water {c.get('on_water', 0)}; not computed {c.get('not_computed', 0)}"
        )
    u = a26.index[a26.state.isin(COMPUTED)]
    assert set(u) == set(a12.index[a12.state.isin(COMPUTED)])
    new = sorted(set(u) - set(v11.index[v11.state.isin(COMPUTED)]))
    out += ["", f"182 -> 186: computed in 2.0.1, NOT COMPUTED in 1.1.0 ({len(new)}):"]
    for s in new:
        r = a26.loc[s]
        out.append(
            f"  {s:6s} {r.klass:10s} {r['name']:30s} {r.county:8s} 1.1.0 dist to mesh "
            f"{v11.loc[s, 'dist_to_model_km']:.2f} km -> 2.0.1 {r.dist_to_model_km:.2f} km; Sandy 2012 ground "
            f"{a12.loc[s, 'state']}, 2026 ground {r.state}"
        )
    s12 = a12.state.replace({"on_water": "dry"})
    s26 = a26.state.replace({"on_water": "dry"})
    j = a26[COLS].join(s12.rename("state_2012")).join(s26.rename("state_2026"))
    for k in ("wet_share", "depth_max", "level_median", "ground_median", "n_wet"):
        j[f"{k}_2012"], j[f"{k}_2026"] = a12[k], a26[k]
    j["dlevel"] = (j.level_median_2026 - j.level_median_2012).round(3)
    j["dground"] = (j.ground_median_2026 - j.ground_median_2012).round(3)
    ch = j[(j.state_2012 != j.state_2026) & j.index.isin(u)]
    ch = ch.sort_values(["state_2026", "klass", "county"])
    ch.to_csv(HERE / "power_changes.csv")
    both = j[(j.state_2012 == "wet") & (j.state_2026 == "wet")]
    out += [
        "",
        f"Sandy, 2012 ground -> today's ground, sites that change ({len(ch)}): "
        f"wet -> dry {(ch.state_2026 == 'dry').sum()}, dry -> wet {(ch.state_2026 == 'wet').sum()}; "
        f"wet on both {len(both)}",
    ]
    for s, r in ch.iterrows():
        nm = r["name"] if isinstance(r["name"], str) else "(unnamed)"
        size = (
            f"{r.mw:.1f} MW"
            if pd.notna(r.mw)
            else (f"{r.kv_max:.0f} kV" if pd.notna(r.kv_max) else "")
        )
        d12 = f"{r.depth_max_2012:.2f}" if pd.notna(r.depth_max_2012) else "  -  "
        d26 = f"{r.depth_max_2026:.2f}" if pd.notna(r.depth_max_2026) else "  -  "
        out.append(
            f"  {s:6s} {r.klass:10s} {nm[:34]:34s} {r.county:10s} {size:>9s}  {r.state_2012} -> {r.state_2026}"
            f"  wet px {int(r.n_wet_2012):4d} -> {int(r.n_wet_2026):4d}  max depth {d12} -> {d26} m"
            f"  dlevel {r.dlevel:+.2f} dground {r.dground:+.2f}"
        )
    out += [
        "",
        "dlevel / dground = change in the median water level / median ground over the footprint (m), "
        "2026 minus 2012.",
    ]
    txt = "\n".join(out) + "\n"
    (HERE / "power_changes.txt").write_text(txt)
    print(txt)


if __name__ == "__main__":
    main()
