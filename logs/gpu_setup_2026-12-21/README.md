# SFINCS on GPU: setup (2026-12-21)

User 12-21: "Can we start on the engine update? Bringing our SnapWave in line with upstream and our fixes, plus setting
up SFINCS on GPU?" This dir is the GPU half; the upstream port is `logs/engine_upstream_2026-12-21/`. Background and
hardware survey: `logs/gpu_feasibility_2026-11-01/README.md` (11-01; the GPU build was DROPPED by the user that day
and parked 12-18; restarted 12-21).

## What and why

- **Source = the upstream pin** `2c4301b6` (`Enh/stable_snapwave_version`, `logs/engine_upstream_2026-12-21/PIN.txt`),
  `git archive`, NO patches. That is where Model 3.0's engine is going, and its stock CPU build
  (`~/nj_sandy_sfincs/sfincs-native/up-2c4301b6-stock-gf11`, gfortran 11.5 `-fopenmp -O3`) is the GPU build's CPU
  twin: any GPU-vs-CPU difference is the compiler + device, not the physics code.
- **Recipe = Deltares' deleted GPU Dockerfile** (`git show d7db3ff~1:source/Dockerfile.gpu.25.5.ccall`):
  `FC=nvfortran FCFLAGS="-acc -Minfo=accel -fast -O3 -gpu=ccall -DSIZEOF_PTRDIFF_T=8" ./configure --disable-shared
  --disable-openmp`, NVHPC **25.5** (the version Deltares built with). Single-CUDA tarball, CUDA 12.9 (13.x needs a
  driver ≥ 580; the driver was not known when this was chosen — `cuda/12.8.1` is the newest module, so ≥ 570). netCDF C
  = the `sfincs-build` conda env (as `hpc/build_sfincs_native.sh`), netcdf-fortran 4.6.1 = the bundled copy built by
  nvfortran in the tree; `CC=nvc` so configure's `AX_OPENACC` cannot hand nvfortran gcc's `-fopenacc`.
