# A5 — the sea-level-rise (SLR) simulations: reviewer audit (Fable, 2026-11-30)

(Returned as text by the reviewer, whose Write tool was refused; saved verbatim by the main session. Check scripts and
outputs beside this file: `c1_boundary.py`, `c2_standing.py/.txt`, `c3_still_vs_tidal.py/.txt`, `c4_block_bias.py/.txt`.)

Scope: the calm-weather tide runs with a raised boundary on `nj2w_bed2026`, the still-water maps, and every step between a run and a published SLR map. Judged as flood-hazard products (extent, depth, frequency), not asset counts.

## Bottom line

The offsets are applied exactly as documented. But **no SLR run on disk is in the configuration the paper will describe**, and three design choices would not survive review as they stand:

1. The runs are astronomical tide only, so they are "MHHW under SLR" maps, not high-tide-flooding (sunny-day) frequency. The "today" run cannot produce a single NOAA minor-flood day at Atlantic City, where 12 per year are observed.
2. The bathtub-vs-dynamic comparison is confounded. In the upper Delaware, 78 % of the gap is a high-water deficit the model already has at +0, before any SLR.
3. "Today" and the future levels are built on two different baselines (per-gauge linear trend vs STAP uniform). "Change from today" is off by up to ~9 cm and has the wrong spatial pattern.

All three are cheap to fix: they are choices of offset, labelling and comparison surface, and the set must be re-run anyway.

## What I checked myself (files, not summaries)

| check | result |
|---|---|
| The six nj2 boundary files minus `p000` (`c1_boundary.py`) | Offsets exact: 0.61 / 1.22 / 0.459 / 0.939 m at all 244 points, constant in time (≤ 4e-16). `msl2026`: 0.100–0.174 m, mean 0.1441. |
| `msl2026` spatial structure | Five step values (0.100 cuts, 0.129 Lewes, 0.144 Atlantic City, 0.145 Sandy Hook, 0.174 Cape May). 15 steps > 1 cm between consecutive points, largest 7.3 cm. The Delaware mouth spans 0.129–0.174 (4.5 cm across ~20 km). The C&D canal point takes Cape May's 0.174. |
| STAP 2025 Table B2 / Table 4 in the text extract | 0.40 m (2050), 0.88 m (2100, SSP2-4.5), NTDE→2005 = 0.059 m: confirmed. Also read: 2020 = 0.12, 2030 = 0.21 (central); 2100 SSP2-4.5 likely range 0.67–1.17. |
| Every SLR run dir's `sfincs.inp`, weir md5, `sfincs.log`, `restart_history.txt`, subgrid inode | All 6 tide + 2 still arms: weir `b13f7f8e` (old), base bed `_subgrid_nj2_2026`, boundary A (EC2015 at the cuts), rivers off. The 6 tide runs log 3630 weir u/v and `segments: 0` (not resumed). The still arms are stage-only. |
| Window statistics on the boundary (28 tidal days after 2.5 d) | Month max − mean higher-high: median 0.276 m (0.18–0.40). Daily higher-high std 0.145 m. |
| The 3 h-block / 24.84 h-day higher-high rule (`c4`) | +0.7 to +1.6 cm against peak-paired MHHW on the boundary series: fine. |
| Per-face tide statistics of the six on-disk runs (`c2`) | `days_wet` is all-or-nothing (0.15–0.8 km² of faces wet on 1–13 days). Newly wet faces carry half the open-water spring–neap signal. ~40 km² of faces hold standing water. |
| Tidal MHH vs the still surface on open water, by region (`c3`) | Table in finding 2. |
| Area statistics JSONs in `floodmaps/slr_2_0/` | Area sensitivity derived in finding 6. |
| De-noise summaries on nj2 (`denoised_mhhw/*.json`) | 3,968–4,901 faces replaced per run, 6.3–7.6 km² of face area (0.14 % of drawn faces). |

Not checked: pixel-level maps (too heavy for the shared node), the 1.1.0 runs, `tide_assets.py` scoring (out of scope).

---

## Findings, ranked by consequence

Classes: **(a)** decide / fix before the SLR set is re-run on the final bed · **(b)** fix or test before submission · **(c)** state as a limitation · **(d)** have the answer ready.

### 1. (a) The runs are not "sunny-day flooding"; they are MHHW-under-SLR. Name them that, or add the non-tidal part.

