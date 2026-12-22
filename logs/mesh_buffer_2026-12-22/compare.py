"""Do the buffered meshes slosh less? The base mesh against the test meshes, one table set. Read-only.

usage: python compare.py <label>=<run_dir> [<label>=<run_dir> ...]        (the first is the reference)

J = std of the 10-min 2nd difference of zs (face_jitter.py's statistic), here per 3 h window: hours 0-3 are the river
spin-up, hours 3-6 are the answer. noisy = J > 0.05 m, on faces wet at every map time of the window.
SAME WATER AREA: the meshes nest in one frame, so every spot has one face per mesh; the common tessellation is the
finest face at each spot. Shares there are AREA-weighted over spots wet in every mesh, so a mesh cannot look quieter
by having more small quiet faces.
"""

import re
import sys
from pathlib import Path

import netCDF4
import numpy as np
import xarray as xr

sys.path.insert(0, str(Path(__file__).parent))
from faces import Faces, pack  # noqa: E402

THR = (0.05, 0.1, 0.3)
WIN = {"hours 3-6 (the answer)": (3, 6), "hours 0-3 (river spin-up)": (0, 3)}
FIVE = ("south_amboy", "christina_wilmington", "noaa_burlington", "great_kills", "noaa_battery")
runs = [(a.split("=", 1)[0], Path(a.split("=", 1)[1])) for a in sys.argv[1:]]
labels = [k for k, _ in runs]


def grab(pat, text, cast=float):
    m = re.search(pat, text)
    return cast(m.group(1)) if m else float("nan")


def load(d):
    f = Faces(d / "sfincs.nc")
    with netCDF4.Dataset(d / "sfincs_subgrid.nc") as s:
        zmin, zmax, vol = (s[k][:].filled(np.nan) for k in ("z_zmin", "z_zmax", "z_volmax"))
    f.ground = zmax - vol / f.size**2
    with xr.open_dataset(d / "sfincs_map.nc") as mp:
        t = mp.time.values
        zs = mp.zs.values.astype(np.float32)
    h = (t - t[0]) / np.timedelta64(1, "h")
    step = max(1, int(round(1 / 6 / (h[1] - h[0]))))
    f.J, f.wet = {}, {}
    for w, (a, b) in WIN.items():
        z = zs[(h >= a - 1e-6) & (h <= b + 1e-6)][::step]
        wet = (f.mask > 0) & np.isfinite(z).all(axis=0) & (np.nanmin(np.where(np.isfinite(z), z, np.inf), axis=0) > zmin + 0.05)
        J = np.zeros(wet.size, np.float32)
        if len(z) > 3:
            J[wet] = np.diff(z[:, wet], 2, axis=0).std(axis=0)
        f.J[w], f.wet[w] = J, wet
    f.last = zs[-1]
    with xr.open_dataset(d / "sfincs.nc") as q:
        nb = q.mesh2d_face_faces.values
    f.nb = np.where(np.isfinite(nb) & (nb >= 0), nb, -1).astype(np.int64)
    log = (d / "sfincs.log").read_text(errors="replace")
    gate = (d / "gate_run.txt").read_text() if (d / "gate_run.txt").exists() else ""
    f.cost = dict(dt=grab(r"Average time step \(s\)\s*:\s*([\d.]+)", log), wall=grab(r"wall_s\s+([\d.]+)", gate),
                  threads=grab(r"threads\s+(\d+)", gate, int), host=grab(r"host\s+(\w+)", gate, str),
                  weir=grab(r"(\d+) structure u/v points found", log, int), hours=float(h[-1]))  # fmt: skip
    return f


F = [load(d) for _, d in runs]
ref = F[0]
for k, f in zip(labels, F):
    assert f.a == ref.a, f"{k}: another frame {f.a} != {ref.a}"


def table(title, head, rows):
    print(f"\n== {title}")
    w = [max(len(str(r[i])) for r in [head, *rows]) for i in range(len(head))]
    for r in [head, *rows]:
        print("  " + "  ".join(str(v).ljust(w[i]) if i == 0 else str(v).rjust(w[i]) for i, v in enumerate(r)))


