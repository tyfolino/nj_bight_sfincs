# The paper's run set on the final beds (2026-11-30, agent FR)

Source of the run list: `logs/paper_audit_fable_2026-11-30/SYNTHESIS.md` step 2-3 + user decisions D2 / D3, and the
reports `a2_forcing` (F5, F6), `a3_engine` (F1, F2, F5, robustness #1), `a5_application` (recommended design).
Domains `nj2w_bed2012_final` / `nj2w_bed2026_final` come from the beds agent (FB). Nothing here is submitted.

## Before submitting (in this order)

1. FB's build finished; both domains in `domain.DOMAINS` (with `face_z_from` = the final bed dir) and sealed in
   `premier.EXPECTED`. The arms take their subgrid from `DOMAINS[dom].face_z_from`; none registers before that.
2. Apply `patch/discharge_from.patch` (`git apply logs/paper_runs_2026-11-30/patch/discharge_from.patch`): it adds
   `Experiment.discharge_from` (config.py, model.py, run_experiments.py, storm.py; files FR does not own). Until it is
   applied NO Sandy paper arm registers (`experiments.HAS_DISCHARGE_FROM`), so a name cannot mean IV rivers on one
   checkout and daily rivers on another. Then `python -m unittest tests.test_paper_runs` (all should run, none skip).
3. E's scoring code final (the md5 guard covers `nj_sfincs/*`).
4. `md5sum $(cat logs/paper_runs_2026-11-30/md5_files.txt) > logs/paper_runs_2026-11-30/expected.md5`, then the three
   `sbatch` lines at the end.

## Arms

`S12` = `struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`; `S26` = `S12` with `+weir-nwbulkhead`.
Every Sandy arm uses the rivers from the USGS 15-min record (`river-iv`) except `river-off`.

| domain | arm | differs from its pair in | pair | waves |
|---|---|---|---|---|
| 2012_final | `p4-premier+river-iv+S12` (THE PREMIER) | `subgrid_from` (final bed), `discharge_from` (IV) | nj2w_bed2012 2.0.1 premier | on |
| 2012_final | `p4-nowaves+river-iv+S12` | waves off | premier | off |
| 2012_final | `p4-premier+rain-off+river-iv+S12` | rain off | premier | on |
| 2012_final | `null-rhoa{1.2501,1.2499,1.2502,1.2498}+p4-premier+river-iv+S12` | `rhoa` (template 1.25) | premier | on |
| 2012_final | `null-repeat+p4-premier+river-iv+S12` | nothing (16 threads, icelake) | premier | on |
| 2012_final | `…+wave-nowavemaker…` | wavemaker off | premier | on |
| 2012_final | `…+wave-niter400…` | `snapwave_niter` 200 → 400 | premier | on |
| 2012_final | `p4-premier+…+tide-epoch0115+…` | +0.115 m at all 244 support points | premier | on |
| 2012_final | `p4-nowaves+…+tide-epoch0115+…` | +0.115 m | waves-off twin | off |
| 2012_final | `p4-nowaves+river-iv+S12+wind-era5` | `meteo_from` None (template ERA5 wind + pressure) | waves-off twin | off |
| 2012_final | `p4-nowaves+river-off+S12` | zero flow at all 61 sources | waves-off twin | off |
| 2026_final | `p4-premier+river-iv+S26` | `subgrid_from`, `discharge_from` | nj2w_bed2026 2.0.1 premier | on |
| 2026_final | `p4-nowaves+river-iv+S26` | waves off | 2026 premier | off |
| 2026_final | `river-baseflow5+tide-{0ft,stap2026,stap2050,2ft,stap2100ssp245,4ft}-noaacuts+weir-normalweather` | the offset s only | the 0 rung | off (calm) |

Null set: the premier + four `rhoa` copies = a 5-member waves-on band (A3 F2 / A4 F4); the exact repeat tests
16 vs 64 threads and icelake vs emeraldrapids at once (A3 F5), byte-compared with
`logs/snapwave_fullrun_2026-11-01/fullrun_compare.py`.

Epoch pair (D2): `data/nj2_design/boundary_offsets/support_point_epoch_nj2.csv` (+0.115 m, all 244 points) through
`Experiment.boundary_point_offsets` = the constant `build_naccs_boundary.py --epoch-offset 0.115` adds, applied to the
written file; start unchanged. The stated rule stays "NACCS as published".

## C. Rivers at instantaneous values

FINDINGS §53 (c) says USGS has nothing finer than daily for 2012. Queried 11-30 with the Irene builder's method
(legacy NWIS `/nwis/iv`, 00060, 6-site requests): see `rivers/build_nowrite.log` and
`rivers/sandy_discharge_iv_gauges.csv` for the per-gauge coverage. **Result: §53 (c) is wrong. 54 of 61 gauges have
2012 IV (38 complete; 16 with gaps > 2 h filled to the USGS daily volumes, every full day within 0.95-1.01 of its
daily mean); 7 small creeks have none (daily means at local noon): 01411300, 01410500, 01483170, 01483165, 01477120,
01409095, 01467150.** Over the model window (10-28 → 10-31) the IV series carries 320 Mm³ against 387 Mm³ as the
engine read the daily file (0.83: the 00:00 stamping pulls the 10-30/31 flood ~16 h earlier); total inflow at
10-30 00:00 (NY-bight peak ~01:00) 1,969 vs 2,205 m³/s; its own crest 2,420 m³/s at 10-30 05:30. Trenton (01463500)
has a 24 h IV gap, filled. Builder:
`rivers/build_usgs_sandy_discharge_iv.py` (helpers copied verbatim from
`logs/irene_prep_2026-11-24/rivers/download_usgs_irene_discharge_iv.py`). Products in `data/nj2_design/discharge/`:
the GeoDataset (`usgs_sandy_discharge_nj2_iv.nc`), the engine file the arms use
(`sfincs_netsrcdisfile_sandy_iv_nj2.nc`: the template file's 61 sources, x / y / area_scale bit for bit; 15 min,
10-28 00:00 → 10-31 06:00) and its zero-flow twin (`…_zero_nj2.nc`, the rivers-off arm).

## D. SLR ladder

One configuration, six rungs (A5): final 2026 bed, calm, today's normal-weather weir (`_NJ2_NW_WEIR`), boundary B,
base flow by the rule "a source runs its Oct-Nov median flow when that median is ≥ 5 m³/s" (selects exactly the five
rivers of `baseflow_normalweather_bigrivers_nj2.csv`: Trenton 200.2, Schuylkill 42.2, Passaic 11.6, Raritan 8.7,
Brandywine 6.5 m³/s; the sixth is 3.9; tested), 32 days 10-12 → 11-13, zs hourly + zsmax 3 h (hourly zs on every rung
allows A5's zs-based high water and before / after-spring checks).

STAP-2026 ("today"): Table B2, Atlantic City, ~50 %: 2020 = 0.12, 2030 = 0.21 m above the 1995–2014 baseline;
2026 = 0.12 + 0.6 × 0.09 = 0.174; + 0.059 (Table 4, NTDE 1983–2001 → 2005) = **0.233 m** above the 1983–2001 epoch.
Rungs: 0 (validation; NOAA / VDatum datums are on this epoch), 0.233, 0.459, 0.61, 0.939, 1.22 m. Files:
`data/nj2_design/tide_slr_2026-11-30/` from `slr/make_tide_slr_paper.py` (p000 + s; the 0.459 / 0.61 / 0.939 / 1.22
files reproduce the scratch originals exactly, max |diff| 0).

## E. engine.txt

`nj_sfincs.run.stamp_run_env` (called by `hpc/sfincs_run.slurm` after `record_engine.py`, and by `run_sfincs`)
appends `omp_num_threads`, `nj_swomp_wavefront`, `swomp_wavefront_log` (does the log show the wavefront sweep),
`cpu_model`, `repo_commit`, `repo_dirty` (modified + staged tracked files), `repo_diff_sha256` (`git diff HEAD`).

## Jobs (three scripts, nothing chained by dependency)

| script | what | resources | estimate |
|---|---|---|---|
| `sandy_runs.slurm` | array 0-3, one lane each: (0) premier, rain-off, no-wavemaker, waves-off; (1) 3 nulls, wind-era5; (2) null, epoch-on, niter400, epoch-off; (3) 2026 premier, 2026 waves-off, rivers-off; then the paired reads (last lane out) | emeraldrapids, 64 c, 300 G, 30 h | lanes 6-12 h + reads ~2.5 h → ~15 h |
| `sandy_repeat_icelake.slurm` | the exact repeat, 16 threads, icelake; byte compare vs the premier | icelake, 16 c, 160 G, 36 h | ~8 h (+ wait for the premier) |
| `slr_runs.slurm` | array 0-5, one rung each | emeraldrapids, 64 c, 220 G, 30 h | ~14 h each, in parallel |

Scratch footprint (apparent size, before `scripts/dedupe_experiment_inputs.py --apply`): ~11 waves-on × ~19 GB +
5 waves-off × ~11 GB + 6 SLR × ~15 GB ≈ 360 GB; after dedupe of the staged inputs ≈ 230 GB.

Submit (repo root):

    md5sum $(cat logs/paper_runs_2026-11-30/md5_files.txt) > logs/paper_runs_2026-11-30/expected.md5
    EXPECT_MD5=logs/paper_runs_2026-11-30/expected.md5 sbatch logs/paper_runs_2026-11-30/sandy_runs.slurm
    EXPECT_MD5=logs/paper_runs_2026-11-30/expected.md5 sbatch logs/paper_runs_2026-11-30/sandy_repeat_icelake.slurm
    EXPECT_MD5=logs/paper_runs_2026-11-30/expected.md5 sbatch logs/paper_runs_2026-11-30/slr_runs.slurm
