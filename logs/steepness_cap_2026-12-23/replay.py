"""Stage a ONE-CALL replay: start the engine at hour H from the water level the wave solver used in a finished run (its stored `zsm`), run 2 minutes.
Every SnapWave call starts cold (no warm start), so the call depends only on depth, wind and boundary: the replay should give the same hm0. check = compare with the original.
    python replay.py stage SRC_RUN MAP_RUN HOUR DST [KEY=VALUE ...] | check MAP_RUN HOUR DST"""
import os, subprocess, sys, netCDF4 as nc, numpy as np
from pathlib import Path
def idx(d, h):
    u = d["time"].units.split("since ")[1].strip().replace(" ", "T")[:19]; hr = (d["time"][:].astype("f8") + (np.datetime64(u) - np.datetime64("2012-10-28T00:00:00")) / np.timedelta64(1, "s")) / 3600
    i = int(np.argmin(abs(hr - h))); assert abs(hr[i] - h) < .02, hr; return i
def op(p): d = nc.Dataset(str(p) + "/sfincs_map.nc"); d.set_auto_mask(False); return d
if sys.argv[1] == "stage":
    src, mp, h, dst = sys.argv[2], sys.argv[3], int(sys.argv[4]), Path(sys.argv[5]); from nj_sfincs.restart import inp_set
    subprocess.run([sys.executable, "scripts/engine_gate.py", "make", src, str(dst), "--hours", "1"], check=True); d = op(mp); i = idx(d, h); z = d["zsm"][i, :].astype("f4"); m = d["msk"][:] > 0
    z = np.where(np.isfinite(z) & (z > -90), z, -9999).astype("<f4"); z[m].tofile(dst / "replay_ini.bin"); t0 = np.datetime64("2012-10-28T00:00:00") + np.timedelta64(h, "h"); f = lambda t: str(t).replace("-", "").replace("T", " ").replace(":", "")
    v = dict(tstart=f(t0), tstop=f(t0 + np.timedelta64(120, "s")), tspinup="0.0", inifile="replay_ini.bin", dtmapout="60.0", dtmaxout="120", dthisout="60.0"); v.update(a.replace("_T_", " ").split("=", 1) for a in sys.argv[6:])
    q = dst / "sfincs.inp"; t = q.read_text()
    t = inp_set(t, v)
    t = "\n".join(l for l in t.splitlines() if l.split("=")[0].strip() != "rstfile") + "\n"; n = dst / "sfincs.inp.new"; n.write_text(t); os.replace(n, q); print(dst.name, "wet", int((z[m] > -90).sum()), "of", int(m.sum()))
else:
    a, h, b = op(sys.argv[2]), int(sys.argv[3]), op(sys.argv[4]); i = idx(a, h); f = lambda d, v, k: d[v][k, :].astype("f8")
    for k in range(b["hm0"].shape[0]):
        x, y = f(a, "hm0", i), f(b, "hm0", k); g = (abs(x) < 1e3) & (abs(y) < 1e3); dd = abs(f(a, "snapwavedepth", i) - f(b, "snapwavedepth", k))[g]; e = abs(x - y)[g]
        print(f"out {k}: faces > 11 m original {(x[g] > 11).sum()} replay {(y[g] > 11).sum()} | max {x[g].max():.2f} / {y[g].max():.2f} | |dhm0| p50 {np.median(e):.4f} p99 {np.percentile(e, 99):.3f} max {e.max():.2f} | |ddepth| p99 {np.percentile(dd, 99):.4f} max {dd.max():.3f}")
