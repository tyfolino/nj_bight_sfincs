# Independent review before the nj30 rebuild (2026-12-23)

Reviewer: an independent Claude (Fable) agent, read-only outside this folder. Everything quoted here is in a file in this folder
(`s*.py` = the check, `s*.txt` = its output). CONFIRMED = I reproduced it; PLAUSIBLE = inferred. Runs: **run 3** = `nj3r_bed2012c`
waves off (65712104); **slope / width** = the two river-test beds (65743696, 38 h); **2.1.0** = its waves-off run. All tide numbers
are waves off, before the storm.

## Summary and verdict

**Verdict: FIX THESE FIRST. It is a short list: one 35-minute test and two small edits. Nothing in the rebuild job is broken, and the rebuild
does not have to wait for the final decision on the solver setting found below.**

1. **The damped creeks are held down mainly by one engine default, not by the bed or the cell count.** SFINCS multiplies its viscosity by
   `nuviscfac` = 100 on every link where the cell size changes. Our runs never set it. With `nuviscfac = 1` on the frozen mesh (job 65780911,
   13 h, waves off, everything else run 3's) Christina Newport's tide range in the window goes 0.54 → 0.77 m and Frederica's high water 0.36 → 0.47 m
   (observed 0.66), and switching viscosity off altogether adds almost nothing more (0.80 m, 0.48 m). CONFIRMED on the full mesh, first 13 h only.
2. **The same default is what makes the waterfront gauges slosh (issue C1).** With `nuviscfac = 1` the gauge noise halves (sum of J10 over 55 gauges
   1.20 → 0.57 m; gauges above 0.05 m: 5 → 0; Burlington 0.41 → 0.015 m, Great Kills 0.19 → 0.02 m in hours 3–6). That is the noise the 100 m
   waterfront buffer was adopted to cure, at +4 % cells. CONFIRMED at the gauges; the face-count measure (0.90 %) is NOT computed, my cuts wrote
   hourly maps only.
3. **It is not ready to adopt.** One sensor gets clearly worse: Hackensack HUD002 rises 0.31 m less by hour 13 (0.75 against 1.06 m; no observation
   there before the storm), and Gowanus, HUD002 and Newport get slightly noisier (J10 +0.01 to +0.03 m). `viscosity = 0` is out: the Battery point
   falls to −2.7 m and five gauges are noisy. Sandy's peak, 38 h and waves are untested.
4. **So, before `sbatch`:** (a) repeat the 6 h reference cut on the frozen mesh with `nuviscfac = 1` and 5-minute maps and read `compare.py`'s
   noisy-water number. If it is near the buffer's 0.12 %, the buffer row may not be needed, and that IS a mesh decision. (b) Decide whether the
   narrow-channel band is made continuous now (scope 1 (c)). (c) Complete the md5 list. Then submit with `R5MODE=slope`, argued on depths.
5. **The river-rule test and the wave test both read differently from what is written**: Greenwich is cured by the slope bed (0.99, not "1.16, too
   much"); the wave test shows no setting that helps (should-fix 5, 7).

## Blockers (settle before `sbatch`)

None in the job's own logic. Three things to settle before `sbatch`, in order of weight:

1. **Read the noise with `nuviscfac = 1` before building the buffer into the mesh.** Evidence: `s14_full.txt` (job 65780911; control: the 16-thread
   reference cut repeats run 3 to 0.0 m). Gauge J10, hours 3–6, frozen mesh: Burlington 0.411 → 0.015 m, Great Kills 0.188 → 0.019, Battery
   0.050 → 0.039, Hudson cut 0.043 → 0.003; worse: Gowanus 0.016 → 0.047, HUD002 0.011 → 0.025, Newport 0.008 → 0.028. The buffer's own test
   gave 0.00 / 0.02 at Burlington / Great Kills. Effect if skipped: +4 % cells and one more rule row that may be curing a solver default.
   Smallest fix: `engine_gate.py make <base> <dst> --hours 6 --set nuviscfac=1` (keeps `dtmapout = 300`), run, `compare.py base=… nvf1=…`. About 35 min
   on 16 threads. If the team would rather not wait: keep the buffer, it does no harm beyond its cost, and say so.
2. **`R5MODE`: pick on depths, and correct the record.** The gauge table that was to pick the river rule is confounded twice: by the viscosity drag
   (Newport and Frederica do not respond to ANY bed: 0.51 → 0.48, 0.45 → 0.36) and by a scoring slip (should-fix 7). Scored on observed samples only,
   hours 13–38, fitted M2 range model / observed (`s9_rivergauges.txt`): Greenwich 0.63 → **0.99**, Sluice Creek 0.69 → **1.35**, Waretown 0.94 → 0.93;
   five-gauge mean miss run 3 0.355, slope 0.317, width 0.318; the other nine gauges unchanged (0.106). Pick-rule item 2 ("none newly above 1.1") is
   broken by Sluice Creek in both beds. Item 3, the Cohansey soundings (median −4.88 → +0.60 m, n 7,634; theirs), is the real case, and slope and
   width tie, so the single 1.2 m floor wins by item 4. Side effect to know: the slope bed lowers Newbold's mean level by 0.07 m and Burlington's
   low water by 0.16 m in hours 14–38; the width bed by 0.01 and 0.07 (`s10_delaware.txt`).
3. **The narrow-channel band: change it in this rebuild or accept it for this mesh** (should-fix 1). With `nuviscfac = 100` each of its 2,439
   switches is a strong brake; with `nuviscfac = 1` it matters far less. Since the setting is not decided, the continuous band is the insurance.

## Should-fix (cheap, in the same rebuild or right after)

1. **Make the narrow-channel band continuous** (scope 1 (c)): test the width on a 1 km running median and raise the limit to 100 m.
   Switches of the band along tidal channel 3,685 → 226, about +36,500 cells (+0.5 %), no time-step cost (`s16_rule.txt`, CONFIRMED as arithmetic
   on the 25 m samples; not meshed). Edit `scripts/build_refinement_v4.py` (`narrow_from`, `RECIPE` "narrow"), which `rivers_rule.py:49` imports.
2. **Add `scripts/build_refinement_v4.py` and `logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py` to the md5 list** in the README's submit
   line. Both are run by the job and neither is guarded (CONFIRMED: `rivers_rule.py:49`, `steps.sh` levee counter).
3. **Free scratch before the job, not after.** `mmlsquota` 12-23 10:45: scratch **1.036 T of a 1 T soft limit, 6 days of grace**; home 81.2 G of 100.
   The job adds about 25 G (my estimate from today's sizes: products 2 × ~1 G rebuilt, gate beds 1 G, two meshes 7 G, two table sets 5 G, two staged
   grids 7 G, work folders, one map). The hard limit (2 T) is far, so the job will run; but when the grace ends every write fails, and on this system
   that looks like a crash or a cut-off file, not a quota message. The wave test (~20 G), the mesh-buffer test (~16 G) and my own folder are stated
   as deletable in their READMEs: the user's call.
4. **Replace `design.py`'s area check** ("bed changed > 0.1 m within 500 m") with nothing or with a real one: it passes on any ground
   (table row 1). Smallest fix: print the median ground level of each added / removed patch; a patch above the fill level explains itself.
5. **Wave test 65733947: read it as "no setting shown to help", and do not adopt `miche` on it** (`wave_test/out/read_cuts.txt`; reading rules
   written in its README before the run). CONFIRMED from the output:
   - Face-hours above 11 m in the Delaware mouth: `asis` 1,686, **`null` 0**, `niter400` 0, `miche` 177. The README's own rule: "a setting helps
     only if it is well below BOTH asis and null". Neither is. A 0.008 % change in air density removes the spike as completely as 400 iterations
     do: the spike is a chaotic event, as the README warned.
   - The gauge spike this test was meant to cure did not happen in any cut: Cape May peak 1.66 / 1.64 / 1.67 / 1.65 m (premier: 3.23).
   - Calls at the iteration cap: 13 / 13 / 11 / 14 of 19. `miche` does not converge better.
   - Long-wave height at the wavemaker line at hour 48 drops the same way in all four cuts (1.28 → 0.37 → 0.67 m). By the README's rule 3 the
     iteration cap is not its cause. It repeats to two decimals in every cut, it sits at the hour-48 output (2.0 days after the start) and takes two hours to
     recover, and the boundary wave height, period and direction are smooth across those hours (`snapwave.bhs / btp / bwd`, CONFIRMED). So it is
     not noise and not the forcing files. This is A2's first suspect and it now needs its own trace.
   - `miche` does do what it was built for (faces steeper than 0.14: 25,944 → 43) but it also moves validated gauges: Bowers −0.14 m,
     Lewes and Brandywine −0.07 m at the peak. The four Monmouth marks do not move in any cut (3.62 / 2.78 / 4.02 / 3.58 m).
   So the agreed order ("`miche` if 65733947 supports it → one engine attempt → end the wave area") starts at step 2, or at a trace of the hour-48 drop.
6. **Write the tide estimator down** before the freeze run (table row 12), and score the creek gauges with it in `accept`-style output.
7. **`window_check.py` (12-23) mis-scores Greenwich, Bivalve, Tuckerton and Absecon Creek**: their observations stop at hour 27.9 and `np.interp`
   fills the rest with the last value. Its "Greenwich 0.75 → 1.16, too much tide" is that artefact; on observed samples only the slope bed gives
   **0.99** (`s9_rivergauges.txt`, CONFIRMED). The murderkill README's line "the gauges do not favour the sloped bed" should be withdrawn.

## Fine to leave

- **The job does not overwrite nj3r** (CONFIRMED by reading): beds go to `bed_rules_nj30/`, unchanged products are symlinks, `build_beds.py:47-49`
  refuses to write through one, `chain.sh` works on sed copies and starts from an empty scratch folder, nothing is frozen or registered.
- **Beds are built on nj3r's region file** (`build_bed_rules.py:55`), not nj30's. Fine: products are written in whole 12 km blocks and the new
  area (+30 km²) is at the edges of blocks already built (PLAUSIBLE; the table builder would stop on a missing bed).
- **`build_beds.py:26` leaves `R5_DIR` / `R7_DIR` on nj3r** on purpose. They are only read. If `channel_samples.parquet` or `decks.parquet` were ever
  missing, `prep_r5` / `prep_r7` would write into nj3r's folders through the symlink; both exist today.
- **Subgrid tables are not the cause of anything found here.** Link count 14,763,544 = table rows; link sill ≥ the higher of its two faces on 100 %
  of links; Murderkill conveyance from the tables = the painted channel's (`s3_links_run3.txt`). CONFIRMED.
- **The 16-thread 6 h reference cut repeats run 3 exactly** at every gauge (largest difference 0.0 m, `s14_full.txt`): waves-off cuts are a fair test bench.
- **Lake rule, New Castle point, alpha, rebuild order**: see the table.
- **Time limit**: 5 h against a ~2 h estimate is enough margin; next maintenance is 01-12.

## Scope 1: the river resolution rules

### (a) What damps the tide on the way to Frederica

**Answer: the solver's viscosity term, almost all of it the ×100 the engine applies on links where the cell size changes.
Not the bed depth, not bed friction, not the subgrid tables, not a sill, not marsh storage, not the gauge's cell.** The start-up (a flat 0 m start)
is a real but second-order part of the low score.

What each candidate explains, Murderkill, run 3 (the slope bed and 2.1.0 give the same picture):

| candidate | test | result |
|---|---|---|
| Observed damping is real | Frederica against Bowers, observed | yes: observed M2 0.25 m against ~1.1 m at the mouth. The creek is choked in nature. The model has 0.11 m: about half of what is real. |
| Bed too shallow | slope bed (channel area at −0.5 m: 80 vs 60 m² at km 0), 2.1.0 (bed −3.1 m) | **no**: deeper beds give 0.09 and 0.12 m. CONFIRMED (`s2_basin_*.txt`, `s1_gauges.txt`) |
| Subgrid tables lose the channel (too few cells across) | conveyance of each cross-section from the link tables against the painted channel | **no**: median ratio 1.15 upper reach, 0.98 in the uniform 50 m reach (`s3_links_run3.txt`). CONFIRMED |
| Bed friction (Manning 0.02) + inertia, with the run's own flow and its own tables | 1-D momentum budget from the mouth (`s4_momentum.py`) | **no**: it predicts an M2 range of **0.97 m** at Frederica (slope bed 1.00, 2.1.0 0.84) against 0.11 / 0.09 / 0.12 in the runs. Friction at the stored speeds is 0.004–0.010 m per km; the runs lose 0.05–0.07 m per km of range. CONFIRMED |
| Sill or broken connection | route bed, link sills | **no** (theirs, and `s2`: route bed −2.1 m throughout) |
| Marsh storage | basin volume against level | part of the REAL damping (wet area 2.4 km² at 0 m, 16.4 km² at +1 m), and in the budget above already |
| The gauge's own cell | levels along the whole route | **no**: the range falls steadily, 1.05 m (km 12.5) → 0.68 (km 8) → 0.29 (km 4) → 0.11 (km 0) |
| Start-up | level series | **partly**: Frederica's mean level is still rising at hour 38 (0.47 → 0.78 m, hours 14–38). It lowers high waters, not the fitted range. |
| Cell-size changes | head step per link on the route (`s8_breaks.txt`, `s17_turns.txt`) | **yes, the worst links**: 30 links (9 % of the route) carry 0.42 m of summed mean head step against 0.66 m on the other 345; per link 1.41 cm against 0.16–0.23 cm; 2.5 velocity heads per link against 0.2–0.4. Same on Sluice Creek (1.0 against 0.2–0.4). CONFIRMED |
| Staircase corners (advection) | toy channels; corners against straight links on the route | **secondary on the real mesh, large in the toy.** Route: a corner link loses twice a straight one (0.41 against 0.21 velocity heads). Full-mesh cut with advection off: no change at Frederica in its first 5 hours (then cut off, see below). |
| **Viscosity** | engine source; toy; full-mesh cuts | **yes.** See below. |

**Why viscosity.** The engine (v2.3.3, `sfincs_momentum.f90:515-527`) adds `nuvisc × depth × ∇²u` with `nuvisc = 0.01 × cell size`, and on every
link at a cell-size change multiplies it by `nuviscfac`, **default 100** (`sfincs_input.f90:189`, comment: "to prevent instabilities on
refinement"). Our `sfincs.inp` has `viscosity = 1`, `nuvisc = 0.01` and no `nuviscfac`. In a channel one or two cells wide whose neighbours are
bank or marsh cells with no flow, ∇²u ≈ −2u / dx², so the term is a drag proportional to speed, of about 0.02 u / dx: at 0.3 m/s in 25 m cells
0.024 m per km, **more than bed friction (0.014)**, and 100 times that on a cell-size change (about 0.09 m per link, which is what `headloss.txt`
found: "0.50 m over 40 m"). It gets STRONGER as cells get finer, as long as the channel stays one or two cells wide. CONFIRMED in the source;
the sizes are my estimate.

**Toy channels** (regular grid, production engine, 10 km channel 50 m wide into a pond; pond range / sea range; `s6_toy*.txt`). CONFIRMED:

| channel | both on (our settings) | viscosity off | advection off | both off |
|---|---|---|---|---|
| straight, no bank cells | 0.82 | – | 0.82 | – |
| straight, dry bank cells beside it | 0.63 | 0.79 | 0.65 | – |
| staircase (diagonal), no bank cells | 0.56 | 0.79 | 0.56 | 0.79 |
| staircase, dry bank cells, 50 m cells | **0.18** | 0.20 | 0.50 | 0.79 |
| same, 25 m cells | 0.18 | 0.21 | 0.50 | – |
| same, 12.5 m cells (4 across) | 0.30 | – | (not finished) | – |

Friction alone lets 0.79 through. Our settings let 0.18 through a staircase channel with bank cells, at any cell size. In the toy the two terms
multiply: either one alone leaves 0.2–0.5. (With no bank cells the engine switches advection off by itself: `advection_mask`, `sfincs_domain.f90:2152`.
With that mask off the no-bank staircase gives 0.21.) For scale: Manning 0.035 instead of 0.02 gives 0.52 in the straight channel.

**Full-mesh cuts** (frozen nj3r mesh, run 3's inputs, one inp key changed, compared with run 3 over the same hours; the 16-thread reference
cut repeats run 3 to 0.0 m at every gauge). Job 65780911, 13 h from the flat start, 24 threads, both finished (`s14_full.txt`, `s14b_series.txt`). CONFIRMED:

| | run 3 | `nuviscfac = 1` | `viscosity = 0` | observed |
|---|---|---|---|---|
| Christina Newport: highest / lowest level, hours 2–13 | 0.31 / −0.22 m | 0.40 / −0.36 | 0.41 / −0.36 | 1.13 / −0.27 |
| Frederica: highest level (hour 13, still rising) | 0.36 m | 0.47 | 0.48 | 0.66 |
| Sluice Creek range in the window | 0.71 m | 0.77 | 0.81 | 1.34 |
| Greenwich range | 0.81 m | 0.79 | 0.80 | 1.32 |
| 39 gauges with observations: mean abs(highest-level error) | 0.236 m | 0.230 | 0.234 | |
| gauge noise, sum of J10 over 55 gauges, hours 3–13 / gauges above 0.05 m | 1.20 m / 5 | **0.57 / 0** | 0.92 / 5 | |
| Battery lowest level | −0.53 m | −0.52 | **−2.73 (broken)** | |
| Hackensack HUD002 at hour 13 | 1.06 m | **0.75** | 0.93 | none |

- **The ×100 on cell-size changes is nearly the whole viscosity effect at the two damped gauges**: `nuviscfac = 1` gives what `viscosity = 0` gives
  (Newport 0.77 against 0.80 m of range, Frederica 0.47 against 0.48 m). Ordinary viscosity in the narrow channel, large in the toy, adds little here.
- Newport is still far from observed (high water 0.40 against 1.13 m), partly because the cut starts flat at 0 m and is only 13 h long. How much
  of the gap closes over 38 h is UNTESTED. Greenwich does not move: its problem was the bed, as the river test showed.
- Independent evidence that it is not "just Frederica": Newport (observed), the halved noise at 55 gauges, Burlington and Great Kills going quiet.
  Against it: HUD002 (−0.31 m at hour 13, and noisier), Gowanus and Newport noisier, Newbold's low water 0.13 m higher at hour 13.
- Advection off, full mesh: only its first 5 hours exist (my srun was killed by the login-node restarts; `s14b_first_attempt_to_hour5.txt`, a
  partly written file, read to hour 4.5 only). No change at Frederica (0.10 against 0.10 m), and Burlington gets noisier (±0.25 m). UNTESTED beyond that.

### (b) How much channel is affected, domain-wide

Method (`s7_domain.py`, `s7b_rank.py`): every named NHD channel sampled every 25 m (3,086 km on the mesh), kept where it is tidal in run 3
(bed below −0.3 m, wet all of hours 14–38, M2 range above 3 cm): **2,416 km**. Width = 2 × distance to the mapped bank. CONFIRMED counts:

| channel width | km | at 12.5 / 25 / 50 m cells | cell-size changes along the channel | per km |
|---|---|---|---|---|
| under 25 m | 752 | 106 / 645 / 1 | 38 | 0.05 |
| 25–50 m | 555 | 22 / 532 / 1 | 341 | 0.6 |
| **50–75 m** | 325 | 1 / 172 / 152 | **971** | **3.0** |
| **75–100 m** | 169 | 0 / 44 / 126 | **565** | **3.3** |
| 100–150 m | 165 | 0 / 28 / 137 | 370 | 2.2 |
| 150–250 m | 195 | 0 / 18 / 177 | 137 | 0.7 |
| over 250 m | 255 | 0 / 34 / 221 | 17 | 0.07 |

- **Broken refinement: 494 km** of tidal channel 50–100 m wide carry 1,536 of the 2,439 cell-size changes (63 %). That is the 50 m limit
  applied sample by sample.
- **Cells across:** under one cell on 677 km, one to two on 885 km, two to four on 477 km, four or more on 376 km.
- Of 302 named rivers with at least 2 km of tide, 138 keep less than 0.8 of their mouth's M2 range at their upper end and 70 less than 0.5.
  ⚠️ That is NOT a count of errors: real creeks damp too (Frederica observed keeps about 0.2 of Bowers' range; the model 0.1). Only a gauge
  proves an error, and only three gauges sit up such rivers. Rivers with more than 20 changes keep a median 0.38; with none, 0.91; but the
  long rivers are also the ones with many changes (rank correlation of tide kept with length −0.58, with changes per km only −0.13). So this
  table says where to look, not what is wrong.

Ranked by (cell-size changes) × (tide lost); position = middle of the reach with under two cells across; M2 range at the mouth end / upper end,
run 3, hours 14–38; `s7b_rivers.csv` has all 302:

| river | tidal km | median width m | km under 2 cells | changes | M2 mouth → head m | lon, lat | gauge / Sandy relevance |
|---|---|---|---|---|---|---|---|
| Salem River | 42.9 | 53 | 24.1 | 56 | 1.25 → 0.15 | −75.44, 39.66 | no gauge; Salem city |
| St Jones River | 20.1 | 49 | 13.2 | 52 | 1.20 → 0.14 | −75.48, 39.11 | no gauge in the model; Dover |
| Blackbird Creek | 18.8 | 68 | 12.9 | 50 | 1.27 → 0.12 | −75.60, 39.42 | none |
| South River | 21.1 | 55 | 15.6 | 71 | 1.32 → 0.55 | −74.38, 40.42 | **Sandy: Sayreville / South River flooding, marks** |
| Christina River | 26.6 | 63 | 15.6 | 52 | 1.35 → 0.34 | −75.64, 39.68 | **gauge Newport: 0.51 of observed range, Sandy peak −0.17 m, 2.3 h late** |
| Passaic River | 26.8 | 100 | 4.8 | 143 | 1.48 → 1.14 | −74.13, 40.82 | **Sandy: Newark / Kearny / Lyndhurst**; most changes of any river |
| Duck Creek | 30.0 | 62 | 24.6 | 37 | 1.91 → 0.21 | −75.46, 39.29 | none |
| Mispillion River | 18.3 | 56 | 13.1 | 35 | 1.09 → 0.13 | −75.39, 38.95 | none in the model; Milford |
| Tuckahoe River | 23.0 | 93 | 10.6 | 40 | 0.87 → 0.20 | −74.75, 39.30 | none |
| **Murderkill River** | 22.6 | 50 | 18.0 | 32 | 1.04 → 0.07 | −75.46, 39.01 | **gauge Frederica: 0.45 of observed range, Sandy peak −0.25 m, 2.9 h late** |
| Hackensack River | 36.5 | 189 | 7.4 | 89 | 1.47 → 0.99 | −74.03, 40.93 | **Sandy: Meadowlands, mark 6061**; sensor HUD002 has 0 changes below it |
| Darby Creek | 11.2 | 66 | 6.8 | 43 | 1.37 → 0.52 | −75.27, 39.88 | Philadelphia airport side |
| Raccoon Creek | 17.3 | 61 | 8.9 | 36 | 1.39 → 0.52 | −75.34, 39.76 | none |
| Alloway Creek | 24.2 | 69 | 15.0 | 32 | 1.08 → 0.32 | −75.44, 39.54 | none |
| Cohansey River | 33.3 | 160 | 2.6 | 27 | 1.36 → 0.26 | −75.23, 39.43 | gauge Greenwich is below the changes (0 on its way): 0.63 → 0.99 with the slope bed |
| Mantua Creek | 16.2 | 41 | 10.6 | 52 | 1.37 → 0.86 | −75.20, 39.80 | Paulsboro |
| Schuylkill River | 25.4 | 120 | 4.1 | 74 | 1.41 → 1.23 | −75.20, 39.98 | Philadelphia |
| Rahway, Raritan-side and Monmouth rivers | | | | | | | Rahway 42 changes on 9 km; Swimming River 12 on 7.6 km (1.36 → 0.18) |

Gauges with cell-size changes between them and the strongest tide on their own river (`s7b_rank.txt`): **Christina Newport 36, Frederica 27**,
Absecon Creek 4, Shark River 3, Sea Bright 2; all others 0 or 1. The two gauges with many changes are exactly the two that stay damped under
every bed. Greenwich (0 changes) is the one the bed cured. That pattern is the best field evidence that the mesh, not the bed, holds those two back.

### (c) Are the rules sensible, and what one rule would I change

| rule | sensible? |
|---|---|
| 25 m cells where a named channel is under **50 m** wide, each 25 m sample judged alone | **The limit is in the wrong place and has no memory.** 494 km of tidal channel are 50–100 m wide; that is where a 50 m cell is one or two channel widths and where the band flips. A limit must sit where few rivers are, or be applied to a smoothed width. |
| 12.5 m cells where an **inflow** channel is under **25 m** wide (bed above −4.5 m) | Sensible as a cost rule: it gives the 65 gauged rivers two cells across. It is not a cure for damping: in the toy 12.5 m cells (four across) pass 0.30 against 0.18, and the viscosity drag grows as cells shrink. I would NOT extend it to all channels under 50 m (+283,000 cells, +3.9 %, time-step limit down to 0.87 s on 4 km). |
| Named channels only | Sensible. Unnamed tidal creeks are short marsh guts; naming is a public, stated filter. Not tested further. |
| 50 m buffer round the narrow samples; 100 m waterfront buffer | The 50 m buffer is why 3,685 switches of the rule become "only" 2,439 changes on the mesh. The 100 m waterfront buffer removes changes on small rivers (Passaic 143 → 3, Schuylkill 74 → 20, Christina 52 → 27) and adds them on the big stems (table row 9). |

**The one rule I would change (public data, no hand edits):**

> *25 m cells within 50 m of every named channel whose width, taken as the median over 1 km of channel, is under 100 m.*

- Switches of the band along tidal channel: 3,685 → **226** (`s16_rule.txt`). A 2 km median gives 117; a 100 m limit without the median still 1,674,
  so the median is the part that matters.
- Cost: about **+36,500 cells (+0.5 %)**. Time step: none. A 25 m cell in these rivers allows 1.8 s at the worst (2.4 s at the 1st percentile,
  `s7b_rank.txt`) against today's average step of 0.64 s.
- Not meshed, not run. It removes the ×100 links from rivers 50–100 m wide. It does NOT remove the ordinary viscosity drag in channels one or two
  cells wide: that is a solver setting, not a mesh property (below).

**The setting that has to be decided beside it** is not a mesh rule: `nuviscfac` (and possibly `nuvisc`). It is one line in `sfincs.inp`, applies to the
whole domain, and is describable in a methods sentence. The engine default of 100 is a stability aid for refinement edges; the noise tests of 12-21/22
(alpha, the 100 m buffer) were all run with it, so a change needs the same noise read (the 6 h cut) as well as the creek gauges.

### (d) Before this rebuild, or later?

**The rebuild does not have to wait for the viscosity decision. Only the runs on it, and the freeze, do.**

- `nuviscfac` and `nuvisc` are lines in `sfincs.inp`. Nothing in the mesh, the beds or the subgrid tables depends on them. A rebuild made today
  is equally valid under either setting. The one exception is a matter of economy, not validity: the 100 m waterfront buffer may be unnecessary
  with `nuviscfac = 1` (blocker 1), and that is cheaper to learn before the mesh is built than after.
- What does depend on them, and must be repeated if they change: the 6 h noise read (`accept.txt`, noisy water ≤ 0.2 %; it was calibrated with the
  ×100 in place), the tide read at the creek gauges, and the Sandy runs. All are runs on the finished mesh, none is a rebuild.
- **The river rule (`R5MODE`) is the one rebuild input the damping touches**, because it was picked on gauges that the viscosity holds down. My reading:
  pick `slope` on the DEPTH evidence, which no solver setting can change (Cohansey bed against 7,634 independent soundings: median −4.88 m → +0.60 m),
  not on the gauges. Then it need not wait either. The known cost: Sluice Creek, whose bed is assumed, already has 1.35 of its observed range with
  the slope bed and will get more if the drag is removed.
- **The narrow-channel band (scope 1 (c)) is a mesh rule.** If it is to change, this rebuild is the cheap moment: later it costs mesh + tables + the
  6 h cut again (about 1.5 h of the 2 h job). It is a small edit to code this job has never run end to end, so it carries its own risk; if the team
  prefers no edits today, the same links can be neutralised by the inp setting instead, at the price of a second mesh later if that setting
  turns out too noisy.
- Frederica and Newport will stay damped on the rebuilt mesh under today's settings whichever river rule is used (CONFIRMED for the frozen mesh:
  0.45 → 0.36 and 0.51 → 0.48 with the slope bed). That is not a reason to hold the rebuild; it is a reason not to read the freeze test's
  "damped creeks improve" from the bed.

## Scope 2: every decision of 12-19 to 12-23, with a verdict

Verdicts: **sound** = evidence holds; **sound, untested** = the rule is reasonable but nothing has run on it; **weak** = the evidence
does not support the wording; **not audited** = outside what I could check today.

| # | decision (date) | what I checked | verdict |
|---|---|---|---|
| 1 | Computed area = sea reach below NACCS Sandy + 3 m, + 500 m, + whole catchments (12-19); re-run for nj30: +30 / −2.4 km² | `design.py`, `drycheck_design.txt`, `s11_brooklyn.txt` | **sound; its check is not.** `design.py` accepts an area change if "the bed changed > 0.1 m near it". In four 3 km boxes the old cached bed and today's gate bed differ by > 0.1 m on 66–91 % of ALL pixels (CONFIRMED), so the check can never fail. The four changes I looked at are ground at +1 to +40 m (inland Brooklyn 6.8 km², Millstone 7.3 km²): harmless, catchment edges moving. |
| 2 | Rivers enter at their gauges; same 65 inflows for nj30 (12-19) | `design.py` refuses if an inflow moves > 100 m | **sound** (CONFIRMED by reading; dry check showed 0 moved) |
| 3 | 12.5 m cells only on inflow channels under 25 m wide (12-01 / 12-19) | `s7b_rank.txt`, `s3_links_run3.txt`, toy | **sound as a cost rule, not a cure for damping.** 677 km of tidal channel have less than one cell across and 885 km have 1–2. The subgrid tables do carry such a channel (Murderkill: table conveyance = the painted channel's, median ratio 0.98–1.15, CONFIRMED). See scope 1. |
| 4 | Narrow-channel rule: 25 m cells where a named channel is under 50 m wide, tested sample by sample (inherited from 2.x, never a dated decision) | `s16_rule.txt`, `s7b_rank.txt` | **poorly built.** The band switches on and off 3,685 times along 2,416 km of tidal channel; 63 % of the real cell-size changes sit on channels 50–100 m wide. One-line fix in scope 1 (c). |
| 5 | Chart rule R3, fixed 12-21, live in both beds | README numbers only | **not audited** (RMSE 1.32 → 1.04 m not reproduced). Run 3's evidence (mark 6061 2.14 → 2.38 m) is theirs. |
| 6 | Lake rule R6: tidal only if the lidar pool ≤ MHHW + 0.25 m (12-22) | `s12_lakes.txt` | **sound** (CONFIRMED: 610 lakes, 10.3 km² change, none the other way). 130 of them (1.7 km²) stand only 0.25–0.5 m above MHHW, so the count is sensitive to the 0.25 m; the largest is unnamed, 0.72 km², pool 1.26 m vs MHHW 0.98 (NHD id 26094586): worth one look. |
| 7 | Bridge rule R7 reads the final channel (12-22) | `build_bed_rules.py:1700-1738` | **sound, untested alone**: the river test changed rivers, lakes and bridges together. |
| 8 | River rule: slope vs width vs flat, and the pick rule (12-22) | `s9_rivergauges.txt`, `s10_delaware.txt`, `window_check.py` | **weak as scored; slope is still the defensible pick.** See blocker 1. |
| 9 | 100 m waterfront buffer, bed −20…+1 m (12-22) | `mesh_buffer` README, `s13_buffer.txt` | **sound for noise (0.90 → 0.12 %, theirs), but it may be curing an engine default (blocker 1); tide effect unmeasured.** The untrimmed test mesh has FEWER cell-size changes along tidal channels overall (2,439 → 2,173) but adds them on the big stems (Delaware 3 → 46, Kill Van Kull 1 → 25, Arthur Kill 3 → 23, C&D Canal 3 → 30). The 6 h cut cannot show a tide effect. The trimmed form has never been meshed (they say so). |
| 10 | Smoothed 25 m coastal band (12-22) | README | **sound, untested**: pixel count only, no mesh, no run. The rebuild's 6 h cut is its first test. |
| 11 | `alpha` stays 0.5 (12-22) | README table | **sound** (noisy faces 0.84 → 6.2 % at 0.7). |
| 12 | Freeze test = the gauges; tide before the storm, then Sandy waves on (12-22) | ISSUES "When 3.0 is frozen", `s9`, `s1` | **right idea, not yet a test.** No estimator is written down, and three are in use: STATUS quotes Frederica 0.60 and Waretown 0.65; `window_check` 0.47; fitted M2 on observed samples gives 0.45 and 0.94. The window (to hour 38) starts from a flat 0 m start and the creeks are still filling at its end (Frederica's level still rising at hour 38). Write ONE estimator before the freeze run: fitted M2 at observed times, no gap filling, plus the high-water error. |
| 13 | No 38 h tide run inside the rebuild (12-22) | `steps.sh`, `accept.py` | **acceptable.** Consequence: a tide problem of the new mesh shows only in the Sandy waves-off run. |
| 14 | Wave test reading and the order of wave fixes (12-22) | `wave_test/out/read_cuts.txt` | **the test does not support step 1 (`miche`).** See should-fix 5. |
| 15 | `CREEK_NOT_RESOLVED_GAUGES` = Frederica + Sluice Creek left out of summary statistics (11-24) | `domain.py:100-125`, `s7b` gauges table | **label is wrong for Frederica.** Its river is 50–60 m wide with 2 cells across; Christina Newport has the same symptom (0.51) and stays in. Keep both numbers side by side until the cause is fixed. |
| 16 | New Castle gauge point moves 160 m for nj30 (12-22) | README, `steps.sh` step 6 | **sound** (1.33 → 1.57 m, observed 1.55; theirs). The move is applied correctly in the job (CONFIRMED by reading). |
| 17 | Rebuild order: beds → gate bed → rules → mesh → tables → 6 h cut (12-22) | `steps.sh`, `chain.sh` | **implemented as decided** (CONFIRMED by reading; never run end to end). |
| 18 | A3, upper Delaware low: "energy lost to the waterfront sloshing fits, not shown" | `s14_full.txt` | **still unexplained; viscosity is not it.** Highest level in hours 2–13 with `nuviscfac = 1`: Philadelphia +0.01 m, Burlington +0.01, Newbold +0.01 against run 3; with viscosity off Burlington −0.08, Newbold −0.05. First tide only; the Sandy peak is untested. 3.0 has about 10 % less M2 at Newbold and Burlington than 2.1.0 (0.92 / 0.90 against 1.03 of observed, `s9`). |
| 19 | "Sandy's peaks at the four creeks are fine, within 0.17 m" (STATUS) | `s15_peaks.txt` | **not for Frederica.** Highest observed level against the highest model level within 3 h of it, run 3: Frederica −0.25 m and 2.9 h late (2.1.0 −0.31), Newport −0.17 and 2.3 h late, Sluice +0.11. |
| 20 | MOTF on rain-off runs; Shark throat rule C-T; waves on miche-2; `gammax` 2; structures registry; footprints (12-18 to 12-21) | – | **not audited** |


## What I did not check

- The rebuild job end to end (nobody has). I ran none of its steps; my findings on it are from reading the scripts and the dry-check logs.
- Sandy's peak with the solver settings tested here; waves-on runs; the 2026 bed; any 38 h run with those settings.
- The toy channels are a regular grid without subgrid tables, 50 m wide, 10 km long, one pond: they show the mechanism, not its size on the real mesh.
- The chart rule's numbers, the MOTF / rain-off decision, the Shark rule, structures, footprints, the tide-only run's 13-of-14 result.
- Memory use of two product builds side by side (24 cores, 200 G); the freeze script's boundary-count brackets under nj30 with the trimmed buffer
  and smoothed band (they passed on the untrimmed test mesh: Rockaway 146 of 115–175).
- Whether nj30's new area lies wholly inside bed blocks already built.
- The cause of the hour-48 drop in long-wave height at the wavemaker line.
- `git show` of each commit line by line: I read the current files, which the clean working tree says are the committed ones.

## Files in this folder
`run.sh` (wrapper for the reserved node) · `s1`/`s9` gauges · `s2` basin and storage · `s3` link tables · `s4` momentum budget · `s6*` toy channels ·
`s7`/`s7b`/`s13`/`s16` domain-wide channels and rules · `s8` head steps on four routes · `s10` main-stem gauges in the river test · `s11` area changes ·
`s12` lakes · `s14` the two full-mesh cuts · `s15` Sandy peaks at river gauges. Scratch: `/scratch/tpj8/fable_review_2026-12-23/` (toy runs, two 14 h
cuts whose inputs are hard links to the mesh-buffer reference cut, caches; about 1 GB of its own). All of it can be deleted.
