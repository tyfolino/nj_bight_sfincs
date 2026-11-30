# Paper tables without new runs (agent H, 2026-11-30)

Six analysis tables for paper 1, computed on the **Model 2.0.1** Sandy runs. Every script takes run dirs as arguments
and reads the domain from the path (`experiments/<domain>/<arm>`), so the same commands run unchanged on the final-bed
runs (`nj2w_bed2012_final` / `nj2w_bed2026_final`) once FB has registered those domains and the runs are scored.
Read-only on `experiments/`. Outputs are in `out/<domain>__<arm>/` (Table 2 is in `out/`). All six need under 10 G
and finish in about 1 minute each.

Runs used (2012 bed, uninterrupted, production engine `…swomp-2-gf11@dd78d82a`):
- waves on: `experiments/nj2w_bed2012/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright` (`P`)
- waves off: `experiments/nj2w_bed2012/p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright` (`N`)

## Re-run

```bash
cd ~/nj_bight_sfincs
export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD
T=logs/paper_tables_2026-11-30; HOLD="srun --jobid=<holder> --overlap -n 1 -c 4 --mem=48G"
P=experiments/nj2w_bed2012/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
N=experiments/nj2w_bed2012/p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
$HOLD python $T/t4_estimator_radius.py $P      # builds out/<run>/marks_windows.csv (the shared HWM cache) + self-check
$HOLD python $T/t1_forcing_baseline.py $P
$HOLD python $T/t2_snapwave_caps.py            # no args: every waves-on run under experiments/nj2*/; or pass run dirs
$HOLD python $T/t3_capped_peak_overlap.py $P [--proxy-hours 44,45,48,49]
$HOLD python $T/t5_waves_contribution.py $P $N [--B 20000]
$HOLD python $T/t6_prestorm_offsets.py $P [--pre 2012-10-28T12:00,2012-10-29T12:00]
```

You need a run's floodmap gallery tif (`experiments/<domain>/floodmaps/<arm>_hmax_lev3.tif`) and its `metrics.csv`
row, so run the scorer on the run first. After any change to the scorer or to a run, pass `--refresh` to t1/t4 (they
rebuild `marks_windows.csv`).

**Self-check.** `common.mark_table` re-implements the HWM scorer (`validate.metrics.hwm_metrics` as of 11-30) on
small windowed reads, and checks the scorer's own configuration against `metrics.csv`. If n, RMSE or bias differs by
more than 5e-4 m it stops. Both runs passed: P n 163, RMSE 0.3180, bias −0.0431; N n 163, RMSE 0.4702, bias −0.1860.
If E's frozen protocol changes the scorer, update the constants in `common.py` (`DEPTH_MIN`, `GROUND_CAP`, the
window rule), or the self-check will fail.

**Conventions.** HWM numbers use the **median of wet pixels** in a **"50 m"** window, which is a ±16-pixel square
(about 103 m × 103 m) on the native 3.125 m floodmap. Wet means depth ≥ 0.15 m. Ground cap 0.5 m. Only quality ≤ 2
marks inside the ring are used, and a dry mark is scored at the window's lowest ground. Residual = model − observed,
in m NAVD88. "Lake marks" are the run's own `lake_outlet_blocked` ids (6121, 6122, 6124, 6129, 6130), set by a rule
computed from the bed. Gauges are the 47 that have an observed, published or caught crest (`common.gauge_errors`,
the rule from `logs/poster_diagnostics_2026-11-13/gauge_peaks.py`).

---

## Table 1: forcing-product baseline (`t1_forcing_baseline.py`)

The table compares the SFINCS level at each scored mark with two baselines. Each baseline is a peak over the run
window (10-28 00 → 10-31 00) minus the observed mark:
- **SP**: NACCS at the nearest *always-valid* save point. This is the nearest of the 2,034 points (out of 2,493 in
  `_sandy_parsed_nj2.npz`) that have no dry flag in the window. NACCS levels are converted from LMSL to NAVD88 by
  sampling NOAA's VDatum TSS grids at each point, the same source the boundary builder uses first.
- **BP**: the nearest of the 244 forced boundary points of the staged run.

Distance bins are measured from the mark to the nearest forced face (`mask == 2`). Skill = 1 − MSE_sfincs / MSE_base.

