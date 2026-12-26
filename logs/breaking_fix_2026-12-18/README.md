# Can SnapWave's breaking be made to bind? Peak-window cuts (2026-12-18) — RUN (65476805), READ 2026-12-23: NOT MET

User 12-18: physical realism over the best Sandy fit; the gammax ceiling (`snapwave_gammax` 2, Hrms ≤ 2 h) binds in
the last 1–3 wet faces at the shore at every value tried (Fable review `../gammax_review_2026-12-18/REPORT.md` §1),
because this engine's Baldock breaking saturates: it is fed min(Hrms, 0.78 h), so D/E falls just where it should grow.
This is the review's **Step 2** (§5): test whether breaking can be made to bind, so the ceiling's value stops mattering.
Nothing here changes the 3.0 lock (gammax 2, FINDINGS §64) unless the user decides so after D3.

## The engine change: nj-miche-3

Stock v2.3.3 already READS the upstream keyword `snapwave_baldock_opt` (default 1, `sfincs_snapwave.f90:673`), but every
Baldock call passes a literal `1`. miche-3 passes `baldock_opt` to the five INCIDENT-wave calls (initial condition ×2,
the sweep, the output loop ×2); the IG calls stay at 1. Option 2 is the cubic form already in `baldock()`:
`Dw = 0.28·α·ρg/T·exp(−(Hmax/H)²)·(Hmax³ + H³)/(γh)` (vs option 1: `…·(Hmax² + H²)`), which keeps growing once H > Hmax.
A log line `SnapWave nj-miche-3: baldock_opt (incident waves) = N` is printed; a value other than 1 / 2 falls back to 1.

| | |
|---|---|
| source | `/scratch/tpj8/sfincs-build/src-miche3` = `cp -a src-miche` (the miche-2 source, untouched) + `apply_miche3.py` |
| patch | `nj-miche-3_on_miche-2.patch` (82 lines, also in `/scratch/tpj8/sfincs-build/patch_miche/`) |
| binary | `~/nj_sandy_sfincs/sfincs-native/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-3-gf11/bin/sfincs`, sha256 `634feaa5…c5c9`, stamp `src=54764fb diff=d0f54935edbfa259` (build log `/scratch/tpj8/sfincs-build/build_miche3_gf11.log`, 12-18 on hal0400) |
| Build-Revision | `… nj-swomp-1 nj-swomp-2 nj-miche-3` |

## The job: `cuts.slurm` (one job, 64 CPUs, 200 G, 8 h limit; ~4–5 h expected)

1. **spin**: the scored mask + flux premier (`/scratch/tpj8/engine_gate/snapwave_full72_2026-12-14/premier`, apex hole
   closed, `snapwave_nj_fluxform = 1`, gammax 2, 2012 bed) run 0 → 40 h on miche-2, writing ONE restart file at hour 40.
2. **four cuts**, hours 40 → 52 (10-29 16:00 → 10-30 04:00, the storm peak), all resuming from that one file
   (`set_window.py`: tstart, tspinup 0, rstfile — as `nj_sfincs/restart.py` resumes), one after another at 64 threads:

| cut | engine | extra keys | role |
|---|---|---|---|
| D0m2 | miche-2 | — | baseline (the current 3.0 setup) |
| D0m3 | miche-3 | — (baldock_opt 1) | **T0**: must equal D0m2 byte for byte |
| D1 | miche-2 | `snapwave_nj_hk_uncapped = 1` | Baldock on the real H, option 1 |
| D2 | miche-3 | `snapwave_nj_hk_uncapped = 1`, `snapwave_baldock_opt = 2` | Baldock on the real H, cubic |

⚠️ A resumed waves-on run is not its uninterrupted twin (CLAUDE.md §5: the restart file has no SnapWave field, no
wavemaker filter; `cnb` soil event state resets), so **the cuts are compared only with each other**, never with the
72 h premier. They share every one of those effects.

3. **reads** (`read_cuts.py` → `out/read_cuts.txt`; plus per cut the review's `clip_census.py` at 10-29 22:00,
   10-30 00:00, 02:00 and `log_calls.py`; `engine_gate.py compare D0m2 D0m3` → `out/T0_compare.txt`).

## Diagnostics, fixed before any run (from the review §5; T0 added)

