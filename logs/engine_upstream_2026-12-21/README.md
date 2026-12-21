# Engine update: our SnapWave onto upstream's latest, with our fixes (2026-12-21)

User 12-21: "Bringing our snap wave in line with upstream and our fixes". The plan is the "Proposed order" in
`../snapwave_upstream_2026-12-18/README.md`. This file is the record and is edited in place. Nothing here touches
`hpc/production_engine.txt`. Nothing goes upstream (no PRs or comments).

## 1. Pin + stock build — DONE

| | |
|---|---|
| pin | `Enh/stable_snapwave_version` **`2c4301b6fa3d7c64e5651fa974723bf3c6b1953e`** (2026-12-18 12:04 +0100, "Bump date"). `git ls-remote` on 12-21: the remote head has not moved since 12-18, so there is nothing new since the 12-18 read. `main` = `20eb822`. `PIN.txt` |
| source | `/scratch/tpj8/sfincs-build/up-src-2c4301b` (clone of `upstream.git`, branch `pin-2c4301b`, clean) |
| binary | `~/nj_sandy_sfincs/sfincs-native/up-2c4301b6-stock-gf11/bin/sfincs`, sha256 `27e18eb1…f745`, stamp `src=2c4301b diff=e3b0c442 (clean)` |
| build | `hpc/build_sfincs_native.sh` unchanged: host gfortran 11.5, `-fopenmp -O3 -fallow-argument-mismatch -w`, bundled netcdf-fortran, netcdf-c 4.10.1 (sfincs-build env); log `/scratch/tpj8/sfincs-build/build_up-2c4301b6-stock.log` |
| Build-Revision | `$Rev: v2.5.1beta Hautacam+branch:stable_snapwave_version` |

## 2. Inputs and readers (#354 input rewrite, #326 NetCDF output)

### Read from the source (12-21)

**inp keys.** I took the union of every key in the 2.1.0 premier, the waves-off twin, nj3r run 1 and the
breaking_fix D0m2 cut, and checked each one against the upstream sources:
- Every key is still read (upstream's `get_keyword` also accepts legacy aliases and logs a warning when one is
  used). The one exception is **`storeqdrain`**, which upstream no longer reads: drain discharge now goes to the
  his file as `drainage_discharge` without that switch.
- Logical keys accept `1`, so our `snapwave_igwaves = 1` style still parses.
- Upstream ignores keys it does not know, such as our `snapwave_nj_*` (no error).

**DEFAULTS that changed under our feet.** Our inp files leave these unset, so a stock upstream run takes the new
values:

| key | ours (v2.3.3) | upstream 2c4301b |
|---|---|---|
| `snapwave_gammax` | 2.0 | **999** (no cap) |
| `snapwave_gammaig` | 0.2 | **0.7** (IG breaking) |
| `snapwave_baldock_exponent` | — | **2** (new: breaking × (H/Hmax)^2 when H > Hmax) |
| `snapwave_gamma_fac_br` | — | 0.45 (new, IG source term #494/#497) |
| `snapwave_gammaxig` | — | 1.0 (new) |
| `snapwave_mwind` | — | 2 (new) |
| `snapwave_waveforces_factor` | 1.0 | renamed `snapwave_waveforces_ratio` (we never set it) |
| `snapwave_igfac_spreading`, `_igfac_xi`, `_jadcgdx`, `_fwfile`, `_vegetation` | — | new, off / neutral |

The `gammaig` change alters the IG energy that reaches the wavemaker. A stock-vs-ours difference in the NY bays is
therefore partly this setting, not the solver.

**Restart file.** The layout written and read is unchanged (`write_rst_file` is identical; the reader remaps `zs`
to real*8 after reading real*4). Our hour-40 restart file should therefore resume on upstream, and the gate's
peak cuts test exactly that.

**Output names.** Every variable our code reads still exists: `zs`, `zsmax`, `hm0`, `msk`, `zb`, `point_zs`,
`point_zb`, `station_name`, `drainage_discharge`, `crosssection_discharge`, `mesh2d_node_x/y`, `total_runtime`,
`status`. Upstream adds `mesh2d_face_x/y`, `waterlevel(_max)`, `zvolmax`, `hm0_zs`, `valid_cell` and the
vegetation / urban-drainage variables. Dimension names and dtypes are checked at run time
(`reader_check.py`, gate step R0).

### Run-time check — PENDING (gate job 65680205, step R0, `out/reader_check_R0.txt`, `out/reader_check_S2.txt`)

`reader_check.py` runs five checks against our own engine's output on the same inputs:
1. map / his inventory diff (names, dims, dtypes, units);
2. `premier.output_complete`;
3. hydromt `read_results` plus `validate.core.his_series` / `his_bed`;
4. restart naming against `restart.RST_RE`, and `readable_until`;
5. `sfincs.log` warnings, and whether `log_calls.py`'s iteration regex still matches.

## 3. Engine gate — SUBMITTED, job **65680205** (`gate.slurm`, 64 c, 240 G, 24 h, requeue; queued 12-21)

The gate runs on the nj2w 2012 final bed, using the 2.1.0 premier's inputs with the apex hole closed (the
`sfincs.nc` of the 12-14 mask + flux run, as in `logs/breaking_fix_2026-12-18/`). The gate dirs are
`/scratch/tpj8/engine_gate/engine_upstream_2026-12-21/`.

