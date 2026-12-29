# Flow on the GPU, SnapWave on the CPU cores (2026-12-28)
User 12-28: "Build it now". The December GPU build (`../gpu_setup_2026-12-21/`) runs waves on one core. This one keeps our parallel sweep.

**Build** (`build.sh`, 19:36-19:40, hal0220): source = the tree of the newer engine in the wave comparison (`up-2c4301b6-seeds-swomp-flux-1`), no source edits, NVHPC 25.5.
- `up-2c4301b6-seeds-swomp-flux-1-nvhpc255-gpu`: `-acc` everywhere, `-mp -Mrecursive` on the SnapWave files, `sfincs_snapwave.f90` and the sort only (`nvfortran_sel.sh`). The flow files carry OpenMP and OpenACC on the same loops, and NVIDIA's 25.5 guide does not say what both switches do there, so they never see `-mp`. 53 GPU kernels, as in December.
- `...-nvhpc255-cpu`: the twin, same compiler and optimisation, all OpenMP, no GPU.
- `-tp=haswell`: the default targets the build host, and the GPU nodes differ.
- 🔴 **Why a twin:** the fixed wave seeds give other random phases in nvfortran than in gfortran. On the toy the two compilers differ by up to 0.33 m at a gauge (`out/toy_cpu.txt`). So GPU against the gfortran engine is NOT a test of the GPU, and a GPU run is not a paired twin of a gfortran run.

**Tests**
1. Toy (4,560 faces, long waves + wavemaker): CPU twin at 1 and 4 threads identical (`out/toy_cpu.txt`). GPU: `toy_gpu.slurm`, job 66030985.
2. Storm cut: `nj30`, 2012 bed, waves + rain on, hours 36-38, from the comparison job's hour-36 restart file. CPU job 66031066 (`cpu_cut.slurm`: twin at 64 / 32 / 16 threads, gfortran at 64, a null with `rhoa` 1.2501); GPU job 66031067 (`gpu_cut.slurm`: one GPU + 16 cores). Compare with `cmp.py`.

**How to read it (written before any GPU result)**
- *Agreement:* GPU against `nv16`, beside `nv16` against `nv16_null`. OK if the GPU's p99 and p99.9 of |change| in `zsmax`, `hm0` and at the gauges are no larger than the null's. Larger: find the cells before any use.
- *Speed:* simulation time only (total less input), GPU + 16 cores against the twin and gfortran at 64 threads, and split into flow and SnapWave.
- *Expected:* on 2.1.0, waves were 33 % and flow 53 % at 64 threads. With the flow 4x faster and waves still on 64 cores: 1.7x. With 16 cores the sweep takes about 2.5x longer (12-21: 471 s against 187 s), which would eat the whole gain: about 0.9x. Most GPU nodes have 32 cores shared by 3-4 GPUs.
- Two hours cannot show drift over a storm. A full run is still needed before any use.

**Results**
- *Toy on a GPU* (66030985, gpu028, A100, 53 s, exit 0): agrees with the CPU twin. Largest difference, both cases: `zsmax` 0.009 mm, gauge level 0.04 mm, `hm0` 0.16 mm (p99 0.002 mm). 1 and 4 wave threads identical on the GPU. The toy is too small to say anything about speed.
- *Storm cut, speed* (66031066 on hal0300, 66031067 on volta002, V100 + 16 cores; all exit 0). Seconds for the two simulated hours, input (225-370 s) left out:

| run | total | waves | everything else |
|---|---|---|---|
| gfortran, 64 threads (`gf64`) | 660 | 215 | 445 |
| twin, 64 (`nv64`) | 726 | 230 | 496 |
| twin, 32 (`nv32`, beside the two 16s) | 1,139 | 369 | 770 |
| twin, 16 (`nv16`) | 1,988 | 592 | 1,397 |
| **GPU + 16** | **978** | **858** | **120** |

  The GPU does everything but the waves 3.7x faster than gfortran on 64 cores, but waves on 16 cores take 88 % of its time, so the run is 0.67x the speed of our CPU runs. It beats gfortran only if the waves take under 540 s. ESTIMATE, not run: with 64 cores beside the GPU at hal speed 120 + 230 = 350 s, 1.9x; only gpu019-026 have 64 cores, and one run would take a whole node with its 2-4 GPUs. The volta node's cores ran the waves 1.45x slower than hal's.
- *Storm cut, agreement* (`out/cmp_*.txt`, `where.py` -> `out/where.txt`; faces wet in both). |Change|, GPU against `nv16` / null:

| | p99 | p99.9 | max |
|---|---|---|---|
| `zsmax` | 0.070 / 0.071 mm | 0.75 / 0.72 mm | 0.36 / 0.20 m |
| `hm0` | 0.008 / 0.013 mm | 0.10 / 0.16 mm | 0.11 / 0.07 m |
| gauge level | 0.74 / 0.36 mm | 4.6 / 4.0 mm | 5.3 / 4.1 mm |

  By the rule: `hm0` passes; `zsmax` p99.9 and the gauges are slightly OVER the null, so it is not a clean pass. Found: the gauge excess is all Reedy Point, the one gauge over 1 mm in the null too; peaks (max over the outputs) move over 5 cm on 37 of 5.3 M faces (null 4), the six largest in one patch at UTM 18N 458,900 / 4,349,300 (0.10-0.15 m, level about 0.9 m). Its cause is not traced. One null is a small sample.
  Twin at 64 and 16 threads: bit-identical.
- *Another random wave draw* (`gf64` against `nv64`; compiler and draw change together, the toy points to the draw): 4 of 55 gauges differ by over 5 cm at some output: Sea Bright storm-tide 0.84 m, Shark River 0.25, Manasquan 0.17, Atlantic City 0.07; two-hour peaks by over 25 cm on 20,143 faces. So single values at the ocean front depend on the draw.
- The six `snapwave.upw` (8.9 GB each) are deleted; the cuts stay on scratch.
