# A4 — Validation and its statistics (independent audit, 2026-11-30)

Scope: HWM scoring, mark selection, MOTF extent, gauges, modern-tide check, the paired bootstrap, calibration vs
validation, benchmarks, and (added by the coordinator) simplicity of the rules. Read-only on the repo and
`experiments/`; everything here is in this directory.

**What I checked myself (files, not summaries)**

| check | how | result |
|---|---|---|
| 2.0.0 headline | recomputed from `logs/runs_2_0_twin_2026-11-22/out/read/per_mark.csv` | RMSE 0.3217, bias −0.0319, n 163: matches the row |
| 2.0.1 headline | re-sampled all 251 in-ring marks with the scorer's own sampler, windowed reads (`a7_all_quality.py`, holder, 24 G, minutes) | q ≤ 2: 0.3180 / −0.0431, n 163: matches `metrics.csv` to 4 dp |
| 1.1.0 MOTF CSI | recomputed from the saved pixel table `logs/motf_classify_v11_2026-11-12/out_*/pix.npz` (`a5_…py`, holder, 12 G) | 0.802 / 0.868 / 0.086 and 0.821 / 0.845 / 0.034: match |
| scoring code | read `validate/metrics.py` (`hwm_metrics`, `motf_metrics`, `gauge_peak_*`), `scripts/paired_hwm_bootstrap.py`, `logs/v2_validation_2026-11-03/build_v2_marks.py`, `domain.py` gauge facts | see findings |

No whole run was re-scored. All HWM numbers below are **median of wet pixels in the scorer's window, "50 m", q ≤ 2,
native 3.125 m floodmap, model − observed**, unless a line says otherwise. Outputs: `a1_out.txt` (estimator, effective n,
bootstraps), `a2_out.txt` (forcing baseline), `a3_groups.txt`, `a4_gauges.txt`, `a5_out.txt` (CSI on normally-dry land),
`a6_tide.txt`, `a7_out.txt`, `a8_simple_protocol.txt`.

Fix classes: **(a)** before the final beds / version are adopted · **(b)** fix or test before submission ·
**(c)** state as a limitation · **(d)** reviewer may ask, have the answer ready.

---

## In plain words

The model's agreement with the Sandy high-water marks is real and robust, and it is better than the headline makes it
look: the typical mark is matched to about 0.10 m, whatever estimator, radius, quality class or mark subset is used.
What is weak is not the model but how the validation is framed. Four things would be attacked: (1) the flood-extent
score (CSI ≈ 0.80) is inflated by tidal marsh that floods every day and is scored against a FEMA product that a flat
bathtub reproduces as well as any model; (2) nothing in the Sandy validation is a true holdout, and the marks that are
set aside were picked from the worst residuals; (3) the headline RMSE, and the "waves are worth 0.15 m" claim, are
carried by two to five marks on the Monmouth lakes; (4) waves-on runs do not repeat to better than ~0.1–0.2 m in the
NY bays, and no confidence interval in the plan includes that. All four have cheap fixes, and a simpler protocol
(below, §C) gives essentially the same numbers with far fewer rules.

---

## A. Findings, ranked by consequence for the paper

### 1. The MOTF extent score is inflated by intertidal ground, and MOTF cannot show skill over a bathtub — (b)

*Reviewer:* "CSI 0.80 over what land? How much of the 'hit' area is salt marsh that is wet on any spring tide? What
does a bathtub score?"

*Evidence.* `motf_metrics` scores every pixel with ground > 0 m NAVD88 (`footprint = … & (dep_at > 0.0)`,
`metrics.py`). MHHW is ~0.4–1.0 m NAVD88 here, so the marsh platform counts as land. On 1.1.0's saved pixel table
(self-check reproduces the published rows exactly), with `data/normal_surface_v4/mhhw_navd88_v4.tif`:

| scored land (1.1.0, native, 15 m MOTF lattice) | hit / miss / FA km² | CSI | POD | FAR |
|---|---|---|---|---|
| rain on, published rule (ground > 0 m) | 1201 / 183 / 113 | 0.802 | 0.868 | 0.086 |
| rain on, **normally dry (ground ≥ MHHW)** | 746 / 182 / 111 | **0.718** | 0.804 | 0.130 |
| rain on, ground ≥ MHHW + 0.3 m | 391 / 179 / 109 | 0.576 | 0.686 | 0.219 |
| rain off, published rule | 1170 / 214 / 42 | 0.821 | 0.845 | 0.034 |
| rain off, **normally dry** | 719 / 209 / 40 | **0.743** | 0.775 | 0.052 |
| the removed part (0 < ground < MHHW), rain on | 455 / 1.7 / 2.1 | 0.992 | | |

