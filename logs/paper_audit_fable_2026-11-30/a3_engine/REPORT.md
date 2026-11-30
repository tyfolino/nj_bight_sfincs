# A3: engine, numerics, reproducibility, re-runnability (Fable audit, 2026-11-30)

(Returned as text by the reviewer, whose Write tool was refused; saved verbatim by the main session. Check scripts beside
this file: `snapwave_caps.sh`, `hm0_physical.py`, `out/hm0_physical_sandy2012.txt`. Nothing tracked was edited; the
engine was not compiled or run.)

## Ranked findings in brief

1. **F1 (b, then c): SnapWave does not converge at the storm peak.** The 2012-bed Sandy premier caps 21 of 73 calls, including hours 42–49 consecutively, with 89.0 % of nodes converged at hour 48. Irene caps 58 of 100 and Dec 2022 caps 70 of 103.
2. **F2 (b): the waves-on noise band was never measured on nj2**, and several quoted Δs sit inside the old v4 band. There is no band for CSI at all.
3. **F3 (a): the paper's model version is not frozen, tagged or described.** `MODEL_VERSION` says 2.0.0 while `PREMIER_ARMS` points at 2.0.1 arms; MODEL.md §8–9 are the 1.1.0 recipes.
4. **F4 (b): a third party cannot rebuild the runs today.** The production engine commit, the frozen mesh, templates and beds are single copies on purgeable scratch; there is no data checksum manifest, LICENSE or CITATION.
5. **F5 (b, cheap): bit-identity is proven on the v4 mesh only.** There is no nj2 repeat and no cross-CPU test of the swomp-2 engine, and the 2012 premier ran on icelake while its twins ran on emeraldrapids.
6. **F6 (b): two of the four physics patches are not filed upstream** (the drafts sit in `docs/upstream/`).
7. **F7–F10 (c/d):** fixed seeds give one IG realisation; the engine uses one mean wave direction for the whole boundary; no subgrid-level sensitivity on this mesh; two small test gaps.

---

Fix classes: **(a)** must fix before the final version is adopted · **(b)** fix or test before submission · **(c)** state as a limitation · **(d)** reviewer may ask, have the answer ready.

## What I actually checked (files, not summaries)

