"""What single bank-to-bank depth passes the same flow as a real tidal channel, by width? (survey pixels of
logs/bed_leftovers_2026-12-21/tidal_depth.py, 10 m; seconds)

R5 paints ONE depth from bank to bank, so the mid-channel depth is too deep a reference and the flats too shallow. Each surveyed
pixel sits at a relative distance from the bank (0 = bank, 1 = mid-channel). Per 3 km tile and width class: average the depth in 5
equal bank-to-middle bins (each bin counts once, whatever the survey's cover), then take the depth d of a rectangle with the
same conveyance, mean(h^5/3), h = water depth at mid-tide (0.9 m above MLLW). Tiles need all 5 bins. Undredged = not eHydro.
"""
import numpy as np

D = np.load("/scratch/tpj8/chart_rule_2026-12-21/tidal_depth.npy")
x, y, sv, z, zd, wd, ds, eh = D.T
MID = 0.9
rel = np.clip(ds / (wd / 2), 0, 0.999)
tile = (x // 3000).astype("i8") * 100000 + (y // 3000).astype("i8")
for tag, base in (("undredged", eh == 0), ("all surveys", eh >= 0)):
    print(tag)
    for lo, hi in ((25, 50), (50, 100), (100, 200), (200, 400), (400, 1e4)):
        m = base & (wd >= lo) & (wd < hi)
        d_eq, d_mean, d_mid = [], [], []
        for t in np.unique(tile[m]):
            k = m & (tile == t)
            b = (rel[k] * 5).astype(int)
            n = np.bincount(b, minlength=5)
            if (n < 5).any():
                continue
            h = np.maximum(sv[k] + MID, 0)
            q = np.bincount(b, h ** (5 / 3), 5) / n
            d_eq.append(q.mean() ** 0.6 - MID)
            d_mean.append((np.bincount(b, sv[k], 5) / n).mean())
            d_mid.append((np.bincount(b, sv[k], 5) / n)[4])
        if len(d_eq) > 3:
            p = lambda v: np.percentile(v, (25, 50, 75)).round(1)
            print(f"  width {lo:3.0f}-{hi:5.0f} m, {len(d_eq):3d} tiles | same-flow depth below MLLW p25/50/75 {p(d_eq)} | plain mean {p(d_mean)} | mid-channel {p(d_mid)}")
        else:
            print(f"  width {lo:3.0f}-{hi:5.0f} m: {len(d_eq)} tiles, too few")
