# Independent review: the smoothed 25 m coastal band, the waterfront buffer, and bed-rule artifacts (2026-12-22)

Read-only. Scripts and their `.txt` outputs are in this folder; caches in `/scratch/tpj8/fable_review_2026-12-22/` (1.9 GB,
safe to delete). CONFIRMED = reproduced here with numbers; PLAUSIBLE = inferred. Beds: 2012c subgrid tables and source rasters
unless said. Tide evidence: the calm-tide month (2012b bed) and the pre-storm 25 h of runs 2 / 3 (2012b / 2012c), same mesh.

## A. Verdict: KEEP the smoothed surf row and KEEP the trimmed buffer. Three small things before the mesh.

**The smoothed band (`--surf smooth`)** is sound and correctly built (CONFIRMED, `a1_band.py`, same arrays as the build):
- Reproduced: polygons 1,086.2 km² in 5 pieces (build log: same); 25 m ground 908 → 916 km², drops 29.5, adds 36.8 km².
- 25 / 50 m edge in water 1,012 → 386 km. Of the 386, **96 km is the 6 km cut itself**, unchanged by smoothing: it crosses
  back bays (median bed −2.3 m): Sandy Hook Bay (−74.023, 40.443, 6.2 km), Barnegat Bay (−74.142, 39.823, 5.5 km),
  Little Egg / Great Bay (−74.278, 39.585; −74.251, 39.629), Jamaica Bay side (−73.980, 40.551), the Delaware shore at Lewes
  (−75.150, 38.820, 6.3 km). These arcs are what will still look "rule-made" on the next map.
- No-data and edges: the normalised Gaussian is right at the frame edge and seaward of the forced line (bed valid on 100 % of
  the strip; window padded 5 sigma). Land height barely matters: clipping the bed to ≤ +3 m before smoothing moves 0.4 km².
  Sigma: 200 m gives 443 km of edge, 800 m 362 km; 400 m is a fair middle.
- "Joined to the shore" drops 5 detached pieces, 7.8 km²: Cape May shoals (−74.943, 38.893, 4.3 km², bed up to −3.3 m) and two
  Lower Bay banks (−73.992, 40.504, 1.9 km²; −73.963, 40.520, 1.6 km²). **This is what the rule loses**: 2.0 km² of bed
  shallower than −5 m (0.27 km² shallower than −3 m) goes from 25 m to 50 m; waves break there in a storm. Small (PLAUSIBLE).
- What it adds: troughs and inlet throats inside the band, 2.1 km² deeper than 12 m, deepest 21.7 m (Townsends Inlet,
  −74.716, 39.118): dx/√(g(h+2)) 1.64 s against 1.62 s for today's deepest 25 m cell. No time-step cost. +11–12 k cells.
- Forced line: 3.6 km of its 248 km lies on 25 m cells (raw 2.4 km). hydromt: polygons are tested with `intersects`
  (holes honoured by `quadtree_fast`), then the gate on the four corners of each 50 m cell; with zmin −100 only the +3 m top
  gate acts, so the band grows by at most one 50 m cell. Row order is kept (`rows[AT:AT]`), which matters for gated rows.
- Consequence class: **cosmetic for the flow**. Your own attribution (gauge_jitter §5) has the surf edge at 0.35 % noisy,
  0.9 % of the noisy jumps. Not tested with waves on.
- A simpler rule exists but costs too much: no depth gate (25 m on everything below +3 m within 6 km) = 1,323 km²,
  +489 k cells (+6.7 %), 25 m cells in 48 m of water, limit 1.12 s. Not recommended.

**The buffer (100 m, bed −20…+1 m; `a2_buffer.py`)** (CONFIRMED on the 25 m arrays, not on a mesh):
- Tested form 650 km² → adopted 343 km² (131 above 0 m, 103 at 0…−2, 95 at −2…−8, 14 at −8…−20). The +1 m gate removes
  316 km² of dry ground: that is the saving, and it is sound (the noise is a waterline effect).
- The deep cut removes only 0.61 km², but there the jump goes back onto the bulkhead beside > 20 m water, the worst case in
  the noise table: **2.9 km of 1,975 km of developed waterfront**, almost all East River (−73.959, 40.758, 1.4 km;
  −73.937, 40.775; −73.946, 40.772) and 0.2 km at Philadelphia (−75.126, 39.906). Acceptable; say it in the table footnote.