| check | how | result |
|---|---|---|
| Production binary is the documented one | `sha256sum $(cat hpc/production_engine.txt)` vs `BUILD_INFO` vs the runs' `engine.txt` | all `dd78d82a…` |
| The tracked patches reproduce the production source | `git archive 091f531 source` into scratch, `git apply snapwave_igseed_wmseed_v2.3.3.patch`, `patch -p1` swomp, `patch -p0` swomp2, then `diff -r source/src` against `/scratch/tpj8/sfincs-build/src-swomp-2/source/src` | 0 differing lines |
| Each patch, line by line | the three patch files, the patched sweep body (`snapwave_solver.f90` 676–990), `sfincs_wavemaker.f90`, `sfincs_initial_conditions.F90` | §2 |
| hydromt-sfincs patch = what is installed | `git diff` of `~/nj_sandy_sfincs/hydromt_sfincs` (at `d8514d64`) vs `hpc/patches/quadtree_mixin_pad2.patch` | identical; installed hydromt 1.4.1, xugrid 0.15.3, numpy 2.5.3 match the lock |
| Bit-identity evidence | `logs/snapwave_fullrun_2026-11-01/byte_compare_*`, `negative_control.txt` | present: full 72 h, map + his, 16 and 64 threads; the compare tool does flag a different run |
| Which runs were resumed | `restart_history.txt` + `engine.txt` of every run under `experiments/nj2w_bed2012` and `nj2w_bed2026` that the plan or `PREMIER_ARMS` names | all waves-on runs `segments 0`, `restart_count 0`; one waves-off tide run resumed (`tide-0ft-msl2026-spring6d`) |
| SnapWave convergence in the paper runs | `snapwave_caps.sh` on six `sfincs.log` | F1 |
| Wave fields at the Sandy peak | `hm0_physical.py` on the 2012-bed premier map (holder job) | F1 |
| Initial-condition file read | file size 17,202,584 B = 4,300,646 active points × 4 B; engine reads `inizs4` (real*4, stream) | consistent (the log's "real*8" warning is a stale upstream message) |
| Unit tests | `python -m unittest discover -s tests` on the holder | 658 tests, OK, 7 skipped, 47 s |
| Imposed wave direction handling | `snapwave_boundaries.f90:668` + the premier's `snapwave.bwd` / `.bhs` | F8 |

Not checked: that Deltares PR #371 is merged (no network check); the v2.3.3 default of every `sfincs.inp` key; the contents of OneDrive; whether the fork on GitHub holds the production branch (local refs only).

## 1. Findings, ranked by consequence for the paper

### F1. SnapWave does not converge at the storm peak, and the unconverged field is held for the hour: **(b) test, then (c)**

*Reviewer:* "Your wave solver ends at its iteration cap in a third of its calls, including every call through the peak, with up to 11 % of nodes unconverged. Why should I believe the 0.15 m you attribute to waves, or any wave map?"

Evidence, read from the logs today (`snapwave_caps.sh <log>`); all runs uninterrupted, production engine, 64 threads:

| run | calls | capped | lowest %ok | note |
|---|---|---|---|---|
| Sandy, 2012 bed, 2.0.1 premier (job 64341533) | 73 | 21 | 89.0 | capped at hours 42–49 **consecutively** (landfall ≈ h 47.5, harbour peak h 48–50); h 48: error 1.00, 89.0 % ok; h 45: 93.2 % |
| Sandy, 2012 bed, rain-off twin (64270363) | 73 | 22 | 88.3 | |
| Sandy, 2026 bed premier (64523107) | 73 | 22 | 89.9 | |
| Sandy, 2026 bed `bed-final2026cooper` (64542307) | 73 | 22 | 89.1 | |
| Irene, 2012 bed (64530300) | 100 | **58** | 84.0 | median error at the cap 1.0 |
| 23 Dec 2022, 2026 bed (64539783) | 103 | **70** | 84.9 | median error at the cap 1.0 |

- `%ok` is the share of the 3,386,040 SnapWave nodes that met the criterion, so 89 % means about 370,000 nodes did not. FINDINGS §44 describes a capped call as "a handful of cells never settle while the field is done". That was written for calls at 96–99 %; it does not hold for these peak hours or for the two holdout storms.
- `dtwave = 3600`: the field from a capped call forces the flow for the next hour, while the surge rises about 1 m.
- Wave field at the peak, 2012-bed premier, SnapWave faces deeper than 1 m:
  - `hm0` maximum 15.7–18.3 m at hours 40–46 (10–11 m at hours 47–52), with 10–320 faces above 12 m in those hours.
  - 1,200–3,400 faces with `hm0` > 1.5 × depth every hour. The engine's `snapwave_gammax` default is 2.0 (`sfincs_snapwave.f90:662`), so the solver allows this.
  - Stored wave force: p99 24–50, but the maximum is 5,600–13,900 at hours 39–42 and 45–47. FINDINGS §44 (f) calls O(1–10) physical and traced a 34,000 value to a spurious wave.
- The cause on record is wind growth with the period at its floor (§44 (g)). Raising `snapwave_niter` to 800 did not remove it and itself moved Keansburg 0.39 m in a 6 h cut (§44 (e)). MODEL.md §5 says the cap count was "not recounted here" for 2.0.

Consequence. The headline wave contribution (waves-off minus waves-on ΔRMSE +0.149 [+0.054, +0.252], n 163) is far larger than this could reverse, so "waves matter" stands. What does not stand unqualified:
- any wave-height or wave-force map;
- the size of the wave contribution to the decimetre;
- the noise band described as physics (it is most likely this non-convergence seen from outside; F2);
- the holdout storms' waves-on results, whose wave field failed to converge in 58–68 % of calls.

Cheapest fix, in order:
1. **(b)** Report the cap count and lowest %ok for every waves-on run in the paper (one table column).
2. **(b)** Locate the unconverged nodes at hour 48 from the stored fields (period at the floor, `hm0` > depth) and show whether any scored mark, gauge or MOTF-scored area sits among them. If none do, that is a one-sentence defence.
3. **(b)** One run through the peak at `snapwave_niter` 400 on nj2 (2.5 h), read beside the null set of F2.
4. **(b)** Do the same count for Irene and Dec 2022 before F7 / T4 is drafted. With 58–68 % capped, a waves-off twin is the defensible headline for those storms unless step 2 clears them.
5. **(c)** State it: stationary solver, wind growth on, not converged in N of M calls, `hm0` never published unclipped.

Confidence: counts and field statistics high; attribution of the noise band to this, medium.

### F2. The waves-on noise band has not been measured on the paper's mesh, and several quoted Δs sit inside the old one: **(b)**

*Reviewer:* "Your intervals are bootstraps over marks. You show yourself that a 0.008 % change in air density shifts NY-bay marks coherently. A bootstrap over marks cannot see a shift that has one sign at 44 of 46 marks."

- The band was measured on the v4 mesh (1.0.0): gauge peak median 2.1 cm, max 10.4 cm; per mark p90 8.3 cm, max 18 cm. No null pair exists on nj2 (plan S2, not run).
- It was measured with **two** copies; a maximum from two members is a lower bound.
- Quoted waves-on Δs inside or near that band:
  - 2026 bed − 2012 bed ΔRMSE +0.044 [−0.003, +0.123];
  - 2.0 vs 1.1.0, −0.002;
  - premier vs rain-off, 0.322 vs 0.331, and CSI 0.795 vs 0.811;
  - Hell Gate test, `east_river` bias +0.106 → +0.022 and "harbour + Raritan ~3 cm";
  - any per-basin bias difference in the NY bays or Delaware.
- No band exists for CSI / POD / FAR.

Fix **(b)**: run the null set on nj2, 2012 bed, Sandy, with 4 copies rather than 2 (2.5 h each), and report per-mark, per-gauge, per-basin and CSI bands. Then adopt one plain rule: **a sensitivity that does not need waves is measured on a waves-off pair** (zsmax p99 0.18 mm), as the dike set already was. Only the wave contribution itself is measured waves-on, quoted with the band beside the bootstrap interval. The bed comparison and the rain contribution can be re-read that way at no new waves-on cost. Confidence: high.

### F3. The model version the paper will cite is not frozen, tagged or described: **(a)**

- `nj_sfincs/premier.py`: `MODEL_VERSION = "2.0.0"`, but `PREMIER_ARMS` points at the 2.0.1 arms (`…+weir-seabright`; `…+weir-nwbulkhead+weir-seabright` on the 2026 bed).
- Six tracked files were modified and uncommitted at audit time, `premier.py` and `experiments.py` among them.
- `docs/MODEL.md` header says "Version 2.0.0 … 2026 bed … not yet run". The string "2.0.1" appears nowhere in `MODEL.md` or `CHANGELOG.md`. Git tags are `v1.0.0` and `v1.1.0` only.
- The 2.0.0 runs the paper plan §4 quotes (jobs 64003605 / 64003606) were retired to OneDrive on 11-29, and the beds are about to change again (`_subgrid_nj2_2012_final2`, `_subgrid_nj2_2026_final2`, `bed-final2026cooper`).
- `MODEL.md` §8 "Reproduce" and §9 are the **1.1.0 / 1.0.0** recipes (`NJ_DOMAIN=v4_refreeze_swz`, `setup_face_z.py --from v4_refreeze_swz --bed _subgrid_v1_1c`, `v11_premier.slurm`, `--time=20:00:00 --constraint=emeraldrapids`). Nothing there re-makes an nj2 run.
- §3's "results bit-identical on this run" and §5's "this domain's repeat is bit-identical" are inherited sentences about the v4 mesh.

Fix **(a)**: adopt the final beds as one act. Commit, tag `v2.0.x`, set `MODEL_VERSION`, write the CHANGELOG entry, rewrite MODEL.md §1, §7, §8, §9 for nj2 (both beds), and re-make every paper number on that tag. Carry no 2.0.0 or 2.0.1 number into the draft. Confidence: high.

### F4. A third party cannot rebuild the runs today; the pieces exist but are not archived: **(b)**

- **Engine source.** The production source is commit `54764fb` on branch `nj/v2.3.3-swomp-2` in `/scratch/tpj8/sfincs-build/src-swomp-2`, whose only remote is the local `~/nj_sandy_sfincs/SFINCS-src`. Scratch purges files unread for 90 days. Local refs show one fork branch (`fork/nj/snapwave-winddir-main`) and no sign the production branch was pushed. The tracked patches recover it exactly (checked), so nothing is lost, but "apply three patches at two `-p` levels" is not a citation.
- **Engine binary.** It links 42 shared libraries from the `sfincs-build` micromamba env, which has no lock file in `env/`, plus the host gfortran 11.5 runtime. `hpc/build_sfincs_native.sh` hard-codes `/scratch/tpj8/sfincs-build`.
- **Inputs.** `data/frozen_mesh_nj2`, `NACCS`, `elevation_v3`, `elevation_modern_2026`, every sealed template, bed table and run are on `/scratch`. The cold copy is a manual desktop pull to OneDrive, and `experiments/ARCHIVED.md` still lists `frozen_mesh_nj2` on the "next pull list".
- **Checksums.** There is no manifest under `data/`. The fingerprint covers `z` and `mask` of `sfincs.nc` only; `provenance.txt` records forcing by source name and size, not by hash.
- **Build chain.** Template and beds are "data, not rebuilt by one command", with hand steps. hydromt-sfincs is an unreleased commit (`d8514d64`, reports itself as 2.0.0rc2) plus a local patch. `hpc/environment.yml` (hydromt 1.3.1) contradicts the lock.
- **Repo.** No `LICENSE`, no `CITATION`. 26 tracked code / config files contain `/scratch/tpj8` or `/home/tpj8` paths.
- **Evidence.** `logs/` is gitignored (159 files force-tracked), so the bit-identity comparison and noise-band outputs that FINDINGS cites are not in what a reader of the repository receives.

Fix **(b)**, proportionate:
1. Push `nj/v2.3.3-swomp-2` to the public fork, tag it and archive the tag (Zenodo). SFINCS is GPL-3, so the fork must be too.
2. Deposit the **staged input directories as run** for the two Sandy premiers, plus `sfincs_his.nc`, the `zsmax` blocks, `engine.txt`, `sfincs.log` and a `sha256` list. Per run this is about 4.5 G: `sfincs.nc` 2.4 G, `sfincs_subgrid.nc` 1.7 G, meteo 0.36 G and the small files. `roughness.nc` (1.9 G) can stay out, because the engine logs that it ignores `manningfile` when a subgrid file is given. Do the same for one SLR / tide run.
3. Then claim only what is checkable: *"the deposited inputs and engine source reproduce the deposited outputs bit for bit on x86-64 with gfortran 11; the model-building scripts are provided for transparency."*
4. Lock the `sfincs-build` env, add `LICENSE` and `CITATION.cff`, cite hydromt-sfincs by commit hash as unreleased, and delete or regenerate `hpc/environment.yml`.
5. Until the deposit exists, get `frozen_mesh_nj2`, the two sealed templates and the final bed tables onto OneDrive.

Confidence: high.

### F5. Bit-reproducibility: true where tested, but not tested on the paper's configuration: **(b), cheap**

Sound evidence:
- The full 72 h 1.0.0 premier on swomp-2 is byte-identical (map and his, 2,020 iteration lines) to the unparallelised patched build at 16 and at 64 threads, with a negative control.
- A seeded 6 h cut repeated byte-identically between an emeraldrapids node and an icelake node on another cluster (§44 (d)); that was the pre-swomp engine.

Gaps:
- No exact repeat exists on the nj2 mesh or the 2.0 configuration (new wavemaker line, drainage structure, 3,994 weir points).
- Cross-CPU identity was never tested with swomp-2. The 2012-bed premier ran on **icelake** (`hal0307`); its rain-off twin and both 2026-bed premiers ran on **emeraldrapids** (`hal0416`, `hal0433`, `hal0432`).
- "Bit-identical to 1.0.0's engine" means identical to our own serial patched build, not to upstream v2.3.3.
- `NJ_SWOMP_WAVEFRONT` is an environment variable that switches the sweep path inside the binary; `engine.txt` does not record it.

Fix **(b)**: make one of the F2 jobs an exact repeat of the 2012-bed premier on the other CPU type at 16 threads and byte-compare. One run closes all three gaps. Record `NJ_SWOMP_WAVEFRONT` and `OMP_NUM_THREADS` in `engine.txt`. I expect it to pass.

### F6. A non-upstream engine is acceptable, but two of the four physics patches are not filed upstream: **(b)**

- Wind direction: a real bug; the fix is reported merged upstream (PR #371; not re-verified by me).
- IG wavenumber and wavemaker angle factor: backports of what v2.4.0 ships.
- IG seed and wavemaker seed / phase: reproducibility fixes. Upstream `main` still had the bug on 2026-10-22 by the repo's own test. The drafts in `docs/upstream/` are **not filed**.
- The two speed patches: bit-identical.

Fix **(b)**: file the two drafted issues (reproducibility, wavemaker frequency offset) before submission and cite their numbers. **(d)**: for "why not v2.4.x?", the answer on record is FINDINGS §47 (v2.4.0 changes short-wave breaking and shoreline setup), which means a re-baseline, not a patch swap.

### F7. Fixed seeds make one realisation, not a reproducible statistic: **(c)/(d)**

`nj-igseed-1` re-seeds before the Herbers draw on every call, so every boundary point and hour uses the same 400-component sample. `nj-wmseed-1` fixes the wavemaker's 100 IG phases for the whole run. The paper's IG signal is one draw. §44 (e) measured one sample against another at 0.2–0.36 m at NY-bay gauges in 6 h, the same size as the null band.

Fix: **(c)** say "one fixed realisation". **(d)** if the wavemaker stays in the headline, two more seeds would turn the claim into a range. The seed is a literal, so that needs a rebuild per seed; do it only if the wavemaker on/off run shows the wavemaker matters on 2.0. Confidence: medium-high.

### F8. Engine behaviours the methods section should not hide: **(c)**

- **One wave direction for the whole boundary.** `snapwave_boundaries.f90:668` reduces the imposed directions to one Hs-weighted mean per call, and every boundary spectrum is centred on it (upstream design, kept by our fix). In the premier's `snapwave.bwd` the 69 points differ from that mean by up to 25° at hour 48 (142.7°–183.1°), with a median per-hour maximum of 40°; the Hs-weighted mean departure is 4–6°. Confidence medium: I read the boundary routine, not every use of `wdt_bwv`.
- Wave force is short-wave breaking only; IG reaches the water only through the wavemaker (§45).
- `hm0ig` is 2–3× the published SFINCS value for a comparable storm (§45, §49); the injected IG size is not validated.
- First-order upwind advection, `alpha = 0.5`, mean time step 0.84 s (2012 bed) and 0.73 s (2026 bed).
- Stationary wave field updated hourly, tested on v3 only (§61: NY bays +0.040 m against 30 min updates).
- Restart files do not carry the SnapWave field, advection velocities, `zsm`, the wavemaker filter or `cna` soil state. All paper runs are uninterrupted (checked), so this is one sentence, but a stated rule.
- Unclipped `hm0` is not physical; the floodmap bleeds onto inactive ground unless screened; meteo files are in the engine's corner convention. All three are handled in code and each needs a line.

### F9. Subgrid and numerical settings: defensible, no sensitivity on this mesh: **(d)**

Subgrid tables: 10 levels, `weight_option "min"`, `max_gradient 999`, `huthresh 0.01`, `nrmax 2000`, native pixel 3.125 m. A referee may ask for the dependence on level count and on `huthresh` / `alpha`; one waves-off run with 20 levels answers it. `cdval = 0.001 0.0025 0.0025` keeps the drag flat above 28 m/s, a deliberate choice that needs a sentence and a reason. I did not check each key against the v2.3.3 default table. Confidence: medium.

### F10. Test coverage: **(d), small gap**

658 tests pass. They cover staging order, fingerprints, restart planning and stitching, the output-complete audit, meteo grid, weir counting and scoring. Missing:
- a test that applies the tracked patches to a v2.3.3 tree and checks a recorded hash;
- a test that `MODEL_VERSION`, `PREMIER_ARMS`, the CHANGELOG and the MODEL.md header agree (it would have caught F3).

The toy plane-beach reproducer (about 1 s) run against the production binary would be the one end-to-end engine test.

## 2. Each engine patch, read from the diff

| patch | kind | what it changes | my reading | describable as |
|---|---|---|---|---|
| `nj-winddir-fix-1` | **bug fix** | with wind growth on, boundary spectra were built on a wave-centred grid, the grid was then re-centred on the mean wind and the spectra copied by bin index, so swell was launched downwind. Now built after the final grid, centred on the imposed mean direction; guards a zero-sum lobe; warns when `sector < 360` | correct; no effect with wind growth off | "a boundary-direction bug, fixed upstream" |
| `nj-igk-fix-1` | **backport** | IG wavenumber from the IG frequency, not the short-wave one; wavemaker angle factor `max(−sin φ, 0)` | correct as algebra; I did not diff against v2.4.0 | "two corrections taken from v2.4.0" |
| `nj-igseed-1` | **reproducibility** | fixed `random_seed` before the Herbers draw, every call | correct; one fixed sample (F7); no formula changed | "random numbers seeded" |
| `nj-wmseed-1` | **reproducibility** | fixed seed before the wavemaker phase draws; phase in closed form `2πft + φ0 + dφ·t` in double precision, replacing an accumulated single-precision sum | correct; `t` is `real*8` there; same frequencies as stock; identical to stock when `tstart = tref` (Sandy: yes) | same sentence |
| `nj-swomp-1` | **speed** | OpenMP over per-node loops; parallel `maxval` / `minloc` that keep the serial first-occurrence rule; leaked scalars (`Ak`, `Hk`) re-derived | correct; one benign shared write (`a = 1`, a dead debug variable) | "parallelised, bit-identical" |
| `nj-swomp-2` | **speed** | Gauss–Seidel sweep run level by level, so nodes of one level share no data | correct for the body's dependencies (reads other nodes only through `prev`, writes only its own entries); serial fallback with Neumann nodes or vegetation | same sentence |
| hydromt `quadtree_mixin_pad2` | **builder crash fix** | pads a one-cell-wide chunk to two cells | values for real cells unchanged by construction | "one robustness patch to the builder" |

## 3. Simplicity and explainability (added criterion)

### 3.1 What a methods section has to describe

1. **SFINCS v2.3.3 + SnapWave with wind growth on, IG on (Herbers boundary) and a wavemaker line.** These three are modelling choices, and they are what make the engine hard to describe.
2. **Two bug fixes / backports** (wind direction; IG wavenumber and wavemaker angle): one sentence, citing upstream.
3. **Seeding:** one sentence, plus "one realisation".
4. **Parallel sweep:** one sentence ("bit-identical output"), evidence in the supplement.

Non-default settings that need a number in the setup table, from the premier's `sfincs.inp`:
- Waves: `snapwave_wind 1`, `snapwave_dtheta 5`, `snapwave_sector 360`, `snapwave_gamma 0.78`, `snapwave_fw 0.01`, `snapwave_niter 200`, `snapwave_hmin 0.01`, `dtwave 3600`, `snapwave_igwaves 1`.
- Flow: `alpha 0.5`, `advection 1`, `viscosity 1` / `nuvisc 0.01`, `huthresh 0.01`, `btfilter 60`, `tspinup 3600`, `rhow 1024`, `latitude 39.86`, `cdval 0.001 0.0025 0.0025` at 0 / 28 / 50 m/s.
- Other: infiltration `cnb`; binary initial level 0.0 m with one held pool; subgrid 10 levels at 3.125 m pixels.

### 3.2 What could be dropped, and at what cost

| item | drop it? | cost | view |
|---|---|---|---|
| swomp-1 / swomp-2 | no need | none: bit-identical, so the science is the unparallelised engine | keep; one sentence |
| winddir fix | only by moving to an upstream release containing PR #371 | that release also carries v2.4's breaking changes (§47): a full re-baseline | keep; cite upstream |
| igk fix | same | same | keep; cite v2.4.0 |
| igseed + wmseed | only by turning IG and the wavemaker off | next row | keep while IG is on |
| **IG + wavemaker (a choice, not a fix)** | possible | measured so far: IG without a wavemaker ΔRMSE +0.0005 [−0.0024, +0.0036] (v3, n 94); wavemaker open-coast paired median +0.021 m, beachfront marks only (v3); no on/off pair on 2.0 | **the one real simplification available**: it would remove three of the four physics patches, F7, the unvalidated IG size and the resume fragility. It is the user's and supervisor's call (standing preference: IG on). The wavemaker on/off run on 2.0, listed as optional in the plan, decides it; I would make it non-optional |
| wind growth in SnapWave | possible in principle | §61 (d) says wind-off "diverges on this" mesh; it is the reason for the winddir patch and the main driver of F1 | not small; keep and report F1 |
| `snapwave_niter 200` | no | raising it does not converge and moves the answer by a noise-sized amount | keep; describe as a cap that is reached |

Simple rules for the paper, one sentence each:
- Every run is uninterrupted, on one engine binary (sha256 given), from inputs with a stated fingerprint.
- A sensitivity that does not involve waves is measured on a waves-off pair; a waves-on Δ is quoted with the measured null band beside its bootstrap interval and is not interpreted below the band.
- Wave fields are reported clipped and only as context; the wave contribution is reported through water levels.
- Outputs are bit-reproducible from the deposited inputs and engine source (after F4 and F5).

### 3.3 Proposed engine / numerics paragraph, and what each sentence rests on

> (1) Simulations use SFINCS v2.3.3 (subgrid quadtree, first-order upwind advection, α = 0.5) coupled to its stationary wave solver SnapWave, with wind growth, 5° directional bins over 360° and hourly wave updates. (2) Infragravity energy is generated at the wave boundary following Herbers and introduced to the flow along a wavemaker line near the 5 m contour. (3) Four source changes were made: a correction to the direction of the imposed boundary spectrum when wind growth is active (since merged upstream), two corrections taken from v2.4.0 (infragravity wavenumber; wavemaker orientation), and fixed seeds for the two random-phase draws, so that a run repeats exactly and represents a single realisation of the infragravity signal. (4) The wave solver's directional sweep was parallelised without changing its output: results are bit-identical to the serial code, and a 72 h storm on 5.2 million cells takes about 3 h on 64 cores. (5) The wave solver reached its iteration limit in N of 73 hourly calls, including the hours of peak surge, with at least X % of nodes converged; wave heights are therefore not interpreted individually. (6) Because the coupled wave–flow solution amplifies small input changes, differences between two wave-resolving runs are reported against a null band measured from K runs that differ only by a negligible change in air density (Supplement S2). (7) All runs were uninterrupted. (8) Engine source, inputs as run and outputs are archived at [DOI].

| sentence | rests on | status |
|---|---|---|
| 1 | `sfincs.inp` and `sfincs.log` of the premier (read) | true now |
| 2 | log: "IG bc using Herbers: yes", 8 polylines / 7,934 wavemaker points; MODEL.md for the contour | true now; IG size unvalidated (F8) |
| 3 | the patch file (read); the PR #371 merge and the v2.4.0 equivalence were **not verified by me** | check both before writing "merged" and "taken from" |
| 4 | `logs/snapwave_fullrun_2026-11-01/` (v4 mesh, 16 and 64 threads) | true on v4; needs the F5 repeat to be true of the paper's runs. Timing: this premier's log gives 11,182 s; the plan's 2.4 h figure is the 2.0.0 run |
| 5 | F1 table: N = 21, X = 89.0 (2012 bed) | true now; re-count on the final runs |
| 6 | nothing on nj2 yet (F2) | **needs the null set** |
| 7 | `restart_history.txt`, `engine.txt` (read) | true now for every waves-on run; re-check on the final runs |
| 8 | F4 | **needs the deposit** |

## 4. Sound, and worth documenting as strengths

- The patches in the repository reproduce the production source exactly, and the binary hash is recorded in every run.
- The parallelisation preserves the serial Gauss–Seidel read order and the intrinsics' tie rules, and was verified on a full production storm with a negative control. It is publishable upstream on its own.
- Finding and fixing the unseeded random draws, showing seeded runs repeat across clusters, and measuring the residual noise band honestly are real contributions for SFINCS users.
- Every waves-on run a paper number would come from is uninterrupted, on one binary, with host, job, thread count and restart count recorded. The fingerprint check on the staged copy and the output-complete audit are real protections.
- The binary initial-condition path is consistent between writer and engine.
- The environment lock is explicit with md5s and matches what is installed; the hydromt patch matches the working tree.
- 658 unit tests pass in under a minute.

## 5. Proportionate robustness improvements

1. Record in `engine.txt` / `provenance.txt`: the repository commit and dirty flag, `OMP_NUM_THREADS`, `NJ_SWOMP_WAVEFRONT`, and the SnapWave cap count and lowest %ok. Put the last two in `metrics.csv` so no waves-on row is read without them.
2. Have the check-in warn (not gate) when a waves-on run's cap share passes a stated fraction.
3. Add a test that `MODEL_VERSION`, `PREMIER_ARMS`, the top CHANGELOG entry and the MODEL.md header name one version.
4. Add a test that applies the three engine patches to `git archive 091f531` and compares a recorded tree hash.
5. Write a `sha256` manifest for `data/frozen_mesh_nj2` and the two sealed templates at freeze time.