| marks | n | SFINCS RMSE / bias / med\|e\| | NACCS save point | boundary point | skill vs SP / BP |
|---|---|---|---|---|---|
| all | 163 | 0.318 / −0.043 / 0.105 | 0.350 / +0.051 / 0.149 | 0.587 / −0.148 / 0.371 | 0.18 / 0.71 |
| forced line < 3 km | 40 | 0.503 / −0.205 / 0.110 | 0.405 / +0.024 / 0.216 | 0.558 / −0.067 / 0.442 | −0.54 / 0.19 |
| 3–10 km | 58 | 0.168 / +0.008 / 0.097 | 0.220 / +0.074 / 0.104 | 0.385 / +0.075 / 0.207 | 0.42 / 0.81 |
| > 10 km | 65 | 0.269 / +0.011 / 0.113 | 0.405 / +0.047 / 0.137 | 0.734 / −0.397 / 0.630 | 0.56 / 0.87 |
| without the 5 lake marks | 158 | 0.237 / −0.015 / 0.103 | 0.339 / +0.062 / 0.147 | 0.582 / −0.137 / 0.368 | 0.51 / 0.83 |
| … < 3 km | 35 | 0.270 / −0.102 / 0.096 | 0.366 / +0.068 / 0.226 | 0.530 / −0.005 / 0.442 | 0.46 / 0.74 |

All five lake marks lie within 3 km of the forced line. The per-basin rows are in `t1_forcing_baseline.txt`; for
example, Raritan Bay (n 21) reads SFINCS 0.240, SP 0.506, BP 1.027.

**Why the audit's two numbers differ.** They answer different questions:
- A2 used the nearest NACCS save point of the whole archive, with *any* valid value (median 0.6 km from a mark).
  Its 0.364 reproduces exactly on the NACCS side. Restricting to always-valid points gives 0.346. A2 transferred the
  VDatum offset from the nearest of 376 tabulated points; sampling the grids per point instead gives 0.350, and
  A2's any-valid rule on per-point grids gives 0.369.
- A4 used the nearest *forced boundary* point (median 6.9 km). Its 0.587 reproduces exactly.

**Recommendation for the paper:**
- Use SP (always-valid, per-point VDatum) as **the forcing-product baseline**. It is the fair and harder competitor,
  NACCS's own answer at the mark, and it is the one a reviewer means by "is this just NACCS?".
- Report BP beside it as "the boundary carried inland". It measures what computing the bays adds, which is the
  lineage's structural argument.
- Always split by distance from the forced line. Within 3 km, the marks mostly test NACCS.

## Table 2: SnapWave convergence (`t2_snapwave_caps.py`)

A call is capped when the log says "ended at iteration 50" (niter 200, printed /4). "Lowest %ok" is the lowest
final converged share over all calls.

| run | calls | capped | lowest %ok (h) | capped hours |
|---|---|---|---|---|
| 2012 bed premier (P) | 73 | 21 | 89.04 (48) | 0–1, 13–14, 17, 20, 25, 35–38, **42–49**, 55, 62 |
| 2012 bed rain-off | 73 | 22 | 88.27 (48) | …, 42–43, 45–48, 50, … |
| 2026 bed premier | 73 | 22 | 89.85 (48) | …, 35–38, **41–50**, 53, 63–64 |
| 2026 bed final_cooper | 73 | 22 | 89.14 (48) | …, 42–45, 47–49, … |
| Irene (2012 bed) | 100 | 58 | 84.03 (0) | runs of up to 9 h |
| Dec 2022 (2026 bed) | 103 | 70 | 84.85 (66) | runs of up to 17 h |
| Dec 2022 + ERA5 wind | 103 | 68 | 88.73 (81) | runs of up to 11 h |
| 5 retired nj2w Sandy premiers | 73 | 20–30 | 88.8–89.9 (48) | all capped through h 42–50 |

Every run is uninterrupted (`restart_history`: 0 segments). Full lists are in `out/t2_snapwave_caps.txt`, and every
call is in `t2_snapwave_caps_calls.csv`. These agree with A3. A3's 89.9 and 84.9 are the same calls rounded
(89.85, 84.85).

## Table 3: do the capped hours touch the scored data? (`t3_capped_peak_overlap.py`, run P)

The map stores no time of maximum. For each face, the script takes the hourly snapshot H with the highest level
inside the 6-h `zsmax` block that holds the face's maximum. The peak then lies in (H−1, H+1), forced by calls H−1
and H. "Both capped" is a lower bound on the share in a capped hour; "either capped" is an upper bound. For gauges
the script uses the scorer's 10-min his peak time, which is exact.

| scored data | n / area | peak in a capped hour |
|---|---|---|
| HWMs (q ≤ 2) | 163 | **56 % (both) – 83 % (either)**; 120 of 163 marks peak at h 49–50 |
| HWMs without the lake marks | 158 | 56 – 84 % |
| gauges (47) | 47 | **29 (62 %)**, exact |
| MOTF-scored NJ land (face level, ground > 0, wet in model or MOTF) | 1,497 km² | **29 – 47 %** (hits only: 27 – 46 %) |

