# Cape Henlopen jet: independent review (Fable), 2026-12-27

**Recommendation: move the shore end of the forced line 3 km down the Atlantic beach (the existing `mask_shift3000.npy`: beach end 38.7726 N 75.0863 W, rejoining the present line at 38.8171 N 75.0405 W; 498 inactive cells switched on, no cell, bed or table change). 1.5 km is the smallest move that works; I would not take it, because it sits one step from failure.** And fix a second, separate fault I found on the same line: the forcing support points (section 4).
All tests are on the lower-bay cut (`local.py --bay`), 10-28 18:00 to 10-30 06:00, so they are not the full model. Speeds are in water deeper than 1 m. Hours count from 10-28 00:00.

## 1. Phase A, as written blind (file `PHASE_A.md`, saved 16:12, not edited since; its header says ~16:20)
    
    Coordinates: metres on the grid frame from lon -75.088, lat 38.800 (gx to grid-east, gy to grid-north).
    
    What the nj30 Sandy run shows (extract.py, look1/2.py):
    - The jet is not tidal. It appears during spin-up (6 h tide run: hole opens at t = 3000-3600 s), reaches 13.3-13.8 m/s by hour 2
      and stays there for all 72 h, flood and ebb alike, always northward. Hole in zs down to -4 m (boundary +1.57 at the peak).
      13.8 m/s is the engine limiter (uvlim = 10 m/s per link), so this is a runaway capped by a limiter, not a balanced flow.
    - The forced line does not end cleanly at the shore. Coming in from the NE it reaches (201,-77), (151,-127), (101,-127), then turns
      back NW: (51,-77), (1,-27), then nine 25 m forced cells run down the beach face (-36,-65) ... (89,-315). So there is a hook: a
      wedge of inactive cells pointing NW, forced cells on both its sides, and a concave pocket of shallow (-3 to -6 m) active water
      between the hook and the land. One forced cell (151,-177) is an orphan (zs stays 0.00: no interior neighbour); harmless.
    - The jet starts in that pocket: 2-3 m/s at the hook's forced cells, 9 m/s 75 m inside, 13.8 m/s at (-24,48)/(-62,80), then
      spreads north into the 25 m scour hole (still 5 m/s 500 m north, in 26 m of water: tens of thousands of m3/s).
    - Model 2.x has the same line (forced cells at the same places to within a cell from 185 m outward), all 50 m, ending as a plain
      staircase with no hook. Its speeds at the tip are 0.5-3.2 m/s and follow the tide. zs just inside is 0.04-0.10 m below the line.
    - The forced LEVEL is not the cause here: within 500 m of the tip every forced cell gets the same level to 1 cm.
    
    Cause, as I read the engine (sfincs_boundaries.f90, update_boundary_fluxes):
      q = sqrt(g h) (zs_b - zs_in) + uvmean,  uvmean = 60 s running mean of q, relaxed over btrelax = 3600 s.
      In steady state uvmean -> 60 x the first term, so a level deficit that PERSISTS beside a forced cell is answered with ~61x the
      Riemann inflow: 0.14 m at h = 6 m gives ~11 m/s. That integrator is harmless where inflow fills the deficit. It runs away where
      more inflow makes the deficit deeper. With advection on, that is any place where the incoming stream must converge or turn:
      the velocity head (U^2/2g) is taken out of zs just inside, the forced cells see a bigger deficit, and they push harder. The
      boundary hands the water its kinetic energy for free (a level clamp with no Bernoulli term), so nothing stops it but friction
      and the limiter.
      The hook is such a place: two arms of forced cells feed a shallow pocket closed by land, the only way out is north, and the
      first interior cells are 25 m cells 3-6 m deep. A headland tip is a bad place for the line's end in any case (the real level
      has a dynamic low there that an interpolated level cannot have), which is why 2.x already shows 3 m/s, but 2.x stays bounded.
      So: generic weakness (level clamp + integrator + advection at a headland) x local trigger (the hook and the 25 m pocket).
    
    Fixes I would test, smallest first:
     T1  un-force only the hook (the nine 25 m cells, (1,-27), (51,-77), maybe (101,-127)): they become closed. Line ends ~200 m off.
     T2  un-force further, to where the bed is deeper than ~10-15 m (roughly 300-500 m of line), to see how the answer changes.
     T3  land the line on a straight piece of Atlantic beach south of the cape instead (needs inactive cells switched on; check that
         the mesh has usable cells there, the inactive cells SE of the line are 100-200 m).
     Diagnostic only, not a fix: btfilter off / advection off in the cut model, to confirm the mechanism.
    Predictions: T1 removes the runaway but may leave a 2.x-like 2-3 m/s tidal stream at the new end; if a jet re-forms at the new
     end at the storm peak, the generic weakness dominates and the end has to go further from the tip (T2/T3).
    Side finding to check later: support point 55 lies INSIDE the bay (-75.107, 38.809) and is the second-nearest point for every
     forced cell out to 3.5 km; where the pair switches (3.5-4.3 km from the cape) the imposed level steps by up to 0.10 m between
     neighbouring cells. Not the cause of this jet, but a second place to look for boundary currents.

