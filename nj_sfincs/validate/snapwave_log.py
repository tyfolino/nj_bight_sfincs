"""SnapWave convergence of a waves-on run, read from its ``sfincs.log`` (2026-11-30).

Every SnapWave call ends with ONE summary line, then the call's timing line::

       converged at iteration     34 error =    0.00003   %ok =  100.00
    Computing SnapWave at t =     7200.1 s took  55.88 seconds
        ended at iteration     50 error =    0.59837   %ok =   97.83
    Computing SnapWave at t =    46800.8 s took  66.38 seconds

"ended" = the call stopped at its iteration cap without meeting the criterion (a CAPPED call);
``%ok`` = the share of SnapWave nodes that met it. The iteration the log prints at the cap is
``snapwave_niter / 4`` (``snapwave_niter = 200`` logs "ended at iteration 50"), so the cap is
read off the log, not assumed. The per-iteration lines of the start-up call (``iteration  1
error = …``) are not summaries and are not counted. A run resumed from a restart file has a
concatenated log (``restart.py``); every segment's calls are counted and the row says so.

Why it is on every row (a3 REPORT F1, 2026-11-30): the 2.0.1 Sandy premier caps 21 of 73 calls,
hours 42–49 in a row, 89.0 % of nodes converged at the worst call; a wave map or a wave
contribution is read with that beside it.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

_SUMMARY = re.compile(
    r"^\s*(converged|ended) at iteration\s+(\d+)\s+error\s*=\s*(\S+)\s+%ok\s*=\s*(\S+)"
)
_CALL = re.compile(r"Computing SnapWave at t\s*=\s*([-+0-9.Ee]+)\s*s")
_RESUMED = "===== resumed run ====="


def _f(s: str) -> float:
    try:
        return float(s)
    except ValueError:  # Fortran overflow prints ******
        return float("nan")


def parse(text: str) -> list[dict]:
    """One dict per SnapWave call: ``capped``, ``iter``, ``error``, ``pct_ok``, ``t_s``
    (the model time of the call, from the timing line that follows; NaN if absent)."""
    calls: list[dict] = []
    pending = None
    for line in text.splitlines():
        m = _SUMMARY.match(line)
        if m:
            if pending is not None:
                calls.append(pending)
            pending = {
                "capped": m.group(1) == "ended",
                "iter": int(m.group(2)),
                "error": _f(m.group(3)),
                "pct_ok": _f(m.group(4)),
                "t_s": float("nan"),
            }
            continue
        c = _CALL.search(line)
        if c and pending is not None:
            pending["t_s"] = _f(c.group(1))
            calls.append(pending)
            pending = None
    if pending is not None:
        calls.append(pending)
    return calls


def _max_run(flags) -> int:
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0
        best = max(best, cur)
    return best


def summarise(calls: list[dict]) -> dict:
    """The row keys from ``parse``'s calls (``snapwave_conv_*``)."""
    nan = float("nan")
    n = len(calls)
    out: dict = {"snapwave_conv_calls": n}
    if n == 0:
        out.update(
            {
                "snapwave_conv_capped": 0,
                "snapwave_conv_min_pct_ok": nan,
                "snapwave_conv_min_pct_ok_t_h": nan,
                "snapwave_conv_max_consecutive_capped": 0,
                "snapwave_conv_cap_iter_logged": nan,
                "snapwave_conv_capped_t_h": "[]",
            }
        )
        return out
    capped = [c["capped"] for c in calls]
    pct = np.array([c["pct_ok"] for c in calls], float)
    t_h = np.array([c["t_s"] for c in calls], float) / 3600.0
    k = int(np.nanargmin(pct)) if np.isfinite(pct).any() else -1
    caps = [c["iter"] for c in calls if c["capped"]]
    out.update(
        {
            "snapwave_conv_capped": int(sum(capped)),
            "snapwave_conv_min_pct_ok": float(pct[k]) if k >= 0 else nan,
            "snapwave_conv_min_pct_ok_t_h": float(t_h[k]) if k >= 0 else nan,
            "snapwave_conv_max_consecutive_capped": _max_run(capped),
            # the iteration the log prints at the cap (= snapwave_niter / 4)
            "snapwave_conv_cap_iter_logged": float(max(caps)) if caps else nan,
            # model hours of the capped calls, rounded to the hour they force
            "snapwave_conv_capped_t_h": "["
            + ";".join(
                f"{h:.0f}" if np.isfinite(h) else "nan"
                for h, c in zip(t_h, capped)
                if c
            )
            + "]",
        }
    )
    return out


def convergence_keys(model_dir: Path | str) -> dict:
    """``snapwave_conv_*`` for a run dir: from its ``sfincs.log`` (all segments of a resumed
    run). A run without SnapWave reads ``snapwave_conv_calls = 0``; no log, no keys but
    ``snapwave_conv_log = "missing"``."""
    log = Path(model_dir) / "sfincs.log"
    if not log.is_file():
        return {"snapwave_conv_log": "missing"}
    text = log.read_text(errors="replace")
    out = summarise(parse(text))
    out["snapwave_conv_log"] = "resumed" if _RESUMED in text else "single"
    return out
