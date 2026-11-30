"""Table 2: SnapWave convergence per waves-on run (A3 F1). Read-only; parses sfincs.log only.

usage: python t2_snapwave_caps.py [<run_dir> ...]
       (no arguments: every run dir under experiments/nj2*/ and experiments/nj2*/_retired/ whose
        sfincs.inp has snapwave = 1 and whose sfincs.log has SnapWave calls)

A call is CAPPED when the log says "ended at iteration N" instead of "converged at iteration N"
(snapwave_niter 200 prints as 50: the engine prints iter/4). Per run: calls, capped calls,
lowest final %ok over all calls (share of SnapWave nodes meeting the criterion when the call
stopped), median final error over capped calls, the capped hours (model hours since tref; each
call's field forces the flow for the next dtwave = 1 h, so capped calls = capped hours), and the
longest run of consecutive capped hours. Also restart_history (a resumed waves-on run is a
different run, CLAUDE.md section 4).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import common as C  # noqa: E402


def runs_default():
    out = []
    for inp in sorted(C.ROOT.glob("experiments/nj2*/*/sfincs.inp")) + sorted(
        C.ROOT.glob("experiments/nj2*/_retired/*/sfincs.inp")
    ):
        rd = inp.parent
        kv = dict(
            (a.strip(), b.strip()) for a, b in (ln.split("=", 1) for ln in inp.read_text().splitlines() if "=" in ln)
        )
        if kv.get("snapwave") == "1" and (rd / "sfincs.log").is_file():
            out.append(rd)
    return out


def runs_of(hours):
    """'42-49' style compression of a sorted hour list."""
    if not len(hours):
        return "", 0
    hours = sorted(hours)
    parts, start, prev, longest = [], hours[0], hours[0], 1
    for h in hours[1:] + [None]:
        if h is not None and h == prev + 1:
            prev = h
            continue
        parts.append(f"{start}" if start == prev else f"{start}-{prev}")
        longest = max(longest, prev - start + 1)
        if h is not None:
            start = prev = h
    return ", ".join(parts), longest


def one(rd: Path) -> dict:
    _, dom, arm = C.run_identity(rd)
    c = C.snapwave_calls(rd)
    tref, t0, t1, kv = C.inp_times(rd)
    rh = rd / "restart_history.txt"
    rh_txt = rh.read_text().strip().replace("\n", " / ") if rh.is_file() else ""
    capped = c[c.capped] if len(c) else c
    hrs, longest = runs_of(capped.hour.tolist() if len(c) else [])
    eng = (rd / "engine.txt").read_text().split("\n")[0] if (rd / "engine.txt").is_file() else ""
    return dict(
        domain=dom, arm=arm, retired=rd.parent.name == "_retired",
        window=f"{t0:%Y-%m-%d %H} .. {t1:%Y-%m-%d %H}",
        niter=kv.get("snapwave_niter", ""), dtwave=kv.get("dtwave", ""),
        calls=len(c), capped=len(capped),
        capped_share=len(capped) / len(c) if len(c) else np.nan,
        lowest_pct_ok=float(c.pct_ok.min()) if len(c) else np.nan,
        lowest_pct_ok_hour=int(c.hour[c.pct_ok.idxmin()]) if len(c) else -1,
        median_err_capped=float(capped.error.median()) if len(capped) else np.nan,
        capped_hours=hrs, longest_capped_run_h=longest,
        restart_history=rh_txt, engine=eng,
    )


def main(args):
    rds = [Path(a).resolve() for a in args] or runs_default()
    t = pd.DataFrame([one(rd) for rd in rds])
    C.OUT.mkdir(parents=True, exist_ok=True)
    stem = "t2_snapwave_caps" if not args else "t2_snapwave_caps_selected"
    t.to_csv(C.OUT / f"{stem}.csv", index=False, float_format="%.3f")
    with open(C.OUT / f"{stem}.txt", "w") as f:
        f.write("Table 2 - SnapWave convergence (calls, capped, lowest final %ok over all calls, capped hours)\n\n")
        for _, r in t.iterrows():
            f.write(f"{r.domain}/{'_retired/' if r.retired else ''}{r.arm}\n"
                    f"   window {r.window}  niter {r.niter}  calls {r.calls}  capped {r.capped} "
                    f"({100 * r.capped_share:.0f} %)  lowest %ok {r.lowest_pct_ok:.2f} (h {r.lowest_pct_ok_hour})  "
                    f"median err at cap {r.median_err_capped:.2f}  longest capped run {r.longest_capped_run_h} h\n"
                    f"   capped hours: {r.capped_hours}\n   restart: {r.restart_history or '(none)'}\n")
    print((C.OUT / f"{stem}.txt").read_text())
    # per-call detail for every run (for Table 3 and the hour-by-hour supplement)
    det = []
    for rd in rds:
        c = C.snapwave_calls(rd)
        _, dom, arm = C.run_identity(rd)
        c.insert(0, "arm", arm)
        c.insert(0, "domain", dom)
        det.append(c)
    pd.concat(det).to_csv(C.OUT / f"{stem}_calls.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1:])