# ── 1. size and cost ──────────────────────────────────────────────────────────────────────────────────────────
rows = []
for k, f in zip(labels, F):
    c, act = f.cost, f.mask > 0
    steps = c["hours"] * 3600 / c["dt"] if c["dt"] else float("nan")
    c["work"] = act.sum() * steps
    rows.append([k, f"{f.lev.size:,}", f"{f.lev.size / ref.lev.size - 1:+.1%}", f"{act.sum():,}", f"{(f.lev == 4).sum():,}",
                 c["dt"], c["wall"], f"{c['wall'] / ref.cost['wall'] - 1:+.0%}" if c["wall"] == c["wall"] else "-",
                 f"{c['work'] / ref.cost['work'] - 1:+.0%}" if c["work"] == c["work"] else "-", c["threads"], c["host"], c["weir"]])  # fmt: skip
table("size and cost (work = active faces x steps, free of node noise)",
      ["mesh", "faces", "vs ref", "active", "25 m faces", "avg dt s", "wall s", "wall vs ref", "work vs ref", "threads", "host", "weir u/v"], rows)  # fmt: skip

# ── the common tessellation ───────────────────────────────────────────────────────────────────────────────────
keys = []
for f in F:
    ok = np.ones(f.lev.size, bool)
    for g in F:
        if g is not f:
            ok &= g.container(f.lev, f.m, f.n) >= 0
    keys.append(pack(f.lev, f.m, f.n)[ok])
key = np.unique(np.concatenate(keys))
L, M, N = key >> 52, (key >> 26) & ((1 << 26) - 1), key & ((1 << 26) - 1)
area = (ref.a["dx"] / 2.0 ** (L - 1)) ** 2 / 1e6
at = [f.container(L, M, N) for f in F]
assert all((i >= 0).all() for i in at)
active = np.all([f.mask[i] > 0 for f, i in zip(F, at)], axis=0)
print(f"\ncommon tessellation: {key.size:,} cells; {area.sum():,.0f} km2 "
      f"(grid {ref.size.astype(float).dot(ref.size) / 1e6:,.0f}); active in every mesh {area[active].sum():,.0f} km2")  # fmt: skip
first = np.full(key.size, "same cells in every mesh", dtype=object)  # the first mesh that refined the spot
for k, f, i in reversed(list(zip(labels, F, at))[1:]):
    first[f.lev[i] > ref.lev[at[0]]] = f"refined by {k}"
zones = ["all common water", *sorted(set(first))]

for w in WIN:
    # ── 2. noisy share on each mesh's own faces, and on the same water ─────────────────────────────────────────
    table(f"{w}: each mesh's OWN always-wet faces", ["mesh", "wet faces", *[f"% J>{t}" for t in THR], f"km2 J>{THR[0]}"],
          [[k, f"{f.wet[w].sum():,}", *[f"{100 * (f.J[w][f.wet[w]] > t).mean():.3f}" for t in THR],
            f"{(f.size**2)[f.wet[w] & (f.J[w] > THR[0])].sum() / 1e6:.1f}"] for k, f in zip(labels, F)])  # fmt: skip
    wet = active & np.all([f.wet[w][i] for f, i in zip(F, at)], axis=0)
    rows = []
    for zn in zones:
        s = wet & ((first == zn) | (zn == zones[0]))
        for k, f, i in zip(labels, F, at):
            v = f.J[w][i[s]]
            rows.append([zn if k == labels[0] else "", k, f"{area[s].sum():.1f}",
                         *[f"{100 * area[s][v > t].sum() / max(area[s].sum(), 1e-9):.3f}" for t in THR]])  # fmt: skip
    table(f"{w}: the SAME water area, area-weighted", ["zone", "mesh", "km2", *[f"% J>{t}" for t in THR]], rows)

    # ── 3. is the new edge quiet? fine side of every wet 'finer | coarser' jump ────────────────────────────────
    rows = []
    for k, f, in zip(labels, F):
        c = f.nb
        cz = (c >= 0) & (f.lev[np.maximum(c, 0)] < f.lev[:, None])
        fine = np.flatnonzero(cz.any(axis=1) & (f.mask > 0))
        cz, cc = cz[fine], np.maximum(c[fine], 0)
        keep = f.wet[w][fine] | (cz & f.wet[w][cc]).any(axis=1)
        fine, cz, cc = fine[keep], cz[keep], cc[keep]
        noisy = (f.J[w][fine] > THR[0]) | (cz & (f.J[w][cc] > THR[0])).any(axis=1)
        step = np.where(cz, np.abs(f.ground[fine][:, None] - f.ground[cc]), 0).max(axis=1)
        base = ref.container(f.lev[fine], f.m[fine], f.n[fine])
        new = (base >= 0) & (ref.lev[np.maximum(base, 0)] < f.lev[fine])
        for nm, s in (("edge the reference has too", ~new), ("NEW edge (the buffer's)", new)):
            if s.any():
                r = [f"{100 * noisy[s & q].mean():.1f}" if (s & q).any() else "-" for q in (step < 1, (step >= 1) & (step < 3), step >= 3)]
                rows.append([k, nm, f"{s.sum():,}", f"{noisy[s].sum():,}", f"{100 * noisy[s].mean():.2f}", *r])
    table(f"{w}: wet resolution-jump faces, noisy if either side J > {THR[0]}",
          ["mesh", "edge", "faces", "noisy", "%", "% step<1 m", "% 1-3 m", "% >=3 m"], rows)  # fmt: skip