| cut | engine | window | role |
|---|---|---|---|
| R0 | upstream stock | 0–1 h cold, 64 threads | reader check + first pace |
| N2 | our miche-2 | 40–52 h, resumed from `breaking_fix/spin`'s hour-40 restart | **null** (`rhoa` 1.2501): the waves-on noise band against D0m2 |
| U999 | upstream stock | 40–52 h, same resume | every upstream default (gammax 999) |
| U2 | upstream stock | 40–52 h, same resume | + `snapwave_gammax = 2` |
| S999 | upstream stock | 0–6 h cold (`tspinup` 3600) | FINDINGS §47: v2.4.x unclamped "exploded at hour 1" |
| S2 | upstream stock | 0–6 h cold | + gammax 2; writes a 3 h restart file (restart reader check) |
| reference | `breaking_fix/D0m2` (miche-2, 40–52 h) and `breaking_fix/spin` (miche-2, hours 0–6 of 0–40) | | already on disk |

- **How they run.** The five cuts run side by side (taskset core sets of 14 / 14 / 12 / 12 / 12 threads). The
  upstream node sweep is SERIAL, so threads beyond a few buy little.
- **Reads.** All the reads are in `out/`:
  - `read_gate.py` reports, per cut:
    - finite values / max |zs|;
    - hourly max hm0 and faces with hm0 > 10 m;
    - hm0/depth p50 / p99 / max on shallow wave faces, which is the breaking-binds test (≈ √2·γ ≈ 1.1 when breaking
      holds; growing toward the clip when it saturates);
    - window-zsmax Δ vs D0m2 over all wet faces and four boxes (NY bays, back bays, Delaware Bay, Atlantic beach
      strip), with **N2's Δ as the noise band**;
    - zs Δ vs spin for the cold cuts;
    - wall time and SnapWave calls converged / at cap.
  - Plus, per cut: `log_calls.py`, `engine_gate.py compare` vs D0m2, the `approx_gauges.py` / `approx_hwm.py`
    proxies (v210's scored error + Δ vs D0m2, with N2 as the null) and the gammax-2 `clip_census.py`.
- ⚠️ **Resumed waves-on cuts are compared only with each other.** A resume starts SnapWave cold and the wavemaker
  filter fresh, for every cut alike. A Δ of a few cm in the bays is inside the null band (CLAUDE.md §5).

**Result: not run yet.**

## 4. Our fixes against the pin

| ours | upstream 2c4301b | port? |
|---|---|---|
| nj-winddir-fix-1 | fixed (`build_boundary_support_points_spectra` called) | no |
| nj-igk-fix-1, IG k from `sigm_ig` | fixed | no |
| nj-igk-fix-1, wavemaker `angfac` | **identical**: all 16 `wavemaker_angfac` assignments and their neighbour / `idir` sequence match our patched v2.3.3 line for line (the 4 "from the north" cases are `max(-sin(phi), 0)`; the `cos/sin(phi − 0)` lines were never changed by us) | no |
| nj-igseed-1 (Herbers draw) | still `call RANDOM_NUMBER(P0(i))` unseeded in `compute_herbers` | **yes**: ported |
| nj-wmseed-1 (wavemaker phase seed + closed-form phase) | still unseeded `random_number(r)` and the accumulated real*4 `phi = modulo(phi + dphi*dt, 2 pi)` | **yes**: ported |
| nj-swomp-2 (wavefront-parallel sweep) | node sweep still serial | yes: plan below, not started |
| nj-miche-2 `snapwave_nj_fluxform` | upstream still forms the inflow as `cgprev*eeprev` (product of interpolations) | after the gate |
| nj-miche `nj_force_applied` | **= upstream #444** (8177b3c, our own comment says so) | no |
| apex-hole mask closure | **not #498.** #498 (dbfe6dd) adds the missing triangle at staircase corners, where a masked-out (`snapwave_mask` 0) corner cell left an inner node with no upwind points and Hm0 ≈ 0. A mesh-connectivity fix inside the SnapWave domain. Ours was an INPUT gap: flow-active water across the Sandy Hook–Rockaway entrance outside the SnapWave mask (wet dead edges 486 → 114). #498 may shrink the residual dead-edge count; it does not replace the mask closure (on nj3r the rule SnapWave area covers it) | no (input step) |
| nj-miche-3 `baldock_opt` | upstream dropped it for `baldock_exponent` | no |

### Seeds port — `nj-seeds_on_2c4301b.patch` (101 lines; `apply_seeds.py` makes it, with exact-match anchors)

- Source `/scratch/tpj8/sfincs-build/up-src-2c4301b-seeds` (branch `nj-seeds-on-2c4301b`).
- Binary `~/nj_sandy_sfincs/sfincs-native/up-2c4301b6-seeds-1-gf11/bin/sfincs`, Build-Revision
  `… stable_snapwave_version nj-igseed-1 nj-wmseed-1`. Same seeds as v2.3.3 (20121029 / 20121030 + 7919·i) and
  the same closed form, `cos(2πft + φ0 + dφ·t)` in real*8.
- Built 12-21 (sha256 `b1a6cee4…a3a8`, stamp `diff=62fd1ec27e6a01e4`, log `/scratch/tpj8/sfincs-build/build_up-2c4301b6-seeds-1.log`).
- **Repeat test: job 65680304** (`repeat.slurm`, 64 c, 6 h). Four 1 h cold cuts of the premier inputs run side by side: Q1 / Q2 on seeds, which must be bit-identical (`engine_gate compare` STRICT, exit 0), and P1 / P2 on stock, which are expected to differ through the unseeded draws. Results go to `out/repeat_*`. It is separate from the gate because SLURM spools a batch script at submit time, so an edit to `gate.slurm` would not have reached the queued job.

## 5. Plan: the wavefront-sweep port (the plan as written; what was built is §6)

Upstream's sweep (`snapwave_solver.f90` ~l. 891) has changed since swomp-2 was written:
- **#462:** Neumann nodes are updated directly after their inner node WITHIN each sweep (inverse map
  `neu_start` / `neu_list`, l. 626–653).
