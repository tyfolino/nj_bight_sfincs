"""Which of b100's extra 25 m cells cost what? By mean ground (cells) and by depth (time step). Read-only, ~40 s."""
import nj_sfincs  # noqa: F401
import netCDF4 as nc
import numpy as np

S = "/scratch/tpj8/engine_gate/mesh_buffer_2026-12-22"


def load(d):
    g = nc.Dataset(f"{S}/{d}/sfincs.nc")
    s = nc.Dataset(f"{S}/{d}/sfincs_subgrid.nc")
    for q in (g, s):
        q.set_auto_mask(False)
    r = {k: np.asarray(g[k][:]) for k in ("level", "n", "m", "mask")}
    zmin, zmax, vol = (np.asarray(s[k][:]) for k in ("z_zmin", "z_zmax", "z_volmax"))
    dx = 200 / 2.0 ** (r["level"] - 1)
    r |= dict(dx=dx, zmin=zmin, mean=zmax - vol / dx**2, x=np.asarray(g["mesh2d_face_x"][:]), y=np.asarray(g["mesh2d_face_y"][:]))
    return r


b, a = load("base"), load("b100")
key = lambda r: r["level"].astype("i8") * 10**10 + r["n"].astype("i8") * 10**5 + r["m"]
new = ~np.isin(key(a), key(b)) & (a["mask"] > 0)
print("b100 cells the base lacks:", new.sum(), "| each replaces 1/4 of a 50 m cell, so net extra =", round(new.sum() * 0.75))
for t in (-1, 0, 0.5, 1, 2, 3, 5):
    print(f"  mean ground below {t:+.1f} m: {(new & (a['mean'] < t)).sum():8,d}  net extra {(new & (a['mean'] < t)).sum() * 0.75 / len(b['level']) * 100:4.1f} % of the base mesh")
for nm, r, sel in (("base", b, b["mask"] > 0), ("b100", a, a["mask"] > 0), ("b100 new cells", a, new)):
    dt = r["dx"] / np.sqrt(9.81 * np.maximum(0.5 - r["zmin"], 0.1))
    dt[~sel] = 9
    o = np.argsort(dt)[:5]
    print(nm, "smallest dx/sqrt(gh):", [(round(float(dt[i]), 2), f"{r['dx'][i]:g} m", round(float(r["zmin"][i]), 1), int(r["x"][i]), int(r["y"][i])) for i in o])
    print("   cells under 1.35 / 1.45 / 1.55 / 1.65 s:", [int((dt < q).sum()) for q in (1.35, 1.45, 1.55, 1.65)])
for lim in (12, 15, 18, 20, 22, 25):
    print(f"  new cells with lowest bed deeper than {lim} m: {(new & (a['zmin'] < -lim)).sum():,d}")
