# SnapWave spikes: an independent read of why, and what to do for Model 3.0 (2026-12-14)

Independent review by a Fable agent (read-only; no job submitted, nothing built or edited outside this directory).
Saved by the main session from the agent's hand-back text (the subagent could not write report files). User 12-14:
"the Fable agent's plan seems great".

Engine read: `/scratch/tpj8/sfincs-build/src-swomp-2/source/src/` (`snapwave/snapwave_solver.f90`,
`snapwave/snapwave_windsource.f90`, `snapwave/snapwave_domain.f90`, `sfincs_snapwave.f90`, `sfincs_momentum.f90`).
Line numbers are in that tree.

## 1. Summary in plain English

The spikes are not one bug. They are a chain of four links, plus a setup defect that nobody had mapped.

1. **Cold start at the period floor.** Every hourly wave solve starts from nothing, with every cell at a 1-second
   period (the shortest allowed). Ocean swell (10–13 s) then floods in. For a few sweeps the map is a patchwork of
   "fast" cells (energy travels ~10 m/s) and "slow" cells (~1 m/s).
2. **The flux pump.** Where a fast cell with little energy sits beside a slow cell with more, the code's averaging of
   the two upwind neighbours manufactures energy, about ×2–3 per 50 m cell. A row of such cells grows until
   depth-breaking stops it at roughly half the water depth. That is the 15–23 m seen in 25–32 m of water. The
   arithmetic and a small 2-D copy of the solver both give ~18 m in 25 m.
3. **The convergence test locks the damage in.** A cell is "done" when it changes by less than 0.1 % of the largest
   energy anywhere, and is then never solved again in that call. A spike inflates that largest energy ×100 or more, so
   most of the domain is declared done while still wrong. Cells that stay live flip between two states; the call hits
   the cap and returns whichever state it landed on.
4. **The force is recomputed from the spike height at the 1-second period**, which inflates it 30–100×. That is what
   moves water.

**The setup defect: the SnapWave mask has holes in open water inside the flow domain.**
- The largest is a 25 km² strip right across the Sandy Hook – Rockaway harbour entrance.
- Others: a cut across the Narrows (25 m deep), the Arthur Kill / Raritan mouth, the Delaware at Liston Point.
- Cells on the rim of a hole are never solved and stay "fast and empty" permanently, the ideal partner for link 2. The
  fixed 17–20 m cluster east of Sandy Hook sits on the rim of the entrance strip.
- The strip also blocks ocean swell from entering Lower Bay: at hour 46, hm0 is 3.8–4.1 m on its ocean side and
  0.0–1.2 m on its bay side.

**What to do:** close the mask holes (no engine change), turn on the already-built flux-form switch, and stop the
first call's force acting on water at rest. Then test whether warm start and the applied-dissipation force are still
needed. The Miche breaker and under-relaxation are optional guards, not the cure.

## 2. Ranked theories

"T3" = the existing 18 h flux-form cut (`logs/snapwave_spikes_2026-12-01/t0t3/`). "Toy" = `toy2d.py` here.
"Steep" = hm0 > 1 m and hm0/(1.56 tp²) > 0.14.

### 1. Flux pump (the amplifier)
- **Mechanism:** the upwind inflow is `cgprev·eeprev`, a product of two separately interpolated values. Beside a fast,
  low-energy node it exceeds the true flux by `(w1·r + w2)`, r = cg_fast/cg_slow ≈ 8–11. Gain per cell
  `w2(w1·r + w2)` ≈ 2–3.
- **Code:** `snapwave_solver.f90:710-711` (interpolation), `:794` (R), `:800-808` (B).
- **For:** T3 cut steep faces 88 %, hm0 max 20.2 → 7.3 m; by region (`t3_regions.txt`) Sandy Hook-east 20.2 → 2.1 m at
  h 17, Hook bay side at h 0 12.9 → 4.9 m, |fw| 24,952 → 658 (×38). `pump_equilibrium.txt`: the pump saturates at
  hm0 = 0.43–0.67 h (11–16 m in 25–32 m, 11 m in 18 m, 5 m in 10 m) = the observed sizes. Toy: 17–19 m in 25 m with the
  stock stencil, 0.8 m with flux form. A 3 s floor still pumps (gain 1.47); a 5 s floor does not (0.98), which is why
  `sigmax` cuts relocate the spikes.
- **Against / limits:** flux form leaves 3,267 steep faces (2,250 at h 0), hm0 up to 7.3 m; convergence got worse
  (7 of 19 calls capped vs 4, `%ok` at the cap 90–96 % vs > 99.8 %, `log_calls_t3.txt`): it removes the amplifier, not
  the oscillation. T3 is one 18 h rain-off cut.