The residuals do not show a worse fit where the peak is capped:
- Marks peaking in a capped hour (both): n 91, RMSE 0.242, med|e| 0.105. The others: n 72, RMSE 0.393,
  med|e| 0.103.
- Gauges in a capped hour: RMSE 0.240, bias −0.081 (n 29). The others: 0.188, −0.064 (n 18).
- Peak hour follows geography (NY peaks at h 48–50, the south later), so this comparison is confounded and shows
  absence of evidence only.

Proxies at h 48 (capped, 89.0 % ok) on SnapWave faces:
- Period at the 1.0 s floor with hm0 > 0.1 m: 4,464 faces.
- hm0 > depth: 23,931 faces.
- Either proxy: 27,978 faces, 19 km² of it on MOTF-scored land. 33 marks lie within 100 m of one, 79 within 500 m,
  93 within 1 km. 24 of 47 gauges lie within 500 m.
- h 44, 45 and 49 are similar (`t3_proxies.csv`).
- These proxies are surf-zone and shoreline features. They are not the unconverged set, which is ~370,000 nodes at
  h 48, and the engine stores no per-node flag.

**So the one-sentence defence ("no scored data is touched") is not available.** Most marks and gauges peak in a capped
hour. The defensible statements are: (i) the cap count, stated in the paper; (ii) the fit is no worse where the peak
is capped; (iii) the `niter` test (A3 step 3) is the only direct check.

## Table 4: estimator / radius / ground cap (`t4_estimator_radius.py`, run P)

| estimator (cap on) | 25 m | 50 m | 100 m | 150 m |
|---|---|---|---|---|
| median RMSE / bias / med\|e\| | 0.299 / −0.038 / 0.107 | **0.318 / −0.043 / 0.105** (scorer) | 0.317 / −0.043 / 0.100 | 0.314 / −0.039 / 0.102 |
| nearest | 0.299 / −0.037 / 0.107 | 0.318 / −0.041 / 0.107 | same | same |
| max | 0.301 / −0.022 / 0.108 | 0.324 / −0.009 / 0.114 | 0.512 / +0.101 / 0.126 | 0.582 / +0.159 / 0.141 |

- Without the lake marks (n 158), median: 0.239 / 0.237 / 0.237 / 0.233; median|e| 0.098–0.106 everywhere.
- **The ground cap changes nothing under median or nearest.** It removes wet pixels at 1 / 2 / 12 / 16 marks per
  radius, and changes the median-50 m level at 1 mark (6202) by < 1 mm.
- Under **max** the cap matters: max-50 m without the cap reads RMSE 0.516, because mark 6159 picks a pixel 5.1 m
  too high. Max grows with the radius, as the scorer's docstring says.
- The 25 m column is lower because of one mark. 6122 (Deal Lake, a lake mark) has no wet pixel at 25 m and is
  scored at ground (−1.37 instead of −1.95).
- So: median and nearest are stable to within ±0.02 m RMSE and ±0.01 m median|e| across 25–150 m; only max is
  unstable.

## Table 5: waves contribution, with intervals (`t5_waves_contribution.py`, P vs N)

Delta = waves off − waves on. The bootstrap is paired, B = 20,000, 95 % percentile interval. Basin blocks are the
scorer's 26 basins; 5 km means 30 single-linkage clusters.

| marks | n | on: RMSE / bias | off: RMSE / bias | ΔRMSE iid | ΔRMSE basin-block | ΔRMSE 5 km | Δbias basin-block |
|---|---|---|---|---|---|---|---|
| all | 163 | 0.318 / −0.043 | 0.470 / −0.186 | +0.152 [+0.059, +0.256] | [+0.031, +0.303] | [+0.023, +0.330] | −0.143 [−0.229, −0.088] |
| without lake | 158 | 0.237 / −0.015 | 0.282 / −0.127 | +0.045 [+0.023, +0.069] | [+0.024, +0.071] | [+0.018, +0.090] | −0.112 [−0.145, −0.079] |

- Median|e| changes by +0.038 (all) and +0.028 (without lake). Its interval includes 0 under every bootstrap.
- **47 gauges:** waves on RMSE 0.222, bias −0.075, 85 % within ±0.25 m; waves off 0.280, −0.187, 64 %.
  ΔRMSE +0.059 [+0.025, +0.101], Δbias −0.112 [−0.153, −0.082] (iid over gauges).
