"""Save the small files of the old nj3r_bed2012b set, prove the copies, and work out what deleting it frees. Deletes nothing."""
import hashlib, os, shutil, subprocess, sys
from collections import Counter, defaultdict
from pathlib import Path
X = Path("/scratch/tpj8/nj_bight_sfincs/experiments"); S = [X / "nj3r_bed2012b", X / "nj3r/_subgrid_nj3r_2012b"]; K = Path("logs/scratch_cleanup_2026-12-28"); R = K / "records"
F = [p for s in S for p in s.rglob("*") if p.is_file() and not p.is_symlink()]; st = {p: p.stat() for p in F}; ino = Counter(v.st_ino for v in st.values()); one = {v.st_ino: v for v in st.values()}
(K / "manifest.txt").write_text("".join(f"{v.st_size:>13} links {v.st_nlink:>3} {int(v.st_mtime)} {p.relative_to(X)}\n" for p, v in sorted(st.items())))
free = sum(v.st_size for i, v in one.items() if v.st_nlink == ino[i]); shared = {i: v for i, v in one.items() if v.st_nlink > ino[i]}
print("files", len(F), "| deleting frees %.1f GB; shared with other folders, stays: %.1f GB" % (free / 1e9, sum(v.st_size for v in shared.values()) / 1e9))
keep = [p for p in F if st[p].st_size < 20e6 or p.name == "sfincs_his.nc"]; big = [p for p in F if st[p].st_size >= 20e6 and p.suffix != ".tif" and p.name not in ("sfincs_his.nc", "sfincs_map.nc", "sfincs.nc", "sfincs_subgrid.nc")]
print("kept", len(keep), "files, %.0f MB" % (sum(st[p].st_size for p in keep) / 1e6), "| other large files that go:"); [print("   %.0f MB %s" % (st[p].st_size / 1e6, p.relative_to(X))) for p in big]
md = lambda p: hashlib.md5(p.read_bytes()).hexdigest(); bad = 0; out = []
for p in keep: q = R / p.relative_to(X); q.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(p, q); a, b = md(p), md(q); bad += a != b; out.append(f"{b}  {q.relative_to(K)}\n")
(K / "records.md5").write_text("".join(out)); print("copies that differ from the original:", bad)
want = set(shared); who = Counter()
r = subprocess.run("find /scratch/tpj8 -path /scratch/tpj8/sfincs-nj-agri -prune -o -type f -size +500M -links +1 -printf '%i %p\n'", shell=True, capture_output=True, text=True).stdout
own = tuple(str(s) + "/" for s in S)
for l in r.splitlines():
    i, p = l.split(" ", 1)
    if int(i) in want and not p.startswith(own): who["/".join(p.split("/")[3:6])] += 1
print("who shares the big ones:"); [print("  ", n, k) for k, n in who.most_common(20)]
sys.exit(1 if bad else 0)
