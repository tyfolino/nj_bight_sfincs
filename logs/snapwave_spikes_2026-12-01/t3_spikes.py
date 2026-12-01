"""T3 read: short-period spike counts, production vs a patched cut (PATCH.md test plan).

    python logs/snapwave_spikes_2026-12-01/t3_spikes.py <prod_dir> <test_dir> [<label>]

Per run, from sfincs_map.nc (hourly): faces whose hm0 is > 1 m AND steeper than the breaking limit
(hm0 / (1.56 tp^2) > 0.14, the T4 criterion) at any output hour, and the top faces by hm0. If the map
holds no tp, it reports hm0 only and says so. Read-only.
"""

import sys
from pathlib import Path

import numpy as np
import xarray as xr


def read(d: Path):
    ds = xr.open_dataset(d / "sfincs_map.nc")
    names = {v.lower(): v for v in ds.data_vars}
    hm0 = ds[names["hm0"]] if "hm0" in names else None
    tp = ds[names["tp"]] if "tp" in names else None
    return ds, hm0, tp


def summary(label, d):
    ds, hm0, tp = read(d)
    print(f"== {label}: {d}")
    print("   map vars:", ", ".join(sorted(ds.data_vars)))
    if hm0 is None:
        print("   no hm0 in the map")
        return None
    h = np.asarray(hm0.values, float)  # (time, face)
    hmax = np.nanmax(h, axis=0)
    out = {"hm0_max": hmax}
    print(
        f"   hm0 max over faces {np.nanmax(hmax):.2f} m; faces with hm0 > 3 m at any hour: {int((hmax > 3).sum())}"
    )
    if tp is not None:
        t = np.asarray(tp.values, float)
        steep = h / (1.56 * np.where(t > 0, t, np.nan) ** 2)
        bad = (steep > 0.14) & (h > 1.0)
        per_hour = bad.sum(axis=1)
        anyf = bad.any(axis=0)
        out["bad_faces"] = anyf
        print(f"   faces ever steeper than 0.14 with hm0 > 1 m: {int(anyf.sum())}")
        hrs = [f"{i}:{int(n)}" for i, n in enumerate(per_hour) if n]
        print("   by output hour (index:count):", " ".join(hrs) if hrs else "none")
    else:
        print("   no tp in the map: steepness test skipped (hm0 only)")
    top = np.argsort(np.nan_to_num(hmax, nan=-1))[::-1][:15]
    print("   top faces by hm0 max:", ", ".join(f"{i}:{hmax[i]:.2f}" for i in top))
    return out


def main():
    a, b = Path(sys.argv[1]), Path(sys.argv[2])
    label = sys.argv[3] if len(sys.argv) > 3 else "test"
    pa, pb = summary("production", a), summary(label, b)
    if pa and pb and "bad_faces" in pa and "bad_faces" in pb:
        both = pa["bad_faces"] & pb["bad_faces"]
        print(
            f"== spikes: production {int(pa['bad_faces'].sum())}, {label} {int(pb['bad_faces'].sum())}, "
            f"in both {int(both.sum())} (PATCH.md T3: B1 holds if the {label} count drops to ~0)"
        )


if __name__ == "__main__":
    main()
