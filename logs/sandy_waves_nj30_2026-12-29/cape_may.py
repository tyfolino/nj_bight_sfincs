"""Delaware Bay mouth, 2.1.0 against 3.0: highest wave per hour, and the Cape May / Philadelphia water level around the peak, waves on - off."""
import sys, numpy as np, netCDF4 as nc
from concurrent.futures import ProcessPoolExecutor
from pyproj import Transformer
T = "+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"; T0 = np.datetime64("2012-10-28T00:00:00")
R = {"3.0": ("experiments/nj30_bed2012/p4-premier+river-iv+struct-registry2012", "experiments/nj30_bed2012/p4-nowaves+river-iv+struct-registry2012"), "2.1.0": ("experiments/nj2w_bed2012_final/p4-premier" + T, "experiments/nj2w_bed2012_final/p4-nowaves" + T)}
def hrs(v): u = v.units.split("since ")[1].strip().replace(" ", "T")[:19]; return (np.asarray(v[:], "f8") + (np.datetime64(u) - T0) / np.timedelta64(1, "s")) / 3600
def waves(k):
    p = R[k][0]
    with nc.Dataset(p + "/sfincs.nc") as d: x, y = np.asarray(d["mesh2d_face_x"][:]), np.asarray(d["mesh2d_face_y"][:])
    lon, lat = Transformer.from_crs(32618, 4326, always_xy=True).transform(x, y); de = np.flatnonzero((lon < -74.6) & (lat > 38.6) & (lat < 39.6)); a, b = de.min(), de.max() + 1; m = np.zeros(b - a, bool); m[de - a] = True; s = []
    with nc.Dataset(p + "/sfincs_map.nc") as d:
        for i, h in enumerate(hrs(d["time"])):
            if not 38 <= h <= 54: continue
            v = np.ma.filled(d["hm0"][i, a:b].astype(float), np.nan); v = np.where(np.abs(v) > 9e3, np.nan, v)[m]; s.append(f"{h:.0f}:{np.nanmax(v):.1f}({int((v > 8).sum())},{int((v > 11).sum())})")
    return k + " hour:highest hm0 (cells > 8 m, > 11 m)  " + " ".join(s)
def gauge(k):
    o = []
    s = {}
    for w, p in zip(("on", "off"), R[k]):
        with nc.Dataset(p + "/sfincs_his.nc") as d:
            n = [str(q).strip() for q in nc.chartostring(d["station_name"][:])]; t = hrs(d["time"]); s[w] = (t, {g: np.ma.filled(d["point_zs"][:, [i for i, q in enumerate(n) if g in q][0]].astype(float), np.nan) for g in ("cape_may", "lewes", "philadelphia")})
    for g in ("cape_may", "lewes", "philadelphia"):
        t, a, b = s["on"][0], s["on"][1][g], np.interp(s["on"][0], s["off"][0], s["off"][1][g]); h = np.arange(38, 60, 1.0); i, j = np.nanargmax(a), np.nanargmax(b)
        o.append(f"{k} {g}: peak on {a[i]:.2f} at {t[i]:.2f} h, off {b[j]:.2f} at {t[j]:.2f} h; above 0.1 m below its peak for {60 * (np.nansum(a > a[i] - .1)) * np.median(np.diff(t)):.0f} min | on-off hourly mean: " + " ".join(f"{q:.0f}:{np.nanmean((a - b)[(t >= q - .5) & (t < q + .5)]):+.2f}" for q in h))
    return "\n".join(o)
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex: r = [*ex.map(waves, R), *ex.map(gauge, R)]
    print("\n".join(r))