| | diagnostic | want | if not |
|---|---|---|---|
| **T0** | every map + his variable of D0m3 byte-equal to D0m2 (timing variables excepted) | identical | stop: D2 is not interpretable; find the loop |
| D1 | faces at the clip at 10-30 00:00 vs D0m2 | review's prediction: falls by **less than half** | > 90 % drop: uncapping alone suffices, no patch needed |
| D2 (i) | faces at the clip vs D0m2 | < 10 % of D0m2 | |
| D2 (ii) | p99 of hm0 / depth over wave faces shallower than 3 m | ≤ ~1.0 | |
| D2 (iii) | \|fw\| / fwmax on D0m2's clip faces | ≲ 1 without the cap doing the work | |
| D2 (iv) | SnapWave calls at the iteration cap | ≤ D0m2 | |
| D2 (v) | \|Δhm0\| vs D0m2 on faces deeper than 3 m | a few cm (the validated surf zone must not move) | |

(i)–(iii) met → **D3** (not in this job): the full 72 h with D2's settings at gammax 2 AND 0.6, p26-scored, paired
against the gammax-2 premier; read first the 159 marks without 6121 / 6122 / 6124 / 6130 (want ΔRMSE inside ±0.01),
gauges and CSI; the four marks in their own row, not used to decide; the acceptance test is that gammax 2 and 0.6 then
AGREE (paired ΔRMSE inside ±0.005 on all 163). Not met → 3.0 ships on the review's Step 1 (gammax 2 as a stated
safeguard). Known side effect of `hk_uncapped` (PATCH.md S2): bottom friction also sees the larger H.

## Submit (from the repo root; the md5 file is written, re-write it after ANY edit to the guarded files)

```
md5sum scripts/engine_gate.py nj_sfincs/restart.py logs/breaking_fix_2026-12-18/{cuts.slurm,set_window.py,read_cuts.py} \
  logs/gammax_review_2026-12-18/clip_census.py logs/snapwave_theories_2026-12-14/log_calls.py \
  > logs/breaking_fix_2026-12-18/expected.md5
EXPECT_MD5=logs/breaking_fix_2026-12-18/expected.md5 sbatch logs/breaking_fix_2026-12-18/cuts.slurm
```

Dry-tested 12-18 (make + `set_window.py` into a throwaway dir, deleted): inp keys as above, the restart file links in,
`sfincs.nc` identical to the scored premier's. The solve itself has not run.

Gate dirs: `/scratch/tpj8/engine_gate/breaking_fix_2026-12-18/{spin,D0m2,D0m3,D1,D2}`. Result: below.

## Result (read 2026-12-23; `out/read_diag.txt`, `out/spikes_and_gauges.txt`, `out/D*_clip_census.txt`, `out/D*_log_calls.txt`)
All five solves finished 12-18. `read_cuts.py` had crashed on a scalar variable (fixed 12-23), so the job looked unread. At 10-30 00:00:
| diagnostic | want | D0m2 | D1 (uncapped) | D2 (uncapped + cubic) |
|---|---|---|---|---|
| T0 engine check | identical | D0m3 = D0m2, STRICT (`T0_compare.txt`, engine_gate's fields) | | |
| (i) faces at the ceiling | < 10 % of D0m2 | 9,735 | 4,242 (44 %) | 2,604 (27 %) ❌ |
| (ii) p99 hm0/depth, < 3 m | <= ~1.0 | 2.83 | 1.96 | 1.60 ❌ |
| (iii) fw/fwmax on D0m2's ceiling faces, median | <~ 1 | 4.8 | 4.5 | 3.1 ❌ |
| (iv) calls at the iteration cap, of 13 | <= D0m2 | 10 | 10 | 10 ✅ |
| (v) change in hm0 where deeper than 3 m, median / p99 | a few cm | – | 0.003 / 1.91 m | 0.022 / 0.22 m (3.2 m at 02:00) ❌ |

D1 fell by 56 %, a little more than the review's "less than half". (i)-(iii) are not met, so by the rule above there is **no D3: gammax 2 stays a stated safeguard**.
**For issue A1** (not a pre-written diagnostic): face-hours above 11 m in the Delaware mouth 1,230 / 0 / 12, but the 12-22 wave test showed a null input change
removes the same spike, and this job has no null, so it is not evidence for either setting. D1 raised Bivalve's peak 0.33 m, D2 0.08 m.
**For issue A2:** the long-wave height at the wavemaker line also drops at hour 48 here (1.36 -> 0.60 -> 0.78 m), in every cut, on the 2.x mesh. So the drop is not
special to the 3.0 mesh and does not explain why 3.0 alone misses the four Monmouth marks: that points to the dune. Its cause is still not traced.