- **#463:** cold or relaxing nodes are held back from the convergence flag, with per-iteration counters.
- **#454:** `neuboundaries_light` connects each Neumann node to the quadtree neighbour opposite its open side.

`swomp_levels` (our level schedule, `hpc/patches/snapwave_swomp2_on_swomp1_v2.3.3.patch`) must be re-derived:
1. A node's level = 1 + the max level of its upwind points (`prev(1:2, itheta, k)` over all directions of the sweep).
2. **New edge for #462:** each Neumann node in `neu_list(neu_start(k):neu_start(k+1)-1)` gets level(k) + 1. Any
   node that reads a Neumann node as upwind sits after it, because inside one sweep the Neumann copy now carries
   energy along the edge.
3. The Neumann update is done by the thread that owns its inner node, in the same level step.
4. #463's counters (not-converged, held back) become OpenMP reductions. The held-back test itself is per node.
5. **Acceptance:**
   - the port at 1 thread is **bit-identical** to upstream's serial build on the gate cuts (as swomp-2 was to
     v2.3.3);
   - at N threads it is bit-identical to 1 thread (the level order makes the result thread-count independent);
   - then the pace on nj2w and nj3r.

The order after that, as 12-18: flux form if the gate still shows spikes → readers / keys fixes in nj_sfincs →
PRs against the work branch, rebased at the time.

## 6. Sweep port — BUILT; toys BIT-IDENTICAL; real-domain + pace job 65687051 (`swomp.slurm`)

### What (`nj-swomp_on_2c4301b-seeds.patch`, 689 lines, on the seeds tree)

