# GPU build of the SFINCS flow solver: feasibility and plan (2026-11-01)

Read-only check. Nothing was installed, built or submitted. No GPU node was logged into, so
every GPU model and driver statement below says where it came from.
Draft for Deltares: `sfincs_gpu_question.md` in this folder (the user files it).

## The short answer

**Yes, waves-off v4 should be able to run on one Amarel GPU, from our own v2.3.3 source, with a
few one-line sync fixes. Nothing found is a hard blocker for waves-off, but nobody has run this
combination, and upstream still calls GPU "beta".** The gain is an estimate: roughly 20–50 min
against 1.56 h on a full 64-core node. **Waves-on is a separate, harder job:** the STATUS figure of
~14 h → 1.5–2 h depends on a CPU-SnapWave + GPU-flow build that does not exist today (see below).

Next step: one `nvidia-smi` line for the user, then the disk decision. Sending the Deltares
question costs nothing and can go first.

## 1. Hardware

| nodes | GPUs/node | feature tag | CPU cores, RAM | model |
|---|---|---|---|---|
| gpu[031-048], gpuk[013-018] (24) | 3 | `adalovelace`, ndr | 32, 515 GB | **L40S: inferred.** The Rutgers hardware page lists a 3×L40S Clark node; memory 48 GB is from other clusters' docs |
| gpu[029-030], gpuk[007-012] (8) | 4 | `adalovelace`, hdr | 32, 250 GB | Ada family, exact model not verified |
| gpu[015-028], gpuk[001-006] (20) | 2–4 | `ampere`, hdr | 24–64, 190–1500 GB | Ampere family (a 2020 OARC notice mentions A100), exact model and memory not verified. gpu017/018 are drained |
| volta[001-003] (3) | 2 | `volta`, edr | 40, 192 GB | Volta: avoid. NVIDIA's current container page no longer lists it |
| gpuc[001-004] (`cgpu`, Camden) | 2–4 | | | avoid: Camden sees a different `/scratch` (memory note) |

Measured from `sinfo` / `scontrol`: 55 nodes and 178 GPUs in `gpu`. **Access:** the partition allows
accounts `general,oarc`; our association lists `general`. 3-day limit, QoS `gpu` caps submissions at
200 per user. `PreemptMode=REQUEUE`, and OARC says owners preempt immediately. At 09:30 on 11-01:
131 jobs running, 200 pending (164 on priority). Wait time not measured. Maintenance 11-10 and
12-15 covers these nodes too. We have never run on this partition (no `sacct` history since 09-01).

**Unverified: GPU model, memory and driver per node.** Slurm does not record them (GRES is untyped)
and `/etc/slurm/gres.conf` is not readable. The user can settle it in a minute:
`srun -p gpu --gres=gpu:1 -c 1 -t 5 --constraint=adalovelace nvidia-smi` (and again with `ampere`).

⚠️ **One run uses one GPU.** The code has no MPI (0 files), and OpenACC here is single-device.
A 3-GPU node gives three simultaneous runs, not one faster run.

⚠️ **The `gpuk*` nodes may share the `halk*` late-write trap.** Not verified. Exclude them until
someone checks (`--exclude=gpuk[001-018]`).

### Does v4 fit? Yes (estimate from code)

From `sfincs.log` of `p4-nowaves`: 3,965,303 active z points, 8,010,201 u/v points, 10 subgrid
levels. Summing every array in the `enter data` list of `sfincs_openacc.f90` at its declared size:

- subgrid tables `subgrid_uv_havg/nrep/pwet` 320 MB each, `subgrid_z_dep` 159 MB: 1.1 GB
- everything else: about 2.3 GB, including some arrays this configuration never allocates
- **total ≈ 3–3.5 GB; budget 5 GB with runtime overhead.** This fits any GPU here, including the
  smallest candidate. To be measured with `nvidia-smi` during the test.

Host RAM: not separable. The only `MaxRSS` (218 GB, job 63181564) includes scoring in the same job.
Ask for `--mem=96G`; all GPU nodes have ≥ 190 GB.

## 2. Toolchain

