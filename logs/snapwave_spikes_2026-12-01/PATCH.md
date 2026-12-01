# nj-miche: switchable SnapWave fixes for the short-period spikes (2026-12-01)

Written and compiled; NOT yet run. Background: [CODE.md](CODE.md) (code reading) and [PHYSICS.md](PHYSICS.md)
(physics, literature, upstream). Independent review: [../fable_audit_2026-12-01/SNAPWAVE_PATCH.md](../fable_audit_2026-12-01/SNAPWAVE_PATCH.md).
Data test T1: [T1_flux_pump.md](T1_flux_pump.md).

**What is and is not known about the cause** (after the audit and T1):
- **Known (code + data):** no steepness limit (`Hmx = γh`); every call starts inner nodes at the 1 s period
  floor; the breaking sink saturates (`Hk = min(H, γh)`); the wave force is recomputed from the spike height at
  the floor period.
- **Candidate 1 (audit B1, not proven):** the upwind inflow `cgprev*eeprev` creates energy where a fast,
  lower-energy upwind node meets a slow, energetic one. T1 shows it beside 80 % of the large spike seeds,
  against ~2 % for controls, but it does not pass the audit's bar.
- **Candidate 2 (CODE.md, not proven):** an un-relaxed D/E 2-cycle at short periods.
- The decisive test is T3. **Do not write a causal sentence in the paper, or file the upstream issue,
  until T1–T3 are read.**

## Source and builds

| | miche-1 | miche-2 (current) |
|---|---|---|
| source | `/scratch/tpj8/sfincs-build/src-miche` (branch `nj/v2.3.3-swomp-2-miche`, uncommitted, off production HEAD 54764fb) | same tree |
| patch | `patch_miche/nj-miche-1.patch` (re-apply: `patch_miche/apply_miche1.py`) | `patch_miche/nj-miche-2.patch` (re-apply: `patch_miche/apply.py`, from a clean tree) |
| install | `~/nj_sandy_sfincs/sfincs-native/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-1-gf11` | `…-swomp-2-miche-2-gf11` |
| BUILD_INFO stamp | `src=54764fb diff=cb15cb89f885d2f0`, sha256 `a12bf94b…` | `src=54764fb diff=68c6105d86161334`, sha256 `58c56db7…` |

`patch_miche/` = `/scratch/tpj8/sfincs-build/patch_miche/`. The production engine (`hpc/production_engine.txt`)
and its source tree are untouched.

## The switches (`sfincs.inp`; defaults = the production engine's code path)

