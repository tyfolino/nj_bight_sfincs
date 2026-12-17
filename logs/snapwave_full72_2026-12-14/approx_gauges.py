"""Approximate p26 gauge errors of an UNSCORED run: premier's scored peak error + (run − premier) his peak Δ.
Checked on the scored null copies (approx vs their real rows). Read-only, light.
    python approx_gauges.py <premier dir> <test dir> <null dir> [...]"""
import sys
from pathlib import Path

import netCDF4 as nc
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
G = pd.read_csv(REPO / "data/validation_nj2/protocol_2026-11-30/gauges.csv")


def peaks(r):
    d = nc.Dataset(r + "/sfincs_his.nc")
    d.set_auto_mask(False)
    nm = ["".join(c.decode() for c in row).strip() for row in d["station_name"][:]]
    z = d["point_zs"][:]
    return dict(zip(nm, np.nanmax(np.where(np.abs(z) > 1e3, np.nan, z), 0)))


def scored(r):
    p = Path(r)
    m = pd.read_csv(p.parent / "metrics.csv", index_col=0)
    return m.loc[p.name]


P, T, nulls = sys.argv[1], sys.argv[2], sys.argv[3:]
pp, rp = peaks(P), scored(P)
peak_keys = G[G.error_key.str.startswith("peak_err_") & ~G.error_key.str.contains("prefail")]
e0 = np.array([rp[k] for k in peak_keys.error_key])
n = peak_keys.name.tolist()


def approx(r):
    q = peaks(r)
    return e0 + np.array([q[s] - pp[s] for s in n])


def rms(e):
    return float(np.sqrt(np.nanmean(e**2)))

print(f"gauges with a peak key (prefail excluded): {len(n)}")
print(f"premier scored  RMSE {rms(e0):.3f} bias {np.nanmean(e0):+.3f}")
for r in nulls:
    a, s = approx(r), np.array([scored(r)[k] for k in peak_keys.error_key])
    print(f"null {Path(r).name.split('+')[0]:18s} approx RMSE {rms(a):.3f} bias {np.nanmean(a):+.3f} | scored RMSE {rms(s):.3f} "
          f"bias {np.nanmean(s):+.3f} | approx−scored per gauge max {np.nanmax(np.abs(a - s)):.3f} m")
a = approx(T)
print(f"TEST {T}\n     approx RMSE {rms(a):.3f} bias {np.nanmean(a):+.3f}")
de = peak_keys.name.str.contains("delaware|lewes|cape_may|ship_john|brandywine|bivalve|greenwich|sluice|murderkill|philadelphia|newbold|burlington|marcus|christina|new_castle|reedy|salem|maurice|cohansey|dennis|stow", regex=True).values
print(f"Delaware + Cape May (n {de.sum()}): premier RMSE {rms(e0[de]):.3f}  test approx {rms(a[de]):.3f}")
print(f"elsewhere (n {(~de).sum()}): premier RMSE {rms(e0[~de]):.3f}  test approx {rms(a[~de]):.3f}")
print("\nlargest changes (|err| premier → test approx):")
for i in np.argsort(-np.abs(a - e0))[:10]:
    print(f"  {n[i]:34s} {e0[i]:+.3f} → {a[i]:+.3f}")
