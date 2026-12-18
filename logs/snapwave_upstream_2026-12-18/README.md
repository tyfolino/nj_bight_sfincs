# Our SnapWave engine vs upstream's latest (2026-12-18)

The user's ask (12-18): Model 3.0 should run on the LATEST upstream SnapWave, carrying our parallel sweep and fixes, so
that PRs are made against current code, not v2.3.3.

Upstream bare clone: `/scratch/tpj8/sfincs-build/upstream.git` (cloned 12-18).

| ref | commit | date |
|---|---|---|
| our base | v2.3.3 `091f531` + our patches (`src-miche`, `54764fb`) | 2025-05 / 2026-11-04 |
| last release | `v2.5.0_Hautacam_release` `9491715` | 2026-11-02 |
| main | `20eb822` | 2026-12-16 |
| **SnapWave work branch** | `Enh/stable_snapwave_version` `2c4301b` (main merged in; has #494–#498, which main lacks) | 2026-12-18 |

Since v2.3.3, the SnapWave sources show +9,330 / −2,192 lines on the work branch. `snapwave_solver.f90` alone is +2,296
lines changed, and a 4,045-line RF table was added. There are 24 SnapWave commits since v2.3.3. Those relevant here:
- #371, wind bug fix;
- #444, excessive wave forces at nearly dry nodes;
- #454, Neumann boundaries at refinement edges;
- #462, Neumann nodes updated WITHIN each sweep;
- #463, cold / relaxing nodes held back from the convergence flag;
- #484, DwAk energy and calm-wind fixes;
- #460, spatial friction;
- #494 / #497, IG source term; `snapwave_gammaxig`;
- #498, staircase gaps next to masked-out corner cells.

## Our fixes against the work branch (read from the source, `git show Enh/stable_snapwave_version:<file>`)

| ours | upstream now | still needed? |
|---|---|---|
| winddir (boundary spectra on the final theta grid, FINDINGS §43) | `call build_boundary_support_points_spectra()` active (`snapwave_boundaries.f90:660`) | **no** (upstream fixed) |
| igk: IG wavenumber from `sigm_ig` | `sigm_ig` used (`snapwave_solver.f90:141,151`) | **no** |
| igk: wavemaker `angfac` | written as `cos/sin(phi − 0)`, not our `max(−sin phi, 0)` | check that it is equivalent (orientation, §47) |
| igseed / wmseed (fixed seeds; closed-form wavemaker phase) | no `random_seed` anywhere in `source/` | **yes**, a PR candidate |
| swomp-2 wavefront-parallel sweep | the node sweep (`do count …`, line ~891) is still SERIAL; only the per-sweep pre- and post-loops are `!$omp parallel do` | **yes**, the main PR. The port must add #462's in-sweep Neumann copy as a dependency edge in `swomp_levels` |
| miche-3: pass `baldock_opt` | `snapwave_baldock_opt` is COMMENTED OUT (`snapwave_input.f90:78`). Breaking is strengthened instead by `snapwave_baldock_exponent` (default 2): f = (H/Hmax)^iexp "to enhance breaking when H > Hmax … where Baldock dissipation can be too low in the surf zone" | **no**: our D2 cut tests an option upstream dropped. Upstream's knob addresses the same problem (FINDINGS §64) |
| `snapwave_gammax` 2 | default **999** (no cap); separate `snapwave_gammaxig` 1.0 | a setting, not a patch |
| apex-hole mask closure | #498 closes staircase gaps next to masked corner cells | check if it is the same defect |
| flux form, hk uncapped, relax, warm start (miche-1/2) | #444 (near-dry forces), #463 (relaxing nodes): related, not read | check |

## What it means

- Moving to the latest SnapWave = moving to the latest SFINCS: SnapWave lives inside it. Flow-side changes since v2.3.3
  include the input rewrite (#354) and the NetCDF output redo (#326). Our readers and `sfincs.inp` keys must be checked.
- FINDINGS §47 (09-18): v2.4.x was REFUSED on v3. Unclamped (`gammax` 999), it exploded at hour 1. Clamped, it gave
  1.1–1.4× the setup. Upstream's #444 / #454 / #462 / #463 may address the causes, so it is worth re-testing on the 3.0
  domain before porting anything.
- A new engine is a breaking / setup epoch (§47). Model 3.0 is a new mesh anyway, so the two epochs can coincide.

## Proposed order (not started)

1. Pin `Enh/stable_snapwave_version` at a commit (2c4301b today) and build it stock.
2. Engine gate on the nj2w 2012 final bed, 40 h spin-up + peak cuts, as `logs/breaking_fix_2026-12-18/`:
   - stock defaults (`gammax` 999, `baldock_exponent` 2);
   - and `gammax` 2.

   Does it still explode, and does breaking now bind?
3. Port, in order: the seeds (small) → the wavefront sweep (re-derive the levels with #462; bit-identical to the
   upstream serial build) → whatever of mask / flux / relax is still needed after step 2.
4. Check the readers and keys against #354 / #326 on the 3.0 toolchain.
5. PRs against the work branch, rebased at the time.