| keyword | set to | what | why |
|---|---|---|---|
| `snapwave_nj_miche` | 1 | breaker height `Hmx = 0.88/k·tanh(γkh/0.88)` (Battjes & Janssen 1978; SnapWave paper Eq. 9), per node with the local k; was `γh` | restores the published, steepness-aware breaker height. It is NOT shown to be the cause. |
| `snapwave_nj_hk_uncapped` | 1 | Baldock sees the real Hrms (clipped at `gammax·h`), not `min(Hrms, γh)` | as upstream Galibier. Side effect (audit S2): bottom friction / vegetation also see the larger H (Df up to ×17 at saturated nodes). |
| `snapwave_nj_relax` | 0.25 | under-relaxed D/E (sweeps 2+) **with the PR #463 hold-back** — a node is not flagged converged while it is cold (own energy < 1 % of its inflow estimate) or its D/E is > 10 % from target — and D/A built from the UNrelaxed D/E, relaxed once (audit S4). Log line per iteration: `nj-miche held back …`. Values outside (0, 1] → 1.0 with a warning. | upstream default since v2.4.0; the guard is upstream's own fix (e5398ab, merged 2026-11-27) for the failure relax 0.25 causes (audit B2). Port note: v2.3.3 does not refresh `E(k)` during the sweep, so the node's own lagged energy is `sum(ee(:,k))`. The Neumann part of #463 is not ported: our runs have no Neumann nodes (the wavefront sweep is on, which requires none), and in v2.3.3 the Neumann copy does not depend on `ok`. |
| `snapwave_nj_warmstart` | 1 | inner nodes start each call from the previous call's `ee`/`aa`, σ = E/A (wind on only; the first call and dry→wet nodes start cold) | removes the 1 s start; cheaper calls. Caveats (audit S5): a resumed run starts cold; the hourly solve now depends on history. |
| `snapwave_nj_force_applied` | 1 | wave force from `min(Dw, share·D/E·E)`, share = `Dw/(Dw+Df+Dveg)` of the last sweep, at inner nodes | as upstream 8177b3c (#444): the force is the breaking dissipation the balance applied (audit S3, fixed in miche-2). |
| `snapwave_nj_fluxform` | 1 | upwind inflow = the interpolated FLUX `w1·cg(k1)·ee(k1) + w2·cg(k2)·ee(k2)` (and for action, with the stock period clamp; and IG with `cg_ig`), not `cgprev·eeprev`. Energy-only uses (`Ek`, `Hk`, wind input) unchanged. | the direct test of audit B1 (T3), and the root fix if B1 holds. Upstream main (41395a1, 2026-11-28) still uses `cgprev*eeprev` (solver :860-861, :967), so this is our change, not a port. |

`sfincs.log` prints `SnapWave nj-miche-2: miche= … fluxform= …` on every run.

Not changed (known, separate): the stale `E(k)` in `DwAk` (breaking never shifts the period; upstream fixed it,
needs its own re-baseline); the global-eemax convergence test (the #463 hold-back softens it); the leaked scalar
`Hk` in the output `uorbi` (affects the Df output only); the wind-off force branch is uncapped.

Risk if used piecemeal: warm start WITHOUT a sink fix carries a spike from one call to the next; relaxation
WITHOUT Miche converges to the unphysical branch (CODE.md §2).

## Test plan (from the audit; after every paper task has started, user 12-01)

| # | test | pass | falsifies |
|---|---|---|---|
| T0 | **First.** All switches off vs production, `scripts/engine_gate.py make … --hours 6` on a waves-on rain-off cut that includes a capped call; compare `sfincs_map.nc` / `sfincs_his.nc` variable by variable | bit-identical | the off path. Any differing bit: stop, find the loop (libmvec vectorisation is the residual risk). |
| T1 | ✅ data only — [T1_flux_pump.md](T1_flux_pump.md) | ≥ ~90 % of large seeds beside a fast & empty node | **not passed (40 %); not falsified** (80 % beside a fast, lower-energy node vs ~2 % of controls) |
| T2 | two-column toy: fixed fast-empty column (cg 11.4, ee = waveps) beside a solved column at T 1.3 s, ray 23° off the interface, stock stencil | growth ≈ ×3 per cell, saturating near Hrms/h ≈ 0.4 | B1 if no growth |
| T3 | spike cut (hours 44–49 and 15–18), stock + ONLY `snapwave_nj_fluxform = 1` | spikes gone with Miche off | B1 if they remain (then the cycle story stands) |
| T4 | same cuts, all on, plus ablations (one off at a time) | no face with hm0/(1.56·tp²) > 0.14 and hm0 > 1 m; Dw ≈ 0 in sheltered water deeper than 10 m | the patch, if steep faces or a one-cell Dw strip at mask edges remain |
| T5 | relax 0.25 / 0.5 / 1.0 (Miche on); crit 1e-3 vs 2.5e-4; niter 200 vs 800 | hm0/tp at harbour gauges agree to cm / 0.1 s; no station collapses mid-storm | relax 0.25 + hold-back as a safe setting |
| T6 | warm vs cold on the cut, and one deliberate resume | differences inside the known waves-on noise (0.1–0.3 m at bay gauges) | warm start |
| T7 | open coast, premier window, paired: Hm0/Tp at 44065/44025-type points, setup at open-coast gauges, marks away from the harbour | Hs ≤ ~3 %, setup cm | "Miche leaves the validated coast alone" (the audit's worked number says it will move it slightly: Hmx −16 % at 30 m / 14 s) |
| T8 | iterations per call and wall time, all on vs stock | ≤ ~1.5× | practicality (#463 alone cost upstream +33 % SnapWave time) |

Order: T0, then T2/T3 before any causal sentence; T4–T8 before a re-baseline (a new engine label → a 2.1.x premier,
scored with `p26_*`). Cheap setup-side check worth doing alongside (audit S6, no engine): list SnapWave mask-edge
(non-inner) nodes deeper than 10 m — each is a potential seed.

## Upstream issue (draft; HOLD until T1–T3 are read; the user posts)

Title: *SnapWave: short-period wind sea reaches hm0 ≫ the steepness limit in sheltered deep channels*.
Facts that hold whatever T3 says:
- In sheltered 20–35 m channels, hm0 reaches 10–38 m at tp 1.1–1.6 s; the steepness limit there is ~0.3–0.6 m.
- The breaker height has no steepness limit: the Miche line is commented out, so `Hmx = γh`.
- Every call starts inner nodes at Tpini = 1 s, which is also the sigmax floor.
- The breaking height is capped at γh, so dissipation saturates.
- The force is recomputed from that height at the floor period.

Cause: write only after T3 — either the product-interpolated upwind flux (`cgprev*eeprev`) beside fast,
low-energy nodes, or the un-relaxed D/E cycle.
