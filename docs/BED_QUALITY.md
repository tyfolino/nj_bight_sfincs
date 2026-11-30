# Bed quality — rules, record, fix table, vintage table (revised 2026-11-30)

**Status.** The beds of Model 2.0.1 (`_subgrid_nj2_2012`, `_subgrid_nj2_2026`) and the final2 tables are described
here by the rules that built them; 2.0.2 rebuilds both by one method (decision D1: the final2 channel paints on both
beds, the dune / seawall notch overlay and the lower-only-inside-mapped-water rule on the 2012 bed). Sources: the bed
audit `logs/paper_audit_fable_2026-11-30/a1_beds/` (catalog replay of every entry, `c1_catalog.txt`; area shares at
40,000 points, `c2_tier_shares_*.csv`) and the log READMEs named per row. Model card: [MODEL.md](MODEL.md) §3.

## 1. The rule set (what the paper states)

Each bed starts from one topobathymetric DEM (NOAA CUDEM 1/9″), with the open-coast beach and dune taken from the last
lidar flown before the storm (2012 bed) or the newest lidar (present-day bed), land outside CUDEM from state and national
lidar, and the outer shelf from GMRT. Four corrections follow, each lower-only or raise-only and confined to mapped water
or mapped structures: **(C1)** a lidar water surface is not a bed — wherever the DEM holds the water surface, soundings
replace it, in the order channel survey nearest the target date, then NOAA survey or chart, then an assumed section
(flagged); **(C2)** lakes stand at their pool; **(C3)** bridge decks and pile-supported piers are not ground; **(C4)**
buildings are raised 10 m. Barriers narrower than a cell are weirs, not bed.

**Which survey.** For every source family the 2012 bed takes the survey nearest to — and, where one exists, before —
October 2012; the present-day bed takes the newest; where only one survey exists, both beds share it.

That is 3 base rules (B1 topobathy, B2 beach and dune, B3 gaps) + 4 corrections in place of 47 (2012) / 55 (2026) list
entries, and it is the same bed: the replay reproduces the built bed within 0.5 m at 98.5 % / 98.3 % of points. CUDEM
sets 86.5 % of the 2012 bed's active area; all hand fixes together ~0.1 %, but they are the entries that open or close
flow paths. The rule table with area shares and the named exceptions are in [MODEL.md](MODEL.md) §3. The guard
thresholds inside individual overlays (0.1 … 2.0 m) are build guards, not parameters: state "lower-only, inside mapped
water", not each number.

## 2. What actually governed the fixes