# ── 4. what the buffer's faces are ────────────────────────────────────────────────────────────────────────────
w = next(iter(WIN))
rows = []
for k, f in list(zip(labels, F))[1:]:
    b = ref.container(f.lev, f.m, f.n)
    add = (b >= 0) & (ref.lev[np.maximum(b, 0)] < f.lev) & (f.mask > 0)
    rows.append([k, f"{add.sum():,}", f"{(add & f.wet[w]).sum():,}", f"{(add & (f.ground < 0)).sum():,}", f"{(add & (f.ground >= 0)).sum():,}"])
if rows:
    table("active faces the buffer made", ["mesh", "all", "always wet h3-6", "mean ground < 0 m", ">= 0 m"], rows)
    rows = []
    s = active & np.all([f.wet[w][i] for f, i in zip(F, at)], axis=0)
    for k, f, i in list(zip(labels, F, at))[1:]:
        dz = np.abs(f.last[i[s]] - ref.last[at[0][s]])
        rows.append([k, *[f"{v:.4f}" for v in (*np.percentile(dz, [50, 90, 99]), dz.max())], f"{np.mean(f.last[i[s]] - ref.last[at[0][s]]):+.4f}"])
    table("|level - reference| at the last map time on the same water [m]", ["mesh", "p50", "p90", "p99", "max", "mean signed"], rows)

# ── 5. gauges, 60 s series ────────────────────────────────────────────────────────────────────────────────────
G = {w: {} for w in WIN}
for k, (_, d) in zip(labels, runs):
    with xr.open_dataset(d / "sfincs_his.nc") as hs:
        t = hs.time.values
        h = (t - t[0]) / np.timedelta64(1, "h")
        dt = (h[1] - h[0]) * 3600
        nw = int(round(1800 / dt)) | 1
        for j, nm in enumerate(hs.station_name.values):
            z = hs.point_zs.values[:, j].astype(float)
            if not np.isfinite(z).all():
                continue
            hp = z - np.convolve(z, np.ones(nw) / nw, mode="same")
            for w, (a, b) in WIN.items():
                q = (h >= max(a, 0.25)) & (h <= min(b, h[-1] - 0.25))  # the running mean needs 15 min each side
                late = z[(h >= a) & (h <= b)][:: int(round(600 / dt))]
                G[w].setdefault(nm.decode().strip(), {})[k] = (np.diff(late, 2).std(), np.sqrt((hp[q] ** 2).mean()))
fmt = lambda v: f"{v[0]:.3f} / {v[1]:.3f}"  # noqa: E731
for w in WIN:
    full = {g: v for g, v in G[w].items() if len(v) == len(labels)}
    if not full:
        continue
    five = [g for g in full if any(s in g for s in FIVE)]
    rest = sorted((g for g in full if g not in five), key=lambda g: -max(v[0] for v in full[g].values()))[:8]
    rows = [[g, *[fmt(full[g][k]) for k in labels]] for g in five + rest]
    rows.append([f"median of {len(full)}", *[fmt(np.median([full[g][k] for g in full], axis=0)) for k in labels]])
    table(f"gauges, {w}: J10 [m] / rms of zs minus its 30-min mean [m]; the five, then the 8 noisiest others",
          ["gauge", *labels], rows)  # fmt: skip