- **Test:** done (T3); the full storm is missing.
- **Fix:** `snapwave_nj_fluxform = 1` (miche-2 build, bit-identical when off): the flux `cg·e` then obeys a maximum
  principle.
- **Risk:** +17 % wall; not upstream; changes the field a little everywhere (hm0 p90 0.18 m, zs p90 0.02 m in T3): a
  re-baseline.

### 2. Wet dead mask edges (the fixed cluster)
- **Mechanism:** with `sector 360`, any node lacking an upwind pair in any of 72 directions is made non-inner. If it is
  not a wave-boundary node it holds `ee = waveps` at the boundary period with the boundary cg (11–15 m/s): permanently
  fast and empty.
- **Why we have them:** the footprint is `V3.region ∪ Delaware Bay` and the band is SFINCS-inactive cells only, so
  flow-active water outside V3's ring gets no waves. `add_waves` also demotes boundary cells to 1 north of
  `open_coast_max_y`.
- **Code:** `snapwave_solver.f90:447-475, 477-500`; `snapwave_domain.f90:351-355, 413-418`; `nj_sfincs/model.py:1925-1945`;
  `nj_sfincs/snapwave_domain.py:23-37`; `nj_sfincs/domain.py:2910`.
- **For:** `dead_edges.txt`: 615 wet dead-edge faces, 378 deeper than 5 m, 158 deeper than 10 m, in six places: the apex
  strip (−73.95, 40.50/40.55), the Narrows (−74.05, 40.60; median bed −24.9 m), Arthur Kill / Raritan (−74.25/−74.30,
  40.50), Liston Point (−75.55/−75.50, 39.45). `wedge.txt`: 25.5 km² of flow-active water without waves across the
  harbour entrance. The persistent 20.24 m cluster (−73.942, 40.498) is the first solved column beside the strip; its
  neighbour reads hm0 0.00, tp 12.57 (dead). In the T3 production run 35 of 45 steep > 10 m face-hours lie within 150 m
  of a wet dead edge; only 0.095 % of faces do.
- **Against / limits:** over the full 72 h, dead edges own only ~3–4 % of steep face-hours (6,168 of 172,368 within
  150 m; `spike_vs_edges.txt`) and 204 of 8,430 steep > 10 m face-hours. The Narrows spike patch is ~1 km from the
  Narrows cut. So this explains the fixed cluster, not the whole population.
- **Test (no build):** in an `engine_gate` copy set `snapwave_mask = 1` on the strip's faces in `sfincs.nc`, delete
  `snapwave.upw`, run the 18 h cut on the production engine (~45 min).
- **Fix:** close the holes; where SnapWave must end in water, end it at a narrow or shallow section. Print the
  wet-dead-edge count (`dead_edges.py`) at build time.
- **Risk:** Lower Bay, Raritan and Sandy Hook Bay waves and setup change (more swell gets in): a physics correction and
  a re-baseline. FINDINGS §46 measured the same kind of gap on v3 at ΔRMSE −0.0145 m.