The method written on 2026-11-07 (§5: observations FIND, independent sources FIX, held-out observations JUDGE; "no fix
is made because it improves a score") is the design. **It did not govern most of the fixes**, and the paper must not
claim it did. From the fix table (54 rows: overlays, roughness overlays, structures, the two 2.0.2 additions):

| how the entry was found | rows | examples |
|---|---|---|
| part of a rule before any run (design) | 12 | buildings, modern land, BlueTopo / newest-eHydro (2026), Hudson and Brooklyn carves |
| source-vs-source audits, bed audits, the deck sweep | 16 | unpave, harbour / creek eHydro, Sayreville, Little Egg, the relevance fixes, NBI, eHydro fill, decks |
| eye checks / pickers | 8 | lake pools, piers, deck-site patches, the NJ 36 recut |
| tide gauges (range, M2), then judged on the same gauges | 8 | the river hierarchy v4e, Sluice creek beds, the six final2 paints, channel n |
| Sandy marks | 5 | Keansburg levee (restored), Overpeck dam open, the Monmouth lake fix, Sea Bright seawall, the notch overlay |
| MOTF | 3 | developed-land Manning (×2 beds), Elizabeth / Rahway levees |
| leveed-area / tidal-reach audit | 2 | the dike set, the Cohansey check valve |

Stated honestly:
- **Most fixes predate the method** (unpave, river hierarchy, lakes, decks, NBI, eHydro fill, relevance fixes): found by
  comparing sources, a deck sweep and eye checks, not by observations. Fine, and say so.
- **The river paints after 11-07** (Hackensack, Raritan, Cooper, Big Timber) were found from tide-station ranges and
  judged on the same stations: circular as a test, but not tuning — every value is a chart or survey depth, none was
  fitted, and the silted and central Hackensack variants tied (Σ|ratio − NOAA| 0.758 vs 0.755). Genuinely held out for
  them: the Sandy marks (final2 − base, 2012 bed, waves off: HWM ΔRMSE −0.0000 [−0.0008, +0.0008], median, 50 m, n 163;
  Newark Bay bias −0.034 → +0.010) and the Irene / Dec 2022 gauges for the model as a whole.
- **One value is calibration:** developed-land Manning n 0.04 in NJ (`manning_developed_v4`, catalog "ASSUMED value"),
  found from the Newark MOTF miss and accepted on MOTF CSI (0.771 → 0.779) and the marks (ΔRMSE −0.0033 [−0.0058,
  −0.0014], 1.1.0, n 119). NY / PA / DE keep NLCD n 0.10–0.13 (no buildings burned there). Outside the bed, the
  curve-number AMC factor 1.5 is a stated trade-off between marks and false alarm (1.0.0).
- **The search was one-directional in outcome.** 19 of the 31 overlays on the 2012 bed are lower-only; the waves-off bias
  is −0.19 m. Barriers that were missing came back as weirs (levees, dikes, Sea Bright); no equal effort looked for beds
  that are too LOW.

**How to write it:** "Bed values come from independent sources (surveys, charts, lidar, levee and bridge databases) and
were never fitted. Defects were located by comparing sources and, for the tidal rivers, with tide stations; the Sandy
marks and two further storms are held out for those fixes. One value was calibrated (developed-land Manning n)." With
the fix table as the supplement.

## 3. The fix table

`logs/docs_2026-11-30/bed_fix_table.csv` (written by `make_bed_tables.py` beside it; edit the script, not the CSV). One
row per overlay, roughness overlay, structure and 2.0.2 addition. Columns: key · beds · rule (B1–B3, C1–C4, R roughness,
S structure, **X named exception**) · what was done · how found · independent source · data vintage · assumed? · size ·
Sandy HWM effect (paired; median, 50 m, q ≤ 2, n stated) · tide effect · evidence log.

| rule | rows | measured effect on the Sandy marks, where a pair isolates it |
|---|---|---|
| C1 water | 18 | river hierarchy v4d + v4e + channel n −0.0021 [−0.0089, +0.0029] (n 110); final2 paints −0.0000 (n 163) |
| C2 lakes | 4 | not isolated |
| C3 decks, piers | 7 | decks −0.0010 [−0.0021, −0.0003] (n 110) |
| C4 buildings | 2 | no buildings at all −0.003 [−0.057, +0.039] (n 110) |
| B2 / B3 (modern land, tier-edge trims) | 4 | notch overlay −0.0009 [−0.0043, +0.0021] (n 163) |
| R roughness | 4 | developed n 0.04 −0.0033 [−0.0058, −0.0014] (n 119; calibrated) |
| S structures | 5 | dike set −0.0003; Elizabeth / Rahway +0.0000; Sea Bright −0.0007 |
| X named exceptions | 10 | Hackensack (3), Raritan, Cooper, Big Timber, upper Gowanus (×2 beds), Overpeck open, Cohansey valve |

No entry was adopted on a Sandy-score gain: every isolated effect on the headline is ≤ 0.004 m. Rows marked "not
measured" have no pair that isolates them.

## 4. The vintage table ("circa-2012" and "2020s")

`logs/docs_2026-11-30/bed_vintage_table.csv`. Area: % of the active area each source sets (40,000-point replay);
band: % of ground between −5 and +5 m NAVD88 (2012 bed).

| source family | survey dates | pre / post Sandy | 2012 bed area (band) | 2026 bed area | note |
|---|---|---|---|---|---|
| NOAA CUDEM 1/9″ (compiled 2014–2019) | 61 % of its area pre-Sandy, 36 % 2014 on (inferred) | mixed | 86.5 % (91.0) | 29.8 % | back bays, bay side of barriers, NE NJ land are Nov 2013 – Jun 2014 |
| USACE NCMP topobathy lidar | 2010 | pre | 1.1 % (2.2) | 0.03 % | the 2012 beach and dune |
| modern lidar, 15 projects | 2015–2024 | post | — | 61.5 % | the present-day land |
| NJ 10 ft DEM (`Statewide_10ft_DEM_2021`) | lidar 2014–2019 | post | 7.9 % (3.8) | 0.1 % | inland NJ land, post-Sandy in the 2012 bed |
| USGS 3DEP 1/3″; CoNED (compiled 2015); GMRT | mixed; to 2014; compilation | — | 0.6 % | 0.1 % | GMRT in MSL, no offset |
| USACE eHydro | 2012 bed: nearest Sandy, 2011-10 … 2020-05 (+ 2024 Little Egg); 2026 bed: newest, 2013-06 … 2026-10 | mostly post | 0.5 % (0.6) | 2.0 % | |
| NOAA BlueTopo (class 1–3) | surveys newer than the CUDEM cut-off; 2013+ | post | < 0.01 % | 2.9 % | |
| NOS surveys / charts / dredged areas | 1915, 1934, 1956–1988, 1982, 2014, 2016 | old | ~0.7 % (1.4) with the river hierarchy | ~0.7 % | the same in both beds: neither era |
| assumed beds | — | — | < 0.1 % | < 0.1 % | flagged ASSUMED |
| building footprints | NJDEP ~56 % 2014; USA Structures 2025 + Microsoft | post / present | 2.5 % | 2.6 % | NJ only |
| land cover | NLCD 2012; NLCD 2025 (2026 bed) | — | — | — | roughness and CN |

**Name the beds by what they are:** the 2012 bed is "circa-2012" (pre-Sandy beach, dune and Delaware estuary; post-Sandy
back bays, NE NJ land and inland NJ land); the present-day bed is "present-day (2020s)" (2015–2024 land, 2024–26 channels
where eHydro goes, CUDEM ≤ 2014 under 30 % of the area, 1915–1988 charts in the upper rivers). Its only observational
checks are tides and one storm (Dec 2022). The CUDEM survey dates are inferred (NCEI published no per-pixel metadata for
these tiles; `logs/modern_bed_2026-10-28/cudem_survey_dates.md`).

## 5. The method going forward: observations FIND, independent sources FIX, held-out observations JUDGE

Kept as the design for any further fix, and as the paper's description of the late (tide-led) fixes.

**Why connectivity first.** Two kinds of bed error differ in consequence: wrong depth in water that is already connected
(changes storage and, through constrictions, the tide — rarely who floods) and connectivity (a deck dam, creek plug or
fill that closes a path; a levee, wall or dune smeared away that opens one), which decides whether a neighbourhood
floods at all. A source-vs-source audit cannot rank these (~30,000 flags per bed; its lists reshuffle on every rebuild)
and misses most real blockages, which have no deeper source to compare against (`logs/bed_envelope_2026-11-07/`). Even
the largest miss (Newark, 51.7 km²) was mostly not a blockage (`logs/newark_motf_2026-11-02/`).

**Find.** (A) Sandy, 2012 bed: every MOTF miss and false-alarm region, largest first, in one class of a fixed tree;
high-water-mark residuals mapped beside it. (B) Daily tide, both beds: the model's tide against tide gauges and the
tidal reach VDatum / NWI imply.

| class | test (from the model's own peak and the pixel ground) | meaning |
|---|---|---|
| not simulated | outside the active mask / above a river cut | scope, not bed |
| under a footprint | inside a burned building footprint | scoring artefact (report, don't fix) |
| ground above the water | pixel ground ≥ the nearest modelled peak − 0.15 m | MOTF wider than this water level, or the level is low |
| path never travelled | ground below the water, a path below the water exists | friction / time / route |
| **held behind a crest** | every path crosses a crest above the water | **a blockage: locate it** |
| false alarm: missing barrier | the water entered across a line a levee / wall / dune / gate source puts higher | **an opening: locate it** |
| false alarm: ground too low / MOTF narrow | otherwise | ground or MOTF |

**Fix.** Only what a source independent of the bed documents (survey, chart, NLD, NBI / OSM, lidar of the right era,
the user's eye on imagery), entered as a row of the fix table. Depth in open water: one rule (survey of the right era
deeper than a flat DEM water surface → the survey, lower-only, inside mapped water), not site by site.

**Judge.** Paired, on observations the fix was not chosen from; bed and structure effects on **waves-off** pairs (waves-on
pairs carry a ~0.1–0.2 m NY-bay noise band). Report the tide station a fix was located with separately from those it
was not.

**Priority (user 11-06).** Fix only what opens or blocks a flow path near real Sandy water or an asset; rank by hydraulic
consequence. The audit is a locator and a once-per-freeze sanity sweep, not a to-do list.

## 6. Open

- Upper Hackensack / Raritan: after the final2 paints the tide still reaches only 0.6–1.0 of NOAA's range; bed vs
  friction undiagnosed (one channel-n run would separate them). State the chart-era bed and the deficit.
- A per-pixel **source-index raster** per bed (which entry won): the figure that makes the entry list explainable
  (`c2_tier_shares.py` shows the replay is accurate enough).
- Input manifest with md5 for every file both recipes read (`data/manifests/`, agent D) and the bed builders under git.
- The `z_level` "up" on 235 faces in the final2 lower-only check has no written reading.
- QA is uneven: hand fixes concentrate in NJ; the DE / PA banks were not swept.
