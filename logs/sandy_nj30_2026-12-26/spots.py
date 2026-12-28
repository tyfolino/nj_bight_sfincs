"""Two review claims, read on the Sandy runs: the Cape Henlopen level hole (C1) and the Schuylkill above Fairmount Dam (C2)."""
import sys
import netCDF4, numpy as np
from pyproj import Transformer
sys.path.insert(0, "logs/mesh_buffer_2026-12-22")
from faces import Faces
T = Transformer.from_crs(4326, 26918, always_xy=True)
A = "/p4-nowaves+river-iv+struct-registry2012"
RUN = {"run3": "experiments/nj3r_bed2012c" + A, "nj30": "/scratch/tpj8/sandy_nj30_2026-12-26" + A}
SPOT = {"Cape Henlopen, 600 m": (-75.0898, 38.8025, 600), "same, 1.5-3 km ring": (-75.0898, 38.8025, 3000),
        "Schuylkill 0.3 km above dam": (-75.1865, 39.9705, 200), "Schuylkill below dam": (-75.1815, 39.9640, 200)}
for k, d in RUN.items():
    F = Faces(d + "/sfincs.nc")
    with netCDF4.Dataset(d + "/sfincs_map.nc") as m:
        zs = m["zs"]; nt = zs.shape[0]; it = np.unique(np.linspace(1, nt - 1, 13).astype(int))
        lev = np.stack([np.ma.filled(zs[int(i)], np.nan).ravel() for i in it])
        pk = np.nanmax(np.ma.filled(m["zsmax"][:], np.nan), axis=0)
    print(f"\n{k}: {nt} map times, shown {it.tolist()}")
    for s, (lon, lat, r) in SPOT.items():
        x, y = T.transform(lon, lat); q = np.hypot(F.x - x, F.y - y)
        w = np.flatnonzero((q < r) & (q >= (1500 if "ring" in s else 0)) & (F.mask > 0) & np.isfinite(pk))
        if not w.size: print(f"  {s}: no wet cells"); continue
        L = lev[:, w]
        print(f"  {s}: {w.size} wet cells, peak median {np.median(pk[w]):.2f} max {pk[w].max():.2f}")
        print("     median", np.round(np.nanmedian(L, 1), 2).tolist()); print("     min   ", np.round(np.nanmin(L, 1), 2).tolist())