- Two builds: `gpu-2c4301b6-nvhpc255` (`-gpu=ccall`) and `gpu-2c4301b6-nvhpc255-managed` (`-gpu=ccall,mem:managed`,
  the control for upstream #287, GPU ≠ CPU near discharge sources).

## The OpenACC gaps from 11-01, re-read on the pin (no fix needed)

| 11-01 gap (v2.3.3) | on 2c4301b6 |
|---|---|
| restart writes `scs_Se` (cnb) without `update host(scs_Se)` | FIXED: `sfincs_output.f90:260`, inside `if (write_map .or. write_his .or. write_rst)` |
| `update host(cuminf)` guarded by `scsfile /= 'none'` | FIXED: guarded by `infiltration` (`:336–339`) |
| SnapWave reads the HOST `zs`, never refreshed from the device | FIXED: `sfincs_snapwave.f90:406–421` pulls `zsm` (wavemaker) or `zs`, and wind, before each call; `:574` pushes `fwuv, hm0, hm0_ig` back |

So the pin has, in principle, the CPU-SnapWave + GPU-flow coupling the 11-01 note said did not exist. Two limits remain
for waves-on: `snapwave/*` has 0 `!$acc` lines (SnapWave runs on the host), and the recipe's `--disable-openmp` makes that
host SnapWave SERIAL — our wavefront sweep (`swomp`) needs OpenMP. A waves-on GPU build would need `-acc -mp` together
(nvfortran supports it; untested here) plus the swomp port.

## Jobs

| job | what |
|---|---|
| 65679968 / 65679969 | `nvidia-smi` probes, `adalovelace` / `ampere` (5 min, `probe_<c>_<id>.out`) |
| 65680218 | `cpu_side.slurm` try 1: STOPPED by its own guard (scratch 964 G after the 18 G extract; other jobs grew scratch ~44 G meanwhile) |
| 65680564 | try 2: SDK installed (stage trimmed); GPU build FAILED — nvfortran read the conda env's gfortran-built `netcdf4_f03.mod` (`-I$ENV/include`) → private netCDF-C include dir |
| **65680679** `cpu_side.slurm` (main, 64 c) | ✅ both GPU builds, gate dirs, CPU twin runs (16 min) |
| **65680680** `gpu_tests.slurm` (gpu, 1 GPU, afterok) | `nvidia-smi` / `nvaccelinfo`, GPU runs, compares (`engine_gate.py compare` + `compare_extra.py`), GPU memory log — ✅ DONE 12-21 13:35 on `volta001` |

Gate dirs `/scratch/tpj8/engine_gate/gpu_2026-12-21/` (deleted 12-22): `toy_{cpu,gpu}` = `v1_monmouth/faber-waves-premier`, 6 h,
`snapwave=0` (547 k faces); `nj2w6_{cpu,gpu,gpu_managed}` = the 2.0 waves-off twin
(`nj2w_bed2012_final/p4-nowaves+river-iv+…`), 6 h, with 3,999 weir u/v, 1 drain, 61 river sources, cnb, the regional
inifile. CPU twin at 64 threads.

⚠️ `gpuk*` nodes are excluded (the `halk` late-write trap is unverified for them).
⚠️ The SDK lives on scratch (`/scratch/tpj8/nvhpc`): files unread for 90 days are purged, and the GPU binary's runtime
libraries (RUNPATH) are there. Keep it read, or rebuild with `-static-nvidia` later.

## Results

**SDK:** NVHPC 25.5, CUDA 12.9, in `/scratch/tpj8/nvhpc` = **3.9 G** (`nvhpc_env.sh`). Trimmed BEFORE install: comm_libs
(MPI / NCCL / NVSHMEM, 5.5 G), math_libs (cuBLAS / cuFFT…, 6.2 G), profilers (Nsight, 2.3 G) — SFINCS uses none. Re-add
profilers from the tarball if a kernel profile is wanted. Extract peak 18 G (stage deleted).

**Builds (11:16, hal0343):** `~/nj_sandy_sfincs/sfincs-native/gpu-2c4301b6-nvhpc255` and `…-managed`
(sha256 `25a6e814…` for managed; see each BUILD_INFO), 53 OpenACC kernels reported by `-Minfo=accel`, configure saw
`OPENACC_FCFLAGS='-acc'`, `OPENMP_FCFLAGS=''`. RPATH: conda `sfincs-build/lib` (netCDF C 4.10.1) + the SDK's
`compilers/lib` and `cuda/12.9/lib64` on scratch. Private netCDF-C include dir `/scratch/tpj8/sfincs-build/gpu-netcdfc`
(headers only; the conda include dir's gfortran `.mod` files break nvfortran).

**CPU twin (up-2c4301b6-stock-gf11, 64 threads, hal0343):** toy 6 h 42.6 s; nj2w 6 h cut **547.9 s** (3,999 weir u/v,
as the 2.0 run). For scale: the production v2.3.3 engine did the full 72 h in 4,937 s (≈ 411 s per 6 h; the first 6 h
are not a typical 6 h, and this is a different engine, so not a like-for-like pace).

**Hardware (probe 65679968, gpu036, `adalovelace`, 11:28 after a ~50 min wait):** **NVIDIA L40S, 46,068 MiB, compute
capability 8.9, driver 580.126.09 (CUDA 13.0)** — settles the 11-01 "inferred" row. 3 GPUs per node; `nvidia-smi` inside
the job lists all three with OTHER users' processes on two of them (devices are not cgroup-isolated): the test job prints
`CUDA_VISIBLE_DEVICES` to confirm OpenACC lands on the allocated GPU. The 25.5 / CUDA 12.9 build runs on this driver
(driver ≥ 525; a CUDA 13 SDK would also work now). The `ampere` probe (65679969) is still queued (est. 12-22 15:20).

**GPU runs: job 65680680 DONE 12-21 13:35** (started 13:26, not 12-22 03:08; `volta001`, one **Tesla V100 32 GB**, host
serial; another user's job sat on the node's other GPU). All three runs exit 0, waves off, first 6 h only:

| cut | CPU, 64 threads (icelake) | GPU `ccall` | GPU managed memory |
|---|---|---|---|
| toy (547 k faces) | 42.6 s | 28.1 s (1.5×) | – |
| nj2w (5.18 M faces) | 547.9 s | **138.1 s (4.0×)** | 286.8 s |

- GPU memory: ~3.0 GB for nj2w (device 1 in `gpu_mem_65680680.csv`; the script's "peak 17,283 MiB" is the OTHER user's).
- The two GPU builds are bit-identical to each other, so managed memory only costs time; upstream #287 (sources) does
  not show: near sources max Δ 1 mm, near weirs 10 mm.
- **GPU vs CPU, nj2w:** highest water of the 6 h: p50 1e-6 m, p99 1.3 mm, 1,159 of 2.55 M faces > 1 cm, 9 > 10 cm;
  peaks at the 54 gauges differ by ≤ 3 mm. **But water level in time differs at a few harbour gauges:** Hackensack HUD-002
  up to 0.31 m (median 0.05 m, > 1 cm at 29 of 37 steps), Narrows-Brooklyn 0.14, Great Kills 0.055, Newark Bay 0.048.
  Newark / Hackensack / Great Kills are known slosh spots (`logs/gauge_jitter_2026-12-21/README.md`), so a tiny
  rounding difference growing in the slosh is the likely reading. NOT proven: no CPU-vs-CPU null (another compiler, or
  a perturbed input) was run on this engine and cut.
- NOT tested: the storm itself, a 72 h run, waves on (SnapWave has no GPU code; this build runs it serial on the host),
  our seeds / wavefront patches, nj3r.

## Queue: the real cost of the GPU route

The `gpu` partition had 210 pending / 128 running jobs at 10:40; our priority is 10 (fairshare; we have never used it).
A 5-min probe waited > 1 h; the 4 h test job's estimate is ~16 h after it became eligible. Owners preempt
(`PreemptMode=REQUEUE`). So a GPU run's wall time is dominated by the wait, not the solve, unless our priority rises
with use or OARC can give access to an owner partition. Excluding `gpuk*` (unverified late-write risk) removes 18 of 55
nodes.

## For the user (no message sent)

- Ask OARC (optional): is there a faster lane for short GPU jobs, and do `gpuk*` nodes share the `halk*` delayed
  `/cache/home` write behaviour? (Outputs here go to `/scratch`, which may make the second question moot.)
