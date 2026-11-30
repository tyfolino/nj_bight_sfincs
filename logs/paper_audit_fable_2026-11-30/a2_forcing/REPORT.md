# Paper audit A2: domain, mesh, boundaries and forcing (2026-11-30)

(Returned as text by the reviewer, whose Write tool was refused; saved verbatim by the main session. Scripts and outputs
beside this file: `check_forcing.py/.out`, `check_cuts.py/.out`, `naccs_baseline.py/.out` (+ `naccs_baseline_per_mark.csv`),
`mesh_marks_waves.py/.out` (+ `hm0_by_hour.csv`), `prestorm_bias.py/.out`.)

**What I read as files:** the staged 2.0.1 Sandy premier `experiments/nj2w_bed2012/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright/` (job 64341533, `restart_count 0`, engine `…swomp-2-gf11@dd78d82a`): `sfincs.inp`, `sfincs.log`, every forcing file, `sfincs.nc`, `sfincs_his.nc`, `sfincs_map.nc`. Also `data/gtsm/naccs_sandy_nj2.nc`, `data/nj2_design/naccs/_sandy_parsed_nj2.npz`, the active `Domain` object, and the engine source under `/scratch/tpj8/sfincs-build/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-gf11/src/`. The 2.0.0 premier that MODEL.md describes is in `_retired/`; mark residuals come from `logs/runs_2_0_twin_2026-11-22/out/read/per_mark.csv` (n 163, median 50 m, native).

**Not checked:** I did not re-derive VDatum offsets, run any model, read the 2026-bed tide / SLR run dirs, or independently verify the engine's meteo corner convention (only that the files are written consistently with it). The NACCS baseline is a nearest-save-point read, not the scorer's median-50 m estimator.

---

## 1. Ranked findings

Categories: **(a)** fix before the final beds / version are adopted; **(b)** fix or test before submission; **(c)** state as a limitation; **(d)** reviewer may ask, have the answer ready.

### F1. The wave solver does not converge through Sandy's peak — (b), confidence high

- **Reviewer:** "Waves are your headline process result (0.15 m of RMSE). In the shipped run the wave solver stops at its iteration cap, unconverged, for eight consecutive hourly calls spanning the peak."
- **Evidence:** `sfincs.log` of the 2.0.1 premier. `snapwave_niter = 200` prints as 50 iterations (`snapwave_solver.f90` l.1020–1025 prints `iter/4`); "ended at iteration 50" means the cap was hit.
  - **21 of 73 calls capped**, at run hours 0, 1, 13, 14, 17, 20, 25, 35–38, **42–49**, 55, 62.
  - Hours 42–49 are 10-29 18:00 → 10-30 01:00 UTC; the NY-bight peak is near hour 49.
  - Converged-node share at the cap over hours 42–49: 99.1 / 99.9 / 95.7 / 93.2 / 99.0 / 97.7 / **89.0** / 95.2 %, with final relative error 0.07–1.0.
  - Hours 55 and 62 capped at error 0.00–0.02 (harmless).
- **Docs:** MODEL.md §5 quotes "26 of 73 on the previous wave bed, not recounted here"; STATUS still lists capped-hour `zsmax` as an open read.
- **Unphysical heights are local** (`hm0_by_hour.csv`): `hm0` above 12 m on 0–320 faces per hour of about 2.3 M wet SnapWave faces; `hm0` above depth on 0.2–0.6 %. But 5–11 % of nodes unconverged at hours 44, 45, 48, 49 is more than a few hundred cells.
- **Cheapest fix:**
  1. From the existing map, report the share of marks and wet area whose `zsmax` was set in a capped hour.
  2. One `snapwave_niter` 800 run paired against the premier.
  3. State the cap count in the methods either way.

### F2. No forcing-product baseline: how much of the skill is NACCS's? — (b), confidence high

- **Reviewer:** "The boundary is a validated ADCIRC hindcast of this storm, imposed 1–3 km off the beach and at two cuts inside the harbour. Show what SFINCS adds over the nearest NACCS save point."
- **My check** (`naccs_baseline.out`), NACCS peak at the nearest always-valid save point against the scored marks:

| marks | SFINCS RMSE / bias | NACCS nearest point RMSE / bias |
|---|---|---|
| all 163 | 0.322 / −0.032 | 0.364 / +0.018 |
| without the 5 lake marks (158) | 0.242 / −0.004 | 0.342 / +0.040 |
| within 0.5 km of a save point (92) | 0.227 / −0.026 | 0.301 / −0.006 |

- **By basin:**
  - SFINCS clearly wins at Absecon (0.08 vs 0.35), Great Bay (0.40 vs 0.58), Long Beach Island (0.21 vs 0.41), Manasquan (0.29 vs 0.38), Raritan Bay (0.25 vs 0.50), Newark Bay (0.11 vs 0.25) and Upper Bay NY (0.16 vs 0.33).
  - It ties beside the forced cuts: East River 0.130 vs 0.135 (bias +0.106 vs +0.114), Hudson NJ 0.203 vs 0.197.
  - NACCS wins in a few small-n basins (Cape May back bays, n 4: 0.27 vs 0.09).
- **Proximity** (`mesh_marks_waves.out`): 30 of 163 scored marks lie within 2 km of a forced face, 54 within 5 km, 98 within 10 km. Sixteen gauges are within 5 km (Sea Bright sensor 0.6 km, Manasquan 0.8, Mantoloking 1.0). The Battery is 10.4 km from the Hell Gate cut.
- **Fix:** put this baseline in T3 (no runs; redo with the scorer's estimator if wanted). Say that open-coast and cut-adjacent marks mainly test the forcing product, and split skill by distance from the forced line. The answer is favourable.

### F3. The Sandy boundary is 0.13–0.30 m low before the storm, nearly everywhere — (c) + (d), confidence high on size, low on cause

- **Evidence** (`prestorm_bias.out`), model minus NOAA 6-min, mean over 10-28 12:00 → 10-29 12:24:
  - Battery −0.13, Sandy Hook −0.16, Cape May −0.26, Lewes −0.18, Ship John −0.31, Reedy Point → Newbold −0.18…−0.24.
  - Atlantic City is the exception (+0.05). Mean of 13 gauges **−0.19 m**.
  - The boundary file is the cause: nearest boundary point minus gauge on 10-28 is −0.13…−0.24 at 11 of 13.
- **Peaks are less biased:** −0.05…−0.24 at complete NOAA records (mean −0.09); +0.50 at Atlantic City, where NACCS is +0.43 high 3 km away.
- **History:** the file's own attribute admits 0.14 m at Sandy Hook (1992 epoch). FINDINGS part 3 says the +0.115 m epoch term was rejected because it "scored worse", on a predecessor domain.
- **Reviewer:** every hydrograph in F6 will show the model 0.2 m under the gauges for two days. Leaving out a known sea-level term because it scored worse, beside an IG wavemaker 2–3× the literature, looks like compensating errors.
- **Handling:** do not re-open it. State the rule it really is: "NACCS is used as published, with a datum conversion only; no bias correction" (the same rule that rejected the Hell Gate offset). Add a supplement table of NACCS minus gauge (pre-storm mean and peak), and say the roughly −0.1 m gauge peak bias is inherited. Pin what NACCS documents about the sea level of its historical runs.

### F4. Hell Gate — (c), confidence high

- **Evidence:** the two save points on the cut (SP11877, SP19080) peak 3.60 m at 10-30 01:15; the Battery observed 3.44 (`check_cuts.out`).
- **Engine weighting now verified:** `sfincs_boundaries.f90` l.545–579 uses the two nearest support points with inverse-distance weights. FINDINGS still says this is unverified. The outlier SP11893 (10-28 mean −0.13 m, range 2.57 m, on the Sound side of the tidal step) is in the file but cannot reach a cut cell.
- **Judgement:** the current handling (state as a limit, show the −0.25 m arm, no fitted offset) will satisfy a reviewer. Two additions:
  - Say the harbour is bracketed by three forced sections of one product, so harbour skill is not an independent test.
  - The claim that the 2.0 Meadowlands MOTF dip is "likely the computed harbour" is marked untested in FINDINGS. Quote the `nj2w_oldcut` result or drop the attribution.

### F5. River inflow is daily-mean, stamped at 00:00 — (b) cheap, confidence medium

- **Evidence:** `sfincs_netsrcdisfile.nc` has 4 time steps; totals 550 / 1,188 / 2,205 / 1,634 m³/s.
- **Contradiction:** FINDINGS §53 (c) says USGS has nothing finer for 2012, yet STATUS 11-27 says Irene (2011) used 15-minute values at 43 gauges. I did not check USGS myself.
- **Timing:** a daily mean placed at 00:00 and interpolated linearly is applied about 12 h early. At Sandy's peak the model carries the full 10-30 Schuylkill mean (725 m³/s) when the real flow was between 191 and 725.
- **Size:** small for Sandy on the NJ side (23 of 61 inflows never exceed 5 m³/s; 3 exceed 100).
- **Gap:** §53 says no discharge-off arm has ever been run, for a model called compound.
- **Fix:** rebuild from instantaneous values with the Irene builder when the final-bed premier is re-run; one rivers-off waves-off twin for T3.

### F6. Sensitivities missing on the 2.0 mesh — (b), confidence high

T3 has waves on/off and rain on/off. It lacks wind off (or ERA5 wind vs the NACCS blend, which doubles east–west wind stress over Raritan Bay), rivers off, and wavemaker off (measured on 1.0.0 only; it carries the Monmouth lake marks). Each waves-off twin costs about 1.2 h. Wind and wavemaker are the two rows a reviewer is most likely to ask for.

### F7. SLR runs: uniform Atlantic City offset on a tide-only boundary — (c), with one (a) item, confidence high

- **What is applied:** a constant added to the EC2015 tide at all boundary points; no wind, pressure, rain or waves (`calm.py`, `logs/slr_stap_2026-11-15/`).
- **Known consequence:** the 11-24 correction puts the Battery and Philadelphia 0.06 m (2050) and 0.09 m (2100) below Atlantic City, so harbour and upper-Delaware assets flood about 6–10 years early. A per-point offset file exists (`data/nj2_design/boundary_offsets/`) but is unused.
- **Judgement:** uniform is defensible and simple if stated with that consequence. Limits to state: fixed bed, today's crests, unchanged boundary tide, calm weather only.
- **(a) item:** STATUS 11-28 says the on-disk SLR / tide runs used the old normal-weather weir file, cuts A not B, and no base flow. The paper's set must be one consistent re-run on the adopted bed.

### F8. Holdout storms use different boundary products — (d), confidence medium

Dec 2022 uses CORA water levels, which the project's own file attribute calls "evaluated and REJECTED as a water-level forcing source (tide late +6…+24 min, levels 0.14–0.31 m low)", plus a gauge-anchored constant. A reviewer will ask about circularity. Give an F2-style baseline (product alone vs model) per storm.

### F9. Structures: sourced and neutral on scores, but located from the validation data — (c) + (d), confidence medium

- **In the run:** 3,994 engine structure points. Sources are NLD crests (levees), lidar maximum within 30–60 m (dikes, which the weirs README calls "locators, not surveyed dike lines"), and the bed's own transect crest (Sea Bright).
- **Headline effect:** ΔRMSE −0.0003 (dikes), 0.0000 (levees), −0.0007 (Sea Bright), all median 50 m, paired.
- **Handling:** state the find / fix / judge rule once, with a supplement table of crest source and prompting observation. Two assumptions need a sentence each: Overpeck gate open, levee gates closed.

### F10. Wave setup depends on mesh resolution; no test on the final mesh — (d), confidence medium

FINDINGS §41: 50 m vs 25 m bay shores changed peak setup by +0.5 m; about 0.2 m stayed unexplained. At the marks today, 96 are on 25 m faces, 66 on 50 m, 1 on 100 m. Quote §41 as the measured sensitivity; a finer test is not proportionate.

### F11. One-line items — (d), except the last two, which are (a)

- **Pressure and wind are different products.** Pressure is ERA5; wind is NACCS-blended; the boundary level carries NACCS's own pressure. The mismatch is a few cm. File check: minimum 944.7 hPa; Atlantic City 948.3 against about 945.5 observed.
- **Marine-exposure wind over land:** the blend reads 1.33× at Bergen Point and 1.44× at Delaware City.
- **Drag:** flat at 0.0025 above 28 m/s (the default drops to 0.0015). Wind exceeds 28 m/s in 0.02 % of grid-time, so it is immaterial.
- **Rain is zero over the open shelf** (27 % of the rain grid, AORC's land mask). Land and bays are fine (Atlantic City 142 mm, Battery 30).
- **`pavbnd = 0` with `baro = 1`** is correct, because NACCS already includes the inverse barometer. Say so.
- **Wave boundary:** spread is a constant 30° at all 69 points; `cora_waves_v4.nc` (dated 09-29) names no CORA release. Pin it.
- **(a) Stale `provenance.txt` labels** (wind `naccs_blend`, rain `aorc_sandy_nj`, waves `cora_waves_nj`) contradict the files' own attributes.
- **(a) MODEL.md is a hybrid.** Its domain and forcing sections still describe 1.1.0: 241 points, 3,965,303 active faces, "Upper Bay and Hudson not computed", 7,940 wavemaker points, 412 weir points. The run has 244 points, 4,300,646 active faces (51,621 at 200 m; 250,041 at 100 m; 2,234,014 at 50 m; 1,764,970 at 25 m), 7,934 wavemaker points and 3,994 weir points. Write T1 from the staged files.

---

## 2. Sound, and worth documenting

1. The structural boundary argument: computed Raritan / Lower Bay, cuts on short single sections.
2. NACCS point selection is a stated rule: within 2 km, always wet, dry flags never interpolated, open-coast points shallower than 8 m dropped, per-point VDatum. File check: 244 points × 289 steps, no NaN, largest neighbour peak jump 0.19 m in 1 km.
3. Engine boundary weighting verified from source.
4. Setup is not double counted (NACCS seaward, SnapWave shoreward; FINDINGS §22–23).
5. Wind product chosen against wind observations, not flood marks.
6. Soil factor 1.5 from ERA5-Land, bracketed by 1.0 and 2.38 runs.
7. Spin-up measured (36 h is enough; the premier has 49 h); run uninterrupted and seeded.
8. Meteo files consistent with the corner convention on wind, pressure and rain.
9. The landward edge sits on high ground: 4,282 outflow faces, mean ground 1st percentile 5.5 m, median 15.0 m, none below 3 m.
10. The no-tuning decisions (Hell Gate offset, epoch term, default wave parameters) form one policy; present them together.

## 3. Chosen against the observations we validate on

| choice | how decided | exposure |
|---|---|---|
| Overpeck open; Keansburg; Elizabeth / Rahway; Sea Bright | located by mark / MOTF mismatch, built from independent crests | low if stated |
| Manning 0.04 on NJ developed land | double-count argument; ΔRMSE −0.003 | low |
| Epoch +0.115 m not added | "scored worse" on a predecessor domain | **medium: reframe (F3)** |
| Wavemaker line position | read against marks and one surf-zone sensor | medium: needs the on/off row |
| Raritan cut "where Sandy's marks end" (`domain.py`) | validation data named in a domain rule | wording only: say head of tide |
| Rain-off twin as the MOTF reference | MOTF is surge-only; it also scores higher | show both |
| Mark subsets (5 lake, 6 noted) | defined from model behaviour | always lead with all marks |

---

## 4. Simplicity: rules versus exceptions (coordinator's added criterion)

### 4.1 Where each choice stands

| cluster | general rule that exists | site-specific exceptions today |
|---|---|---|
| Ring | contains NACCS Sandy peak + 3 m, sea-connected | 201 hand vertices; Jamaica Bay walled out (7.9 km); NY ring on named ridges |
| River cuts | head of tide, closed wall, gauged discharge | 13 named cuts; Cohansey + Neshaminy keep the +3 m reach; Maurice on the dam crest; Raritan "where the marks end"; Christina on a bent line |
| Edge walls | outflow faces within 500 m of an inflow or forced-line end are closed | 31 named boxes: 13 river cuts, 11 gate-found leak walls, Henlopen ×2, Jamaica, 4 at Hell Gate / Astoria / Millville |
| Forced line | drawn through NACCS save points | 7 arms with hand cell-count brackets; C&D box; two NY cuts from a 6-option table |
| NACCS points | 2 km, always wet, per-point datum | 8 m screen only seaward of northing 4,476,000 |
| Mesh | 4 levels, 200 → 25 m | 1,532 polygons under 13 names; 1,501 from one rule (channels narrower than 50 m), the rest named areas |
| Wind / pressure | NACCS over water, ERA5 elsewhere, 15 km taper | triangle rules; 243 points dropped |
| Rain / soil | AORC, curve number with recovery, one soil factor | none |
| Rivers | 61 gauged inflows, area-scaled, 150 m inside the crossing | exponent 0.8 above ratio 1.5; 4 moved by hand; 3 gauges summed at Bound Brook |
| Waves | CORA at 69 points; SnapWave 5°, hourly, defaults | footprint of 2 boxes (off in the harbour); wave bed = mean ground |
| Wavemaker | MHW − 5 m, snapped seaward of the beach | 8 pieces, 600 m inlet setback, redrawn per bed |
| Structures | NLD levees at NLD crest | see the list below |
| Start | 0 m NAVD88, 49 h lead | Overpeck pool at −1.005 m |
| SLR | uniform offset on the tide boundary | NOAA tide at the NY cuts; Oct–Nov base flow; normal-weather weirs |
| Engine | SFINCS v2.3.3 | 4 physics + 2 speed patches |

Structure exceptions today:
- Keansburg: 4 pieces plus the Pews gap.
- Overpeck: dam open, bypass sill kept.
- Elizabeth / Rahway: 3 levees, the Bayway wall, 3 tie-ins, 11 ground guards.
- 24 dikes with a lidar-disc crest and a notch-fill rule.
- Port Penn gate open; Cohansey gate with a check valve.
- Sea Bright: 22 stretches, neighbour cap, club gap open.
- Pennsauken levees skipped.
- A separate normal-weather set, and the North Wildwood bulkhead on the 2026 bed.

### 4.2 One-sentence rules, what survives, what folds in

1. **River cuts:** "Each river is cut at the first dam or fall line at or above the head of tide; where it has neither inside the Sandy + 3 m reach, where that reach ends."
   - Cohansey and Neshaminy become the fallback clause, not exceptions. Reword the Raritan as head of tide.
   - Evidence: `v4_hot` / `v4_hot_plus` vs `v4`, marks identical, CSI 0.684 → 0.687 / 0.686, peaks below every cut within −0.01…+0.07 m.
2. **Landward edge and walls:** "The landward edge lies on ground above the design water level and is open only for rain runoff; where the + 2 / + 3 m test runs showed water reaching it, and at every river cut, it is closed."
   - This folds all 31 boxes and both 500 m rules into one sentence plus a supplement list.
   - Evidence: my outflow-face ground check (section 2, item 9). I could not confirm from the map that no outflow face gets wet in the rain-on run; the gate result is from MODEL.md.
   - Jamaica Bay belongs in the extent paragraph ("outside the domain"), not as a wall.
3. **Forced line:** "Water level is imposed along a line through NACCS save points seaward of the surf zone and across two short harbour sections, using every save point within 2 km that stays wet and, on the open coast, lies deeper than 8 m."
   - Arm brackets and corridors are build checks; leave them out.
   - Survive: the two NY cuts (with the Hell Gate limit) and the C&D canal.
4. **Mesh:** "25 m where the bed lies between −8 and +3 m along the ocean shore, inlets and bay margins and within 50 m of channels narrower than 50 m; 50 m over the remaining floodable land and bays; 100–200 m on the shelf."
   - Named urban waterfronts go in one supplement table.
   - I did not test whether the named polygons can be regenerated from the depth rule alone.
5. **Structures:** "Flood-control structures narrower than a cell are weir lines: federal levees at their NLD crest, seawalls and dikes at the lidar crest along the line; gates closed for storms, open for normal weather."
   - Survive with a sentence each: Overpeck gate open (about 1.4 m local effect), Cohansey check valve, Port Penn gate open.
   - Fold in: tie-ins, ground guards, notch fill, neighbour cap, club gap.
   - Pennsauken: give a threshold ("leveed areas under 0.05 km² omitted").
   - None of it is score-driven (the ΔRMSE values in F9).
6. **Rivers:** "All 61 USGS-gauged tributaries enter as discharge at the cut, scaled by drainage area." Keep the small ones; dropping them would be a new exception.
7. **Waves:** "SnapWave runs wherever ocean swell can reach and is off in the sheltered harbour; infragravity motion enters through a wavemaker on the −5 m contour." Say "defaults" once. Survive: the patches and the convergence caveat (F1).
8. **Wind:** "NACCS wind where it has over-water save points, ERA5 elsewhere, blended over 15 km; ERA5 pressure." The cheap evidence for not simplifying to ERA5 alone is 0.71× the observed wind over the bays.
9. **SLR:** "A uniform offset equal to the Atlantic City projection is added to the tidal boundary," with the 6–9 cm consequence stated.

### 4.3 Honest count of methodological choices (my area)

| group | choices | general rules | defaults | site-specific |
|---|---|---|---|---|
| extent, ring, river cuts, walls | 9 | 4 | 0 | 5 |
| forced line, water-level product | 8 | 5 | 1 | 2 |
| mesh | 5 | 3 | 1 | 1 |
| wind, pressure, drag | 6 | 3 | 2 | 1 |
| rain, infiltration, soil | 5 | 4 | 1 | 0 |
| rivers | 5 | 3 | 1 | 1 |
| waves, wavemaker, engine | 10 | 4 | 4 | 2 |
| structures | 9 | 2 | 1 | 6 |
| start, spin-up | 3 | 2 | 0 | 1 |
| SLR / tide runs | 5 | 3 | 0 | 2 |
| **total** | **65** | **33** | **11** | **21** |

With the rewordings in 4.2, the 21 exceptions reduce to about **8 that need their own sentence**, plus four supplement tables (river cuts, walls, structures, refinement areas):
- Jamaica Bay out.
- The two NY cuts and the Hell Gate limit.
- SnapWave off in the harbour.
- Overpeck open.
- Cohansey valve.
- Port Penn gate.
- Engine patches.
- NOAA tide at the cuts for tide runs.

**Structures is the one cluster that will not compress.** It is genuinely site by site; say so and show it does not move the scores.

---

## 5. Proportionate robustness steps

1. F1: the capped-hour read from the existing map, plus one `niter` run.
2. F2: the baseline table in T3 (no runs).
3. F6: three twins for T3 (wind off or ERA5 wind, rivers off, wavemaker off).
4. F5: instantaneous discharge for Sandy when the final-bed premier is re-run.
5. F7: one consistent SLR / tide re-run (already planned).
6. F11: rewrite MODEL.md's domain and forcing sections from the staged 2.0.1 files; fix the provenance labels.

## 6. Summary by category

- **(a)** One consistent tide / SLR re-run (F7); Sandy inflow rebuild in the same pass (F5); MODEL.md and provenance labels refreshed (F11).
- **(b)** SnapWave convergence at the peak (F1); forcing-product baseline (F2); wind / river / wavemaker sensitivities (F6); pin CORA and NACCS versions (F3, F11).
- **(c)** Pre-storm level 0.13–0.30 m low from NACCS (F3); Hell Gate (F4); uniform SLR offset, fixed bed, calm weather (F7); structure assumptions (F9); marine wind over land (F11).
- **(d)** Epoch term (F3); CORA as the Dec 2022 boundary (F8); mesh dependence of setup (F10); ERA5 pressure with NACCS wind, drag, `pavbnd`, shelf rain, constant 30° spread (F11).
