# READ: the 2.1.0 Sandy paper runs (partial, 2026-12-01 ~10:15)

Job 64604376 (`logs/paper_runs_2026-11-30/`) is still running. This file reads the arms that are DONE. Every
arm still to come has a **⏳ SLOT** below. Domain `nj2w_bed2012_final` (`faces=5181372 boundary_edges=4367
sha=71c9af048f8e2e02`) unless named. `P` = the 2.1.0 premier
`p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`. `P201` = the 2.0.1 premier
`nj2w_bed2012/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`.

HWM numbers use the **frozen p26 reading: median of wet pixels, "50 m" window (±16 px ≈ 103 m square on the native
3.125 m map), depth ≥ 0.15 m, ground cap 0.5 m, q ≤ 2 marks in the ring, n 163**, unless a line says otherwise.
"Paired" = `scripts/paired_hwm_bootstrap.py --by-basin` (per-mark iid bootstrap, B 200 000, seed 20261007; that
CI is NOT the p26 basin-block CI on the single-run RMSE). Δ = A − B; a positive per-mark Δ means A is higher.

## 0. What was run here (all read-only on `experiments/`)

| file | what |
|---|---|
| `pair_read.py` + `run_pair.sh` | the bootstrap script's own `main()`, with per-run residuals cached (`cache/*.npz`) and a per-mark CSV `<stem>_marks.csv` |
| `pair_v210_vs_v201.txt` / `_marks.csv` | P vs P201 (cross-domain arm `../nj2w_bed2012/…`; same marks, ring and mesh; both native floodmaps) |
| `pair_null2501_vs_v210.txt` / `_marks.csv` | `null-rhoa1.2501` vs P |
| `pair_rainoff_vs_v210.txt` / `_marks.csv` | rain-off vs P |
| `marks_change_vs_null.csv` | per mark: P − P201 beside null − P |
| `p26_rows.py` → `p26_rows.txt` | the p26 keys of P201, P201 rain-off (from `logs/scoring_protocol_2026-11-30/p26_*.json`), P, P rain-off, null 2501 |
| `gauge_compare.py` → `gauges_vs_v210.txt`, `gauges_v210_v201_null.txt` | the 47 p26 gauges, each on its ONE frozen key |
| `null_band_partial_K2.txt` | `read_null_band.py` on P + one null (a preview; the job's last lane runs the real K = 5 band) |
| `hm0_spikes.py` → `hm0_spikes.txt` | per map hour, the largest hm0 anywhere and in the NY Harbour box, five waves-on runs |

Holder allocation for the heavy reads: **job 64624958** (`paper_read`, hal0383). Pairs peaked at 92–111 GB.

## 1. §5 checks of the finished arms

| arm | job / node | restart | audit | engine weir u/v | SnapWave capped |
|---|---|---|---|---|---|
| P | 64618008 (array 0) / hal0393, emeraldrapids, 64 thr | `segments 0`, never resumed | `output WHOLE` | 3999 = predicted 3999 | 25 / 73, lowest 89.31 % (h 48) |
| `null-rhoa1.2501` | 64618174 (array 1) / hal0432 | `segments 0` | `output WHOLE` | 3999 = 3999 | 21 / 73, lowest 89.03 % (h 48) |
| `rain-off` | 64618008 / hal0393 | `segments 0` (no soil reset question: rain is off) | `output WHOLE` | 3999 = 3999 | 27 / 73, lowest 90.71 % (h 52) |
| exact repeat (64604377) | icelake, 16 thr | — | — | — | BIT-IDENTICAL to P (`out/repeat_compare.txt`) |

No halk node. `engine.txt`: production engine `…swomp-2-gf11@dd78d82a`, `repo_commit 01f2b35`, `repo_dirty 0`.
P201 (job 64341533, hal0307) read 3994 weir u/v: the count is per bed (CLAUDE.md §5), so 3999 on the final bed is
expected. The validate logs carry only the usual `ini` backend and rotation warnings (also in P's log).
⚠️ The domain's audit label still reads "MODEL 2.0.2 provisional" (`domain.py`), while CHANGELOG calls it 2.1.0;
fix it at adoption (`domain.py` is md5-guarded until lane 3 has started).

## 2. The 2.1.0 premier: frozen p26 keys

| | P201 (2.0.1) | **P (2.1.0)** | null 2501 | P rain-off |
|---|---|---|---|---|
| HWM RMSE / bias (m) | 0.318 / −0.043 | **0.317 / −0.048** | 0.316 / −0.044 | 0.568 / +0.230 ⚠️ §4 |
| basin-block CI RMSE ; bias | [0.198, 0.476] ; [−0.132, +0.012] | **[0.197, 0.474] ; [−0.135, +0.007]** | [0.197, 0.474] | [0.399, 0.704] |
| median \|err\| ; within 0.25 / 0.5 m | 0.105 ; 0.847 / 0.945 | **0.101 ; 0.840 / 0.951** | 0.097 ; 0.840 / 0.951 | 0.284 ; 0.448 / 0.675 |
| n dry | 0 | **0** | 0 | 0 |
| excl. 5 lake marks (n 158) RMSE / bias | 0.237 / −0.015 | **0.235 / −0.021** | 0.234 / −0.016 | 0.530 / +0.268 |
| lake list frozen = live rule | True | **True** | True | True |
| gauges (n 47) RMSE / bias / med\|e\| | 0.225 / −0.083 / 0.132 | **0.214 / −0.064 / 0.133** | 0.218 / −0.086 / 0.157 | 0.280 / −0.037 / 0.182 |
| gauges within 0.25 m ; on time (≤ 60 min, of 29) | 0.851 ; 20 | **0.894 ; 23** | 0.894 ; 20 | 0.766 ; 22 |
| MOTF CSI / POD / FAR (normally-dry NJ land) | 0.715 / 0.790 / 0.117 | **0.719 / 0.795 / 0.117** | 0.717 / 0.791 / 0.116 | 0.739 / 0.769 / 0.051 |
| MOTF CSI all land | 0.793 | **0.794** | 0.793 | 0.814 |
| MOTF normally-wet km² | 524.8 | **504.4** | 504.4 | 504.4 |

⚠️ The MOTF "normally dry" land is computed from the bed, so it moved by 20 km² between the 2.0.1 and final beds
(scored km² 4374.7 vs 4374.2): the MOTF change between versions is not on identical land. ⚠️ `p26_hwm_nocap_n_changed`
= 1 on every row (the ground-cap question stays open; < 0.0001 m).

## 3. 2.1.0 vs 2.0.1, paired (what changed: the final 2012 bed + USGS 15-min rivers)

**HWM, all 163 marks: ΔRMSE −0.0013 m, 95 % CI [−0.0048, +0.0027]**, P(2.1.0 better) 0.78 (median, 50 m, n 163).
For scale, the one null copy against P: ΔRMSE −0.0006 [−0.0026, +0.0013]. So over all marks the version change is
the same size as running the same model twice. Where it is not:

| group (paired, Δ = P − P201) | n | Δ median [CI] | ΔRMSE [CI] | null − P, Δ mean |
|---|---|---|---|---|
| open coast | 23 | −0.001 | +0.000 [−0.000, +0.002] | −0.000 |
| inlets | 14 | −0.003 | +0.000 [−0.001, +0.002] | −0.000 |
| NY bays | 49 | −0.018 [−0.034, −0.012] | −0.001 [−0.011, +0.016] | +0.008 |
| NJ back bays | 19 | −0.001 | −0.001 [−0.007, +0.002] | +0.001 |
| rivers / Newark Bay | 16 | −0.018 [−0.029, +0.058] | **−0.021 [−0.044, +0.007]** | −0.008 |

Per basin (mean Δ): Raritan Bay **−0.041** (n 21; 20 of 21 marks lower; bias +0.023 → −0.017; the null moves it
+0.012), Raritan River −0.031, Arthur Kill −0.024, Newark Bay +0.023, Sandy Hook Bay +0.101 (one mark), Delaware
River +0.066 and Delaware Bay shore +0.111 (but see the null column below).

**Marks that moved most** (`marks_change_vs_null.csv`; "null" = that mark's null − P):

| mark | basin | residual 2.0.1 → 2.1.0 | Δ | null | read |
|---|---|---|---|---|---|
| 6140 (q1, Sandy Hook, −74.0111 40.4709) | sandy_hook_bay | −0.084 → **+0.377** | +0.462 | 0.000 | 🔴 a BED effect, not noise: identical in P, the null and rain-off (Δ 0.000). 2.0.1 had 836 wet pixels in the window at a median 3.45 m; the whole window now reads 0.46 m higher. Not within 8 km of a weir. Worth one look at the final bed in this window (water rule / notch fill / a ponded area that now holds higher). It is the largest single 2.1.0 residual change, and it makes this mark worse |
| 6095, 6061, 6063 | newark_bay (Hackensack) | −0.129 → +0.007, −0.103 → +0.009, +0.143 → +0.236 | +0.136, +0.111, +0.093 | ≤ 0.011 | real: the Hackensack channel paints carry more water up-river (two marks better, one worse) |
| 6097 | newark_bay | +0.094 → +0.011 | −0.083 | −0.003 | real, better |
| 6114, 6161, 6116/6173, 6172, 6162 | raritan_bay | e.g. +0.194 → +0.138 | −0.055 … −0.061 | ≤ 0.019 | real (3–10× the null): Raritan Bay drops ~5 cm, mostly toward the observations (the bay's positive residuals) |
| 6075 | delaware_bay_shore | +0.076 → +0.187 | +0.111 | **−0.117** | noise: the null undoes it |
| 6561, 6564 | delaware_river | −0.194 → −0.120, −0.280 → −0.222 | +0.074, +0.058 | −0.070, −0.056 | noise: the null undoes it |
| 6370 | upper_bay_ny | −0.117 → −0.173 | −0.057 | +0.125 | noise |

11 marks move > 0.05 m AND > 2× their own null: 6140, four Newark Bay, six Raritan Bay.

**Gauges** (p26 keys; `gauges_vs_v210.txt`): RMSE 0.225 → 0.214, bias −0.083 → −0.064 (n 47). Most of that is
two things. (1) **Christina River at Newport: −0.493 → −0.152 m, and its crest lag 616 → 66 min.** That is the
15-min rivers: the null keeps it (−0.207), so it is real. (2) The **Delaware Bay / River gauges each rose 0.04–0.11
m** (Cape May +0.11, Sluice Creek +0.10, Bivalve +0.08, Marcus Hook +0.07, Philadelphia +0.05, Delaware City +0.05,
Ship John +0.05). **The null copy puts all of them back** (null − P: −0.05 to −0.12; Philadelphia null = 2.0.1 to
the mm). So the Delaware "gain" is inside the waves-on noise. NY / Raritan gauges: South Amboy −0.06, Arthur Kill
mouth −0.03, Keansburg −0.03 (all small). Open-coast NJ gauges ±0.003. Timed gauges on time: 20 → 23 of 29.

⚠️ **Timing keys are fragile at two Delaware gauges.** Delaware City lag: 2.0.1 +586 min, P −4, null +596 (two
near-equal crests ~10 h apart; the key flips between them). Cape May's lag is 638–758 min in every run. Reedy Point
(+598) and Murderkill Frederica (+912) are > 9 h in every run. `p26_gauge_n_lag_within60` can move by 3 between two
null copies (P 23, null 20) for this reason alone.

**What 2.1.0 changes, in one line:** HWM skill unchanged overall (ΔRMSE −0.001, inside the noise). Real local
moves: Hackensack / Newark Bay up ~0.1 m, Raritan Bay down ~0.05 m (both mostly toward the marks), one Sandy Hook
mark +0.46 m (away). The Christina River gauge fixed by the 15-min rivers. The Delaware gauge "improvement" is noise.

## 4. Rain-off vs the 2.1.0 premier: 🔴 the rain-off run carries a SnapWave spike at the crest

Paired, all marks: **ΔRMSE +0.251 [+0.183, +0.332]**, bias −0.048 → +0.230 (median, 50 m, n 163). Rain-off
RAISES the NY marks: NY bays Δ median **+0.343** (42 of 49 up), Upper Bay +0.94, Hudson +0.73, East River +0.68,
Lower Bay / Staten Island +0.64, Raritan Bay +0.44. Gauges: **the Battery +1.01 m**, Arthur Kill mouth +0.38,
South Amboy +0.45, Keansburg +0.27, Great Kills +0.21, Narrows +0.12 / +0.14. 2.0.1's rain-off had none of this
(HWM 0.318 → 0.334, bias −0.043 → −0.102; its Battery peak 3.30 vs 3.39 m).

**Cause (read from the outputs, not a guess):** the inputs differ only in rain and infiltration (`sfincs.inp`
diff, every other input byte-identical, same discharge file md5). The his series agree to ~cm until **10-29 23:00
(h 47)**. Between 23:00 and 23:20 the rain-off run drops 0.7 m at the Narrows and jumps 0.76 m at the Battery,
then rings ±1 m through the Upper Bay for ~2 h (Battery 4.30 vs 2.97 m at 00:00; 10-min jump 0.98 m, against
0.13 in P). The map at h 47 shows why: **SnapWave hm0 = 23.5 m on one face at the Narrows (−74.0373, 40.5992)**,
wave force |fw| ~1e5, for the whole hour (`dtwave` 3600). That is the §44 limit cycle (cells at the period floor
cycling to hm0 6–23 m), which nj2 now places at the computed Narrows.

It is not rain-off specific. `hm0_spikes.txt`: every waves-on run has these Narrows spikes (P 17.6 m at h 11;
the null 18.0 at h 11 and 18.4 at h 13, and a 12.8 m spike at h 47; P201 16.3 at h 10 and 17.9 at h 14; P201
rain-off 23.5 at h 11). Where it lands in time decides whether it reaches `zsmax`. In the early hours it hits low
water and leaves no trace. At h 47 it rides the crest. The null's smaller h-47 spike is visible too (10-min jump at
Narrows Brooklyn 0.42 m vs 0.13 in P), so part of the null's 4 cm at the Narrows gauges is this too. Every run
also carries a fixed 15–20 m hm0 face at −73.942, 40.498 (east of Sandy Hook), from h 0, in calm water.

**What this means:**
- Rain-off cannot be read as a rain effect in the NY harbour, Raritan Bay or Newark Bay (FINDINGS §39 already says
  "never read bay HWM deltas off a rain-on/off pair"; this run shows a mechanism for that rule).
- **Outside the harbour** (59 marks: open coast, inlets, NJ back bays, Delaware; own bootstrap, same seed):
  rain-off ΔRMSE **+0.016 [+0.006, +0.026]**, Δ median −0.021, mean −0.025 m. Rain adds 1–5 cm in the back bays
  (Barnegat −0.042, Great Bay −0.026, Cape May back bays −0.030, Great Egg −0.054, south coast −0.050 m when off).
  Two Monmouth coastal-lake marks drop ~0.10 m (6122 −1.954 → −2.050, 6124 −0.022 → −0.118). The 2.0.1 pair gave
  +0.016 on all marks, so the outside-harbour reading matches.
- MOTF: rain-off CSI 0.739 vs 0.719 (FAR 0.051 vs 0.117, POD 0.769 vs 0.795): rain is the main false-alarm source
  on normally-dry land, as on 2.0.1 (0.731 vs 0.715). MOTF is NJ land, but the Raritan / Newark Bay shore is in it,
  so a small part of the rain-off POD is spike-lifted.
- 🔴 **The noise band is not Gaussian.** Most of the time it is cm-level, but one ill-timed spike puts ~1 m into NY
  Harbour `zsmax`. The four-null band may or may not catch one. Before any waves-on arm Δ in the NY bays is read,
  run `hm0_spikes.py` on it and its pair (cheap: one slice per hour) and check the 10-min jump at the Battery /
  Narrows around h 45–50.
- To decide (user): re-run rain-off (a new run is a new draw: the engine is seeded, so the same inputs repeat
  bit-for-bit, and changing nothing reproduces the spike), or read rain only outside the harbour, or put the
  Narrows faces into the SnapWave mask / cap hm0 at depth there (that is a model change: 2.1.x).

## 5. Null copies so far (the waves-on noise band)

Done: **1 of 4** (`rhoa 1.2501`). Against P:

- HWM: ΔRMSE −0.0006 [−0.0026, +0.0013]; per-mark |Δ| median 0.004, p90 0.030, max 0.125 m (6370, Upper Bay); 9
  marks > 0.05 m (median, 50 m, n 163). By group: open coast, inlets and NJ back bays 0.000 (no wave noise there at
  all); NY bays +0.008 mean (35 of 49 up), Upper Bay +0.026, Hudson +0.020, Raritan Bay +0.012; rivers / Newark Bay
  ΔRMSE +0.017 [+0.003, +0.031]; Delaware Bay shore −0.117, Delaware River −0.063.
- Station peaks (`null_band_partial_K2.txt`, 55 stations): spread median 0.005, p90 0.062, max 0.124 m (Bivalve).
  **The whole Delaware Bay / River moves together, 0.05–0.12 m lower** (Bivalve, Cape May, Ship John, Greenwich,
  Marcus Hook, New Castle, Newbold, Wilmington, Philadelphia, Burlington). The first > 1 mm departures appear at
  01:00–09:00 on 10-28. NY Harbour gauges 0.03–0.06 m. The open NJ coast is 0.000.
- p26: HWM RMSE 0.316 vs 0.317, gauges 0.218 vs 0.214, CSI 0.717 vs 0.719, SnapWave caps 21 vs 25.

So a waves-on arm's Δ must clear about **±0.03 m per mark in the NY bays, ±0.1 m at Delaware marks and gauges, and
~0.002 m in pooled ΔRMSE**, plus the spike caveat above. ⏳ The K = 5 band (premier + four nulls) will set these
numbers.

## ⏳ SLOTS (not done at ~10:15)

| arm / read | lane | state at 10:15 | where to read it |
|---|---|---|---|
| `null-rhoa1.2499` | 1 | solving since 07:36 (~10:15–10:45 solve + 30 min validate) | `out/nj2w_bed2012_final/<arm>/`, metrics row |
| `null-rhoa1.2502` | 1 | after 1.2499 | same |
| `p4-nowaves+river-iv+…+wind-era5` | 1 | after the nulls | `read_05` |
| `null-rhoa1.2498` | 2 | solving since 09:14 | same |
| `+tide-epoch0115` (waves on, waves off), `+wave-niter400` | 2 | queued in the lane | `read_03`, `read_02`, `read_07` |
| `+wave-nowavemaker`, `p4-nowaves+river-iv+…` | 0 | lane 0 next (rain-off done) | `read_01`, `read_04` |
| 2026-bed premier, 2026 waves-off, rivers-off | 3 | PENDING (est. start ~12:16) | `read_08`, `read_06` |
| **paired-by-basin reads `read_00`–`read_08` + the null band `read_09`** | last lane out | **not yet written** (`logs/paper_runs_2026-11-30/out/read_*.txt` absent) | there |
| SLR ladder (64604378) | — | PENDING, est. start 12-01 22:00 | — |

When the band lands: replace §5 with K = 5, and run `hm0_spikes.py` on all five (and on every waves-on arm) for
spikes at h 44–50. `read_00` (rain-off vs P) will repeat §4 and inherits its caveat.