## 2. What Phase B changed
- **I agree** with the README on the facts: permanent 13.8 m/s jet, needs advection and forced cells at the tip, bed and trench are not the cause, closing forced cells does not survive the storm, moving the shore end does.
- **My Phase A fix was wrong.** I expected un-forcing the hook to be enough, with "move it further" as the fallback. The README's storm runs (8-12 m/s with 16-41 cells closed) and my own `fr_t1` (11.6 m/s) show the fallback is the answer. The hook is a trigger, not the cause.
- **What the README lacks, the cause of the cause.** A forced cell answers a level difference that lasts with ~61 times the plain inflow (running mean `uvmean`, `btfilter` 60 s, `btrelax` 3600 s). Test: `btrelax=300` (gain 6) on the unchanged mask turns the permanent 13.8 m/s into a tidal 5.2 m/s that is gone on the ebb. So 1 cm of lasting mismatch between the forced level and the level the interior wants makes ~0.6 m/s at 10 m depth, and a headland tip, where the real level dips by U²/2g (0.1-0.3 m here), is the worst place for a forced line to end. Model 2.x has the same weakness, milder (3.9 m/s in the cut, 3.2 in its Sandy run): it is not a clean reference.
- **Where I disagree with the README:**
  1. "Forced water levels are the same as 2.x's" is not right. 3.0's file has an extra support point (no. 55, 38.809 N 75.107 W) INSIDE the bay behind the cape. It is the second-nearest point for every forced cell out to 3.5 km. It does not cause the cape jet (`fr_basei`: jet unchanged without it).
  2. "Only place" and "no lasting fast cells elsewhere" hold only above the 5 m/s / 4-of-7 threshold. There is a second boundary jet 3.5-4.4 km ENE of the cape (38.813-38.817 N, 75.043-75.052 W, bed -31 m): 5-7 m/s at h 27-33 and 39-45 in every 3.0 cut run, the shifted ones included, and 4.8-5.1 m/s in the full nj30 Sandy run. Section 4.
  3. The speed table compares different hours (h 25 / h 24, runs unfinished). Over the whole storm the 1.5 km and 3 km moves are equal at the tip (2.6 and 2.4 m/s). The case for 3 km is margin and convergence, not a lower speed.
  4. The result is not monotone close in, and no test bracketed 1.5 km. I ran both sides (section 3).

## 3. Tests I ran (`table.txt`, `results_hourly.txt`; masks by `myshift.py`, same flag rule as `shift.py`)
Shore end = distance of the line's beach end from the tip. "Line elsewhere" = within 600 m of the forced line, away from tip and end (this is the second jet).
| run | change | shore end from tip | tip: storm max (first flood / peak flood) | at shore end | line elsewhere | peak Brandywine |
|---|---|---|---|---|---|---|
| fr_base | none | 0.5 km | 13.8 (13.8 / 13.8), permanent | 13.8 | 6.9 | 1.79 |
| fr_t1 | hook un-forced, 12 cells | 0.5 | 11.6 (11.2 / 11.6) | 11.6 | 6.5 | 1.87 |
| fr_s500 | moved 0.5 km (stopped at h 41) | 0.9 | 6.6 (6.6 / 6.4) | 4.3 | 7.0 | 1.83 |
| fr_s1000 | moved 1.0 km (stopped at h 41) | 1.2 | **13.0, permanent, a 0.5-0.8 km wide jet along the NEW line** | 9.3 | 5.9 | 1.95 |
| fr_s1250 | moved 1.25 km | 1.5 | 5.4 (5.4 / 2.5) | 2.6 | 6.8 | 1.77 |
| shift1500 (theirs, read to the end) | moved 1.5 km | 1.8 | 2.6 (2.6 / 1.5) | 1.5 | 6.8 | 1.77 |
| fr_s2250 | moved 2.25 km, joins the old line AT the forcing step | 2.5 | 1.7 (1.7 / 1.5) | 1.0 | **10.2 at h 35, 3,900 cells > 4 m/s** | **2.01** |
| shift3000 (theirs) | moved 3 km | 3.0 | 2.4 (1.7 / 2.4) | 1.0 | 6.3 | 1.76 |
| fr_s1500w / fr_s3000w | 1.5 / 3 km **with wind and air pressure** | 1.8 / 3.0 | 2.7 (1.6 / 1.5) / 2.0 (1.0 / 1.4) | 1.6 / 1.2 | 6.6 / 5.9 | 1.57 / 1.56 |
| fr_s1500i / fr_s2250i / fr_s3000i | 1.5 / 2.25 / 3 km **with the forcing gap filled** | 1.8 / 2.5 / 3.0 | 3.4 / 2.6 / 3.0, a smooth flood over the whole mouth, no jet | 1.7 / 1.2 / 1.1 | 4.2 / 3.0 / 3.2 | 1.73 / 1.70 / 1.68 |
| fr_btr300 (8 h, diagnostic) | none, `btrelax=300` | 0.5 | 5.2, tidal | | | |
| fr_basei (8 h) | none, forcing gap filled | 0.5 | 13.8, permanent | | | |
"Forcing gap filled" = `bnd_infill.nc` (`mkbnd.py`): point 55 dropped, 6 points added every 1.1 km on the line between point 216 (cape) and point 56, levels linear between those two. A test file, not a product.