- **Modules:** no `nvhpc`. `pgi/19.4` (OpenACC 2.6) and `cuda/10.0…12.8.1` exist. **pgi/19.4 is not
  usable in practice** (my judgement, not tested): it predates Ampere and Ada, and Deltares' recipes
  use nvhpc 24.3–25.5.
- **Deltares GPU container: don't use it.** The docs say: "Docker GPU version of Deltares latest is
  not fully functional, and therefore removed from the repo. If you'd want to use the GPU version of
  SFINCS, get in touch to set up a collaboration." Docker Hub `deltares/sfincs-gpu` was last updated
  2024-06-10 and its tag listing came back empty. It would also lack our branch.
- **Recipe exists in git history only.** GPU Dockerfiles and `build_nvfortran_gpu.sh` were deleted by
  "clean repo" commits dated 2026-03-24; read them with `git show d7db3ff~1:source/Dockerfile.gpu.25.5.ccall`.
  The flags: `FC=nvfortran FCFLAGS="-acc -Minfo=accel -fast -O3 -gpu=ccall -DSIZEOF_PTRDIFF_T=8"
  ./configure --disable-shared --disable-openmp`.
- **NVIDIA HPC SDK, 3 routes:**

| route | disk | note |
|---|---|---|
| Ask OARC for an `nvhpc` module | 0 for us | **Recommended first ask.** Cost is waiting time |
| Tarball install, `NVHPC_INSTALL_DIR` on scratch | **9.5 GB** slim, 20 GB multi (install guide, 25.5) | Needs gcc/gfortran on PATH (present, 11.5). No-root install is my inference; the guide shows `[sudo] ./install`. RHEL 9 support inferred from NVIDIA's Rocky 9 images |
| nvhpc container | **17 GB compressed** (26.9 multi, plus build space) | Too big for now |

Driver need: ≥ 525.60.13 (NGC page, 26.9). Amarel's driver is not verified; the `cuda/12.8.1` module
suggests it is recent. NGC's list names Turing, Ampere, Hopper, Blackwell and omits Ada, so confirm
L40S with `nvaccelinfo` and `-gpu=ccall`.

**Quota now (`mmlsquota`):** home 94.6 G of 100 soft / 110 hard. Scratch **1.145 T of 1 T soft,
grace showing 4 days**: once it expires, new writes fail, whatever this project does. Retiring the 7
v4_refreeze twins (STATUS, user OK 10-29) comes before any install. After a build, the SDK could be
deleted if only the runtime libraries are kept (Deltares tars `REDIST/compilers`; its size and
whether `-static-nvidia` works here are not verified).

## 3. Code

**OpenACC is not only on `main`; our own v2.3.3 tag has it.** It dates from v2.0.0. `!$acc` lines:
v2.3.3 189, main `f3647fc` 309 (the extra are mostly new features). `snapwave/*`: 0 on both.
`f3647fc` is 29 commits past v2.3.3, but `source/src` differs by +25.5k / −9.2k lines (infiltration,
input, discharges, continuity rewritten). Moving to `main` is a re-baseline of the physics code,
not a GPU step. v2.4.1 is 13 commits past. **So the first build should be v2.3.3:** the CPU twin
already exists, and `!$acc` lines are comments to gfortran, so GPU fixes cannot change CPU numbers.

**Status upstream:** a maintainer wrote on 2026-02-05 that the GPU version "still has a 'beta
functionality' status" (#265). The PR template does ask for a Linux GPU compile and run. Published
speed-ups: **none found** for SFINCS, in the docs, issues or two searches; no version has a number.

