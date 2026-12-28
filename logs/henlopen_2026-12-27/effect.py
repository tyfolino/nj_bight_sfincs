"""How far the jet reaches: level difference (variant - base) over the lower bay, by distance from the patch. usage: effect.py BASE VARIANT..."""
import sys
import netCDF4, numpy as np
from pyproj import Transformer
sys.path.insert(0, "/cache/home/tpj8/nj_bight_sfincs/logs/mesh_buffer_2026-12-22")
from faces import Faces
R = "/scratch/tpj8/henlopen_2026-12-27/"; X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0898, 38.8025)
F = Faces(R + sys.argv[1] + "/sfincs.nc"); a = np.flatnonzero(F.mask > 0); d = np.hypot(F.x[a] - X, F.y[a] - Y)
z = netCDF4.Dataset(R + sys.argv[1] + "/sfincs_subgrid.nc")["z_zmin"][:].filled(np.nan)[a]
def rd(n, v, i): 
    with netCDF4.Dataset(R + n + "/sfincs_map.nc") as m: return np.ma.filled(m[v][i], np.nan)[a]
gx = {"Lewes": (-75.1193, 38.7828), "Cape May": (-74.9600, 38.9683), "Brandywine": (-75.1130, 38.9870), "Ship John": (-75.3767, 39.3054 - .02)}
G = {k: a_i for k, (lo, la) in gx.items() for a_i in [int(np.argmin(np.where(z < -1.5, np.hypot(F.x[a] - Transformer.from_crs(4326, 32618, always_xy=True).transform(lo, la)[0], F.y[a] - Transformer.from_crs(4326, 32618, always_xy=True).transform(lo, la)[1]), 1e9)))]}
for n in sys.argv[2:]:
    nt = netCDF4.Dataset(R + n + "/sfincs_map.nc")["zs"].shape[0]; T = [i for i in (12, 18, 24, 30, 36) if i < nt]
    D = np.stack([rd(n, "zs", i) - rd(sys.argv[1], "zs", i) for i in T]); wet = (rd(sys.argv[1], "zs", T[-1]) - z > 0.3); print(f"{n} - {sys.argv[1]}, hours {[round(i/6,1) for i in T]}")
    for lo, hi in ((0, 700), (700, 2000), (2000, 5000), (5000, 15000), (15000, 80000)):
        q = wet & (d >= lo) & (d < hi); x = np.abs(D[:, q]); print(f"  {lo/1000:4.1f}-{hi/1000:4.1f} km: |change| median {np.nanmedian(x):.3f}  p99 {np.nanpercentile(x, 99):.3f}  max {np.nanmax(x):.2f} m")
    print("  gauges [m]:", {k: np.round(D[:, i], 3).tolist() for k, i in G.items()})