*Reviewer:* "High-tide flooding is defined by NOAA (Sweet et al.) as observed water level above a fixed threshold, and most present-day events need a non-tidal residual or the seasonal high on top of a spring tide. You force astronomical tide only. What do your runs say about flood frequency?"

*Evidence.*
- The boundary is EC2015 harmonics plus a constant (`nj_sfincs/experiments.py:1736–1746`); the `logs/slr_2_0_2026-11-22/README.md` cut check notes Sa / Ssa off.
- The highest tide of the simulated month is 0.28 m above the run's MHHW (`c1`). "Today" is +0.144 m. So today's month maximum is about MHHW(1983–2001) + 0.42 m.
- NOAA's minor-flood threshold at Atlantic City is MHHW + 0.55 m (1.8 ft; STAP text l. 301). Atlantic City averaged 12 flood days per year in 2007–2024 (same paragraph).
- The calm "today" run therefore produces zero NOAA flood days. That is correct for what it simulates and wrong as a statement about sunny-day flooding.

*Consequence.* Any "first sunny-day flood", "flood days per year" or "frequency of tidal flooding" drawn from these runs alone understates present-day frequency by construction and puts first-flood dates late.

*Cheapest fix.* Re-label, no new physics. The products are "inundation at mean higher-high water" (what the NOAA SLR Viewer maps) and "at a spring tide" (month max). State in one sentence that weather-driven levels, the seasonal cycle and waves are excluded. If frequency is wanted, do it outside the model: flood level per place from the level curve, exceedance days from NOAA observed hourly levels plus the offset. With assets out of scope I would leave frequency out of paper 1. Confidence: high.

### 2. (b) "Bathtub vs dynamic" (F10) compares the model with VDatum, so it measures model bias as much as dynamics.

*Reviewer:* "Your still-water surface is VDatum MHHW + s; your dynamic surface is the model's own high water. Where the model's present-day high water is below VDatum, you will report a 'dynamic effect' that is a calibration error."

*Evidence* (`c3_still_vs_tidal.txt`; open-water faces; median of model MHH − (VDatum MHHW + s), m; on-disk runs):

| region | +0 | +2 ft | +4 ft | change from +0 at +2 / +4 ft |
|---|---|---|---|---|
| whole domain | −0.020 | −0.028 | −0.033 | −0.005 / −0.009 |
| Delaware River above 39.80 N | **−0.207** | −0.267 | −0.304 | −0.060 / −0.113 |
| Delaware Bay | −0.018 | −0.033 | −0.061 | −0.018 / −0.048 |
| Newark Bay / Hackensack / Passaic | −0.040 | −0.052 | −0.046 | −0.007 / −0.002 |
| Raritan River | −0.057 | −0.070 | −0.067 | −0.008 / −0.006 |
| ocean back bays 39.3–40.1 N | +0.003 | −0.001 | +0.011 | 0.000 / 0.000 |

- In the upper Delaware, 0.21 of the 0.27 m gap at +2 ft exists at +0. The final-bed run with base flow still reads −0.14 to −0.18 m there (`logs/final_validation_2026-11-28/README.md`).
- The part that is an SLR effect (−0.06 m at +2 ft, −0.11 m at +4 ft: tidal range falling as marsh floods) agrees in sign and size with Lee et al. 2017 as summarised in `logs/slr_spatial_2026-11-24/README.md`. It is the publishable result.
- Elsewhere the dynamic high water in the channels is within 1–5 cm of still + s. The area gap (≥ 0.15 m: 502 vs 322 km² at +2 ft, 818 vs 681 at +4 ft) then comes from water not filling the marsh platform to channel level. That depends on marsh friction and face-scale drainage, which are untested. I could not separate those cheaply.

*Consequence.* "Bathtub over-predicts by 36 % at +2 ft" is not defensible as stated.

*Cheapest fix.* Build the bathtub from the model's own +0 high-water surface + s, sea-connected, instead of VDatum + s (`calm.connected_start` already takes a per-face level). The difference from the dynamic run is then purely dynamics. Keep the VDatum version as the "what NOAA's viewer would show" row. Confidence: high on the confound, medium on how much of the area gap survives.

### 3. (a) "Today" and the future are on different baselines.

