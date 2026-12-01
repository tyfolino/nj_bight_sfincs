# Independent review: `nj-miche-1` SnapWave patch (2026-12-01)

Read-only review. Nothing built, run, edited or submitted. Trees: baseline
`/scratch/tpj8/sfincs-build/src-swomp-2` (54764fb), patched `/scratch/tpj8/sfincs-build/src-miche`
(`git diff` is byte-identical to `patch_miche/nj-miche-1.patch`, checked). Line numbers are the
BASELINE tree, `source/src/snapwave/…`, unless marked "patched". Build flags (both engines):
`-fopenmp -O3 -fallow-argument-mismatch -w`, no `-ffast-math`, no `-march`.
Not re-verified here: the Roelvink et al. (2025) Eq. 9 text (taken from PHYSICS.md's "[opened]").
All numbers below are hand calculations from the code and the three evidence files; none is a model run.

## Verdict in five lines

1. **The patch treats the symptom with a physically legitimate sink; it does not touch the energy
   SOURCE, which the patch notes leave unidentified.** I think the source is a non-conservative
   upwind flux (`cgprev*eeprev`, solver :711-712, :790) across a period discontinuity. BLOCKER for
   the paper's causal sentence and for the upstream issue text, not for trying the engine.
2. `snapwave_nj_relax = 0.25` without a freeze guard reproduces the failure upstream fixed in
   PR #463 (merged). BLOCKER for using relax < 1 in a scored run as it stands.
3. The all-off path is identical by reading (argument below), but only the null run proves it. The
   binary exists and has not been run. BLOCKER until that run passes.
4. Miche + uncapped H changes the open-coast swell balance (worked number: breaking sink ×25 at
   Hm0 9.6 m / 14 s / 30 m). Small, systematic, must be measured before a re-baseline. SHOULD.
5. No Fortran, OpenMP or SAVE bug found in the edits. Several SHOULD/NIT items below.

---

## 1. Root cause: what lets hm0 ≫ steepness limit

### 1a. What I agree with (verified in code)

- No steepness limit: `Hmx = gamma*hh` (`snapwave_windsource.f90:86`, `snapwave_solver.f90:85`); with
  wind on, `compute_celerities` overwrites `Hmx(k)` at every call, so the solver-level value never
  matters for inner nodes.
- Breaking is gated (`Hk > baldock_ratio*Hmx`, :753) and saturates (`Hk = min(…, gamma*depth)`, :727).
- Cold start at `Tpini` = 1 s = `2π/sigmax` every call (:548-551).
- `E(k)` in `DwAk` (:776) is `waveps` for inner nodes (:360), so `DoverA ≈ DoverE`.
- Wind input cannot build it: S/cg = u10²ρ/fE ≈ 0.14 J/m² per metre at 25 m/s (my number; CODE.md
  says ≈ 0.1). 43 kJ/m² (the 8 m patch) would need ~300 km of fetch.

### 1b. What the notes miss: where the energy comes from — BLOCKER (for the explanation)

`lagged_sink.py:35` sets the inflow S "that makes Estar the fixed point". The 24.9 m fixed point is
assumed, not derived. A 23.5 m / 1.34 s wave carries E·cg ≈ 345 kJ/m² × 1.05 m/s ≈ 360 kW/m; the
Narrows one hour earlier carried 443 J/m² × 3.75 m/s ≈ 1.7 kW/m, and wind gives < 5 kW/m over 5 km.
Something creates energy flux. A 2-cycle in the sink cannot: it only redistributes.

**Candidate (hypothesis; fits both probed sites quantitatively; not run):**

```fortran
eeprev(itheta) = w(1, itheta, k)*ee(itheta, k1) + w(2, itheta, k)*ee(itheta, k2)   ! :711
cgprev(itheta) = w(1, itheta, k)*cg(k1) + w(2, itheta, k)*cg(k2)                   ! :712
R(itheta) = oneoverdt*ee(itheta, k) + cgprev(itheta)*eeprev(itheta)/ds(itheta, k) - …   ! :790
```

The upwind flux is the product of two separately interpolated quantities, not the interpolated
flux. The error is `−w1·w2·(cg1−cg2)(e1−e2)`: when the FAST upwind node is EMPTY and the SLOW one
is FULL, flux is created. Per hop along such an interface the energy gain is

    G = w2·(w1·r + w2),   r = cg_fast/cg_slow,   max G = r²/(4(r−1)) at w2 = r/(2(r−1)); G > 1 possible for any r > 2.

Fast-and-empty nodes exist in two ways, both visible in `probe_mask.txt`:
- **non-inner nodes at a SnapWave mask edge** (:447-475): never solved, `ee = waveps`, and they keep
  `cg` from `compute_wave_field` at the BOUNDARY mean period (:63-71). Sandy Hook site, hour 17: the
  column next to `swmsk = 0` reads hm0 0.00, tp 12.57 s.
- **`ok`-frozen swell-residue nodes** (:999-1001). The freeze threshold is `crit·eemax` with the
  global eemax. For a ~9.5 m boundary sea, eemax ≈ 5·10⁴ J/m²/rad, threshold ≈ 50 J/m²/rad, which is
  hm0 ≈ 0.25 m for a narrow swell remnant. The Narrows calm column, hour 47: hm0 0.25–0.27 m, tp 10–11 s.

Worked number, Sandy Hook site (h 25.6 m): cg(12.57 s) = 11.4 m/s, cg(1.32 s) = 1.03 m/s, r = 11.
`wavdir` is nautical coming-from (`sfincs_snapwave.f90:594`), so 22.6° (hour 17) and 157.2° (hour 47)
both put the upwind stencil on {same column, EAST column} with w_east = tan 23° = 0.42. The calm
column is the east column at both sites. G = 0.58·(0.42·11 + 0.58) = **3.0 in energy per 50 m cell**;
0.1 m → 20 m in about 10 cells.

It stops where Baldock balances the gain: D/E = (G−1)·cg/ds ≈ 0.04 s⁻¹ = (2.24/T)·e⁻ˣ(1+x) → x ≈ 5.7
→ H/Hmx = 0.42 on the UPWIND-SUM height the code uses (:724-727), which is diluted by w2 = 0.58, so
the node's own Hrms/h ≈ 0.42·0.78/√0.58 = 0.43 → hm0 ≈ 15.5 m at h 25.6 m and 19.3 m at h 31.9 m.
Observed spike columns: 12–20 m and 12–23.5 m (Hrms/h 0.34–0.56).

This explains, without extra assumptions, what CODE.md marks "Inferred":
- deep channels: r grows with depth (swell cg → √(gh), the 1 s wave stays at 0.8–1 m/s);
- sheltered: young wind sea sits near the period floor, so r is largest;
- "sigmax cuts relocate": T = 3 s still gives r ≈ 4.9, G up to 1.5;
- one-cell-wide columns beside a calm column, uniform direction, sharp front;
- spikes in CONVERGED calls: it is a steady state of the discrete equations, not an unconverged iterate;
- the 1-D toy converging (a 1-D chain has no lateral stencil).

The 2-cycle may also exist (the "ended 50" hours) but is not needed for any of the above.

### 1c. Consequence for the patch

- Miche + uncapped H bounds the pumped state: at T 1.3 s the balance moves to Hrms ≈ 0.42·0.37 m
  ≈ 0.16 m (hm0 ≈ 0.2–0.3 m), residual force Dw/c ≈ 0.6 N/m² (was 9.5·10⁴). At T = 3 s the same
  arithmetic gives hm0 ≈ 1.2 m and ≈ 5 N/m² in a one-cell strip. The pump keeps running and its
  product is dissipated, i.e. converted to wave force. Small, but not zero, and it is spurious.
- Relaxation does nothing to it. Warm start lowers r for interior nodes (period no longer 1 s) but
  not at mask edges.
- `force_applied` does not cap it: in a converged pumped state the balance really removed that energy.

**Missing from the patch (SHOULD, in this order):**
1. A switch for flux-form upwinding: `w1·cg(k1)·ee(θ,k1) + w2·cg(k2)·ee(θ,k2)` (and the same for `aa`).
   It is the direct test of 1b and, if confirmed, the root fix.
2. A setup-side check that needs no engine: list SnapWave non-inner / mask-edge nodes with depth > 10 m.
   Each is a potential pump seed.
3. Per-node or flux-based convergence, or at least no permanent freeze (see 2c).

---

## 2. Correctness of each edit

### 2a. `snapwave_nj_miche` — no bug found

- `kwav`/`sig` consistency: in the sweep `compute_celerities` (:746) runs before the gate (:753) and
  the Baldock call (:754) with the same `sig(k)`; again after the solve (:855), so the output loop's
  `baldock(…, 2π/sig(k), …, Hmx(k))` (:1057) is consistent. Frozen nodes keep a consistent triple.
- Non-inner nodes keep `Hmx` from `compute_wave_field` with k at the boundary period; `sig(k)` is set
  to the same period (:497). Consistent. Neumann copy `Hmx(kn) = Hmx(k)` (:959) unchanged.
- Division by zero: `depth ≥ 1e-5` (`sfincs_snapwave.f90:402-414`), so `kwav` is finite in
  `compute_wave_field`; `disper_approx_1` floors its argument. No NaN path found.
- NIT: wind-off path gets Miche with k from the boundary period only. Fine, say so.

### 2b. `snapwave_nj_hk_uncapped`

- SHOULD: `Hk` also feeds bottom friction (`uorbi`, :749-750) and `vegatt` (:759). At saturated
  nodes (Hrms → 2h) `uorbi` rises ×2.56 and `Dfk` ×17. Bounded (uorbi ≤ c), but it is a second physics
  change riding on the switch. Name it in the methods text or keep the cap for `uorbi`.
- IG: with wind ON the IG block reads the POST-solve `Hk` (:846), already uncapped in stock, so no
  direct change. With wind OFF `Dfk_ig` (:877) reads the pre-solve `Hk` and DOES change. No IG term
  reads `Hmx`; `Hmx_ig` is separate; `determine_infragravity_source_sink_term` reads `H`, `ee` only.
- NIT: the 0-c edit is not `gammax`-clipped (the sweep edit is). Harmless: the 0-c `DoverE` is
  overwritten at iter 1. The post-loop fix-up (:586-592) still uses the capped form; only reachable
  if no node updates.
- D/E stays bounded (→ 2.24α/T) with Baldock opt 1, including nearly dry nodes. No blow-up.

### 2c. `snapwave_nj_relax` — BLOCKER as specified (0.25, no guard)

- First-iteration handling is right for what it does: `iter` is the SWEEP counter; iter 1 is direct,
  sweeps 2+ blend. Fixed points are unchanged.
- **But the convergence test is not rescaled.** After the first 4 sweeps DoverE has covered
  1 − 0.75³ = 58 % of the way to its target, after 8 sweeps 87 %; `ee` changes ~4× more slowly, so
  `diff(k)/eemax < crit` (:999) is met ~4× earlier and the node is frozen for the call with a lagged
  sink. Upstream hit exactly this with relax 0.25: PR #463 "Hold back cold and relaxing SnapWave nodes
  from the convergence flag" (Hm0 1.3 → 0.1 m mid-storm at stations). The patch imports the relaxation
  and not the guard. Minimum: do not set `ok(k)` while |DoverE − target| > 10 % (upstream's rule), or
  test with `crit·fac`.
- SHOULD: `DoverA` is relaxed twice (it is built from the already-relaxed `DoverE` at :775-776, then
  relaxed again at :781). During the transient DoverA ≠ DoverE, so σ = E/A drifts; a node frozen
  early keeps a biased period. Upstream has the same structure. Check tp against niter/crit.
- NIT: no validation. `nj_relax > 1` leaves DoverE direct and over-relaxes DoverA (stock :781 uses
  `fac` unconditionally); `≤ 0` freezes DoverE. Clamp to (0, 1].
- OpenMP: `fac` is written once before the parallel region, read-only inside; `DoverE(k)` is the
  node's own entry. No race.
- Implicit SAVE: `fac` (:303) is SAVE by its initializer and is now assigned every call. Fine.

### 2d. `snapwave_nj_warmstart`

- Condition (patched :555) is safe: the division is inside the block, so Fortran's non-short-circuit
  `.and.` cannot divide by zero; a NaN in `ee` makes the comparison false → cold start (good).
  Dry nodes are zeroed in the sweep (:944-950) → cold next call. `callno` is SAVE, read-only here.
  0-c loop: only the node's own `ee`/`aa`/`sig` are touched; private list unchanged. No race.
- SHOULD: a resumed run (restart file) starts cold; `ee`/`aa` are not in the restart file. A preempted
  waves-on run already differs from its twin (CLAUDE.md §4); this adds one more term. State it.
- SHOULD: hysteresis. The hourly "stationary" solve now depends on history. The wind-off stock path
  and `ee_ig` already do this, which is the defence. Any spike that forms is inherited.
- SHOULD: warm start plus the global freeze. Every node still gets 4 sweeps per call, then freezes if
  its change is below `crit·eemax` (~hm0 0.25 m-equivalent). Low-energy sheltered nodes will lag the
  forcing by up to that much per call. Better than stock (frozen near zero), but it is exactly the
  sheltered water this patch is about.
- NIT: non-inner nodes are not warm-started and keep the boundary period: the pump partner of 1b remains.

### 2e. `snapwave_nj_force_applied`

- Semantics right: the implicit sink is `DoverE(k)·ee(θ,k)` (:797), so `DoverE·E(k)` is what was removed.
  `E(k)` is set three lines above; `DoverE` is always allocated; shared reads only. No race.
- SHOULD: the cap is TOTAL dissipation (breaking + friction + vegetation), so where friction
  dominates Dw may exceed the breaking actually applied. Upstream 8177b3c scales by the breaking SHARE:
  `Dw·min(DoverE·E/(Dw+Df+Dveg), 1)`. v2.3.3 does not store the per-term values; store `Dwk/Ek` per node.
- SHOULD: upstream also copies `DoverE` to Neumann nodes; the patch skips all non-inner nodes, so
  Neumann and mask-edge nodes keep the uncapped force. Probably negligible (H ≈ 0 there); confirm.
- NIT: wind-off branch (:1060) not capped.
- Pre-existing, unchanged: `uorbi` in the output loop uses the leaked scalar `Hk` of ONE node for all
  nodes (:1050) → `Df` output wrong everywhere (wind on). Output only.

### 2f. Name resolution / build

- `use snapwave_data, only: nj_*` inside `solve_energy_balance2Dstat`: no clash with dummies.
- `snapwave_windsource` now depends on `snapwave_data`. It compiled (build stamp
  `diff=cb15cb89f885d2f0`), so the order holds in this build system; NIT for any other (CMake/VS).
- An extra `sfincs.log` line on every run: the log is not byte-identical even all-off. Expected.

---

## 3. Is all-off provably identical to production?

By reading, yes; by proof, no. No change alters an evaluated expression on the default path:

| change | default-path effect |
|---|---|
| `fac = nj_relax` (patched :354) | In stock `fac` is a never-written SAVE = 1.0, which GCC may fold; patched it is a runtime 1.0. `(1.0-fac)*DoverA + fac*X` → `0*DoverA + X`; without `-ffast-math` neither build may drop the `0*DoverA`, and no FMA exists without `-march`. Same bits, including Inf/NaN in DoverA. |
| `if (fac < 1.0 .and. iter > 1)` | else-branch is the stock statement, token for token. |
| Miche branches | else-branch `gamma*depth` is one multiply; exact scalar or vector. |
| 0-c warm-start branch | else-branch is the three stock statements in stock order. |
| `Hk` branches | else-branch stock. |
| force line | no-op when the switch is 0. |

Residual risk: gfortran vectorises some loops with libmvec (the tree's own comment at :95-102 says
last bits differ from scalar libm). An added branch can change which loops vectorise. I see no
changed loop whose math calls have a libmvec variant on this glibc (sinh/tanh do not), and the output
loop's `sin(theta)`/`cos(theta)` inner sums are not touched, but that is an argument, not a proof.
`nj_relax` default must parse as exactly 1.0 (it does: `read_real_input` default).
**Required: the null run (test T0).** It is cheap and the binary is built.

---

## 4. Defensibility for a methods section

- **Miche Hmx.** Defensible on its own: BJ78 Eq. 12, the form the engine already uses for IG, and (per
  PHYSICS.md) the SnapWave paper's own equation. Caveats to state: (i) k comes from ONE mean frequency
  σ = E/A per node, so a mixed swell + young-wind-sea node gets one Hmx; (ii) it lowers Hmx at kh ≈ 1.
  Worked number, h 30 m, T 14 s, Hm0 9.6 m (the buoy-44065-type peak): Hmx 23.4 → 19.65 m (−16 %),
  Dw 0.82 → 20.1 W/m² (×25), flux decay length ≈ 830 → 36 km, initial loss ≈ 2.8 % of flux per 10 km
  (self-limiting as H falls). At h 20 m −11 %, at h 10 m −5.5 %. Expect cm-level setup and a
  percent-level Hs change at the open coast: measure, do not assume.
  Do NOT write that it "removes the cause"; write that it restores the published breaker height.
- **Uncapped H in Baldock.** Defensible: Baldock et al. (1998) is defined on the real Hrms; the cap is
  an engine departure. Mention the friction side effect (2b).
- **Relaxation.** A solver detail, not physics; defensible only if the answer is shown independent of
  it (same result at 0.25 and 0.5, tighter crit). Not as it stands (2c).
- **Warm start.** Defensible as "initialised from the previous wave field, as the engine already does
  without wind"; state the restart and hysteresis caveats.
- **Force from applied dissipation.** Defensible and upstream-aligned; cite the upstream commit.
- The paper's causal claim needs 1b resolved either way. If the flux-form test confirms it, the honest
  sentence is: "a non-conservative upwind flux at period discontinuities generated spurious short-wave
  energy next to unsolved mask-edge nodes; we (fixed it | bounded it with the steepness limit)".

---

## 5. Minimum test plan, and what falsifies what

| # | test | pass | falsifies |
|---|---|---|---|
| T0 | All switches off vs production, `engine_gate.py make … --hours 6` on a waves-on rain-off cut that includes a capped call; compare `sfincs_map.nc`/`sfincs_his.nc` variable by variable | bit-identical | the off path (§3). Any differing bit: stop, find the loop. |
| T1 | **Data only, no run:** for every local-max face with hm0 > 10 m and tp < 2 s in hours 17, 21, 26, 47 of the rain-off run, is there a face within one cell on the upwind-lateral side with (tp > 8 s and hm0 < 0.3 m) or at a `snapwavemsk` edge? | ≥ ~90 % yes | my §1b if clearly not. |
| T2 | Two-column toy: one fixed fast-empty column (cg 11.4, ee = waveps), one solved column at T 1.3 s, ray 23° off the interface, stock stencil | growth ≈ ×3 per cell, saturating near Hrms/h ≈ 0.4 | §1b if no growth. |
| T3 | Spike cut (hours 44–49 and 15–18), stock + ONLY a flux-form upwind switch | spikes gone with Miche off | §1b if they remain; then the notes' cycle story stands and Miche is closer to root. |
| T4 | Same cuts, all five on; and ablations (one off at a time) | no face with hm0/(1.56·tp²) > 0.14 and hm0 > 1 m; Dw ≈ 0 in sheltered water deeper than 10 m | the patch, if steep faces or a one-cell Dw strip at mask edges remain (the pump still running, §1c). |
| T5 | Relax sensitivity on the cut: 0.25 vs 0.5 vs 1.0 (Miche on), and crit 1e-3 vs 2.5e-4, niter 200 vs 800 | hm0/tp at harbour gauges and stations agree to cm / 0.1 s; no station drops toward 0 mid-storm | relax = 0.25 as a safe setting (the #463 failure). |
| T6 | Warm vs cold on the cut, and one deliberate resume | differences inside the known waves-on noise (0.1–0.3 m at bay gauges, CLAUDE.md) | warm start if it changes peaks beyond that, or if a resumed run diverges more than a cold one. |
| T7 | Open coast, premier window, paired: Hm0/Tp at 44065/44025-type points, setup at open-coast gauges, marks away from the harbour | Hs change ≤ ~3 %, setup change cm | "Miche does not touch the validated coast" (§4 worked number says it will, slightly). |
| T8 | Iterations per call and wall time, all on vs stock | not worse than ~1.5× | practicality. |

Order: T0 and T1 first (T1 costs nothing), then T2/T3 before any paper sentence about cause.

---

## Findings by severity

**BLOCKER**
- B1. Energy source unidentified; candidate is the non-conservative `cgprev*eeprev` flux at period
  discontinuities (mask-edge non-inner nodes, frozen nodes). The patch bounds it, does not remove it.
  Do not publish or file upstream the current causal story before T1–T3.
- B2. `nj_relax = 0.25` without a convergence-flag guard = the failure upstream PR #463 fixed.
- B3. Off-path identity unproven until T0 (binary built, never run).

**SHOULD**
- S1. Miche changes swell dissipation at kh ≈ 1 (×25 in Dw at the Sandy peak, 30 m): quantify (T7).
- S2. `hk_uncapped` also raises friction/vegetation dissipation (×17 in Dfk at saturated nodes).
- S3. `force_applied` caps at total, not breaking-share, dissipation; skips Neumann/non-inner nodes.
- S4. Double relaxation of DoverA → transient period drift, frozen in by the global criterion.
- S5. Warm start: restart files, hysteresis, per-call lag below the freeze threshold.
- S6. Add the flux-form switch and a deep mask-edge audit; consider per-node convergence.

**NIT**
- N1. No range check on `nj_relax`. N2. 0-c `Hk` not gammax-clipped; post-loop fix-up not switched.
- N3. Wind-off force branch uncapped. N4. New module dependency windsource → data.
- N5. Pre-existing: leaked scalar `Hk` in output `uorbi`; stale `E(k)` in `DwAk` (both noted in PATCH.md).