455 km² of the 1,201 km² of hits (38 %) is ground below MHHW; almost all misses and false alarms are above it. The
project already has the rule that fixes this ("flood depth = normally-dry land only", CLAUDE.md §6); it is applied to
maps and not to the score. Second, FINDINGS §3 records that on v1 "a flat 3.4 m fill reproduces [MOTF] at IoU 0.906".
I could not get a clean domain-wide bathtub number from the saved table (it holds only pixels where MOTF or the model
is wet, so a bathtub's false alarms are under-counted; the 0.88–0.90 it prints is an upper bound), but the point
stands: a product that is itself an interpolated surface over a DEM rewards a bathtub.

Also undeclared in the plan: the model is "wet" at ≥ 0.15 m, MOTF at any depth (CSI 0.802 → 0.822 at 0.05 m);
18 % of misses are pixels under building footprints (FINDINGS part 4 (o)); the reference run was switched to the
rain-off twin on 11-09 after it scored higher.

*Consequence.* "CSI ≈ 0.80" will be read as extent skill. On normally-dry land it is ≈ 0.72–0.74, and neither
number separates this model from a bathtub. Numbers above are 1.1.0; 2.0.x not recomputed (needs the class raster,
~200 G).

*Cheapest fix.* When the 2.0.x class raster is built for F5 anyway: (i) score on normally-dry land (one mask in
`motf_metrics`, the MHHW raster exists), quote the all-land value beside it; (ii) add one bathtub row (nearest
boundary-point peak, sea-connected, same mask); (iii) call MOTF an extent *consistency* check in the text, as the plan
already says, and do not put CSI in the abstract. Confidence: high on the 38 % and on the direction; medium that
2.0.x lands within ±0.02 of the 1.1.0 figures.

### 2. No true holdout in the Sandy validation; the set-aside marks were chosen from the worst residuals — (b), protocol frozen at (a)

*Reviewer:* "How many model configurations were scored against these same marks before the reported one was chosen?
Which marks were excluded, and was that decided before or after seeing the residuals?"

*Evidence.*
- The surviving `metrics.csv` files alone hold 50 scored arms (16 + 13 + 11 + 7 + 2 + 1) on the v4 / nj2 family;
  `experiments/ARCHIVED.md` lists more, and v1–v3 before them. Discrete choices that quote the Sandy marks or MOTF as
  evidence: SnapWave `fw` 0.01 (§56), hourly `dtwave` (§61), the wavemaker and where its line sits (§62), the wave bed
  (§63), developed-land Manning 0.04 (MODEL §2: "ΔRMSE −0.0033, CSI 0.771 → 0.779"), the soil factor, the wind
  product, Overpeck dam open, river-bed versions. Most of these moved the score by < 0.01 m, and the project's rule
  "no Sandy-specific tuning" was really applied (the Hell Gate −0.25 m offset was refused although it improved the
  East River). That is a good story, but it has to be told; today the paper plan covers it with one line
  ("bed fixes found from the same observations").
- **The "noted" marks are post hoc.** `logs/stn_marks_2026-10-20/` holds exactly the ten marks that were outside
  ±0.5 m in the then-premier (FINDINGS line 2229: "The v4 premier's 10 marks outside ±0.5 m, read against their USGS
  STN records"). Only outliers were inspected, so only outliers could be noted. On 2.0.0 all 8 file-noted marks have
  |residual| ≥ 0.34 m. Nobody looked for a questionable mark that the model happens to fit.
- The `lake_outlet_blocked` rule (10-15) was written after the lake marks failed; it is at least a rule computed from
  the bed, not a list.
- The MOTF exclusions were found the same way: the Salem gap (418 km², CSI 0.728 → 0.780) and the four Newark Bay /
  Arthur Kill boxes (+0.001) were located from model false alarms. Each is well evidenced (FEMA NoData tiles; a
  straight cut in FEMA's grid), but the search was one-sided.
- **What is close to a holdout exists and is not used as one.** (i) The 41 q ≤ 2 marks in the four basins new in 2.0
  (East River, Upper Bay NY, Hudson NJ, harbour islands) were added to the file on 11-03/04, first scored on 11-18
  after the mesh and bed were frozen, and the one change they suggested (Hell Gate) was refused. On 2.0.1 they read
  **RMSE 0.164, bias +0.069, median |error| 0.097, 100 % within ±0.5 m** (`a8`). (ii) **Irene is run** (the plan still
  says "nothing run"): 38 gap-free gauges, peak error mean −0.145 / median −0.209 / RMSE 0.281 m, 2 HWMs
  (`logs/irene_run_2026-11-24/README.md`). That is the real out-of-sample number, and it is less flattering than
  Sandy's gauges (0.22 / −0.08).

*Consequence.* As planned, §5 of the paper is a calibration-period score presented as validation. With the two items
above it becomes defensible.

*Cheapest fix.* (a) Before the final runs: write the scoring protocol down once (mark list, quality rule, flags,
gauge list, MOTF mask) and freeze it; then score the final beds once. (b) In the paper: one short "model development
and what was looked at" paragraph with the count of scored configurations and the no-tuning rule; report the 41
harbour marks as a spatial holdout; report Irene with its bias as it is; replace the "noted" exclusion with a single
flagged subset defined by a rule (§C). A leave-one-basin-out test is not meaningful here (nothing is fitted per
basin); say so if asked. Confidence: high.

### 3. The headline RMSE, and "waves are worth 0.15 m", are statistics of two to five lake marks — (b)

*Evidence* (`a1_out.txt`, `a8_simple_protocol.txt`).
- 6122 (Deal Lake) and 6130 (Wreck Pond) carry 44 % of the squared error; the top 8 marks 75 %. RMSE without the
  k largest: 0.318, 0.280, 0.239, 0.219 (k = 0–3).
- Bootstrap 95 % CI of the headline RMSE itself: **[0.22, 0.42]** (iid), [0.22, 0.45] (5 km clusters). The plan
  quotes 0.322 to three digits and no interval.
- The median absolute error is **0.105 m** and does not move: 0.103 without the lake marks, 0.106 on q ≤ 3, 0.113 on
  all 251 marks, 0.097 on the 41 harbour marks, 0.101 de-clustered.
- Waves-off − waves-on ΔRMSE **+0.149** [+0.055, +0.250] (iid; I reproduce the plan's figure). Without the 5
  lake marks it is **+0.040**. Leaving out 6121 alone, or 6124 alone, changes it by −0.036 / −0.035. Those marks sit
  where the wavemaker (IG) reaches the lake, the part of the wave model MODEL.md itself calls 2–3× Leijnse's.
- 2026 bed − 2012 bed ΔRMSE +0.044 → +0.018 without the lake marks.

*Consequence.* "RMSE 0.32 m" undersells the typical agreement and oversells its precision; "waves improve RMSE by
0.15 m" is mostly a statement about three marks and a contested wavemaker.

*Cheapest fix.* Lead with median |error| and the percentage within ±0.25 / ±0.5 m; give RMSE with its CI and with
the lake-flag subset beside it (already computed as `_excl_lake_blocked`). For process sensitivities report the mean
change in modelled level per region (the script already prints it) and the gauge statistic (waves-on 0.222 vs
waves-off 0.280 m RMSE over 47 gauges, bias −0.075 vs −0.187; `a4_gauges.txt`), which do not hang on the lakes.
Confidence: high.

### 4. Waves-on runs do not repeat, and no interval in the plan includes that — (b)

*Evidence.* `logs/v2_0_1_2026bed_2026-11-27/README.md`: adding the Sea Bright wall moved the 21 Raritan Bay marks by
a median −0.185 m (21 of 21 lower), traced to waves-on noise ("all 55 stations part 46 h before the walls can act").
In `metrics.csv` (2012 bed) the rain-off pair with / without the Sea Bright weir differs in headline bias by 0.056 m
(−0.046 → −0.102) for a structure that touches one barrier. The mark-level bootstrap resamples marks; it cannot see
this, because the noise moves a whole bay together (the paired wave difference is correlated at +0.2–0.35 out to
10 km; effective n for its mean ≈ 20 of 163, `a1_out.txt` §5).

*Consequence.* Per-basin biases in the NY bays (Raritan Bay +0.05, n 21, etc.) are one draw from a ±0.1–0.2 m
distribution. The headline RMSE is insensitive (it moved 0.004), which is a point in its favour, but basin tables and
any waves-on arm difference in the bays are not publishable without the band.

*Cheapest fix.* The plan's S2 is one null pair. Make it a small ensemble on the final 2012 bed (5 members, ~2.5 h
each: the `rhoa` × 1.00008 trick or wavemaker seeds), and report the spread of the headline, of each basin bias and of
CSI as the run-to-run band in T3. Keep judging bed changes on waves-off pairs (current practice; sound).
Confidence: high that the band exists, medium on its size on the final bed.

### 5. No skill baseline and no literature benchmark — (b), and it is good news

*Evidence.* I scored the simplest alternative: each mark gets the peak of the nearest forced boundary point from the
staged `sfincs_netbndbzsbzifile.nc` (`a2_forcing_baseline.py`, 2.0.0 residuals):

| marks | n | model RMSE / bias | nearest-boundary-peak RMSE / bias | skill (1 − MSE/MSE₀) |
|---|---|---|---|---|
| all | 163 | 0.322 / −0.032 | 0.587 / −0.148 | 0.70 |
| without the 5 lake marks | 158 | 0.242 / −0.004 | 0.582 / −0.137 | 0.83 |
| > 10 km from a boundary point | 59 | 0.279 / +0.020 | 0.766 / −0.458 | 0.87 |
| ≤ 3 km from a boundary point | 42 | 0.498 / −0.161 | 0.547 / −0.053 | 0.17 |
| Raritan Bay | 21 | 0.25 / +0.05 | 1.03 / −0.87 | |

The model adds most where the lineage's founding argument says it should (Raritan Bay, the rivers, Newark Bay), and
adds little at the 42 marks within 3 km of the forced line, which mostly test NACCS (and hold all five lake marks).
That table is a stronger argument than any single RMSE and it answers "is this just NACCS?" directly. It is not in
the plan. Neither is a comparison with published Sandy hindcasts: `reports/literature_review_2026-10.md` has
Leijnse 2025 (Florence, back-bay RMSE 0.24 m) and Grimley (RMSE 0.92 m over 763 marks) but no Sandy study.
Candidates to tabulate (I did not fetch them; verify every number from the paper): the NACCS / FEMA Region II
ADCIRC validations, Georgas et al. 2014 and Orton et al. (sECOM / NYHOPS), Blumberg et al. 2015 (Hoboken street
scale), Wang et al. 2014 (sub-grid NYC), Hatzikyriakou & Lin (NJ coast), Marsooli & Lin 2018, and Goulart et al. 2024
(SFINCS, NYC, already in `literature_review`). Published HWM errors for Sandy in this region are typically reported
in the 0.15–0.4 m range on smaller mark sets; ours sits inside that on a much larger domain, but that sentence needs
the table behind it.

*Fix.* Add the baseline row to T3 and one benchmark table to the Discussion (1 day). Confidence: high on the
baseline numbers; low on my recollection of the literature values.

### 6. Peaks agree while the water before the storm is low: a reviewer will ask about compensating errors — (b) test, (c) if it stands

*Evidence.* `logs/audit_2_0_hwm_2026-11-18/README.md` A5: in the quiet window before the storm the model is below
−0.10 m at 37 of 43 gauges (Sandy Hook −0.14, Battery −0.13, Cape May −0.25, Lewes −0.18), and the forced level is
−0.15…−0.23 against the nearest gauge at five open-coast sites. With waves off the peaks are low by the same
amount: 47 gauges bias −0.187 m, marks −0.186 m. Waves and the wavemaker add +0.11 (gauges) / +0.15 (marks) and the
bias goes to −0.075 / −0.043. Irene, forced the same way, is low by a median −0.21 m with waves on. NACCS water
levels already include offshore wave set-up (FINDINGS §23).

*Consequence.* One reading is "waves are needed"; the other is "the boundary is ~0.15 m low and the wave model makes
it up at the peak". Peak-only metrics cannot tell them apart, and F6 as planned shows hydrographs but scores peaks.

*Fix.* Add whole-series metrics for the gauges with a record (RMSE and bias over the 72 h, and separately over the
pre-storm day) to T3; repeat for Sandy the boundary-anchor table that was pre-registered for Irene (NACCS peak at the
nearest support point − observed, and what the model adds). If the offset is real, state it as a forcing limit.
Confidence: medium (facts solid, attribution open).

### 7. Gauges: the "40 fair gauges" selection is not needed, and it hides Atlantic City — (b), cheap

*Evidence* (`a4_gauges.txt`, 2.0.1 rows). All 47 gauges with an observed or published crest: **RMSE 0.222, bias
−0.075, median |error| 0.152, 85 % within ±0.25 m**. Dropping the five "reads the forcing" gauges: 0.217 / −0.098 /
86 %. The classification changes nothing, yet it removes the largest NOAA error (Atlantic City **+0.50 m**) on the
argument that the error is the boundary's. The boundary is part of the modelling system; a reviewer will not accept
that removal, and will find the number. Also: "median |lag| 36 min" includes five gauges whose modelled peak is on a
different tide (Cape May +638 min, Reedy Point +598, Delaware City +586, Christina Newport +616, Murderkill +952);
their "peak error" compares two different high waters. 15 of the 47 are scored against a crest published in
OFR 2013-1043 because the served record has a storm-day hole; fine, but say it.

*Fix.* Report all gauges; mark distance to the forced line as a column; give timing as "n within ±60 min" (21 of 29
with a time) and list the other-tide cases; keep Atlantic City in and explain it in a sentence. The Great Kills
−0.34 m correction is well documented (co-located USGS gage, n 21, sd 0.016 m): keep it, footnote it, and show the
uncorrected error (+0.068 → −0.27) once. Confidence: high.

### 8. Modern-tide validation on the 2026 bed is partly a calibration, on few datum stations — (b) wording, (c)

*Evidence* (`logs/final_validation_2026-11-28/read/results_32d/gauges_32d.csv`, `a6_tide.txt`).
- Only **16** stations have a NOAA MHHW on NAVD88 to judge an absolute level. On the before-run: coast and bays
  within ±0.03 m at 8 of them (Battery −0.02, Sandy Hook −0.03, Atlantic City −0.02, Cape May +0.01, Lewes +0.03),
  Great Egg Harbor River −0.15, Marcus Hook → Trenton −0.16…−0.22 (final bed + base flow: −0.14…−0.18). Overall bias
  −0.07, RMSE 0.11 m, median |error| 0.04 m.
- The Hackensack, Raritan and Cooper beds were then changed because of this very check and re-judged on the same
  stations. The fixes come from charts (independent), which is right, but the "after" numbers at those stations are
  calibration, not validation.
- VDatum is a model. At the 16 stations it differs from NOAA by RMSE 0.034, max 0.12 m, and the read itself notes it
  is extrapolated on the upper Passaic. It should be the secondary judge, gauges the primary.
- Model "MHH" is the 28-day mean of daily maxima from 3-hourly `zsmax` blocks, compared with a 19-year datum + 0.144 m.
  A reviewer will ask whether 28 days of this forcing reproduce the epoch datum at the boundary. The clean answer is a
  comparison with NOAA *predictions* over the same window (done for the NY cuts on 11-24; not done domain-wide).

*Fix.* F2: use harmonic constituents (M2 amplitude / phase) and predicted-tide HHW over the same 28 days at every
station with constituents; keep MHHW-vs-datum for the 16; split stations into "used to locate a bed fix" and "not".
State the upper Delaware (−0.14…−0.18 m) as a limit: it matters for the SLR ladder at Burlington. Confidence: medium-high.

### 9. Estimator and radius: no longer a risk, but the description is wrong in two details — (d) + wording

*Evidence* (`a1_out.txt` §1, from the 11-18 audit's window statistics on 2.0.0).

| estimator, n 163 | RMSE | bias |
|---|---|---|
| median, "50 m" (scorer) | 0.322 | −0.032 |
| median, 100 m / 150 m | 0.321 / 0.318 | −0.031 / −0.028 |
| nearest wet pixel | 0.322 | −0.030 |
| maximum, 50 m | 0.331 | +0.004 |
| 25th / 75th percentile | 0.390 / 0.320 | −0.067 / −0.023 |

The window's 5–95 % spread is 1.3 cm at the median mark. CLAUDE.md's warning ("the estimator flips the sign and
inverts rankings") was measured in August on 19 marks of v1 with a 6.25 m map; on the native map it no longer holds.
The bias sign is within noise of zero under every estimator. History: the default was `max` until measured and was
changed to `median` after seeing results, with an a-priori argument (a maximum has no converged value in the radius).
That is defensible and now immaterial; say both. Two details to correct in the text: (i) the window is a **square of
±16 pixels (≈100 m × 100 m)**, not a 50 m circle (`sl = (slice(r0, row + rad + 1), …)`); (ii) pixels are admitted only
if ground ≤ observed + 0.5 m (`GROUND_CAP`), i.e. the observation helps choose the model pixels. It touches 2 of 163
marks here; either drop it or state it. Confidence: high.

### 10. Mark selection details — (d), two cheap (b)

- **Quality.** 88 in-ring marks rated Fair / Poor are not scored. On 2.0.1 (`a7_out.txt`): q ≤ 3 RMSE 0.397, bias
  −0.066 (n 216, 2 dry); all 251: 0.427 / −0.081, median |error| 0.113. The large q 3–4 misses are oceanfront run-up
  marks (6119 −2.8, 6120 −1.9, 6117, 6118, 6076). No quality effect between q 1 and q 2 (0.302 vs 0.326). The q ≤ 2
  rule is USGS's own class and was fixed before any of these models: sound; put the all-quality line in the SI.
- **Region clip** (25 of 276): a mark outside the simulated ring cannot be scored. General principle, sound.
- **Datum.** All marks are STN `vdatum` NAVD88, ft × 0.3048 (`build_v2_marks.py`); all 193 legacy rows were checked
  field by field against STN. Sound.
- **Near-duplicates.** 18 pairs within 150 m (East River, Shrewsbury, Raritan Bay). De-clustered: n 150, RMSE 0.326.
  No effect. Co-located marks agree to a median 0.03 m, except 6080 / 6081 (0.79 m apart at one site): the mark
  observation error is small, with occasional gross errors. Worth one sentence.
- **Weir-line marks.** Only 6154 (1.5 m) and 6209 (30 m) are within 50 m of a structure line; dropping both changes
  nothing (0.319). (d).
- **Sources.** No scored mark within 600 m of an inflow (11-18 audit). Sound.
- **Basin labels (b, cheap).** The first-match boxes put Wreck Pond 6130 in `barnegat_bay`, Deal Lake in
  `south_coast`, Coney Island in `lower_bay_si_shore` (11-18 audit, B8). Any per-basin table in the paper inherits
  that. Fix the rules or regroup into ~6 named regions before F4.
- **`note_kind` (b, cheap).** The scorer now reads the file's notes, so `_excl_noted` excludes 8, not 6; MODEL.md and
  the plan still say "6 noted marks, n 157, 0.291". Under §C the subset goes away.

### 11. The paired bootstrap: fine as a first-order tool, optimistic on width — (b), cheap

`scripts/paired_hwm_bootstrap.py` resamples marks independently (B 200,000, percentile). B is ample. Residuals are
weakly correlated in space (+0.1 out to 5–10 km; +0.5 below 500 m once the lake / noted marks are out), paired
differences strongly (waves: +0.2–0.35 to 10 km; rain: +0.7–1.0). Re-done with whole basins as the resampling unit
(26 blocks; `a1_out.txt` §6):

| pair (ΔRMSE) | iid marks | basin blocks | 5 km clusters |
|---|---|---|---|
| waves off − on, +0.149 | [+0.055, +0.250] | [+0.024, +0.303] | [+0.018, +0.333] |
| rain off − on, +0.010 | [+0.001, +0.019] | [+0.002, +0.016] | [+0.003, +0.018] |
| 2026 − 2012 bed, +0.044 | [−0.003, +0.123] | [−0.007, +0.105] | [−0.008, +0.112] |

No conclusion flips, but the wave interval is ~40 % wider, and the honest statement is "about 20–30 independent
pieces of information, not 163". Fix: add `--block basin` to the script and quote block intervals; say in Methods
that intervals are conditional on one model realisation (finding 4). Confidence: high.

---

## B. Inventory: every rule that decides what is scored and how

"General" = a principle stated without reference to a particular mark, gauge or place. "Exception" = a list or box.

| # | rule | where | kind | chosen before / after seeing results | effect on the headline |
|---|---|---|---|---|---|
| 1 | marks: USGS STN event 24, NAVD88, with position and elevation | `build_v2_marks.py` | general | before | defines the set (276) |
| 2 | region clip: only marks inside the model ring | `_clip_to_region` | general | after a v1.5 artefact, but a necessity | −25 marks |
| 3 | quality ≤ 2 (USGS Excellent / Good) | `hwm_metrics` | general | before (inherited) | 251 → 163; all-quality RMSE 0.427 |
| 4 | estimator: median of wet pixels | `HWM_ESTIMATOR_DEFAULT` | general | after (Aug, v1), with an a-priori argument | none now (±0.01) |
| 5 | window "50 m" (a 100 m square) | `HWM_RADIUS_M` | general | inherited | none (25–150 m) |
| 6 | wet = depth ≥ 0.15 m; pixel ground ≤ obs + 0.5 m | `DEPTH_MIN`, `GROUND_CAP` | general, but uses the observation | inherited | 2 marks touched |
| 7 | dry mark scored at lowest ground in the window | `hwm_metrics` | general | after (it replaced a flattering wet-only score) | 0 dry marks now |
| 8 | `lake_outlet_blocked` subset (5 marks) | `validate/lake_flag.py` | general rule from the bed; reported beside | after | 0.318 → 0.237 |
| 9 | "noted" marks: run-up / questioned / leak (8) | `HWM_MARK_NOTES` + file `note_kind` | **exception list** | **after: only the 10 worst were inspected** | 0.318 → 0.268 |
| 10 | marks near a weir read one-sided | by hand, per case | exception | after | none on the headline |
| 11 | basin grouping (26 boxes, first match wins; 6 groups) | `Domain.hwm_rules`, `BASIN_GROUPS` | general in form, hand-drawn boxes, some misassign | n/a | per-basin tables only |
| 12 | MOTF land = ground > 0 m NAVD88 | `motf_metrics` | general, but the wrong datum | inherited | CSI +0.08 vs normally-dry |
| 13 | MOTF only on simulated faces | `simulated_mask` | general | after two artefacts | necessary |
| 14 | MOTF validity raster: NJ land only | `motf_valid_tif` | general (source coverage) | after | ~2,100 km² |
| 15 | Salem marsh gap box (418 km²) | `motf_gap_boxes_xy` | exception, source NoData shown | after (found from false alarms) | CSI +0.05 |
| 16 | four Newark Bay / Arthur Kill cut-off boxes | `motf_exclude_boxes_ll` | **exception** | after (found from false alarms) | CSI +0.001 |
| 17 | rain-off twin as the MOTF reference | user 11-09 | exception (a different run than the one validated) | after | CSI +0.016–0.019 |
| 18 | waves-off rows flagged `extent_admissible=False` | scorer | general | — | flag only |
| 19 | gauges: pre-failure comparison where the record ends | `record_ends` | general | — | 3 gauges usable |
| 20 | gauges: published crest where the archive has a hole | `published_peak` | general, per-gauge data | after | 15 gauges usable |
| 21 | storm-tide sensors: model gets the same 30-min mean | `centred_mean` | general | after (Sea Bright) | sensor peaks −0.2 m at one site |
| 22 | Great Kills observed series −0.34 m | `_OBS_OFFSET_2026_10_23` | exception, co-located gauge evidence | after (it was an outlier) | 1 gauge |
| 23 | Christina gauges re-datumed NGVD29 → NAVD88 | data fix | general (one datum) | after | 2 gauges |
| 24 | "creek not resolved" gauges out of the summary | `CREEK_NOT_RESOLVED_GAUGES` | **exception list** (2) | after | none on peaks (+0.11, −0.06) |
| 25 | the "fair 40": minus 3 dead, minus 5 "read the forcing" | `logs/poster_diagnostics_2026-11-13` | **exception list** | after | none (0.222 vs 0.217) |
| 26 | tide check: NOAA datum + 0.144 m; VDatum "on reliable water" | `r1_compare32.py` | general | — | — |

Seven of the 26 are exception lists (9, 10, 16, 17, 22, 24, 25). Four of them change no reported number at the
second decimal (10, 16, 24, 25) and can simply be dropped from the paper.

---

## C. A simple protocol the paper can state in one paragraph and one table

> *Sandy is scored against three kinds of observation, with no observation removed on the basis of model
> performance. (1) High-water marks: all USGS Short-Term Network marks for Sandy inside the model domain that USGS
> rates Excellent or Good (n = 163). The modelled peak level at a mark is the median over flooded pixels in a
> 100 m × 100 m window on the 3 m flood map; a mark the model leaves dry is scored at the lowest ground in the window.
> We report the median absolute error, the share within ±0.25 and ±0.5 m, bias and RMSE with a block-bootstrap
> interval. One subset is reported beside the total: marks on water bodies that the fixed bed keeps closed to the sea
> at the modelled peak (dune breaching is not modelled), identified from the bed alone. (2) Water-level gauges: every
> NOAA and USGS gauge and storm-tide sensor in the domain whose record, or USGS's published crest, contains the peak
> (n = 47); distance to the forced boundary is tabulated, not used to exclude. (3) Flood extent: FEMA's MOTF surge
> extent, on normally dry land (ground at or above MHHW) inside New Jersey where FEMA's grid has data, as a
> consistency check, with a bathtub baseline beside it.*

What survives, and why:

| current exception | under the simple protocol | reason |
|---|---|---|
| lake-outlet-blocked (5) | **kept as the one flagged subset** | a rule computed from the bed, names a process that is out of scope |
| noted marks (8) | dropped as a score; discussed by name in the text / SI | post hoc; no rule; the lake subset already carries the two largest |
| one-sided weir reads | dropped | 2 marks, no effect |
| four Newark Bay MOTF boxes | dropped | +0.001 |
| Salem gap, NJ-only validity | kept | missing data in the source, shown from FEMA's own grid |
| ground > 0 m | **replaced by ground ≥ MHHW** | the project's own map rule |
| rain-off twin as reference | the premier is the scored run; rain-off is a sensitivity row | score the model that is being described |
| "fair 40" and creek list | dropped; all 47 gauges | no effect on the numbers |
| Great Kills −0.34 m, Christina re-datum | kept, footnoted | instrument / datum facts with independent evidence |
| published crests, pre-failure reads, 30-min sensor mean | kept | like-for-like comparison rules |

Headline numbers under it (2.0.1, 2012 bed; recomputed here, `a8_simple_protocol.txt`, `a4_gauges.txt`):

| target | n | simple-protocol value | what the plan quotes |
|---|---|---|---|
| HWMs, all | 163 | **median \|error\| 0.105 m; 85 % within ±0.25 m, 94.5 % within ±0.5 m; bias −0.043; RMSE 0.318** (2.0.0: CI [0.22, 0.42]) | RMSE 0.322, bias −0.032 (2.0.0) |
| HWMs, without the 5 lake-blocked | 158 | median \|error\| 0.103; bias −0.015; RMSE 0.237 | 0.242 (2.0.0) |
| HWMs, harbour basins new in 2.0 (spatial holdout) | 41 | median \|error\| 0.097; bias +0.069; RMSE 0.164 | not in the plan |
| HWMs, nearest-boundary-peak baseline (2.0.0) | 163 | RMSE 0.587; model skill 0.70 | not in the plan |
| gauges, peak | 47 | **RMSE 0.222, bias −0.075, 85 % within ±0.25 m**; 21 of 29 timed peaks within ±60 min | "40 fair": 0.226 / −0.103 (1.1.0) |
| gauges, waves off | 47 | RMSE 0.280, bias −0.187 | — |
| MOTF, normally-dry NJ land (1.1.0; 2.0.x to compute) | — | CSI 0.72 rain on (0.74 rain off); all land 0.80 (0.82) | CSI 0.795 (0.811) |
| Irene (out of sample) | 38 gauges | RMSE 0.281, mean −0.145, median −0.209 | "nothing run" |

The HWM and gauge headlines are unchanged by the simplification. Only the extent score moves, and it moves because
of the land definition, not because an exception was removed.

---

## D. Sound, and worth documenting as such

- The scorer never drops a dry mark (the wet-only metric rewarded under-flooding); 0 dry marks at q ≤ 2 now.
- Every headline row I re-derived reproduces to 4 decimals from independent code paths (per-mark table, tiled
  sampler, MOTF pixel table).
- Estimator, radius, quality class and de-clustering leave the typical error at 0.10–0.11 m.
- Arms are compared paired, on a common mark set, with a mark-count guard; cross-domain pairs use one mark file.
- The no-tuning rule was applied against the score (Hell Gate offset refused; levees adopted "not on the scores").
- BED_QUALITY's division of labour (MOTF / tidal reach FIND, independent sources FIX, marks / gauges JUDGE) is the
  right design; say it in Methods.
- MOTF is screened to simulated faces, to NJ, and to where FEMA's grid has data, with the removed area reported.
- Gauge handling of failed records (pre-failure, published crest, 30-min sensor mean, the Great Kills evidence) is
  careful and documented per gauge.
- No scored mark within 600 m of an inflow; only two within 50 m of a structure line.
- The premier is an uninterrupted, seeded run; `output WHOLE` is checked before any score.
- Bed changes are judged on waves-off pairs (mm noise), not on waves-on scores.

## E. Proportionate robustness improvements (in order of value per hour)

1. `motf_metrics`: add normally-dry keys (`motf_csi_dry` …) from the existing MHHW raster; add a bathtub row. (½ day + the scoring node already planned for F5.)
2. Report median |error|, within-±0.25 m, and a block-bootstrap CI for the headline; add `--block basin` to the paired script. (2 h.)
3. Baseline row + the 41-mark holdout row + Irene row in T3. (2 h; numbers are in this directory for 2.0.0 / 2.0.1.)
4. Five-member waves-on ensemble on the final 2012 bed instead of one null pair. (~13 node-h.)
5. Gauge table for all 47 with distance to the forced line, series RMSE and pre-storm bias. (½ day.)
6. Fix the basin boxes or regroup to ~6 regions before F4. (2 h.)
7. Benchmark table against published Sandy hindcasts. (1 day of reading.)
8. Text: "100 m square window", the `GROUND_CAP` rule, the history of the estimator choice, 8 not 6 noted marks.

## F. Things I did not do

- No 2.0.x MOTF recompute (needs the class raster); the normally-dry CSI is 1.1.0's.
- The bathtub CSI is only bounded, not measured, domain-wide.
- Estimator sensitivity is on 2.0.0 (the 11-18 window table), not 2.0.1; the two differ by one weir.
- I did not verify literature values, and did not audit the Dec 2022 or final-bed Sandy reads (running / just read).