*Evidence.*
- Today = NTDE + 34 yr × each gauge's long-record linear trend, nearest gauge, stepwise (`logs/mhhw_v2_2026-11-12/make_tide_msl2026.py`).
- Future = NTDE + 0.059 + the Atlantic City STAP value, uniform.
- STAP's own central path gives 2020 = 0.12 and 2030 = 0.21 above 2005, so 2026 ≈ 0.17 + 0.059 = **0.23 m above NTDE**, not 0.144. The model's today→2050 step is 0.315 m at Atlantic City; STAP's is 0.23 m.
- The spatial pattern is inverted: the model's today→2050 increment is 0.359 m at the NY cuts and 0.285 m at Cape May, while STAP has the Battery rising less than the coast.
- The step file imposes a 4.5 cm level difference across the Delaware mouth.

*Consequence.* "Additional flooding relative to today" is overstated by roughly 9 cm of sea level at 2050 (about a decade), and the today map carries artificial along-boundary steps. The 2050 / 2100 maps themselves are unaffected.

*Cheapest fix.* One uniform "today" offset with a one-sentence source. Two defensible choices: STAP central interpolated to 2026 (0.23 m above NTDE, consistent with the scenarios), or the observed recent mean (STAP Table 4: the 2002–2020 epoch is 0.089 m above NTDE). Pick one before the re-run and drop the per-gauge step file. Confidence: high on the arithmetic; the "right" present-day number is a judgement.

### 4. (a) Every SLR run and map on disk is stale, and the arm names now mean a different model.

*Evidence.*
- All eight `nj2w_bed2026` SLR arms on disk carry the old weir, the base bed, boundary A and rivers off.
- The registry's `_NJ2_NW_WEIR` now points to the `…nwbulkhead_seabright…` file (`experiments.py:1703–1706`). So `tide-stap2050+weir-normalweather` as registered is not the run in the directory of that name.
- The fingerprint (`faces`, `boundary_edges`, `sha(z, mask)`) does not see a weir, a boundary file or a base-flow table, so the audit treats these as sealed.
- Also stale: `floodmaps/slr_2_0/*`, `floodmaps/denoised_mhhw/*` (4 of 6 arms), `logs/slr_2_0_2026-11-22/results/*`, the paper plan's §4 SLR row, the 1.1.0 STAP pair (resumed, old mesh) and the `share/mhhw_plus{2,4}ft_*` package sent 11-04.
- The only run near the final configuration is the validation run (`bed-final2026cooper+river-baseflow+tide-0ft-msl2026-noaacuts+…`). It differs from the planned SLR set: `final_cooper` not `final2`, and all 61 rivers on (the 11-29 decision is five).
- `baseflow_normalweather_bigrivers_nj2.csv` exists but nothing in `nj_sfincs/` or `tests/` references it yet.

*Consequence.* Risk of a mixed ladder: a +0 rung from one configuration under SLR rungs from another.

*Fix before the re-run.*
1. Retire or rename the eight run dirs and their maps, so nothing under a current arm name holds the old model.
2. Register one set where every rung, including today, differs only in the offset. Extend the `test_slr_arms_2026_bed` pattern to the final bed, boundary B and base flow.
3. Write weir md5, boundary file and base-flow file into each map's sidecar.

Confidence: high.

### 5. (b) Mean higher-high on land includes water that entered at the spring tide and never left.

*Evidence* (`c2_standing.txt`).
- Infiltration, evaporation and drains are off. The spring peak falls on about day 3 of the 28.
- A face that has been wet stays "wet": only 0.15–0.8 km² of faces are wet on 1–13 days, so the "wet on at least half the days" rule decides nothing.
- On faces newly wet at STAP 2050, month max − mean higher-high has a median of 0.14 m, against 0.279 m on open water.
- 41 km² of face area (12 % of the new faces at 2050, 48 % at "today") shows under 5 cm between the two, i.e. a constant standing level.

*Consequence.* The "typical high tide" map on normally-dry ground sits between a true typical high and the spring-tide map. It over-states typical-day depth in poorly drained ground. Size is unknown at pixel level; my numbers are face areas.

*Cheapest test.* From a run with hourly `zs`, compare mean higher-high on land faces before and after the spring peak. Or make the spring-tide (month max) map the headline and the mean-higher-high map secondary with this caveat. Confidence: medium (face-level proxy).

### 6. (b) No uncertainty is attached to any extent, and the hypsometry near MHHW is very steep.

