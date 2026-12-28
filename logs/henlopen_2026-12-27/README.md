# Cape Henlopen low-water patch (ISSUES C7): cause and fix, 2026-12-27

🔴 **CORRECTION, 12-27 afternoon: closing 16 cells is NOT the fix. Everything below the line was tested over 6 h of ordinary tide only.** The storm run with it (65964285) reaches 8.0 m/s at the cape at h 25 (2.x at h 24: 2.4).
**What works on the storm cut: move the shore end of the forced line ~1.5 km down the beach, away from the headland** (`shift.py`; 239 existing cells switched on, no cell, bed or table changes; forced 4817 -> 4784).

Storm cut = the lower-bay cut from 10-28 18:00 (`storm_variants.sh`, read by `storm_read.py`, `wide.py`). Top speed within 1.5 km of the cape, second flood (h 22-25 after 10-28 00:00):
| variant | top speed m/s |
|---|---|
| none (notrench / smooth beds, advlim 0.1) | 12.9-13.8 |
| 16 / 24 / 30 / 41 forced cells closed | 11.7 / 11.2 / 10.9 / 8.4 |
| 16 closed + advection cap 0.1 / 0.03 | 11.6 / 11.7 |
| notch in the line filled as in 2.x (`notch.py`), with or without the trench | 7.8 / 7.4 |
| tongue beside the notch trimmed | 13.8 |
| **shore end moved 1.5 km / 3 km** | **2.6 / 1.7** (h 25 / h 24, tests still running then) |
| Model 2.x, same cut | 3.9 |
- **Cause, as far as tested:** the forced line meets the shore AT the headland, where the tide speeds up round the tip, and 3.0's line also folds into a ~100 m notch there. Forced water levels and engine settings are the same as 2.x's (`forcing.py`).
- **Ruled out:** a cliff from the chart rule (not in the composed bed: `composed.py`; the "smooth" variants are near-identical beds); BlueTopo's false trench (below) as the cause.
- **Separate, minor: BlueTopo has a false trench** 50-100 m wide at -15 to -22 m along the cape's beach (`tip.py`); CUDEM -3 to -7 m. "The deeper of the two" lets it into both beds. `trenches.py` lists 158 ha of the same signature domain-wide, real dredging included, not sorted.
- The new shore end stays at ~1 m/s and no lasting fast cells appear elsewhere in the cut (`wide.py`).
- **Through the storm peak (36 h, both finished):** top speed within 1.5 km of the cape 2.6 m/s (1.5 km shift, h 23) and 2.4 m/s (3 km, h 34).
- 🔴 **A second, weaker problem, on the EBB, ~4.2 km NE of the cape** (-75.043, 38.817; ground -31 m, 50-100 m from the forced line; `join.py`): single cells at 5-8 m/s. Not caused by the shift: it is in every 3.0 run,
  and Model 2.x touches 4.2 m/s at the same spot. Cell-hours > 4 m/s, 1.2-10 km from the cape, h 25-54 (cuts and full runs are not the same test; nj30b was read to h 50, fill2 to h 44):
  full nj30 1301, full nj30b 3194, full 2.x 1, cut fill2 2240, cut 1.5 km 422, cut 3 km 77. So "no lasting fast cells elsewhere" above held only for the hours read then.
- **Independent review (Fable, `logs/fable_henlopen_2026-12-27/REPORT.md`): recommends 3 km.** Its runs re-read from the raw output (`check_fable.py`), top speed at the cape: 0.5 km 6.6, 1.0 km 13.0 (a lasting jet),
  1.25 km 5.4, 1.5 km 2.6, 2.25 km 1.7 but 10.2 where it rejoins the old line, 3 km 2.5; with wind 1.5 km 2.7, 3 km 2.1. So 1.5 km passes 250 m from a poor result.
