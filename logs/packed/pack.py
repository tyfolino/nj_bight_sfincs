"""Pack finished, untracked logs/ folders into one .tar.gz per month; read every file back out of the archive and compare md5 before the originals go. Usage (repo root): pack.py <month>"""
import hashlib, os, re, shutil, subprocess, sys, tarfile
from pathlib import Path
mo = sys.argv[1]; P = Path("logs/packed"); arc = P / f"logs_{mo}.tar.gz"; assert not arc.exists(), arc
month = lambda d: (re.search(r"2026-\d\d", d) or ["undated"])[0]
D = [d for d in (P / "folders_2026-12-28.txt").read_text().split() if month(d) == mo]; assert D
def md5(fh):
    h = hashlib.md5()
    while b := fh.read(1 << 20): h.update(b)
    return h.hexdigest()
def walk():
    for d in D:
        for r, dd, ff in os.walk(f"logs/{d}"):
            for f in ff + [x for x in dd if os.path.islink(f"{r}/{x}")]: yield f"{r}/{f}"
stat = lambda p: (lambda s: (s.st_size, s.st_mtime_ns))(os.lstat(p))
orig = {}
for p in walk():
    if os.path.islink(p): orig[p] = ("link", os.readlink(p))
    else:
        with open(p, "rb") as fh: orig[p] = (md5(fh), stat(p))
tmp = arc.with_suffix(".partial"); (P / f".{mo}.list").write_text("\n".join(f"logs/{d}" for d in D) + "\n")
subprocess.run(["tar", "--hard-dereference", "-I", "pigz -p 4", "-cf", str(tmp), "-T", str(P / f".{mo}.list")], check=True)
back = {}
with tarfile.open(tmp, "r|gz") as t:
    for m in t:
        if m.issym(): back[m.name] = ("link", m.linkname)
        elif m.isfile(): back[m.name] = md5(t.extractfile(m))
bad = [p for p, v in orig.items() if (back.get(p) != v if v[0] == "link" else back.get(p) != v[0])]; extra = set(back) - set(orig)
assert not bad and not extra, f"{mo}: MISMATCH {bad[:5]} {list(extra)[:5]}; originals kept"
assert set(walk()) == set(orig) and all(v[0] == "link" or stat(p) == v[1] for p, v in orig.items()), f"{mo}: a folder changed while packing; originals kept"
tmp.rename(arc); (P / f"logs_{mo}.md5").write_text("".join(f"{v[0]}  {p}\n" for p, v in sorted(orig.items()) if v[0] != "link"))
rows = []
for d in D:
    r = next((q for q in sorted(Path("logs", d).glob("*.md"), key=lambda q: q.name != "README.md")), None); t = next((l.lstrip("# ").strip() for l in r.read_text(errors="ignore").splitlines() if l.strip()), "") if r else ""
    n = sum(p.startswith(f"logs/{d}/") for p in orig); rows.append(f"| `{d}` | {mo} | {n} | {t[:150].replace('|', '/')} |")
(P / f".{mo}.rows").write_text("\n".join(rows) + "\n")
for d in D: shutil.rmtree(f"logs/{d}")
(P / f".{mo}.list").unlink(); print(f"{mo}: {len(D)} folders, {len(orig)} files, {sum(v[1][0] for v in orig.values() if v[0] != 'link') / 2**30:.2f} GB -> {arc.stat().st_size / 2**30:.2f} GB; every file read back identical; originals removed")