*Evidence* (stats JSONs; ≥ 0.15 m on normally-dry land, mean higher-high, whole domain): 3 km² at +0.144, 209 at +0.459, 322 at +0.61, 529 at +0.939, 681 at +1.22. That is **6.5–7.6 km² per cm** of sea level around the 2050 level.

| source | size in level | effect at 2050 |
|---|---|---|
| STAP 2050 likely range (0.29–0.52 vs 0.40) | ±0.12 m | roughly 130–300 km² around 209 |
| uniform Atlantic City offset in the harbour / upper Delaware | 0 to −0.06 m (2050), −0.09 (2100) | regional |
| model high water vs NOAA / VDatum | −0.02…−0.03 m coast and bays; −0.08…−0.24 m upper rivers | regional, low-biased |
| lidar in marsh / vegetated ground (not assessed in the repo; my expectation, not measured) | typically +0.1…+0.2 m high-biased | tens of km², low-biased |
| harmonic vs observed MHHW; 28-day window | ~0.02 m; ~0.01 m | negligible |

*Consequence.* A single area per scenario implies precision the work does not have. Scenario uncertainty dominates and is the honest headline.

*Cheapest fix.* Report area as a curve against sea level from the five rungs and read the STAP 17 / 50 / 83 % levels off it. No extra runs: +4 ft (1.22 m) is within 1 cm of the STAP 2100 SSP2-4.5 upper likely bound (1.17 + 0.059 = 1.229 m). Also split area by land cover (wetland vs developed); nothing in `mhhw_maps.py` does this yet. Confidence: high.

### 7. (c) Uniform Atlantic City offset; land motion not modelled.

Already found in-house (`logs/slr_spatial_2026-11-24/`): the Battery and Philadelphia are 0.06 m (2050) and 0.09 m (2100) below Atlantic City in STAP Appendix B. Per-gauge arms are registered but not run, the Lewes / Reedy Point values are derived rather than published, and the along-chain interpolation has no source. For paper 1, state it and do not run the per-gauge arms: harbour and upper-Delaware levels are high by up to 6 / 9 cm, equivalent to 6–10 years. Confidence: high.

### 8. (c) Morphology, marsh accretion and structures are frozen at 2026.

- Fixed bed to 2100: no marsh accretion or drowning, no inlet or barrier change.
- Structures: fixed crests and no new defences.
- Closures are open in "normal weather" at every level, including +1.22 m, where a typical high tide is about 1.9–2.0 m NAVD88 and the Port Monmouth / Waackaack / Elizabeth gates would in practice be operated.
- Dike tide gates are shut to inflow; storm-water outfalls and drain backflow are not modelled.

A reviewer will accept "no adaptation, present-day operation" if it is stated in one sentence. A closed-gate twin at one level (+0.939 m) is the cheap bracket if asked (d). Confidence: high.

### 9. (c) The 2026 bed is an estimate, validated on tide only.

High water is within 2–3 cm of NOAA at the coast, harbour and bays (`results_32d/summary.txt`). It is low in:
- the upper Delaware: −0.14…−0.18 m with base flow;
- the Passaic: −0.18 m;
- the Raritan above Sayreville: −0.14 m;
- the Hackensack above Amtrak: −0.08 m;
- the Great Egg Harbor River: −0.18 m, range ratio 0.55.

SLR flooding on those river shores is under-stated by that much, which is 15–25 years at 2050 rates. Show the tide-skill map beside the SLR map and mark those reaches. Confidence: high.

### 10. (b → c) The bank-face de-noising is a post-hoc correction of a model artefact with an open mechanism.

It is carefully built: noise and held water are told apart from independent snapshots, and replaced values are bounded. But it is 700 lines with six tuned constants and two rules changed after looking at data, and it was written for per-asset counts. For an extent paper it touches 6–8 km² of face area out of about 5,000 (0.14 %).

Recommendation: leave it out of the paper's SLR pipeline, state the artefact and its size as a limitation, and keep the code for the asset work. The cost is isolated speckle along cut banks, a fraction of 1 % of area. A simpler partial alternative if speckle matters: take high water from hourly instantaneous `zs` instead of `zsmax` (my estimate: about 2 cm low at worst, not run). Confidence: medium-high.

### 11. (c / d) Base flow: a general rule replaced by a special case because small creeks pond.