- The +1 m gate leaves about 4 km² of undeveloped ground at +1…+3 m as a 50 m stripe between the 25 m patch and the 25 m
  buffer water (two jumps where there was one). Dry in calm weather, so the 6 h test cannot see it; cosmetic until flooded.
- Deepest buffer bed −19.8 m → 1.71 s: the surf band (21.7 m), not the buffer, holds the 25 m limit.
- **No bad interaction with the surf band:** inside the 6 km strip all 67.3 km² of buffer is already inside the band (0 km²
  new, no new pieces, enclosed 50 m pockets 10 → 10). Outside the strip it adds 276 km² and softens the 6 km arc along
  built shores only.

**Do before the mesh:**
1. **The gate bed is stale.** `bed25_min_lower.tif` and the Step 1 arrays the script reads are from 12-20 21:28; the chart rule
   changed the beds on 12-22 00:10 (228 km² deeper by ~0.9 m). Rebuild `bed25` and Step 1, then the refinement file.
2. The adopted buffer form (−20…+1) is untested on a mesh; the 6 h cut on the final mesh is the test (the README says so).
3. Optional, one line in the methods: cut the surf band at −20 m like the buffer (0.006 km²), so both rows state one limit.

## B. Bed-rule artifacts, ranked

| # | class | where / how much | rule that makes it | consequence | simplest rule-level fix |
|---|---|---|---|---|---|
| 1 | **Assumed tidal channels pass too little tide** CONFIRMED | 2012c pre-storm: **225 km²** of always-wet tidal water has < 0.8 of the open-water range, 75 km² < 0.5 (2012b: 236 / 103; calm month 255 / 146). Delaware Bay creeks both shores, Salem, Cohansey, Maurice, Mullica, Rancocas, Hackensack side channels. R5 bed in tidal water 107 km², ~104 km² of it in channels wider than ~50 m; 61 of 94 km² of R5-dominated water is damped, chart-dominated 42 of 89 | R5: one depth, 1.2 m below MLLW, bank to bank, whatever the width; R3 chart midpoint in rivers | calm high water 0.2–0.8 m low (median −0.37 to −0.82 by class), so tide / SLR maps and pre-storm levels; **not Sandy's peak** (row "checked") | depth by width class from the surveyed channels of the domain (below) |
| 2 | **Dammed lakes held as tidal pits** CONFIRMED | 340 lakes, 8.4 km² (2026: 353, 7.8) flagged tidal although their own lidar pool stands > 0.5 m above MHHW. ≥ 2 ha: 45 lakes, 8.0 km², 39 flooded by run 3. **Union Lake** (−75.064, 39.420, 3.5 km²): pool +8.10 m, model bed −0.21 m, Sandy peak 1.55 m inside it. Laurel Lake (−75.031, 39.335, pool 3.73), Alloway Lake (−75.353, 39.570, 4.14), Beaver, Gropp, Memorial (8.61), Narraticon, Cedar, Evans, Smalleys, Silver (DE) | R6 skips a lake when > half of it is in the tidal raster; that raster follows the DEM's fake ~0 m lake surface (`TIDAL_TOL` on the base). R5 got a per-pixel test for this on 12-20, R6 did not | surge stored where a dam stands (Union: ~6 Mm³ at the head of the Maurice); river inflow routed through a pit; 2.x had these as hand pools (`alloway_pool`, `silver_pool`, `inland_water_bed`) | a lake is tidal only if its lidar pool is ≤ MHHW + 0.25 m (the R5 test, per lake) |
| 3 | **Chart depth dug into an elevated pond** CONFIRMED (1 site) | −75.521, 39.707 (disposal area near New Castle), 0.71 km²: lidar pool +7.06 m, bed −2.85 m flat (chart), full tide and Sandy 1.85 m inside | R3 chart acts in every mapped-water polygon, lakes included | fake tidal basin on high ground | fix 2 cures it (R6 `max` is painted after R3) |
| 4 | DEM water surface kept as bed at 0.00 m CONFIRMED | 15.3 km² in the tidal raster, all outside stream polygons; 6.6 of 7.0 km² always-wet part is damped. Big Round Pond DE (−75.257, 38.857, 1.4 km²), Manor Lake (−74.782, 40.139, 0.8), Cooper River Lake (−75.069, 39.926, 0.5) | R1 where no later rule acts (lake / bay polygons, unmapped creeks) | local: low water cannot fall below 0 m | partly fix 2; the rest is a stated limit |
| 5 | Static sills above low water PLAUSIBLE as artifacts | 45 km² of the damped water sits behind a link sill above MLLW − 0.2 m (8,042 sills; 82 % by area have no water-bed source on either sill face: marsh, dikes, roads). Largest: Sluice Creek −74.916, 39.177 (3.6 km², sill 0.16 m below MLLW), −75.453, 39.462 (2.0), −75.311, 38.910 (1.8), −75.262, 38.854 (1.4) | mostly R1 / R2 ground, i.e. real embankments or unmapped culverts (DEC-A), not a rule | minor share (36 % of the range loss is on links dry at low water) | none by rule; list in `b10_sills.txt` |
| 6 | Chart terraces (cosmetic, already settled) | 23 km² flat to 2 cm; −1.78 m alone 7.5 km² | chart midpoint fallback | none found beyond row 1 | none |
| 7 | Odd-size mesh pockets (cosmetic) | frozen mesh: 2,317 pockets of 50 m cells under 4 ha enclosed by 25 m cells (18.7 km²; 338 mostly water); 1,575 patches of 25 m under 4 ha (24 km²) | developed-land and channel rows, cell by cell | extra jumps; the buffer removes the wet ones near built land | fill enclosed pockets under 4 ha when the rows are rasterised |