**Our patches:** none needed for a waves-off GPU run. Winddir (#371), igk, IG seed and wavemaker seed
touch only `snapwave/*`, `sfincs_wavemaker.f90` and the revision string in `sfincs_lib.f90` (checked
in the patch files). Keep the stack anyway, so the source differs from the engine of record only by
compiler and GPU fixes. Wavefront (swomp) is not needed either.

### Feature check for a waves-off v4 arm (read in v2.3.3, not run)

| feature | on the device? | gap |
|---|---|---|
| subgrid momentum and continuity | yes | |
| quadtree indexing, transitions | yes | none seen |
| advection, viscosity, Coriolis | yes, in the one big flux loop | |
| weirs (412 u/v points) | yes, `compute_fluxes_over_structures` | #248 (open): weir crash on GPU. Maintainer says working in recent versions; fix #358 (no-obs case; we have obs) is after v2.3.3. **Test** |
| discharge (61 stations) | host interpolates, `update device(qtsrc)`, serial loop | **#287 (open):** GPU differs from CPU by > 0.5 m with sources unless `-gpu=mem:managed`. Reporter's fix `qtsrc(1:nsrc)`, cause unconfirmed; v4 has no drains, so it may not apply. **Test with a managed-memory control** |
| rain, wind, pressure forcing | yes | |
| netCDF meteo, corner convention | read and interpolated on host, then pushed | none: the rule lives in our files; same code on v2.3.3 and main (`x_llcorner = x(1)`) |
| CN infiltration `cnb` | yes | **2 sync gaps:** below |
| binary inifile | read on host before `enter data` | none. `inizs4` is still `real*4` on main |
| water-level boundary, `btfilter` | host then device | none |
| his / map / zsmax output | `update host` | none except `cuminf` |
| restart files | `zs`, `q`, `uvmean` synced | `scs_Se` not synced, below |
| `h73table` | | #265 crash; **we don't use it** |

**Gaps found by reading, not yet reported upstream as far as I can find (one line each, GPU only):**
1. `write_rst_file` writes `scs_Se` for `cnb`, but v2.3.3 never does `update host(scs_Se)`, so a GPU
   restart holds a stale soil state. **Fixed on main** (`sfincs_output.f90:251`); backport.
2. `update host(cuminf)` is guarded by `scsfile /= 'none'` (`sfincs_output.f90:189`, still on main
   :309). Our CN comes from `infiltration_file`, so `scsfile` stays `none`, and the map's `cuminf`
   would be stale. Output only; it does not touch the flow.

The two only matter if a GPU run is resumed or `cuminf` is read, but both are cheap to fix. Also,
Deltares' recipe uses `--disable-openmp`, so the host-side loops run serial. Measured at 64 threads
the host-only parts barely scale anyway (below).

### Why waves-on is harder than STATUS assumes

- `sfincs_snapwave.f90:359` builds SnapWave's depth from the HOST `zs`. Neither `update_wave_field`
  nor `sfincs_lib.f90` has an `update host(zs)`, on v2.3.3 or main. The host copy refreshes only at
  output writes, so on a GPU SnapWave would see water levels up to one `dthisout` old (by reading;
  not run).
- Hot flow loops carry `!$omp` and `!$acc` on the same loop, which is why the recipe switches OpenMP
  off. That also makes SnapWave **serial**, cancelling the wavefront gain. Combining them needs
  per-file flags (`-mp` on SnapWave, `-acc` on flow), which nobody has tried, as far as I can find.
- So STATUS's "GPU flow + parallel SnapWave: ~14 h → ~1.5–2 h" stays an unbuilt idea. Ask Deltares.

## 4. Plan

**Baselines (measured).** ⚠️ The 1.56 h figure is a different arm from the 3.9 h one: same engine and
`dt`, but a different bed:

| run | threads | total | flow-side share | host-only parts |
|---|---|---|---|---|
| `p4-nowaves` (63181564, hal0391, shared) | 16 | 14,155 s = 3.93 h | 98.8% | 188 s |
| `bed-aknsill+p4-nowaves` (63325606, hal0437, emeraldrapids) | 64 | 5,598 s = 1.56 h | 96.7% | 187 s |

Both average 0.689 s steps, about 376,000 steps. Boundaries + meteo fields + output cost ~185 s at
both thread counts, so that is a **measured floor of about 3 min**, plus discharge and input.

**Expected gain (ESTIMATE, low confidence).** 2–6× on the flow part of a full 64-core node, which
gives **about 20–50 min** per run, or 4–12× against 16 threads. Basis: no SFINCS benchmark exists, so
this is judgement from the 2.5× CPU scaling (16→64) and other codes: LISFLOOD-FP 8.1 ACC solver 2–28×
against its CPU version, CaMa-Flood-GPU 36.6× with 4 A100s against 192 cores. Those are different
codes. The first timing replaces this number. Main value: a waves-off sweep on a shared GPU instead
of a whole fast node.

**Build** (new `hpc/build_sfincs_gpu.sh`; don't change `build_sfincs_native.sh`, it hardcodes gfortran
and `--disable-openacc`): v2.3.3 + our patches + `gpu_hostsync` (2 lines) with `nvfortran`, the flags
above, bundled netcdf-fortran, netCDF-C from the `sfincs-build` env, `make -j1`, keeping the
`-Minfo=accel` log. Three variants: GPU; GPU `-gpu=mem:managed`; nvfortran CPU control. Label
`bin:v2.3.3-…-nv255-acc@<sha8>`; BUILD_INFO as now.

**Test ladder (full estimates; nothing here is measured):**

| step | what | time | disk |
|---|---|---|---|
| 0 | `nvidia-smi` on `ampere` and `adalovelace` | 1 min | 0 |
| 1 | SDK + 3 builds | ~1–2 h | 9.5 GB + ~0.3 GB |
| 2 | Toys: gate case G1 (`engine_gate.py`), one with a weir, one with sources: CPU vs GPU vs managed | 1 h | small |
| 3 | **Smallest v4 test: 6 h cut of `p4-nowaves`** (`engine_gate.py make … --hours 6`, hard-linked inputs): gfortran CPU twin ~20 min at 16T, nvfortran CPU, GPU twice, GPU managed | wall ~1–2 h + queue | ~1.5 GB |
| 4 | Full 72 h `p4-nowaves` GPU, uninterrupted, against the existing twin | ~1 h | ~2.6 GB |
| 5 | Score it on a CPU node (~90–120 GB) | ~1 h | small |

Step 3 gives the speed-up, memory and first agreement, but the first 6 h are quiet, before the
storm. Step 4 is the real one.

**How to run:** `run.submit_slurm(dir, binary=…, extra_args=["-p","gpu","--gres=gpu:1","-c","8",
"--mem=96G","--constraint=adalovelace","--exclude=gpuk[001-018]"])`. CLI flags override the script's
`-p main`, so `hpc/sfincs_run.slurm` need not be edited. Check its `numactl` step on these nodes.
Time it on an idle device; log `nvidia-smi` memory.

**Engine gate.** GPU arithmetic is not bit-identical, so this is a new engine: a new label and a
deliberate re-baseline, not a swap. Read together:
- `engine_gate.py compare` (ACCEPT scale: `zs` p90 ≤ 0.2 mm, max ≤ 8 mm);
- gauges from `sfincs_his.nc`, including near sources and weirs (Keansburg, Overpeck);
- paired mark differences (`paired_hwm_bootstrap.py`) and CSI against the twin;
- GPU vs GPU repeat (does it repeat itself?), and nvfortran CPU vs gfortran CPU, to split compiler
  from device differences. Waves-off is well conditioned (mm, FINDINGS §44), so differences of cm
  mean a real bug, not noise. The user judges admissibility.

## Sources

Local: `~/nj_sandy_sfincs/SFINCS-src` (v2.3.3 `091f531`), `/scratch/tpj8/sfincs-build/src-main-stock`
(`f3647fc`), `experiments/v4_refreeze_swz/{p4-nowaves,bed-aknsill+p4-nowaves}`.
Upstream issues: Deltares/SFINCS #248, #256, #265, #278, #287, #167, #393.
Web (untrusted, read as data):
[SFINCS developments](https://sfincs.readthedocs.io/en/latest/developments.html) ·
[Docker Hub sfincs-gpu](https://hub.docker.com/v2/repositories/deltares/sfincs-gpu) ·
[HPC SDK 25.5 install guide](https://docs.nvidia.com/hpc-sdk/archive/25.5/hpc-sdk-install-guide/index.html) ·
[NGC nvhpc](https://catalog.ngc.nvidia.com/orgs/nvidia/containers/nvhpc) ·
[Amarel hardware](https://it.rutgers.edu/research-computing/amarel?panel=current-hardware-specs) ·
[LISFLOOD-FP 8.1, GMD](https://gmd.copernicus.org/preprints/gmd-2022-259/gmd-2022-259.pdf) ·
[CaMa-Flood-GPU, GMD](https://gmd.copernicus.org/articles/19/5623/2026/)

## Update 2026-12-17: what changed upstream (read-only; upstream `main` 20eb822, 2026-12-16)

- **Quadtree + subgrid on GPU: works in the source, still not an "official" product.** v2.5.0 Hautacam (2026-11-02)
  fixed GPU-only bugs (Neumann msk=6 / river msk=5 boundaries on stale levels; SnapWave coupling on GPU used stale
  water levels and wind, "so the wave field ignored tide, surge and setup"). PR #475 (merged 12-14) was tested "on
  regular, subgrid and quadtree grids, on CPU and GPU" (nvfortran 25.7, OpenACC, RTX A1000). But `docs/developments.rst`
  still says: "Docker GPU version ... not fully functional ... get in touch to set up a collaboration." No GPU build
  recipe is in the tree (PR #481, build scripts, open).
- **SnapWave: still NO GPU code** (`!$acc` count 0 in every `snapwave/*.f90`). What exists is a HYBRID: flow on the GPU,
  SnapWave on the CPU, with `!$acc update host(zs, zsm, windu, windv)` before and `update device(fwuv, hm0, hm0_ig)` after
  each call (`sfincs_snapwave.f90` l.406–570), and that coupling is now maintained (the v2.5.0 fix).
- **Upstream SnapWave is now OpenMP-parallel** (`snapwave_solver.f90`: 22 `!$omp` vs 0 in v2.3.3; cf. our swomp-2). Not
  shown anywhere: a build with `-acc` for the flow AND `-mp` for SnapWave at once, which is what a fast waves-on GPU run
  needs. That is the question for Deltares (Tim).
- Unchanged for us: waves-on is ~97 % SnapWave, so GPU flow alone buys little; the gain needs GPU SnapWave or the
  `-acc` + `-mp` hybrid.

### 12-17 addendum: upstream #465 / #471 / #469 (Tim Leijnse's SnapWave work)

- **#465 "Stable SnapWave version"** (draft, 12 commits to 12-17, 38 files): a FIX branch, no parallel code. Holds #463 (convergence
  HOLD for cold and relaxing nodes: our Fable chain's "freeze against a spike-inflated tolerance"), #462 (Neumann nodes in-sweep),
  #484 (DwAk energy + calm-wind fixes), #460 (spatial `snapwave_fwfile`), #494 (IG spreading), #495, #497, **#498 (staircase gaps next
  to masked-out corner cells: cf. our mask-hole closure)**. Compare against our miche-2 switches before the Deltares PR.
- **#471 strip-parallel SnapWave** (OpenMP block Gauss-Seidel; 1.3–4× on 24 threads, Windows laptop) **CLOSED unmerged 12-16**:
  maintainer wants a SnapWave clean-up first (default `snapwave_crit` not converged — serial hm0 up to 0.54 m from its own 1e-6
  answer on roi_namur; thread-count dependence up to 0.36 m; `/fp:precise` vs normal up to 9.6 cm).
- **#469 investigation:** LEVEL SCHEDULING (= our swomp-2 wavefront idea) was SLOWER on 10 of 11 testbed models (0.27–0.84×; levels of
  20–350 nodes; Outerbanks 4.5 M cells 0.47×), and "a GPU (OpenACC) version ... would be worse still": ~1e5–1e6 kernel launches per
  call. Our swomp-2 on the v4 mesh, same 16 threads: SnapWave 5.7× (29,728 → 5,172 s), whole run 2.4×, BIT-IDENTICAL (FINDINGS §20) — a data point they lack.
- **Hybrid recipe that works upstream:** build with `-acc --disable-openmp`, then recompile only `snapwave/snapwave_*.f90` with `-mp`
  and link with `-mp` (directives on the same loop break `-acc -mp` elsewhere). SnapWave 2.5–3.3× faster in GPU builds (laptop).
- ⇒ My 12-17 "GPU SnapWave port ≈ 1–1.5 months" is too optimistic: a GPU SWEEP is a research question (upstream's words). Realistic
  GPU path for us = this hybrid with our wavefront SnapWave on the GPU node's CPU cores; measure our level widths first.
