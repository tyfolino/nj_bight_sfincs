# SnapWave spikes: what the engine code does, 2026-12-01

Read-only. Nothing was edited, built, installed or submitted. Light reads ran on job 64624959 (≤ 16 G).

**Source read = the production engine as built:** `/scratch/tpj8/sfincs-build/src-swomp-2` (branch
`nj/v2.3.3-swomp-2`, HEAD 54764fb). `git diff 091f531 -- source | sha256sum` = `f4b340d5eaf79c93` = the
`diff=` field in `sfincs-native/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-gf11/BUILD_INFO`. Line numbers
below are in that tree (`source/src/…`). Our patches (winddir, igk, igseed, wmseed, swomp-1/2) touch the
boundary spectra, IG wavenumber, seeds and OpenMP scheduling; **none touches the iteration, the
limiters, breaking, the period floor, the initial guess or the wave force.** Those are stock v2.3.3.

Run settings that matter (`experiments/nj2w_bed2012_final/<arm>/sfincs.inp` + engine defaults,
`sfincs_snapwave.f90:661-683`): gamma 0.78, **gammax 2.0** (default), alpha 1, hmin 0.01, niter 200
(= 200 sweeps = 50 logged iterations), crit 0.001, **Tpini 1.0 s, sigmax 2π/1 s** (defaults), sigmin 2π/25,
dt 36000 s, c_dispT 1, baldock_ratio 0.2, dtheta 5°, sector 360, wind on, IG on.

## 1. The algorithm

- **Equation.** Stationary energy balance per directional bin, solved as a pseudo-time step with
  dt = 36000 s (so 1/dt is negligible): `cg ∂E/∂s + ∂(cθ E)/∂θ = −D/E·E + S_wind − S_ig`, plus (wind on)
  the same balance for wave **action** `A`, and one scalar frequency per node `σ = E/A`
  (`snapwave_solver.f90:788-858`).
- **How.** Gauss–Seidel. Per node, upwind values are interpolated from two upwind nodes per bin
  (`:705-722`); the θ-direction is one tridiagonal (Thomas) solve per node (`:794-808, 836-837, 863`).
  Four sweeps per iteration, nodes ordered along the mean wave direction rotated by 0, +90, −90, 180°
  (`:432-441, 635-641`); swomp-2 only reorders within level sets, bit-identical.
- **Convergence.** After every 4th sweep: `diff(k) = max|ee−eeold|`, node frozen for the rest of the
  call once `diff(k)/eemax < crit`, where **eemax is the GLOBAL max of ee** (`:996-1010`); `ok` is never
  reset. Call converged when the global `max diff / eemax < crit` (`:1014-1022`).
- **At the cap** (`iter == niter`) it logs "ended at iteration" and **returns the last iterate as is**
  (`:1024-1027`, then the output loop `:1040-1100`). No fallback.
- **Initial guess: COLD every call.** `compute_wave_field` only resets on the first call (`:34-48`), but
  `solve_energy_balance2Dstat` resets every inner node every call: `ee = waveps`, `σ = 2π/Tpini`,
  `aa = ee/σ` (`:404-408, 544-554`). With the defaults **Tpini = 1.0 s = 2π/sigmax: every call starts
  every inner node AT the period floor**, with no energy.

## 2. Why hm0 can be ≫ physical: the limiters and how a cell escapes them

Verified in code:
- **Breaking is depth-limited only.** `Hmx = γ·h` (`snapwave_windsource.f90:86`, `snapwave_solver.f90:85`).
  The steepness-limited Miche form `0.88/k·tanh(γkh/0.88)` is used for IG only (`:89`). Baldock
  (opt 1, `:1145-1170`) only runs when `Hk > 0.2·Hmx` (`:753`). In 32 m of water nothing breaks until
  Hrms ≈ 5 m, and the sink is still ~0 until Hrms ≈ 0.4–0.5 h. Bottom friction is 0 in deep water.
  **Nothing in the engine knows that a 1.3 s wave cannot be 23 m high** (steepness H/L ≈ 6; Miche ≈ 0.14).
- **The breaking sink saturates.** In the sweep `Hk = min(Hrms_upwind, γh)` (`:727`), so
  `D ≤ 0.28αρg/T·2e⁻¹(γh)²` and `D/E ∝ 1/E` above it: more energy is not dissipated faster.
  Energy is then bounded only by the **gammax = 2 clip, Hrms ≤ 2h** (`:726-728, 845-850`), which
  rescales `ee` and `aa` silently. The census below finds `max Hrms/h = 2.00` in EVERY map hour.