| | |
|---|---|
| source | `/scratch/tpj8/sfincs-build/up-src-2c4301b-seeds-swomp` (copy of the seeds tree, branch `nj-swomp-on-2c4301b-seeds`, uncommitted on 2c4301b; the patch is `diff -ru` seeds → swomp and reproduces the tree) |
| binary | `~/nj_sandy_sfincs/sfincs-native/up-2c4301b6-seeds-swomp-1-gf11/bin/sfincs`, sha256 `43b2fd9e…211c`, stamp `diff=aed255ef3a948277`, same script / flags (`hpc/build_sfincs_native.sh`, gfortran 11.5, `-fopenmp -O3 -fallow-argument-mismatch -w`); log `/scratch/tpj8/sfincs-build/build_up-2c4301b6-seeds-swomp-1.log` |
| Build-Revision | `… stable_snapwave_version nj-igseed-1 nj-wmseed-1 nj-swomp-1 nj-swomp-2` |
| switch | unchanged from swomp-2: the level schedule is ON when threads > 1 and `NJ_SWOMP_WAVEFRONT` is unset, or `NJ_SWOMP_WAVEFRONT=1` (also at 1 thread); any other value = the serial sweep; always off with vegetation. Log line on the first call unchanged (`nj-swomp-2 wavefront sweep, levels per direction: …`, which `nj_sfincs.run.run_env` greps) |

**The level schedule (`swomp_levels`), what changed against swomp-2:**
- swomp-2 switched the schedule OFF whenever Neumann nodes existed (the copy into `kn` was the one write outside a
  node's own entries). Upstream #462 moved that copy INTO the sweep (end of the inner node's body). The port
  keeps it there, done by the thread that owns the inner node, and orders on the WRITER of each upwind location:
  the node itself when inner, its inner node when it is a Neumann node (`neumannconnected`), nobody otherwise.
  For every (reader k, writer w of an upwind node of k, w ≠ k), the one later in the serial order gets the strictly
  higher level. That is **both** directions: a reader after w reads this sweep's copy (§5 item 2), and a reader
  BEFORE w must read the previous sweep's copy, so it is held at a lower level than w (§5 item 2 missed this
  anti-dependency). A node never orders against its own Neumann nodes (it reads them before it writes them).
  A node with two writers (inner AND a Neumann node of another) cannot occur (inner = msk 1, Neumann = msk 3);
  if it ever did, the port logs it and runs the serial sweep.
- #463 needs no reduction: upstream keeps the held-back flag as a per-node array (`nofreeze(k)`), summed after
  the sweep (`nnofreeze = sum(nofreeze)`), so each node writes only its own entry.
- swomp-2's `Hk` hand-off (the scalar that leaked into the output loop) is gone: upstream recomputes `Hk` from
  `H(k)` per node and nothing after the sweep reads it. Every per-node scalar and scratch array is private.
- **An upstream race, fixed in the port:** upstream's start-of-sweep loop is ONE `omp parallel do` in which a
  Neumann node copies `ee(:, kn)` while the thread that owns `kn` may be clipping it (`max(ee, waveps)`), so with
  Neumann nodes and > 1 thread the copy depends on timing. The port runs that loop in three passes (Neumann nodes
  with `kn > k`, then all other nodes, then Neumann nodes with `kn < k`), which is the serial index-order result
  at any thread count; without Neumann nodes it is upstream's single loop. (Does not affect our domains: nj2w and
  nj3r have no Neumann nodes, `snapwave_mask` ∈ {0, 1, 2}.)
- **swomp-1 parts still needed on upstream, ported unchanged in intent:** the two refraction loops (per node), the
  4 sorts (4-way), the `inner` loop, the wind re-initialisation loop (per node, `compute_celerities`), the
  `eeold` / `eeold_ig` copy, `swomp_maxval` for `maxval(ee)` / `maxval(diff)` (+ the IG pair), `swomp_zero2`
  first-touch zeroing, the parallel `make_theta_grid` / `update_wind_field` copies (`snapwave_boundaries.f90`,
  the swomp-1 hunks applied with offset), and the chunked nearest-point search in `find_matching_cells`
  (`sfincs_snapwave.f90`, by hand: upstream added `snapwave_extrapolated`). Not needed: the IG source term and
  the output loops, which upstream already parallelised per node.

### Acceptance

Bit-identical here means `swomp_bitcmp.py`: every variable of `sfincs_map.nc` and `sfincs_his.nc` byte-equal
(timing variables excepted), every restart file byte-equal, and the same SnapWave iteration lines. That is
stricter than `engine_gate compare`'s STRICT (a 1e-6 m tolerance).

