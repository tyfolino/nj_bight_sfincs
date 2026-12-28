"""Schuylkill level above and below Fairmount Dam every 6 h, against the USGS gauge 150 ft above it (01474500, zero 4.54 ft NAVD88). usage: read_dam.py name=dir ..."""
import sys
from pathlib import Path
import netCDF4, numpy as np
from pyproj import Transformer
sys.path.insert(0, "/cache/home/tpj8/nj_bight_sfincs/logs/mesh_buffer_2026-12-22")
from faces import Faces
T = Transformer.from_crs(4326, 32618, always_xy=True); SPOT = {"pool 0.3 km above": (-75.1865, 39.9705), "below the dam": (-75.1815, 39.9640)}
L = [l.split("\t") for l in (Path(__file__).parent / "src/iv_sandy.rdb").read_text().splitlines() if l and l[0] != "#"]; s = next(i for i, c in enumerate(L[0]) if c.endswith("_00065"))
t0 = np.datetime64("2012-10-28T00:00"); off = {"EDT": 4, "EST": 5}; O = []
for r in L[2:]:
    try: O.append(((np.datetime64(r[2].replace(" ", "T")) - t0) / np.timedelta64(1, "h") + off[r[3]], (float(r[s]) + 4.54) * .3048))
    except (ValueError, IndexError): pass
O = np.array(O); H = list(range(0, 73, 6)); print("hours since 10-28 00:00 UTC", H); print("USGS pool level   ", np.round(np.interp(H, O[:, 0], O[:, 1]), 2).tolist())
for a in sys.argv[1:]:
    k, d = a.split("=", 1); F = Faces(d + "/sfincs.nc"); z = netCDF4.Dataset(d + "/sfincs_subgrid.nc")["z_zmin"][:].filled(np.nan)
    with netCDF4.Dataset(d + "/sfincs_map.nc") as m:
        for n, p in SPOT.items():
            x, y = T.transform(*p); w = int(np.argmin(np.where((F.mask > 0) & (z < -2), np.hypot(F.x - x, F.y - y), 1e12))); print(f"{k:6s} {n:18s}", [round(float(m["zs"][i, w]), 2) for i in H])
