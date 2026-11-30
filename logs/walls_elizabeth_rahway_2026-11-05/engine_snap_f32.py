"""Exact (float32) reproduction of SFINCS v2.3.3 read_structure_file + find_uv_points_intersected_by_polyline.
Usage: engine_snap.py <rundir> <weirfile> [<weirfile> ...]   -> per file: engine count, old-emulator count, diff."""
import sys, json
import numpy as np, netCDF4
sys.path.insert(0, '/cache/home/tpj8/nj_bight_sfincs/logs/refreeze_2026-10-06/structures')
from weir_on_mesh import read_weir, uv_links, snap
f4 = np.float32
d = sys.argv[1]
nc = netCDF4.Dataset(f'{d}/sfincs.nc')
g = {k: np.asarray(nc[k][:]) for k in ['n', 'm', 'level', 'mask', 'mu', 'mu1', 'mu2', 'nu', 'nu1', 'nu2', 'mesh2d_face_x', 'mesh2d_face_y']}
A = {k: nc.getncattr(k) for k in ['x0', 'y0', 'dx', 'dy', 'rotation', 'nmax', 'mmax', 'nr_levels']}
nc.close()
sg = netCDF4.Dataset(f'{d}/sfincs_subgrid.nc')
uv_zmin_raw = np.asarray(sg['uv_zmin'][:], dtype=f4); z_zmin = np.asarray(sg['z_zmin'][:], dtype=f4); sg.close()
nm, nmu, dirs = uv_links(g)
assert nm.size == uv_zmin_raw.size
active = g['mask'] > 0
act_uv = active[nm] & active[nmu]
uv_zmin = np.maximum(uv_zmin_raw, np.maximum(z_zmin[nm], z_zmin[nmu]))   # sfincs_subgrid.F90 l.360-390
# per-face slots (mu1, mu2, nu1, nu2) -> uv index
nf = g['n'].size
slot = -np.ones((nf, 4), np.int64)
mu, nu = g['mu'], g['nu']
okm = np.stack([g['mu1'] - 1 >= 0, (mu > 0) & (g['mu2'] - 1 >= 0), g['nu1'] - 1 >= 0, (nu > 0) & (g['nu2'] - 1 >= 0)], 1)
fi, si = np.nonzero(okm)          # row-major = uv order
slot[fi, si] = np.arange(fi.size)
# engine float32 geometry
x0, y0, dx, dy = f4(A['x0']), f4(A['y0']), f4(A['dx']), f4(A['dy'])
pi = f4(3.141592653589793)
rot = f4(f4(A['rotation']) * pi / f4(180))
cosr, sinr = f4(np.cos(rot)), f4(np.sin(rot))
nref = int(A['nr_levels'])
dxr = np.array([dx / f4(2 ** (i)) for i in range(nref)], f4); dyr = np.array([dy / f4(2 ** i) for i in range(nref)], f4)
lev = g['level'].astype(np.int64); n_ = g['n'].astype(np.int64); m_ = g['m'].astype(np.int64)
mm = (m_ - 0.5).astype(f4); nn = (n_ - 0.5).astype(f4)
xz = (x0 + cosr * mm * dxr[lev - 1]) - sinr * nn * dyr[lev - 1]
yz = (y0 + sinr * mm * dxr[lev - 1]) + cosr * nn * dyr[lev - 1]
print('max |xz-face_x|', float(np.abs(xz - g['mesh2d_face_x']).max()), '|yz-face_y|', float(np.abs(yz - g['mesh2d_face_y']).max()))
# lookup (level, n, m) -> face
nmaxq = int(A['nmax'])
key = lev * 10**12 + m_ * 10**6 + n_
order = np.argsort(key); skey = key[order]
def lookup(iref, ns, ms):
    k = iref * 10**12 + ms * 10**6 + ns
    j = np.searchsorted(skey, k); j = np.clip(j, 0, skey.size - 1)
    ok = skey[j] == k
    return order[j[ok]]
def direction(ax, ay, bx, by, cx, cy):
    val = (by - ay) * (cx - bx) - (bx - ax) * (cy - by)
    return np.where(val < f4(-1e-6), -1, np.where(val > f4(1e-6), 1, 0))
def cross(x11, y11, x12, y12, x21, y21, x22, y22):
    d1 = direction(x11, y11, x12, y12, x21, y21); d2 = direction(x11, y11, x12, y12, x22, y22)
    d3 = direction(x21, y21, x22, y22, x11, y11); d4 = direction(x21, y21, x22, y22, x12, y12)
    return (d1 != d2) & (d3 != d4), (d1, d2, d3, d4)