The 11-29 check is sound: the lift on small creeks is a conveyance artefact of 25 m cells, not real. But "five rivers on, 56 off" reads as hand-picking. It can be stated as a rule: sources with median flow of at least 5 m³/s (the five carry 84 % of the total; the sixth is 3.9). It buys 3–6 cm in the upper Delaware out of a 15–24 cm deficit. Either state the threshold rule, or run rivers off and state the deficit; the second is simpler. Confidence: high.

### 12. (d) Smaller points to have answers for

- **Normally-dry reference.** Ground ≥ VDatum MHHW (1983–2001) matches what the NOAA viewer maps; say so. By that definition the "today" run wets 101 km² at any depth (3 km² ≥ 0.15 m). Low ground behind dikes within 2 km of tidal water is classed normally wet (`normal_surface.py` docstring), so polder flooding is drawn above MHHW, not above ground.
- **Why October–November 2012 tides for 2050?** The window's MHHW is within about 1 cm of the 19-year value (`validation_window_vs_epoch.csv`). Call it a representative lunar month.
- **Boundary B.** Effect on NJ ≤ 1.8 cm. One line; use B throughout.
- **The 0.15 m threshold** has no cited source in the files I read. Cite one or show 0 / 0.15 / 0.30 m (already in the JSONs).
- **Does the tide change with SLR?** Yes, and the model computes it (finding 2). Lead with it.
- **Resumed runs.** None of the six nj2 tide runs was resumed; the 1.1.0 STAP pair was. Quote only nj2.
- **`docs/MODEL.md` has no SLR method section.** The method lives in five `logs/` READMEs that are not in git.

---

## Every step between a run and a published SLR map

**G** = a general principle statable in one sentence. **S** = a special case or tuned rule.

| # | step | where | G / S | one-sentence statement, or why it is special |
|---|---|---|---|---|
| 1 | Sea level = tide + datum + one constant | `make_tide_nj2.py` | G | "Astronomical tide at every boundary point, raised by one number." |
| 2 | STAP value → offset | `slr_stap` README | G | "STAP central value above 2005, plus 0.059 m to the 1983–2001 datum." |
| 3 | +2 ft / +4 ft | registry | G (redundant) | Planning levels; overlap the STAP rungs. |
| 4 | "Today" = per-gauge trend × 34 yr, nearest gauge | `make_tide_msl2026.py` | **S** | Five step values, different baseline from the scenarios (finding 3). |
| 5 | NOAA harmonics at the two NY cuts (B) | `noaa_cuts` | S (justified) | "Where a NOAA station sits on the boundary we use its constants." |
| 6 | Calm: wind, pressure, rain, waves, infiltration off | `calm.py` | G | "Only the sea moves." |
| 7 | Base flow, five rivers | `baseflow_check` | **S** | Becomes G as "sources ≥ 5 m³/s"; or drop. |
| 8 | Normal-weather weir: closures open, Overpeck shut, dike gates shut, Port Penn open, Cohansey valve | `build_weir_nj2.py` | **S** (a list) | G only as "structures as operated on an ordinary day in 2026"; the list goes in a table. |
| 9 | Start: sea-connected fill through sills and weirs, Overpeck pool kept | `calm.connected_start` | G + 1 S | "Water starts wherever the sea reaches"; the pool is the exception. |
| 10 | 32-day window, first 2.5 d dropped | registry | G | "One lunar month after spin-up." |
| 11 | Daily higher-high from 3 h maxima in 24.84 h days | `mhhw_maps.tide_stats` | G | "Highest water of each tidal day." Checked: ≤ 1.6 cm. |
| 12 | Mean over wet days; drawn if wet ≥ half the days | same | **S** (inert) | The half-days rule changes < 1 km²; drop it. |
| 13 | Month max | same | G | "Highest water of the month." |
| 14 | Bank-face de-noise | `tide_surface.py` | **S** | Six constants; 0.14 % of faces (finding 10). |
| 15 | Noisy-face blanking list (`fT.npy`) | `mhhw_maps --noisy` | S (already off on nj2) | Retire. |
| 16 | Level → 3.125 m pixels on the rotated frame, then de-rotate | `mhhw_maps` | G | "Face water level minus pixel ground." |
| 17 | Simulated-mask screen | `validate.simulated_mask` | G | "Only where the model computed." |
| 18 | Normally-dry: ground ≥ VDatum MHHW; NHD water mask; lake pools; 2 km nearest-neighbour extension; ground < 0 where no MHHW | `normal_surface.py` | G + 3 S | G: "depth is shown on land above mean higher-high water"; the water mask, pools and 0 m fallback patch DEM water surfaces. |
| 19 | Depth threshold 0.15 m | stats | G (uncited) | "Flooded = at least 0.15 m." Needs a source or a sensitivity row. |
| 20 | Still water = VDatum MHHW + s, connected, weirs block | `calm.py` | G | NOAA-viewer equivalent; see finding 2 for the comparison surface. |

