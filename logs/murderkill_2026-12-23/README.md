# Why Frederica's tide got smaller in the river test (2026-12-23, read-only trace)

User 12-23: "Trace it first" (before the nj30 rebuild). Runs compared: run 3 and `river_slope` (job 65743696).

**Answer.** Not the river rule. Both runs barely have a tide at Frederica, and the 0.60 -> 0.31 in `read_test.txt` is mostly how the two
rivers fill from the flat start. With the fill-up removed the tide is 0.47 -> 0.38 of observed (0.25 m), so about 2 cm (`window_check.txt`).

**What was ruled out.** The mouth: from Bowers up to km 2.5 the two runs have nearly the same low water (`trace.txt`). A sill: the painted channel is
continuous (`window.png`).

**What was found: broken 25 m cells.** The narrow-channel rule gives 25 m cells where the river is under 50 m wide. The Murderkill is 50-60 m wide
over its upper 6 km, so it flips over the limit every few hundred metres (`patches.txt`) and the cells go 25 / 50 / 25 / 50.
- Links at a cell-size change are 9 % of the route and carry about 40 % of the summed level steps, 7x more per km (`headloss.txt`, both runs).
- Largest single case: 0.50 m over 40 m of open channel (km 2.21-2.25, hour 12, `river_slope`).
- Christina Newport has many changes too (30 % of the route) but they lose no more per km there. Greenwich has almost none.
- The nj30 rebuild uses the same `narrow_channels_rule.geojson`, so it would repeat this.

**Not shown.** That unbroken cells bring the tide back: the other ~60 % of the steps sit between equal cells. Needs a test mesh.

**Side finding on the river test.** `read_test.py` divides a detrended model range by a raw observed range. Treating both alike
(`window_check.py`, hours 16-38, written AFTER seeing the result), mean miss at the 5 river gauges: run 3 0.355, slope 0.374, width 0.375.
[Greenwich figure WRONG, see Corrections at the end] Greenwich 0.75 -> 1.16, Sluice Creek 0.69 -> 1.37 (too much tide now), Newport 0.50 -> 0.47. So the gauges do not favour the sloped bed; the case for it is
the Cohansey soundings (-4.9 -> +0.6 m) and less under-ranged water (273 -> 252 km2). Slope and width still tie.
(The "others" line of `window_check.txt` includes storm sensors with no real tide: use it only to see that nothing moved.)

Files: `trace.py`, `window.py`, `extract.py`, `headloss.py`, `window_check.py`, `patches.py`; the `.npz` files are rebuildable.

## Is it in 2.1.0 too? Yes (user question 12-23; `v2x_*.txt`, `breaks.txt`)
Waves off, tide in hours 16-38 with the fill-up removed. Observed at Frederica 0.25 m.
| | 2.1.0 | 3.0 run 3 | 3.0 river_slope |
|---|---|---|---|
| Frederica tide | 0.114 m | 0.116 | 0.093 |
| Bowers (mouth) tide | 1.24 m | 1.17 | 1.15 |
| cell-size changes along the 13.3 km | 20 | 30 | 30 |
| mid-river bed | about -3.1 m | -2.1 | -3.1 |

Same 50 m width limit in both recipes (`build_refinement_v4.py` "narrow_channels"), so the same broken 25 m cells. A 1 m deeper bed gave no more tide in
either model. The cause of the damping is still open; the breaks are a suspect, not shown. The Murderkill is not a 12.5 m river: no modelled inflow, and 50-60 m
wide (the 12.5 m rule = inflow channels under 25 m).
**Frederica and Sluice Creek are already left out of the gauge summary statistics** (`CREEK_NOT_RESOLVED_GAUGES`, user 2026-11-24), so the gap fix need not
hold up the rebuild.

## Corrections after the audit (12-23 afternoon)
- **The Greenwich number above (0.75 -> 1.16) is WRONG, and so is the mean miss built on it.** Its observations stop at hour 27.9 and `window_check.py`
  filled the rest with the last value. At observed times only (fitted M2, hours 13-38): run 3 0.65, slope **1.00** (`check_audit2.txt`; audit 0.63 / 0.99).
  Audit's five-gauge mean miss: run 3 0.355, slope 0.317, width 0.318. Sluice Creek 0.69 -> 1.34 stands.
- **Cell-size changes: the mechanism is the engine's `nuviscfac` = 100 (default; `sfincs_momentum.f90:525`).** Set to 1 on the frozen mesh, 13 h from a flat start:
  Newport range 0.54 -> 0.77 m (observed 1.41), Frederica high water 0.36 -> 0.47 m (observed 0.66). Viscosity off gives about the same (0.80, 0.48).
  So it is a real part of the damping, not shown to be all of it. `check_audit.txt`, `check_audit2.txt`, `../fable_review_2026-12-23/REPORT.md`.
