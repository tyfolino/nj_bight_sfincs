"""What deleting each scratch folder would really free: blocks of inodes whose every hard link lies inside it. Read-only."""
import os, sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path("/scratch/tpj8")
SPLIT = {"engine_gate", "nj_bight_sfincs", "experiments", "nj_bight_sfincs_data", "nj2", "nj3r", "nj3r_bed2012", "nj3r_bed2012b", "nj3r_bed2012c",
         "nj2w_bed2012", "nj2w_bed2026", "nj2w_bed2012_final", "nj2w_bed2026_final", "rebuild_nj30_2026-12-22"}
units = []
def expand(p):
    if p.name in SPLIT and p.is_dir() and not p.is_symlink():
        for q in p.iterdir(): expand(q)
    else: units.append(p)
for q in ROOT.iterdir(): expand(q)
def walk(u):
    out, new, stack = {}, 0, [u]
    while stack:
        d = stack.pop()
        try:
            if d.is_symlink(): continue
            if not d.is_dir(): 
                s = d.lstat(); out[s.st_ino] = [s.st_nlink, 1, s.st_blocks * 512]; new = max(new, s.st_mtime); continue
            for e in os.scandir(d):
                if e.is_symlink(): continue
                if e.is_dir(): stack.append(Path(e.path))
                else:
                    s = e.stat(follow_symlinks=False); r = out.setdefault(s.st_ino, [s.st_nlink, 0, s.st_blocks * 512]); r[1] += 1; new = max(new, s.st_mtime)
        except (PermissionError, FileNotFoundError): pass
    return u, out, new
import time
with ThreadPoolExecutor(32) as ex: res = list(ex.map(walk, units))
tot = {}
rows = []
for u, o, new in res:
    for i, (n, c, b) in o.items(): tot[i] = b
    rows.append((sum(b for n, c, b in o.values() if c >= n), sum(b for n, c, b in o.values()), new, str(u.relative_to(ROOT))))
print(f"total {sum(tot.values())/2**30:.0f} GiB in {len(tot):,} files")
print("frees_GiB  holds_GiB  newest      folder")
for f, h, new, n in sorted(rows, reverse=True)[:75]: print(f"{f/2**30:8.1f}  {h/2**30:8.1f}  {time.strftime('%Y-%m-%d', time.localtime(new))}  {n}")