- **D/E and σ are evaluated from the UPWIND sum** (`Ek = sum(eeprev)·dθ`, `:724`) and used without
  relaxation (`fac = 1.0`, `:303`; DoverE not relaxed at all, `:765`).
- **The breaking→period term is switched off by a stale array.** `DwAk` uses `E(k)` (`:776`), but
  `E` is set to `waveps` at allocation (`:360`) and is not assigned for inner nodes until the output loop
  (`:1046`), so `DoverA ≈ DoverE` and breaking never shifts the period (upstream fixed this, §6).
- **Wind input never switches off in finite depth.** `dEtmp = (dE+dcgdx)·tanh(2(Eful−Edmlss)/Eful)`
  (`snapwave_windsource.f90:200`) with `Edmlss ≤ Emaxddmlss < Eful` in finite depth (`:157, 161`), so
  the factor stays > 0 (0.93 at 30 m, U 22 m/s). Small per metre (≈0.1 J/m² per m there), so it is
  NOT what builds a 23 m wave, but it means the only bound is breaking.
- From iteration 2 the wind source of a node is computed from the node's **own previous iterate**
  (`:772`; `dTdx = max((T−Tprev)/ds,0)`, `snapwave_windsource.f90:187`): a switch on the node's own
  history.

**The cycle (worked example, `lagged_sink.py` → `lagged_sink.txt`).** One implicit node update with
the Baldock sink taken from the previous iterate, `E_{n+1} = S/(cg/ds + D(E_n)/E_n)`. With
`x = (Hmx/H)²`, the fixed-point multiplier is `f' = −(2.24α/T)·x²e^{−x}/(cg/ds + D/E)`; at x ≈ 2
(H ≈ 0.7 Hmx) `|f'| > 1` iff `(cg/ds)·T < 0.30`, i.e. in deep water **T < √(0.39·ds)**: 4.4 s on a 50 m
mesh, 3.1 s on 25 m, 6.2 s on 100 m. The breaking rate grows as 1/T while the propagation term cg/ds
shrinks as T, so **short periods make the un-relaxed iteration period-doubling.** Numbers (h 31.9 m):

| T | ds | relax | f' | last iterates, hm0 m |
|---|---|---|---|---|
| 1.3 s | 50 m | none | −1.30 | 62.7 16.3 62.7 16.3 (2-cycle) |
| 1.3 s | 50 m | 0.25 | −1.30 | 24.9 24.9 (converges) |
| 3.0 s | 50 m | none | −1.15 | 42.0 17.9 (2-cycle: a 3 s floor still cycles) |
| 8.0 s | 50 m | none | −0.61 | 24.9 24.9 |