**Fix for row 1, from your own file.** `bed_leftovers_2026-12-21/tidal_depth.txt`, second block (surveyed mid-channel depth
below MLLW by width): 0–50 m 0.4 m; 50–100 m 1.8; 100–200 m 1.8; 200–400 m 2.9. The first block, which led to "1.2 m is right
where it matters", only holds pixels where the surveyed bed is at MLLW (flats beside a surveyed channel). An unsurveyed river
is a lidar water surface from bank to bank, so R5 sets its thalweg too, and the second block is the fair reference. Rule: *the
assumed depth is the median surveyed depth of tidal channels of the same width class* (1.2 / 1.8 / 2.9 m). Untested: needs the
products rebuilt and one tide run. Example: Salem River, −75.499, 39.685: 50 m of channel at −2.07 m, range ratio 0.83 → 0.25
in 7 km with 1.7–2.0 m of water over every link at low tide (`b12_paths.txt`).

## Where I differ from today's two READMEs
- `creek_sills`: I agree on the mechanism (no sill; an assumed shallow bed; friction) and that Sandy's peaks are not hurt.
  I disagree on the size: it is not four creeks but the whole class, 225 km². And on the fix: a taper from the last measured
  section helps only rivers with a measured lower reach (Cohansey, Christina); Salem, Murderkill, Sluice and most of the
  107 km² have none. The width-class depth covers both. The Sluice Creek route also has a real static sill (row 5).
- `surf_zone`: numbers reproduced (29.5 / 36.8 km², 21.7 m). Two things it does not say: 96 km of the remaining edge is the
  6 km arc, and the gate bed is the pre-chart 12-20 bed.
- `bed_leftovers` "Tried and left: R5's 1.2 m": the test sample was selected on the outcome (see above).

## Checked and found fine
- Sandy's peak in damped water (run 3): peak minus the peak at the path's open-water end p10 / p50 / p90 = −0.07 / 0.00 /
  +0.04 m (143 km², ratio 0.5–0.8) and −0.01 / 0.00 / +0.03 (66 km², 0.2–0.5). Crude mark check (nearest wet face within
  75 m, NOT the protocol estimator): 36 marks within 500 m of damped water, median −0.09 m, RMSE 0.46; other 127, −0.10, 0.41.
- Source seams on wet faces: surveys and BlueTopo against the base step no more than base against base (p50 0.15 vs 0.07 m,
  p90 0.78 vs 0.42); eHydro- and BlueTopo-dominated water passes the full tide (0 % damped).
- The 2012c chart rule lowered the static spill level on 130 of the 255 km² damped in the calm month, but cured little of it.
- R6 pooled 9,115 of 12,010 lakes on the mesh; none skipped for lack of lidar.

## Not checked
No mesh was built: the band and buffer were judged on 25 m pixels. Waves-on effect of the band edge. The 2026 bed (lakes
only). R2 lidar seams on land, R7 crossings one by one, R8, roughness. The pre-storm test includes river spin-up and the
start of the surge; the calm month is on the older bed. Widths in `b13` are a local estimate (±1 class). Whether each
static sill in row 5 is a real structure needs imagery.
