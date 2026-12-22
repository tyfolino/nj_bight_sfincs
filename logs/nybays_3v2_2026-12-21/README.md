# Why Model 3.0 run 2 scores worse than 2.x in the NY bays (2026-12-21)

Run 2 (job 65679548, `nj3r_bed2012b`, waves off) vs its `nj2w_bed2012_final` twin. Overall a tie (RMSE 0.475 vs 0.473,
n 163, median, 50 m) that hides NY bays 0.383 vs 0.311 (n 49; ΔRMSE +0.072 [+0.008, +0.151]) and open coast 0.832 vs 0.893.
`per_mark.py` reproduces the published RMSEs from small windows (0.4747 / 0.4726) in 20 s.

## 1. The NY bays gap is two Keansburg marks (`per_mark.csv`, `sides.py`)
Without 6154 and 6155: 0.290 vs 0.280 m.
- **6154 (3.65 → 2.52 m): a scoring artefact.** It stands 2 m from the Pews levee line. The bay side peaks at ~3.6 m in
  BOTH runs. In 3.0 the railroad gap is open (user 12-14, 1.77 m), so the marsh side is wet too (2.4–2.5 m) and
  pulls the 50 m median down. Pre-flight W4 predicted it (`logs/nj3r_first_runs_2026-12-20/PREFLIGHT.md`).
- **6155 (0.56 → 0.12 m, obs 1.59): the known Keansburg pocket** (noted `leak` mark, fills by rain only). The 3.0 creek
  bed is deeper there (lowest pixel −2.1 vs −0.4 m); that this is why it fills less is likely, not tested.

## 2. A real loss: the Hackensack (not in the NY bays group; Newark Bay marks bias 0.00 → −0.13 m, 7 of 8 lower)
Peak level, 3.0 − 2.x: +0.18 m at km 3–4 from the mouth, 0 at km 5, −0.15 at km 11, −0.37 at km 26
(`level_profile.txt`, `hackensack_profile.png`). The sign flips at km 5, where the 3.0 channel gets shallower
(mean depth 2.5 vs 7.4 m), and it stays shallower km 11–19 (~2 vs ~4 m; `hack_profile.txt`). At mark 6061 (obs 2.50)
2.x reads 2.48 and 3.0 reads 2.14. Same mechanism as `logs/hackensack_fable_2026-11-23/` found in 2.0.0; 2.x fixed it with hand
paints (H03725, Route 3, the 1971 dredged area) that the rules replace.

## 3. Cause: rule R3 reads charts at the SHALLOW end of each depth range (`enc_bias.py`, `enc_bias.txt`)
`build_bed_rules.enc_block`: z = MLLW − DRVAL1, and DRVAL1 is the MINIMUM depth of a chart depth area. Checked where a
chart area and a survey overlap (2012 products, DRVAL1 ≤ 6 m):
| survey | n | rule, median error | RMSE | range midpoint, median error | RMSE |
|---|---|---|---|---|---|
| BlueTopo, dated | 26,371 | **+1.33 m (too shallow)** | 2.13 | +0.25 | 1.49 |
| eHydro | 1,231 | **+1.81 m** | 3.68 | +0.52 | 1.96 |
Dredged areas (DRGARE, one value, no range): +1.88 m vs eHydro (n 1,195). Points cluster along channels, so n is not
independent samples. The midpoint is WRONG for wide ranges (5.4–18.2 m: −3.7 m; 9.1–36.5: −6.8), so a fix needs a cap.
Charts set ~485 km² of the bed between 0 and −12 m (4 %), mostly where nothing else exists. Same signature:
Passaic, Raritan River, Maurice (`bed_diff_blobs.csv`: 3.0 1–3.5 m shallower than 2.x there, source mostly `r3_enc`).
Partly also R5 (assumed section) in the Hackensack km 13–18.

## Not established
No run isolates the bed: the mesh and the upstream reach changed too. The tide-only run (65685012) will show it as lost
tidal range if it is real; there is no NOAA/USGS Hackensack gauge among the scored ones, so read the map faces.

## Also seen, not chased
Tide ratio 3.0 vs 2.x (pre-storm range / observed): Greenwich 0.76 vs 1.11, Christina Newport 0.54 vs 0.74; better at Sluice
Creek 0.59 vs 0.28, Sea Isle 0.96 vs 0.74. The Cohansey mouth is 3 m shallower (source `r3_dem_lower`).
A 5.4 km² block off Cape May (38.741, −74.735) is 0.0 m in 3.0 vs −17 m in 2.x, source `r1_base`: check that it is
outside the active area.

Order: `per_mark.py`, `bed_diff.py` (writes `/scratch/tpj8/nybays_3v2_2026-12-21/beds25.npz`, deleted 12-22), then the rest.