**(a) + (b) toys: DONE, all BIT-IDENTICAL** (`out/swomp_toys_hal0404.txt`; runs in
`/scratch/tpj8/engine_gate/engine_upstream_2026-12-21/swomp/toy_hal0404/`, run on hal0404 (emeraldrapids) at
1–8 threads because the queue put the job at ~02:00). The toy is 4,560 faces on 2 quadtree levels (a refined
nearshore band), with IG + a wavemaker. Four cases: as is; wind on with 5° bins; **Neumann sides**
(`snapwave_mask` 3 on the 96 east- and west-edge cells, including where the level changes); Neumann + wind 5°.
Each is compared against the serial seeds build at 1 thread:
- the serial build at 8 threads;
- the port at 1 thread (the serial path), at 1 thread with the level schedule forced on, and at 2, 4 and 8
  threads.

That is 24 of 24 bit-identical (18 / 74 / 18 / 134 iteration lines, 3 restart files each). Levels per direction:
267 336 384 234 at 10°, 419 394 414 374 at 5°.
- Negative control: Neumann vs no Neumann (serial build) DIFFERS (point_zs up to 5 cm), so the comparison sees
  real differences.
- ⚠️ **The toy cannot see the Neumann edges.** A diagnostic build with the Neumann writer edges cut was ALSO
  bit-identical on both Neumann toys (`out/swomp_toys_hal0404_diag_noneuedge.txt`; the build has since been
  deleted). Here every reader of a Neumann node also reads that node's inner node directly, so the constraint is
  already there. The edges were therefore tested on their own: `swomp_levels_test.f90` (compiled from the
  subroutine text, verbatim) runs 400 random graphs (n 50–450, 75 % inner, 60 % of the rest Neumann-connected to
  a random inner node anywhere, random upwind pairs). It compares a nonlinear Gauss–Seidel update plus the #462
  copy in serial order with the same update run level by level in REVERSED order within each level:
  - full schedule: **0 / 400 differ**;
  - Neumann edges cut: 399 / 400 differ;
  - forward edges only (the §5 plan): 396 / 400 differ.

  Output in `out/swomp_levels_test.txt`.

**(b) at 16 / 64 threads, the real domains, and (c) pace: job 65687051** (`swomp.slurm`, 64 c, 200 G, 4 h,
emeraldrapids like R0; expected start ~12-22 02:00). It replaces 65686355, which I cancelled while it was still
pending (8 h limit, start ~03:35):
- T: the toy matrix again, on one node, adding 16 and 64 threads → `out/swomp_toys.txt`.
- W64: nj2w 1 h cold (breaking_fix spin = Q1's inputs; inp identical but `tstop`), port at 64 threads vs **Q1**
  (seeds serial, 16 threads; Q1 = Q2 per job 65680304) → `out/swomp_W64_vs_Q1.txt`. Pace against **R0** (stock
  serial, 64 threads, alone, hal0395 emeraldrapids): 3,780 s wall = 1,752 s "input" + 2,024 s simulation (SnapWave
  1,955 s). The input is mostly upstream's serial MINVAL/MINLOC nearest-point search (swomp-1 fixed it on v2.3.3).
- J64 / JS64: nj3r_bed2012b waves-on premier (`p4-premier+river-iv+struct-registry2012`, its inputs hard-linked
  while job 65680919 runs it; the 30-min young-map guard waived because make never links outputs), 1 h cold, port
  vs serial at 64 threads on the same node → `out/swomp_J64_vs_JS64.txt` + pace. 🔴 Upstream ignores
  `snapwave_nj_fluxform` (ours), so this cut is upstream physics + gammax 2.
- W16 last: the port at 16 threads vs Q1.

**RESULT (W / J / pace): pending.**

## Disk (12-21)

- Builds ~250 MB (`up-*` build dirs) and sources 0.5 GB under `/scratch/tpj8/sfincs-build/`.
- The gate dirs hard-link their inputs. Each cut adds its own map (~2 GB per 12 h cut, less for the short ones),
  and `snapwave.upw` (4.6 GB) is deleted after every solve, so expect ≲ 12 GB in all. `du` is printed at the end
  of the job.
- Sweep port (§6): about 0.9 GB of new files so far: the source tree `up-src-2c4301b-seeds-swomp` 348 M, its build
  dir 137 M, the install 10 M, the toys 0.4 G. The W / J cut dirs hard-link their inputs (`du` shows 80 G, but
  that is shared inodes). Job 65687051 adds about 1.5 G of maps plus up to 6 G of `snapwave.upw` while each cut
  runs (deleted after each solve). The diagnostic no-Neumann-edge build has been deleted.