## 4. The second fault: steps in the forced level (a forcing-file matter, not a mask matter)
Each forced cell takes its level from its two nearest support points. Between the cape point (216) and the next points on the line there is a 7.6 km gap, so the level is flat for 3.5 km and then drops in two steps within 1.3 km: up to 0.096 m and 0.081 m between NEIGHBOURING cells (2.x: one step, 0.096 m). With the gain above that is the 5-7 m/s patch. Where a kink of the line meets the step it runs away (fr_s2250: 10 m/s, bay peak +0.25 to +0.32 m). With the gap filled the patch is gone in all three runs (cell-hours above 4 m/s: 411 -> 2, 1,940 -> 0, 61 -> 0), and the bay peak falls 0.05-0.07 m. So today's bay peak carries several cm from this fault, in 2.x too.

## 5. Answers
1. **Cause** (confidence high): the forced line ends at the headland tip, and the engine's boundary rule turns the tip's real level dip into inflow at ~61x gain; with advection on, more inflow deepens the dip, so it runs to the 10 m/s-per-link limiter. The 25 m hook made 3.0 unconditionally unstable where 2.x is only bad. Not the bed, not the forced level, not point 55.
2. **Smallest defensible change** (confidence medium-high that it works in the full model): a mask-only move of the shore end down the beach. Nothing smaller survives the storm: not closing cells, not the notch fill, not a move under 1.5 km. Side effects in the cut: removing the jet itself changes the bay by up to 0.1-0.18 m at single hours and lowers its peak by 0.01-0.08 m, so Lewes, Brandywine and Ship John scores WILL move. That is the fault leaving, not damage. Cape May's ocean side moves < 0.03 m.
3. **Where and how far** (confidence medium): 3 km (shore end 3.0 km from the tip, 3.2 km from the Lewes gauge, which is on the other side of the cape). Reasons, in order:
   - Margin. 1.0 km is a runaway, 1.25 km gives 5.4 m/s, 1.5 km passes. A pass 250 m from a poor result is not a design, and sea-level-rise runs, the 2026 bed and waves will all move that edge.
   - The headland's footprint (`headland.txt`, the cape flow computed in the 3 km runs): the nearshore level departs from the cape level by 0.16 m at the tip, 0.08 m at 1.5 km, 0.04 m at 2 km, 0.02 m at 2.5 km south. At ~0.6 m/s per cm, the end belongs beyond ~2.5 km.
   - Convergence. With the forcing gap filled, the 2.25 and 3 km lines agree everywhere in the bay to 0.03 m (peaks to 0.02 m). The 1.5 km line differs from the 3 km one by up to 0.07 m (peaks up to +0.05 m).
   - 3 km is tested three ways (plain, with wind, with filled forcing); 2.25 km fails without the forcing fix.
   Cost against 1.5 km: 498 cells on instead of 239; 27 forced cells of 200 m instead of 12 (the rest of the line is 50 m); the in-bay point 55 gets 30-39 % weight on the new stretch instead of 19-33 %.
4. **Forcing** (confidence high that the steps cause the second jet; low on what the right levels are): re-sample the forcing product every ~1 km across the gap and drop point 55. Do not adopt my linear infill as is: it lowers the bay peak 0.05-0.07 m and I cannot say that is right.

## 6. Not tested
- The full model: rain, rivers, structures, the upper estuary, 72 h. Wind is tested only in the cut, whose closed sides at 74.80 W and 39.30 N distort wind setup (Brandywine peak 1.57 against 1.77 without wind).
- Waves on. Wave setup at the new shore end would stand above the forced level; by the same gain that could drive a strong outflow through the shallow forced cells. Also untested: whether the 498 cells have SnapWave flags.
- Whether 2.4-3.4 m/s at the tip on the storm flood is real. I have no current measurement.
- Wind and filled forcing together; the 2026 bed; nj3r (same patch); any storm but Sandy.
- The same step fault elsewhere along the 4,817 forced cells: I checked only within 10 km of the cape.
- Which of the 1.5 / 3 km bay levels is nearer the gauges: needs the full run.

Files: scripts, masks (`mask_s*.npy`), logs and text results here. Extracted fields (0.75 GB, `c_*.npz`, read by `rd.py`, `table.py`, `pts.py`, `headland.py`, `mapc.py` from the folder that holds them): `/scratch/tpj8/henlopen_2026-12-27/fr_fable_npz/`. All my `fr_*` run dirs are removed.