### 3. Freeze against a global, spike-inflated tolerance
- **Mechanism:** `ok(k)=1` when `diff(k)/eemax < crit`, never reset; `eemax` is the global max, spikes included.
- **Code:** `:701`, `:996-1013`.
- **For:** `log_calls_premier.txt`: 32–72 % of nodes frozen after iteration 1 in every one of 73 calls, 67–97 % after
  iteration 3. Call at h 6: error alternates 0.99999 / 134.1 for 45 iterations (one node flipping between ~0 and 134×
  the rest of the domain's max); h 47–50 alternate ~1.0 with 2–4. Toy (`toy2d_deadedge.txt`, `toy2d_freeze.txt`): the
  stock rule "converges" in 5 iterations with a 5.3 m, 8-face remnant frozen in; never frozen, the same case ends at
  0.68 m with no steep face. With a per-node freeze rule the toy shows the log's own signature (0.999 / 282).
- **Against / limits:** toy only, one geometry, IG off; without any freeze the toy does not converge in 50 iterations.
  Not separated from theory 1 in the real engine.
- **Test (no build):** 18 h cut on the production engine with `snapwave_crit = 1e-9` (~2–3 h, estimate).
- **Fix:** a small new patch: per-node relative test plus an active set (re-solve a settled node when an upwind node
  moved). Only if theories 1, 2 and 4 leave capped calls that matter.
- **Risk:** slower calls; needs its own bit-identity gate.

### 4. Cold start at the floor, and a wind-sea period with no restoring force
- **Mechanism:** every call resets inner nodes to `ee = waveps`, `σ = 2π/Tpini`, Tpini = 1 s = the floor. The wind
  source adds action at the node's current period, so a young wind sea takes its period from whichever `waveps`
  background reaches it first.
- **Code:** `:544-554`, `:403-408`; `snapwave_windsource.f90:157-205`; clamps `:739-744, 845-854`.
- **For:** spike faces sit at tp 1.1–1.6 s; spikes are born in iteration 1 (toy running max 17–19 m at iteration 1,
  then collapse with error ×190–213, like the log); toy `tpini4` cuts the transient 18 → 2.6–3.6 m; toy period check:
  a 0.67 m, 2 km-fetch wind sea gets tp 6.5–7.8 s beside a wet dead edge, 3.0 s (≈ the ~2.7 s growth-curve value)
  when the dead edge holds the cold period.
- **Against / limits:** `tpini4` alone still leaves hm0 2× too high in the toy; warm start not run; period neutrality
  from code and toy only.
- **Test:** miche-2 flux form + `snapwave_nj_warmstart` vs flux form alone (18 h, ~50 min). Input-only on production:
  `snapwave_Tpini = 4`.
- **Fix:** warm start (only with flux form on), or Tpini 3–4 s.
- **Risk:** each hour depends on the last; a resumed run starts cold; cannot help call 0.

### 5. One frequency per node
- Flux entering a node still at the floor is divided by its slow cg: ×8–15 in energy, ×3–4 in height, once (bounded).
  Code `:800`, `:739`. This is what flux form leaves (7.3 m at h 0 east of Sandy Hook; a steep 15–16 m column just
  inside the ocean wave boundary in capped hours). Falls out of the warm-start test.

### 6. Force from the spike
- `F = Dw·k/σ/ρ/h`, Dw recomputed from the output H at the floor period; the wave force has no spin-up ramp (wind
  stress and pressure do). Code `:1057-1058`; `sfincs_snapwave.f90:548-554, 606`; `sfincs_momentum.f90:600-602`;
  `sfincs_meteo.f90:1332-1352`.
- For: in niter400 the start-up flood went when |fw| fell ×2.6, hm0 still 10 m.
- Test: miche-2 `snapwave_nj_force_applied = 1`; read h 0 |fw| and the Sandy Hook gauge pulse.
- Fix: `force_applied`, plus ramping `fwuv` over `tspinup` for call 0. Risk: small; a symptom fix, hm0 stays wrong.

### 7. Lagged-sink 2-cycle (the earlier CODE.md story)
- Against: toy `relax` 0.25 leaves the spike (5.18 vs 5.29 m, transient unchanged); `baldock_ratio = 0` changes nothing;
  T3 worked with D/E untouched; the spike height is explained without any lag. Relaxation only if cycles survive 1, 2, 4.

### 8. No steepness limit (`Hmx = γh`)
- True in code (`snapwave_windsource.f90:86`); toy `miche` cuts the transient to 0.9–2.3 m. A missing brake, not an
  energy source; moves the validated open coast (Hmx −16 % at 30 m / 14 s per the audit). Optional guard, last.

### 9. Refraction in θ
- Central differences, dropped periodic wrap, negatives clipped (`:798-812, 836-837`). Against: at 1.3 s in 25–30 m
  `ctheta` is exactly 0, so it cannot make the deep-channel spikes; a toy channel with steep banks converged clean.

### 10. IG sink lagged by one call
- `srcig` is built from the previous call's field and is zero in call 0 (`:493-506, 794, 1238-1308`). Might explain why
  h 0 has 13,232 steep faces and h 1–2 none. Untested: a 3 h cut with `snapwave_shinc2ig = 0` (~10 min).

### 11. Quadtree transitions, wetting/drying, subgrid depth, setup feedback, `dtwave`
- No support: clusters sit on uniform 50 m faces in 15–38 m of water; each call is cold-started (no wave memory for a
  feedback loop).

## 3. What the existing data already rules in or out

**In:** the flux pump is a real, large amplifier; a wet dead mask edge is why the cluster east of Sandy Hook never moves
and survives converged calls and niter 400; capped calls are true period-2 cycles and the output is one arbitrary phase
(why the premier and its rain-off twin disagree at the same hour); "converged" is not converged; the start-up flood is
the same disease at hour 0, visible because the flow is at rest and the force is not ramped.

**Out:** more iterations; the wavemaker; wind input as the energy source; refraction (for the deep spikes);
wetting/drying and refinement transitions; relaxation as a cure by itself.

**Still open:** why call 0 is so much worse than calls 1–2; what drives the residual cycles under flux form; whether the
Delaware Bay mouth event goes with flux form (premier h 49–50: 2,869 + 4,668 steep faces > 10 m in 25–38 m of water,
11–17 km from any dead edge; the largest tall-spike event of the run; T3 stopped at h 18); how much the entrance strip
costs in Lower Bay / Raritan water level.

## 4. Recommended fix path for Model 3.0

- **Step A: fix the SnapWave mask** (setup, no engine). Close the apex strip; end waves at narrow or shallow sections;
  add the wet-dead-edge count to the build. Needed whatever the engine does.
- **Step B: flux form on** (miche-2 build).
- **Step C: the first call.** Ramp the wave force with `tspinup`, or start waves after spin-up.
- **Step D: only if A + B + C leave capped calls or steep faces that matter.** Warm start (with B), then
  `force_applied`, then the convergence patch. Miche and relaxation last, with an open-coast pair.

**Test runs, in order** (18 h rain-off cuts via `scripts/engine_gate.py`, ~41–48 min each on 64 threads; after the
12-15/16 maintenance, chained in ONE job):

| # | Run | Engine | Answers | Cost |
|---|---|---|---|---|
| 1 | Mask holes closed, nothing else | production | Is the fixed cluster gone; how much swell enters Lower Bay | ~45 min + the mask edit |
| 2 | `snapwave_crit = 1e-9` | production | Is the freeze a necessary link | ~2–3 h (estimate) |
| 3 | `snapwave_Tpini = 4` | production | Cold start, input only | ~45 min |
| 4 | Mask closed + flux form | miche-2 | The candidate 3.0 configuration | ~50 min |
| 5 | Run 4 + warm start | miche-2 | Do residual cycles and the 7 m faces go | ~50 min |
| 6 | Run 4 + `force_applied` | miche-2 | Hour-0 force and the Sandy Hook gauge pulse | ~50 min |
| 7 | `snapwave_shinc2ig = 0`, 3 h | production | The IG-sink guess for call 0 | ~10 min |

Runs 1–3 and 7 need no build. Read each on capped calls and `%ok` (`log_calls.py`), steep faces by hour and region
(`t3_regions.py`), hm0 max, |fw| at h 0 in the Hook tile, and wall time. Then one full 72 h storm of the chosen
configuration (~2.5–3 h), read against the existing K = 4 null band (`logs/snapwave_niter400_read_2026-12-14/`), with
attention to h 41–50 and the Delaware Bay mouth. Expect a real shift in NY-bay marks from Step A.

## 5. Where this disagrees with the earlier analyses

- **T3 filed as "FAIL … partial fix".** Read by region, flux form removed every tall spike in the cut and ×38 of the
  hour-0 force: it confirms the pump. What the earlier README omits: convergence got worse (7 capped calls vs 4).
- **CODE.md ranks Miche and D/E relaxation as the two root fixes.** Ranked last here (theories 7, 8).
- **CODE.md: per-node convergence "does not remove spikes".** In the toy the freeze is what keeps a transient as the
  final answer; agreed it is not the first fix, because un-frozen iteration is slow.
- **"A call can meet the criterion with spikes in place."** True, but it is met *because of* the spike (inflated
  `eemax`), plus the permanent dead-edge fixed point.
- **niter400 README §6 says warm start bears on the capped h 0 call.** Call 0 is cold by definition; flux form and a
  force ramp can change it, warm start cannot.
- **The audit's suggestion to list wet mask-edge nodes was never run.** It is the most useful single check here, and it
  turned up the entrance strip.
- **The framing of three spike sites.** The largest tall-spike event in the full premier is none of them: the Delaware
  Bay mouth at h 49–50.

## Limits of this review

- The toy is one flat 25 m basin with a wet dead edge, IG off, no swell. It reproduces the spike height, the
  iteration-1 birth, the error signature and each switch's effect. It is not the NY Bight.
- "Dead edge" is a proxy: a SnapWave-active face within 1.6 face sizes of an inactive one, from `snapwavemsk` / `msk` /
  `zb` in the premier's `sfincs_map.nc`.
- Not confirmed on real output that a dead edge lengthens the wind-sea period around it.
- The cost of run 2 and of the convergence patch are estimates. The hour-0 cause (theory 10) is a guess.

## Files

- `dead_edges.py`, `dead_edges.txt`: wet dead SnapWave edges and holes, by tile
- `wedge.py`, `wedge.txt`: hole sizes; hm0 / tp transects across the entrance strip
- `mask_view.py`, `mask_wide.py`: ASCII maps of mask, hm0, tp, bed
- `log_calls.py`, `log_calls_premier.txt`, `log_calls_t3.txt`: per-call iterations, `%ok`, cycle or decay
- `t3_regions.py`, `t3_regions.txt`: T3 production vs flux form by hour and region
- `spike_vs_edges.py`, `spike_vs_edges.txt`: full 72 h census for the premier and rain-off twin
- `pump_equilibrium.py`, `pump_equilibrium.txt`: where the pump saturates
- `toy2d.py`, `toy2d_deadedge.txt`, `toy2d_freeze.txt`: 2-D numba port of the wind branch and its switch matrix
