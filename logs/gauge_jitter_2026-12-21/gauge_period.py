"""Period and size of the fast wobble at each gauge, from a 60 s his file. Read-only.
usage: python gauge_period.py <dir_with_sfincs_his.nc>"""
import sys, numpy as np, xarray as xr
h = xr.open_dataset(f"{sys.argv[1]}/sfincs_his.nc")
zs = h.point_zs.values.astype(float); t = h.time.values
dt = float((t[1] - t[0]) / np.timedelta64(1, "s"))
names = [x.decode().strip() for x in h.station_name.values]
w = int(round(1800 / dt)) | 1           # 30-min running mean = the tide + surge
ker = np.ones(w) / w
print(f"his every {dt:.0f} s, {len(t)} times; high-pass = zs - {w * dt / 60:.0f}-min running mean")
print(f"{'station':32s} {'hp_rms':>7s} {'J10':>6s} {'J1':>6s} {'peak period':>12s} {'2nd':>8s}")
rows = []
for i, n in enumerate(names):
    z = zs[:, i]
    if not np.all(np.isfinite(z)):
        continue
    hp = (z - np.convolve(z, ker, mode="same"))[w:-w]
    s = int(round(600 / dt))
    J10 = np.std(np.diff(z[::s], 2)); J1 = np.std(np.diff(z, 2))
    f = np.fft.rfftfreq(hp.size, dt); P = np.abs(np.fft.rfft(hp * np.hanning(hp.size))) ** 2
    o = np.argsort(P[1:])[::-1] + 1
    rows.append((J10, n, np.sqrt(np.mean(hp ** 2)), J1, 1 / f[o[0]] / 60, 1 / f[o[1]] / 60))
for J10, n, r, J1, p1, p2 in sorted(rows, reverse=True):
    print(f"{n[:32]:32s} {r:7.3f} {J10:6.3f} {J1:6.3f} {p1:9.1f} min {p2:5.1f} min")
