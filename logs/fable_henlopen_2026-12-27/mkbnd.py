"""Two edited copies of the boundary file (new files here, the original is not touched):
 bnd_no55.nc    : support point 55 (inside the bay, -75.107 38.809) removed
 bnd_infill.nc  : 55 removed AND 6 points added on the straight line from point 216 (cape) to point 56, levels linear between the two series."""
import numpy as np, xarray as xr
src = "/scratch/tpj8/rebuild_nj30_2026-12-22/t2012/sfincs_netbndbzsbzifile.nc"; ds = xr.open_dataset(src).load()
keep = np.array([i for i in range(ds.sizes["stations"]) if i != 55]); a = ds.isel(stations=keep); a.to_netcdf("bnd_no55.nc")
x, y, zs = ds["x"].values, ds["y"].values, ds["zs"].values; f = np.arange(1, 7) / 7.0
nx, ny = x[216] + f * (x[56] - x[216]), y[216] + f * (y[56] - y[216]); nz = zs[:, [216]] * (1 - f)[None] + zs[:, [56]] * f[None]
b = xr.Dataset({"zs": (("time", "stations"), np.concatenate([a["zs"].values, nz], 1))}, coords={"time": a["time"], "stations": np.arange(len(keep) + 6), "x": ("stations", np.concatenate([a["x"].values, nx])), "y": ("stations", np.concatenate([a["y"].values, ny])), "spatial_ref": ds["spatial_ref"]})
b["zs"].attrs = ds["zs"].attrs; b.to_netcdf("bnd_infill.nc", encoding={"time": ds["time"].encoding and {"units": "minutes since 2012-10-28", "dtype": "float64"}})
print("no55", a.sizes, "infill", b.sizes, "new points every %.0f m" % (np.hypot(x[56] - x[216], y[56] - y[216]) / 7))