Note the fixed point itself is hm0 24.9 m at T = 1.3 s: converging does not make it physical (§5).
**Inferred, not proven for the 2-D engine:** in the engine the lag is the sweep structure (bins whose
upwind node comes later in the order read last sweep's value) plus the own-iterate wind switch, and the
cap at γh limits the unstable window to H ≈ 0.5–1 Hmx. The spike faces sit at Hrms/h 0.37–0.56 = H/Hmx
0.47–0.72, inside that window. A 1-D port of the wind branch (`toy1d.py`) converges in 2–8 iterations for
every wind direction tried: the 1-D chain has no loop, so it cannot show the 2-D cycle (negative result).

## 3. Why the period floor and the channel shadows

- **The "period floor" in code** is `σ ≤ sigmax` (`snapwave_solver.f90:739, 854`), default 2π/1 s, and it
  is ALSO the cold-start state (Tpini = 1 s, §1). A face at tp 1.1–1.6 s is a face whose period never left
  its starting value in that call.
- In the data (rain-off 2.1.0, hour 47, `probe_spikes.txt`, `probe_mask.txt`): at the Narrows the WHOLE
  patch, 30 m deep, is hm0 6–23 m at tp 1.05–1.7 s, direction 157° uniform; one hour earlier the same faces
  were hm0 0.84 m, tp 4.8 s. The spike column sits beside a column at hm0 0.26 m / tp 10–11 s: a sharp
  front, no smoothing, as expected when the neighbours have been frozen by the global-eemax test.
  East of Sandy Hook (−73.942, 40.498; hour 17) the spike column is the second column inside the SnapWave
  mask edge; the column next to the edge is non-inner (hm0 0.00, tp 12.57 s = the boundary mean period).
- Shadows/channels: where the boundary energy does not arrive with a long period (behind Sandy Hook, in
  the Narrows under a SSE wind), the node keeps the cold-start floor period; with cg/ds small and the
  Baldock rate ∝ 1/T large, it is in the unstable window of §2. Inferred.
- **sigmax cuts relocate** (FINDINGS §44 (g)): a 3 s floor is still inside T < 4.4 s on 50 m faces
  (table above).

`floor_census.py` → `floor_census_rainoff.txt`: faces with tp < 2 s and hm0 > 2 m per hour. 7,927 at
h 47 (capped); **but also 292 / 806 / 604 at h 17 / 21 / 26, which CONVERGED, with max hm0 17–20 m**.
The spikes are not only unconverged iterates: a call can meet the criterion with them in place.

## 4. From waves to SFINCS forcing, and the caps

- Force: `F = Dw·k/σ/ρ/h` with Dw **re-computed after the iterations from the UNCAPPED H and T = 2π/σ**
  (`snapwave_solver.f90:1057-1058`), not the Dw the balance applied; `snapwave_Fx = Fx·ρ·h`
  (`sfincs_snapwave.f90:606`), averaged to uv, `/ρ` (`:548-554`). hm0 = √2·Hrms (`:533`).
  **Verified:** Baldock(H_map, tp_map)·k/σ reproduces the map's |fw| to 3 digits at every probed face
  (9.54e4 N/m² at the 23.5 m face). The same H at T = 8 s gives 2.8e3: **the floor period alone
  inflates the force ~34×** (F ∝ σ² at fixed H in deep water).
- The only cap: momentum `fwmax = 0.8·h^1.5/15` per uv (`sfincs_momentum.f90:600-602`; a hardcoded
  Tp = 15 s, γx ≈ 1). At h 32 m that is 9.7 m²/s² against an uncapped 93: the cap bites, but it still
  equals a ~3 % water-surface slope across the face (a strong surf-zone setup slope is ~0.1 %).
- No cap on hm0 beyond the gammax clip; no cap on Dw.

## 5. Fixes, ranked

| fix | root or symptom | verdict |
|---|---|---|
| **Miche Hmx** `0.88/k·tanh(γkh/0.88)` for short waves **and Baldock on the uncapped H** | ROOT (the unphysical branch) | Removes the high-energy short-period state: at T 1.3 s Hmx = 0.37 m, D/E → 2.24α/T ≈ 1.7 s⁻¹ ≫ cg/ds. Reduces to γh in the surf zone (kh→0). One sentence in a paper (Battjes & Janssen 1978 / Baldock 1998 with a Miche height). Changes Hs a little for long swell in 10–30 m water: re-baseline. Upstream has the line commented out (`main` :166). |
| **Under-relax DoverE, DoverA (0.25)** | ROOT of the cycle (convergence) | Upstream default since v2.4.0. Converges the scalar model (table). Alone it converges TO the unphysical branch. |
| Warm start (keep the last call's ee/aa/σ) | removes the floor START | Upstream keeps ee across calls (σ still reset to Tpini). Cheaper calls. Carries a spike forward if one forms: only with the two above. |
| Per-node convergence (`diff(k)/max(ee(:,k))`) / no permanent freeze | diagnostic + accuracy | Stops one spike freezing everything else. Does not remove spikes. |
| Force from the dissipation the solve applied (upstream 8177b3c) | symptom (force) | Physically right (force = energy actually removed); kills the 1000× forces, not the hm0. Cheap. |
| hm0 ≤ γh clamp at output / smaller gammax | symptom | **Would not catch the Narrows spike:** Hrms/h there is 0.52 < 0.78. |
| Keep the previous field when a call caps | symptom | **Misses spikes in converged calls** (h 17, 21, 23, 24, 26: 17–20 m). |
| sigmax / Tpini | symptom | Moves the window (3 s still unstable at 50 m); Tpini > floor alone not tested. |
| fix stale `E(k)` in DwAk | separate bug | Upstream fixed. Changes breaking-zone periods everywhere: own re-baseline. |

**Smallest patch I would propose** (pseudo-diff, NOT applied; `snapwave_windsource.f90` +
`snapwave_solver.f90`):

```
 compute_celerities (snapwave_windsource.f90:86)
-      Hmx =gamma*hh
+      Hmx = 0.88/kwav*tanh(gamma*kwav*hh/0.88)        ! nj-miche: depth- AND steepness-limited
 compute_wave_field (snapwave_solver.f90:85)
-         Hmx(k)       = gamma*depth(k)
+         Hmx(k)       = 0.88/kwav(k)*tanh(gamma*kwav(k)*depth(k)/0.88)
 sweep (snapwave_solver.f90:727, and :558/:588 at the initial condition)
-                  Hk = min(sqrt(Ek/rhog8), gamma*depth(k))
+                  Hk = sqrt(Ek/rhog8)                  ! Baldock sees the real H (as upstream)
 sweep (:303, :765, :781)
-   real*4 :: fac=1.0
+   real*4 :: fac=0.25                                  ! nj-relax (upstream default)
-                  DoverE(k) = (Dwk + Dfk + Dvegk)/max(Ek, 1.0e-6)
+                  DoverE(k) = (1.0-fac)*DoverE(k) + fac*(Dwk + Dfk + Dvegk)/max(Ek, 1.0e-6)
                   (DoverA already relaxed with fac at :781)
 output (:1057)  force from the dissipation the balance applied
-               call baldock(rho, g, alfa, gamma, depth(k), H(k), 2.0*pi/sig(k), 1, Dw(k), Hmx(k))
+               Dw(k) = min(Dw_from_H(k), DoverE(k)*E(k))   ! as upstream 8177b3c
```

`DoverE(k)` would need to start at 0 each call (it does: local array, `:359`) and the first-sweep
value un-relaxed, as upstream does for DoverA. Verification plan (needs a build + user approval): the
toy reproducer, then a 6 h cut of 2.1.0 across hours 44–49 on both engines, with an instrumented log of
the 20 largest-hm0 nodes per iteration; then a full premier re-baseline (it is a new engine label).

## 6. Upstream history since our base (091f531 = v2.3.3)

Local clone `~/nj_sandy_sfincs/SFINCS-src-main` reaches 886d10a (2026-09-08); later commits read
through `gh api` (Deltares/SFINCS `main` head 41395a1, 2026-11-28; releases v2.4.0 Galibier 2026-06-15,
v2.5.0 Hautacam 2026-11-02). Commits touching the SnapWave solver / forcing:

| commit | date | what changed that matters here |
|---|---|---|
| 1f1d828 Galibier (#341) | 06-15 | **Hk = H(k), uncapped** (own energy, not the upwind sum) + `snapwave_baldock_exponent` (default 2: D × (H/Hmx)² above Hmx, so breaking no longer saturates); **under-relaxation `relax_factor_DoverE/DoverA` 0.25**; **E(k) refreshed every sweep** (stale-E bug gone); **no per-call ee reset (warm start of ee; σ still reset to Tpini)**; niter now counts iterations (×4 sweeps); converged if `error < crit OR %ok > 99`; post-solve depth limit scales ee only; **gammax default 999 (clip off)**; F from the sweep's Dw (not recomputed); momentum cap `fwmaxfac = 0.25√g ρ gammax²/tp` (with gammax 999: effectively no cap, "issue for Buckley solved if no limiter at all") |
| f40a840 (#351) | 07-13 | ee directional edge rows first-order upwind (the Thomas solver silently dropped the periodic wrap) |
| 2472ede (#371) | 10-08 | boundary spectra on the final θ grid (our winddir fix, credited); wind-only runs |
| 9491715 2026.02 (#383) | 11-02 | release prep; solver refactor, vegetation split out |
| 5d38018 (#458) | 11-25 | geographic grids |
| **8177b3c (#444)** | 11-25 | **"Fix excessive SnapWave wave forces at nearly dry nodes": Dw scaled to ≤ DoverE·E (what the solve removed)** before F |
| 7703ae8 (#454) | 11-27 | Neumann nodes at refinement edges; cg_ig copied to Neumann nodes (an IG self-feeding gain) |

Unchanged on `main`: `Hmx = γh` (Miche line commented out), central-difference refraction in the interior,
Tpini = 1 s = sigmax floor and the σ reset each call, global-eemax criterion with a permanent freeze.

**Would upstream remove the spikes?** Inferred, untested: the cycle (relaxation) and the saturated
sink (uncapped H, exponent 2) are addressed, and 8177b3c caps forces at UNCONVERGED nodes. But the
unphysical short-period branch remains (no steepness limit; a 1.3 s wave in 32 m still meets no sink
below H ≈ 0.5γh ≈ 12 m), a spike in a converged call keeps its force (the solve did remove it), the
log would call such calls "converged" at %ok > 99, and with gammax 999 the momentum cap is gone. Moving
to upstream is also a full engine change (breaking, IG, niter semantics).

## Files

`probe_spikes.py/.txt` (face table: depth, hm0, Hrms/h, tp, dir, |fw|, Baldock F at tp and at 8 s),
`probe_mask.py/.txt` (ASCII neighbourhood with snapwavemsk), `floor_census.py` →
`floor_census_rainoff.txt` (per hour, capped/converged), `lagged_sink.py/.txt` (the scalar cycle),
`toy1d.py` (1-D port of the wind branch, converges: negative result).