- Per-basin mean level, waves on − off (`t5_waves_contribution.txt`):
  - +0.03 to +0.07 m in the harbour, East River and Hudson;
  - +0.15 to +0.22 m in Raritan Bay and the barrier bays;
  - +1.33 m at the south-coast lake marks.
- All intervals are conditional on one realisation of each waves-on run. The run-to-run band is not included
  (A4 #4).

## Table 6: pre-storm and peak offsets at NOAA gauges (`t6_prestorm_offsets.py`, run P)

Pre-storm = mean(series − obs) over 10-28 12:00 → 10-29 12:00 UTC on the 6-min observation times. Peak = series max −
obs max after 10-29 00:00, at gauges whose record holds the crest.

| | gauges | model − obs | nearest boundary pt − obs | nearest NACCS save pt − obs |
|---|---|---|---|---|
| pre-storm mean | 14 | **−0.192** (13 of 14 below −0.10) | −0.207 | **−0.095** (8 of 14 below −0.10) |
| peak | 12 | −0.078 | −0.226 | −0.072 |

Per gauge, pre-storm (model / NACCS save point):
- Sandy Hook −0.16 / −0.19
- Battery −0.13 / −0.14
- Bergen Point −0.15 / −0.15
- Lewes −0.19 / −0.17
- Cape May −0.26 / −0.21
- Atlantic City +0.05 / +0.06
- Ship John −0.31 / −0.20
- Delaware City −0.22 / −0.11
- Philadelphia −0.24 / −0.00
- Burlington −0.23 / +0.08
- Newbold −0.19 / +0.09

On the open coast and in the harbour, NACCS itself is 0.14–0.21 m low before the storm, and the model inherits it.
In the Delaware estuary and river, NACCS at the gauge is only 0–0.11 m low (or high), while the model is 0.19–0.31 m
low. Most of the river's pre-storm deficit is therefore the model's (bed / friction / river inflow), not the
boundary's. This matches A4 #8: the upper Delaware sits 0.14–0.22 m low against MHHW. The "nearest boundary point"
column means nothing at the river gauges, which are 38–70 km from the forced line.

---

## Where this differs from the audit reports

1. **A2 F3, "the boundary file is the cause"**, holds on the open coast and in the harbour only. In the Delaware
   estuary and river the NACCS product at the gauge is close to the gauge pre-storm (−0.11…+0.09). A2's comparison
   there used a boundary point 38–70 km away. The model's −0.19…−0.31 there is mostly a model deficit.
2. **Forcing baseline (A2 0.364 vs A4 0.587)** is reconciled above. Both reproduce exactly. They are different
   baselines, not an error. On the always-valid, per-point-VDatum definition, NACCS reads 0.350 / +0.051 and skill
   is 0.18 (all marks) / 0.51 (without the lake marks).
3. **A2 F2's "SFINCS clearly wins at Raritan Bay (0.25 vs 0.50)"** holds on the save-point baseline (0.240 vs 0.506).
   **A4's "≤ 3 km skill 0.17"** is 0.19 on BP here. On SP the model *loses* within 3 km (−0.54), but only because
   of the lake marks; without them it wins (+0.46).
4. **A3 F1 step 2** proposed "if none [of the scored data] sit among the unconverged nodes, that is a one-sentence
   defence". They do: 62 % of gauges and 56–83 % of marks peak in a capped hour. The defence has to rest on the
   residuals and on a `niter` test.
5. **A4 #3 / #11** are confirmed on 2.0.1 (A4 used 2.0.0):
   - waves ΔRMSE +0.152, A4 +0.149;
   - without the lake marks +0.045, A4 +0.040;
   - the basin-block interval [+0.031, +0.303] is about 40 % wider than iid, as A4 found.
   - Without the lake marks the block interval does not widen: [+0.024, +0.071].
6. **A4 #9** is confirmed on 2.0.1. One addition: the ground cap is immaterial for median and nearest but protects
   `max` (mark 6159). If the paper drops the cap, it should also drop `max` from any supplement row.
7. Minor: A3's 89.9 / 84.9 % are 89.85 / 84.85 rounded.

## Files

- `common.py`: run identity / domain activation, `mark_table` (windowed HWM sampler + self-check, cached as
  `out/<run>/marks_windows.csv`), `snapwave_calls` (log parser), `gauge_errors` (47-gauge rule), `stats`.
- `t1…t6_*.py`: one per table. Each writes `out/<domain>__<arm>/t<k>_*.txt` (readable) + `.csv` (+ per-mark /
  per-gauge CSVs).
- `_probe_tp.py`: the one-off probe that found SnapWave's peak-period floor (tp = 1.0 s, 25.0 s ceiling) used by the
  Table 3 proxy.
