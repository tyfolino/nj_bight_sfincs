"""Rewrite a gate dir's sfincs.inp for the breaking-fix cuts (keys engine_gate.py refuses to --set).

    python set_window.py <dir> --dtrstout S                              # the spin-up: one restart file
    python set_window.py <dir> --resume <rst file> --tstop "YYYYmmdd HHMMSS" [--set KEY=VALUE ...]

--resume does what nj_sfincs.restart.prepare() does for a preempted run (tstart = the file's stamp,
tspinup = 0, rstfile = the file, which is hard-linked into <dir>), plus tstop and any switches.
Prints the keys it changed. Refuses a dir that already has solver output."""
import argparse
import os
import shutil
from pathlib import Path

from nj_sfincs.restart import RST_RE, inp_get, inp_set

ap = argparse.ArgumentParser()
ap.add_argument("dir", type=Path)
ap.add_argument("--dtrstout", type=float)
ap.add_argument("--resume", type=Path)
ap.add_argument("--tstop")
ap.add_argument("--set", action="append", default=[])
a = ap.parse_args()

d = a.dir.resolve()
inp = d / "sfincs.inp"
if (d / "sfincs_map.nc").exists() or (d / "gate_run.txt").exists():
    raise SystemExit(f"REFUSING: {d} already has solver output")
text = inp.read_text()
vals: dict[str, str] = {}
if a.dtrstout:
    vals["dtrstout"] = f"{a.dtrstout:.1f}"
if a.resume:
    m = RST_RE.match(a.resume.name)
    if not m:
        raise SystemExit(f"{a.resume.name}: not sfincs.YYYYMMDD.HHMMSS.rst")
    if not a.tstop:
        raise SystemExit("--resume needs --tstop")
    dst = d / a.resume.name
    if not dst.exists():
        try:
            os.link(a.resume, dst)
        except OSError:
            shutil.copy2(a.resume, dst)
    vals.update(
        {
            "tstart": f"{m.group(1)} {m.group(2)}",
            "tstop": a.tstop,
            "tspinup": "0.0",
            "rstfile": a.resume.name,
        }
    )
for kv in a.set:
    k, sep, v = kv.partition("=")
    if not sep:
        raise SystemExit(f"--set expects KEY=VALUE, got {kv!r}")
    vals[k.strip()] = v.strip()
before = {k: inp_get(text, k) for k in vals}
inp.write_text(inp_set(text, vals))
for k, v in vals.items():
    print(f"{d.name}: {k} {before[k]} -> {v}")
