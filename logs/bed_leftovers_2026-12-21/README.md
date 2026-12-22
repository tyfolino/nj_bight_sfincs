# The bed issues left after the new chart rule (2026-12-21)

User 12-21: settle these BEFORE the rebuild and the repeat of run 2. Follows `logs/chart_rule_2026-12-21/README.md`.
Bed = the 2012 test build (`products/2012_chart`, 25 m composite); the live products are untouched.

| issue | finding | done |
|---|---|---|
| 5.4 km² of flat 0.0 m sea off Cape May (3DEP) | 18.9 km from the nearest flow face, and no wave face reads it: 0.35 km² of 0 m bed over GMRT < −3 m in the whole wave area, in specks ≤ 0.04 km². 3DEP is the bed on 0 km² of active cells (`size.txt`, `size2.txt`, `wave_zero.txt`) | nothing to fix |
| dredged areas ~1.8 m too shallow vs eHydro | that score is AT eHydro points, where the survey is the bed. The chart sets 1.7 km² of active dredged area (eHydro 76, DEM minimum 12) (`size.txt`) | nothing to fix |
| 109 km² of active shallows ~1 m deeper than 2.x | partly a flaw of the new rule: a DEM 0.1 m above the limit of a 0–1.8 m area dropped to its middle, a metre | `CHART_TOL_M = 0.25` |
| mid-Hackensack median −2.3 vs 2.x −5.3 m | its flow area is 95 % of 2.x's; no better source exists (next section) | left |
| Cohansey | same: 1987 NOS soundings reach 10 % of the lower river, none the upper | left; the tide-only run judges it |

## Tried and dropped: digitised NOS surveys as a new R3 tier
144 surveys, 2.27 M soundings (NCEI HYD93; `raw/nos/`), newest first, IDW within 300 m, epoch-corrected 2.9 mm/yr. Against withheld
modern surveys, outside dredged areas and where the DEM contradicts the chart (n 201): chart rule +0.18 / 1.70 m (median / RMSE),
NOS +0.60 / 3.69 (`nos_score.txt`, `nos_where.txt`). They reach 5–7 % of the unsurveyed Hackensack below 40.835 (1915) and 0 % above it,
0 % of the Passaic and of the upper Cohansey. 83 more surveys have no HYD93 file (mostly 2004+, BAG only).

## Tried and left: R5's 1.2 m below MLLW
At tidal stream pixels where R5 would act but a survey exists (`tidal_depth.txt`): channels < 50 m wide are 0.9 m deep (quartiles
0.7–1.3): the guess is right where it matters. Wider than 100 m such pixels are flats at about MLLW, so R5 digs them ~1.3 m
too deep. The other way, unsurveyed 100–400 m rivers may be deeper than the guess in mid-channel. Not changed: no evidence for a better number.

## The tolerance (`gate.txt`)
Chart tier only where the DEM stands above the chart's shallow limit. Bed − reference, median / RMSE in m, + = too shallow:
| | n | old (limit) | T (no tolerance) | **0.25 m** | 0.5 m |
|---|---|---|---|---|---|
| withheld surveys | 1,296 | +0.73 / 1.80 | +0.03 / 1.28 | **+0.12 / 1.26** | +0.22 / 1.24 |
| .. rivers | 392 | +0.97 / 2.21 | +0.07 / 1.37 | **+0.16 / 1.36** | +0.31 / 1.34 |
| NOS before 2004, active pixels the rule changed | 13,202 | +0.51 / 1.94 | −0.22 / 1.83 | **+0.03 / 1.83** | +0.16 / 1.83 |

⚠️ Scored with the bed AT the limit inside the tolerance; the code keeps the DEM there, at most 0.25 m higher. 0.25 m was picked after
seeing this table (it is also the bed rules' tidal tolerance). NOS here is a check on shallow water only.

## Test build with the tolerance
Job 65708220 (287 s + 66 s; the chart rasters did not change, the tolerance is in the composer). 220 km² change by > 5 cm against the
live bed (233 without the tolerance), 132 km² of it active; the tolerance raised 21 km² of active bed by a median 0.75 m (`tol_effect.txt`).
Rivers kept their gain (`rivers_built.txt`): flow area below 0 m vs 2.x, Hackensack 40.785–.92 95 % (tightest tenth 242 m², 2.x 239),
Passaic 87 %, Maurice 95 %, Cohansey 83 %, Schuylkill 124 %.

70 km² of active water stays > 0.5 m deeper than 2.x. The largest patches (Pea Patch / upper Delaware Bay, Lewes, Bombay Hook; `pea_patch.txt`)
are places where CUDEM is a flat 0.0 m (no bathymetry) inside a charted 0–1.8 m area: 2.x stood at the area's shallow
edge (−0.8 m), the rule gives its middle (−1.8 m). NOS soundings, where they exist there, read −1.2 to −1.5 m (n 20–267).

## Not done
No SFINCS run, no subgrid tables, no 2026 products with this rule. The tide-only run (65685012) is on the OLD bed.