Seven special cases (4, 7, 8, 12, 14, 15, parts of 18). Four can go (4, 12, 14, 15), one becomes a rule (7), two stay and are tabulated (8, 18).

---

## Recommended design for paper 1: the simplest defensible one

**One configuration, five sea levels, two maps each, one comparison.**

- **Configuration (one sentence):** the final 2026 bed, 2026 structures as operated on an ordinary day, astronomical tide for one lunar month, raised uniformly.
- **Levels (five runs, each differing only in the offset):**

| offset above 1983–2001 | name in the paper |
|---|---|
| one "today" value (0.23 STAP-2026, or 0.09 observed 2002–2020; decide) | present |
| 0.459 m | STAP 2050 central |
| 0.61 m | +2 ft ≈ STAP 2070 central (low / intermediate) |
| 0.939 m | STAP 2100 central, SSP2-4.5 |
| 1.22 m | +4 ft = STAP 2100 SSP2-4.5 upper likely bound (1.229) |

- **Result:** a curve of flooded area (and maps) against sea level. STAP then says when each level is reached under any scenario or percentile, by interpolation. This carries the scenario uncertainty with no extra runs.
- **Outputs per level:** depth at the spring tide (month max) and depth at mean higher-high water; area ≥ 0.15 m split wetland / developed, whole domain and by region.
- **One comparison:** dynamic vs a bathtub built from the model's own present-day high-water surface + s, at 0.939 m, with the VDatum bathtub as a second row. Lead with the tidal-range change up the Delaware.
- **One validation figure beside it:** model MHHW − NOAA at gauges for the present run.
- **Limitations paragraph:** no weather or seasonal water levels (so not flood frequency); uniform offset; fixed bed, marsh and structures; river shores 0.1–0.2 m low; trapped water; bank-face speckle.

**What can be dropped, and the cost:**

| drop | cost |
|---|---|
| the 1983–2001 `tide-0ft` rung as a scenario (keep one +0 run for validation) | none for the paper |
| per-gauge "today" offsets | none; removes a 4.5 cm artificial step |
| per-gauge STAP arms | harbour / upper Delaware stay up to 6 / 9 cm high: stated |
| de-noise step | speckle on cut banks, < 1 % of area: stated |
| "wet ≥ half the days" rule and the noisy-face list | none |
| small-creek base flow (or all base flow) | upper Delaware 3–6 cm lower still, inside a stated 15–24 cm deficit |
| 6.5-day spring windows and the 16-rung ladder | none for paper 1; a 6.5-day window is a bed-test tool, not a product |
| A-boundary runs | none; B only |

Compute: five 32-day solves in one array job (the 11-22 README estimates 11–16 h each at 64 threads), plus one +0 validation run if the existing one is not on the final bed.

## Sound, and worth documenting

- Offsets are exact and identical in time and space across files; `tests/test_nj2_domain.py::test_slr_arms_2026_bed` pins that each rung differs from +0 only in `calm`.
- The NTDE → STAP baseline shift (0.059 m) is applied and sourced.
- The window-vs-epoch check for the tide month, and the EC2015-vs-NOAA check at the new cuts.
- Open-coast, harbour and bay high water within 2–3 cm of NOAA; back-bay dynamic high water equals still + s to about 1 cm.
- The model reproduces the expected fall of tidal range up the Delaware under SLR.
- Still-water connectivity respects weirs and sills.
- Flood depth is measured from pixel ground on normally-dry land, not from the face's lowest pixel.
- The six nj2 tide runs are uninterrupted, with the engine recorded and the weir u/v count predicted and matched.
- The base-flow artefact was caught and diagnosed before it reached a product.
- The STAP gauge-spread correction (≤ 0.03 → 0.06 / 0.09 m) was found in-house and recorded.