def find_uv(xp, yp):
    ind = {}
    touch = {}
    for ip in range(len(xp) - 1):
        xa, ya, xb, yb = xp[ip], yp[ip], xp[ip + 1], yp[ip + 1]
        xta = cosr * (xa - x0) + sinr * (ya - y0); yta = -sinr * (xa - x0) + cosr * (ya - y0)
        xtb = cosr * (xb - x0) + sinr * (yb - y0); ytb = -sinr * (xb - x0) + cosr * (yb - y0)
        for iref in range(nref, 0, -1):
            na = int(yta / dyr[iref - 1]) + 1; ma = int(xta / dxr[iref - 1]) + 1
            nb = int(ytb / dyr[iref - 1]) + 1; mb = int(xtb / dxr[iref - 1]) + 1
            NN, MM = np.meshgrid(np.arange(min(na, nb) - 1, max(na, nb) + 2), np.arange(min(ma, mb) - 1, max(ma, mb) + 2))
            faces = lookup(iref, NN.ravel(), MM.ravel())
            faces = faces[active[faces]]
            uvs = slot[faces].ravel(); uvs = uvs[uvs >= 0]; uvs = uvs[act_uv[uvs]]
            if uvs.size == 0: continue
            ok, ds = cross(xa, ya, xb, yb, xz[nm[uvs]], yz[nm[uvs]], xz[nmu[uvs]], yz[nmu[uvs]])
            for u, dd in zip(uvs[ok], np.stack(ds, 1)[ok]):
                ind[int(u)] = ip       # last segment wins (0-based here)
                if (dd == 0).any(): touch[int(u)] = tuple(int(v) for v in dd)
    return ind, touch
def engine(weirfile):
    istruc, height, info = {}, {}, {}
    for name, rows in read_weir(weirfile):
        xp, yp, zp = rows[:, 0].astype(f4), rows[:, 1].astype(f4), rows[:, 2].astype(f4)
        ind, touch = find_uv(xp, yp)
        for u, irow in ind.items():
            a, b = nm[u], nmu[u]; idir = dirs[u]
            iref = max(lev[a], lev[b]); dxs = dyr[iref - 1] if idir == 0 else dxr[iref - 1]
            half = f4(0.5) * dxs
            if lev[a] >= lev[b]:
                ang = rot if idir == 0 else f4(rot + f4(0.5) * pi); base = a
            else:
                ang = f4(rot - pi) if idir == 0 else f4(rot - f4(0.5) * pi); base = b
            xuv = xz[base] + half * f4(np.cos(ang)); yuv = yz[base] + half * f4(np.sin(ang))
            d1 = f4(np.sqrt((xuv - xp[irow]) ** 2 + (yuv - yp[irow]) ** 2)); d2 = f4(np.sqrt((xuv - xp[irow + 1]) ** 2 + (yuv - yp[irow + 1]) ** 2))
            w = d1 / (d1 + d2); h = zp[irow] * (f4(1) - w) + zp[irow + 1] * w
            height[u] = max(height.get(u, f4(-9999)), h); istruc[u] = 1
            info.setdefault(u, []).append((name, irow, float(h), touch.get(u)))
    kept = {u for u in istruc if height[u] > uv_zmin[u]}
    return kept, height, info
fx, fy = g['mesh2d_face_x'], g['mesh2d_face_y']
out = {}
for wf in sys.argv[2:]:
    kept, height, info = engine(wf)
    # old emulator (s5 / weir_on_mesh): f8 centres, strict crossing, raw uv_zmin, union of per-line kept
    okept = {}
    for name, rows in read_weir(wf):
        h, k = snap(rows, fx, fy, active, nm, nmu, uv_zmin_raw.astype('f8')); okept.update(k)
    extra = sorted(kept - set(okept)); miss = sorted(set(okept) - kept)
    print(wf.split('/')[-1], 'ENGINE', len(kept), 'OLD-EMULATOR', len(okept), 'extra', len(extra), 'missing', len(miss))
    for tag, lst in (('extra', extra), ('missing', miss)):
        for u in lst:
            a, b = nm[u], nmu[u]
            print(f'  {tag} uv={u} dir={"u" if dirs[u]==0 else "v"} faces {a}(lev{lev[a]}) -> {b}(lev{lev[b]}) '
                  f'mid=({0.5*(fx[a]+fx[b]):.1f},{0.5*(fy[a]+fy[b]):.1f}) crest={(float(height[u]) if u in height else float('nan')):.3f} oldcrest={okept.get(u, float('nan')):.3f} '
                  f'uv_zmin_raw={uv_zmin_raw[u]:.3f} uv_zmin_eng={uv_zmin[u]:.3f} z_zmin=({z_zmin[a]:.3f},{z_zmin[b]:.3f}) hits={info.get(u)}')
    out[wf] = {'engine': sorted(kept), 'old': sorted(okept), 'extra': extra, 'missing': miss}
    np.savez(wf.split('/')[-1] + '.crests.npz', eu=np.array(sorted(kept)), eh=np.array([float(height[u]) for u in sorted(kept)]), ou=np.array(sorted(okept)), oh=np.array([okept[u] for u in sorted(okept)]))
json.dump({k: {kk: [int(x) for x in vv] for kk, vv in v.items()} for k, v in out.items()},
          open('engine_snap_' + d.rstrip('/').split('/')[-1] + '.json', 'w'))