- **Cause, sharper:** the engine answers a LASTING level difference at a forced cell with ~61x the plain inflow (running mean, `btfilter` 60 s + `btrelax` 3600 s; confirmed in `sfincs_boundaries.f90`). At a headland tip the real level dips, so the boundary pumps. "Forced levels are the same as 2.x's" above is not quite right: 3.0 has one extra support point inside the bay (not the cause).
- 🔴 **The forced LEVEL has steps between neighbouring cells, along the whole line (`level_steps.py`):** the engine takes the two nearest save points, so the level jumps where the pair changes. 10 cell pairs > 0.05 m, max 0.103 m; 2.x has 8 (max 0.096), so mostly inherited. The 5-8 m/s ebb patch 4 km from the cape sits on one; filling the gap there removed it (Fable, cut) and lowered the bay peak 0.05-0.07 m.
  Full Sandy run, top speed within 1 km of the other steps (`step_speed.py`; 3.0 / 2.x): Sandy Hook N (-73.905, 40.547) 7.3 / 7.4 m/s, Sandy Hook S 6.3 / 5.7, LBI (-74.184, 39.609) 5.8 / 5.6 with a median hour of 4.3, Barnegat (-74.055, 39.750) 5.1 / not forced there. Cape May steps of 0.05 m: 2.5-3.5; a stretch with no step 1.3. That the steps cause those is likely, NOT tested.
- **NOT tested:** the shifted line in the full model or with waves; repaired levels together with wind; the 2026 bed.

---

**Cause: the forced ocean line runs up the cape's beach, and the engine makes a permanent false jet there.** The low water is the jet's core.

- **What it is** (`flow.py`, nj30 Sandy run): up to 13.3-13.8 m/s at every 6-hourly map, always into the bay whatever the tide; levels down to -4.5 m. Model 2.x: at most 3.2 m/s, no hole.
- **Test bed** (`local.py --bay`): the lower Delaware Bay cut from the nj30 6 h tide run (1.33 M cells, same mesh and tables, no wind, rivers or storm). Jet reproduced: starts at ~1 h, 13.6 m/s.
  A 6 km cut does not reproduce it (no real tide past the cape).
- **One change at a time** (`variants1.txt`, 2 h):
  | change | top speed at 2 h | lowest level |
  |---|---|---|
  | none | 13.6 m/s | -4.0 m |
  | the 24 forced cells within 700 m closed | 3.3 | no hole |
  | `advection = 0` | 2.0 | no hole |
  | `advection_mask = 0` (advection kept on beside the boundary) | 6.6 | -1.3 |
  | viscosity x 10; `nuviscfac` 1; the other advection scheme | 13.4; 13.6; 13.7 | -4.2; -3.9; -4.8 |
  So it needs the forced cells at the beach AND advection. The engine switches advection off right beside a forced cell; that makes it worse but is not the whole cause.
- **Smallest fix** (`variants2.txt`, 6 h): closing the 9 forced cells above -5 m ground does NOT cure it (13.2 m/s). Closing the **16 above -8 m** does: at most 3.9 m/s on the flood, 0.6 at 6 h.
  All 24: at most 3.6 m/s.
- **Only place** (`where_else.txt`): of 4,817 forced cells no other stretch makes a lasting jet (> 5 m/s at 4+ of 7 hours). Three single cells elsewhere, 6-53 km from the line, are unrelated.
- **Reach:** closing the 16 cells moves Lewes by +0.06 to -0.08 m over 6 h, Cape May and Brandywine by up to -0.05 / -0.06 m, Ship John by <= 0.02 m. So the review's "gauges unaffected" is too kind.
- **Cost of the fix:** forced flag 2 -> 1 on 16 cells. Same mesh, same beds, a NEW fingerprint. nj3r has the same patch.
- **NOT tested:** the fix through the storm, with wind, or with waves; which side of Lewes' error it falls on. Any link to the Delaware wave spike (A1) is unproven: 2.1.0 has the spike without the jet.
- The time step in the cut is the same with and without the jet.
