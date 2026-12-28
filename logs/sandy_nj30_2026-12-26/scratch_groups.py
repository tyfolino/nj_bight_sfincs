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

E="nj_bight_sfincs/experiments/"; G="engine_gate/"
GROUPS={"A run 1 (nj3r_bed2012 + its tables)":[E+"nj3r_bed2012",E+"nj3r/_subgrid_nj3r_2012"],
"B old wave cuts: steepness_cap + wave_storm":[G+"steepness_cap_2026-12-23",G+"wave_storm_2026-12-23"],
"C creek + river + wave_test + mesh_buffer tests":[G+"creek_mesh_2026-12-23",G+"river_test_2026-12-22",G+"wave_test_2026-12-22",G+"mesh_buffer_2026-12-22"],
"C2 river_test + creek_mesh only":[G+"creek_mesh_2026-12-23",G+"river_test_2026-12-22"],
"D run 2 waves-off alone":[E+"nj3r_bed2012b/p4-nowaves+river-iv+struct-registry2012"],
"E all nj3r_bed2012b + its tables":[E+"nj3r_bed2012b",E+"nj3r/_subgrid_nj3r_2012b"],
"F _retired folders":[E+"nj2w_bed2026/_retired",E+"nj2w_bed2012/_retired",E+"nj2w_bed2012_final/_retired"],
"G rebuild audit mesh copy":["rebuild_nj30_2026-12-22/audit"],
"A+F":[E+"nj3r_bed2012",E+"nj3r/_subgrid_nj3r_2012",E+"nj2w_bed2026/_retired",E+"nj2w_bed2012/_retired",E+"nj2w_bed2012_final/_retired"],
"A+C2":[E+"nj3r_bed2012",E+"nj3r/_subgrid_nj3r_2012",G+"creek_mesh_2026-12-23",G+"river_test_2026-12-22"]}
paths=sorted({p for v in GROUPS.values() for p in v}); subs=[]
for p in paths: subs+= [(p,c) for c in (ROOT/p).iterdir()]
with ThreadPoolExecutor(48) as ex: res=list(ex.map(lambda t:(t[0],walk(t[1])[1]),subs))
for k,v in GROUPS.items():
    m={}
    for p,o in res:
        if p in v:
            for i,(n,c,b) in o.items(): r=m.setdefault(i,[n,0,b]); r[1]+=c
    print(f"{sum(b for n,c,b in m.values() if c>=n)/2**30:7.1f} GiB freed  {k}")
