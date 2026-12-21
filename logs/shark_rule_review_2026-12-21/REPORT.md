# Which bed rule should fix the Shark River throat? Independent review (2026-12-21)

Read-only review. Evidence read: `logs/shark_river_2026-12-21/`, `logs/inlet_throats_2026-12-21/` (README, scripts,
`f2_pixels_*.npz`, `abfix.csv`, `gauge_metrics.txt`), `logs/bed_rules_2026-12-20/README.md`,
`logs/fable_audit_bedrules_2026-12-20/REPORT.md` + `recheck/RECHECK.md`, `logs/grid_rules_2026-12-19/bed/REPORT.md`,
`nj_sfincs/bedrules.py`, `scripts/build_bed_rules.py`. Own numbers: `c_variants.py` → `c_variants.csv`,
`throat_window.py` (both here; seconds each, north-up products, CUDEM through `rasterio.sample`).

**The C / D follow-up arrived while I was writing** (`logs/inlet_throats_2026-12-21/` README "Follow-up: rules C and
D", `cd_fix.py`, `cd_pixels.csv`, `cd_throats.csv`, `cd_suspicious.csv`). I read it and its numbers are used below.
It did not test a thresholded C, which is my top choice.

## Recommendation

1. **Top choice — C-T: "the deeper of the two, eHydro only, with a 2 m threshold".** On the shoreface the topobathy
   lidar stays the bed, except where a USACE hydrographic survey (eHydro) lies more than 2 m below it; there the
   survey is the bed. Charts (ENC, BlueTopo) stay blocked exactly as F2 left them.
2. **Runner-up — E: one dated exceptions-table row** (Shark River Inlet throat: survey `NJ_10_SRI_20150902_CS`
   replaces NCMP 2010, reason "lidar returned the water surface"). Zero side effects and already accepted by the
   user, but it repairs one site and protects nothing else.

Either way, add the two checks at the bottom. They matter more than the choice between 1 and 2: this failure was
predicted in the design, a check for it was specified, and the check was never run on the 2012 bed.

**Methods sentence (C-T):** *"On the open-ocean shoreface the bed is the most recent topobathymetric lidar, except
where a USACE hydrographic survey lies more than 2 m below it; such a gap marks a lidar return from the water surface
rather than the bed (the known failure of green lidar in deep or turbid water), and the survey is used."*

**Cost (2012 bed / 2026 bed; from the inlet campaign's own pixel table, not a composer run):**

| | 2012 | 2026 |
|---|---|---|
| Shark River throat taken from the survey | all 0.012 km² (every pixel is > 5 m deeper; p90 −5.05 m) | not needed (already open) |
| Shark throat area below 0 m NAVD88 | 1.6 → **369 m²** (= option B's number; 2.0 bed 355) | 375 (unchanged) |
| beach face changed (the Sea Bright–Manasquan beach-fill survey) | **0.003 km²** | **0.024 km²** |
| channel edges changed (Sandy Hook Ch., Rockaway, Barnegat outer, Coney Is.) | 0.050 km², mean −7.8 m | 0.031 km², mean −9.4 m |
| new data / new parameters | none / one (2 m) | |

Threshold sensitivity, beach face changed: 1 m → 0.042 / 0.109 km²; 2 m → 0.003 / 0.024; 3 m → 0.000 / 0.006.
Shark is fully fixed at any of them. Not verified: the 369 m² is `abfix.py`'s B figure, which C-T equals at Shark
because every blocked pixel passes the threshold; nobody has run C-T through `compose_products`.

**Strongest objection:** *"You put a 2015 (post-Sandy) survey into a pre-Sandy bed, over a 2010 (pre-Sandy) lidar."*
**Answer:** the 2010 lidar did not measure that bed, so nothing pre-Sandy is displaced. Across the full 190 m of the
throat it reads a flat 0.0 to +0.25 m NAVD88 (+0.8 m at the bridge end) with a spread of 0.03–0.17 m, wall to wall (`throat_window.py`): that is
a water surface. Three independent things say the throat was open in October 2012: (a) the USGS gauge inside
(01407770) had a 1.54 m tide against 1.56 m in the ocean in the two days before landfall, and the plugged bed gives
0.28 m; (b) the 2015 and 2026 surveys agree in the throat (−7.0 / −6.8, −6.8 / −6.1, −10.5 / −10.5 m), so this
jettied, dredged section is stable; (c) CUDEM, a third source, has −3.6 to −4.6 m there. And the bed's own date rule
already takes the nearest later survey for 157 of 166 channel areas; this is not a new kind of borrowing.

## Why not the others

| option | principle | fixes Shark (A0, m²) | side effect, measured | generalises? | reviewer's attack |
|---|---|---|---|---|---|
| **A** survey wins inside federal channel polygons | "a maintained channel is the survey's ground" | 192 with the ENC stand-in (half); NCF itself not on disk, **unverified** | none known | only where a polygon exists and is drawn right; a new layer that can silently miss | "why does a polygon's edge decide data quality?" |
| **A′** channel surveys exempt, beach-fill survey not | survey type | 369 | none (beach strip untouched) | yes, wherever eHydro exists | "one survey excluded by name" — a hand pick inside a rule |
| **B** eHydro exempt everywhere | "a survey beats lidar" | 369 | repaints 0.62 km² of pre-Sandy beach with a **2021** survey (mean abs change 0.47 m); 2026: 2.34 km², 0.47 m | yes | "a 2021 beach in a 2012 bed" |
| **C as worded** deeper of lidar and **any** survey | lidar only errs shallow | 406 | **undoes F2**: changes 7.3 km² (2012) / 9.3 km² (2026), 1.6 km² by more than 2 m, 6.8 km² of it from ENC band floors (follow-up's measurement; my own count agrees: 6.8 km², 2.7 km² of it ground the lidar puts above 0 m NAVD88) | yes, too far | "a chart band's shallowest depth is not a sounding" |
| **C_noENC** (follow-up): eHydro + BlueTopo, no threshold | lidar only errs shallow | 369 | 0.58 km² (2012), 87 % of it post-Sandy surveys, 0.41 km² the 2021 beach-fill survey at −0.5 m median; 3.3 km² (2026) | yes | "the minimum of two noisy surfaces is biased deep"; and the 2021 beach in a 2012 bed |
| **C-T** (top) | a gap > 2 m is a failed return, not change | 369 | 0.003 / 0.024 km² of beach | yes; silent where no survey exists | "why 2 m?" → the two populations do not overlap (beach p10 −0.9 m; throat p90 −5.1 m) |
| **D_open100** sea polygon opened by a 100 m disk | "an arm of the sea under 200 m wide is not open coast" | 408 | 0.139 km² (2012) / 0.111 km² (2026); only 0.026 / 0.007 km² of that is inlet or channel, the rest is coastline corners handed to CUDEM and ENC (median −0.56 m, p10 −2.4, p90 +0.83) | only inlets narrower than 200 m | "why 100 m?"; "you test the polygon's width, not the data" |
| **E** one table row | honesty about one bad patch | 369 | none | no | "how do you know it is the only one?" → needs the checks below |

Why C-T over A′, which has the same effect today and which the user turned down: A′ decides by the survey's *name*,
C-T by what the two measurements *say*. C-T needs no list of which surveys are "channel" surveys, keeps the pre-Sandy
beach by itself, and will do the right thing with a survey nobody has classified yet.

Why C-T over E: same result at Shark, plus it catches the same failure anywhere a survey exists, on any future bed
(the 2026 bed is open today only because no modern lidar happens to hold data in the throat). E is the right
fallback if a threshold in the rule is unwelcome.

**One C-T side effect to look at once:** the 0.024 km² strip on the edge of the Sandy Hook tip, where 2017–2022
lidar reads about +1 m and the channel survey −13 m. A spit edge beside a 13 m channel can be either. It changes the
Hook-tip section by +2 %. Under B and A′ the same strip changes too.

### D, as measured (sea polygon opened by a disk of radius r)
- **It works at Shark and it is small.** r = 100 m: 408 m² (2.0 bed 355), 0.14 km² changed on the 2012 bed, no
  other throat moves by more than 7 %. No new data. I agree with the follow-up on those numbers.
- **Is r defensible? Only weakly.** (a) It is set by one site: 50 m gives 306 m² (the last ~40 m inside the jetty
  tips stays lidar), 100 m gives 408, 150 m gives 414. Shark is the only place where the choice matters, so there is
  nothing to validate it against. (b) What it costs grows with r while what it fixes does not: 0.058 → 0.139 →
  0.234 km² changed for r = 50 / 100 / 150. (c) At r = 100 m, 81 % of the changed area (0.113 of 0.139 km²) is not
  an inlet at all: it is corners and pockets of the coastline (Sea Bright, Corson, Townsends, the Delaware side)
  where pre-Sandy 2010 lidar is swapped for CUDEM, a post-Sandy compilation, or dug by ENC; 0.019 km² of it by more
  than 2 m. That is an era swap nobody chose. (d) It tests the width of a map polygon, not the measurement. A
  surface return in an inlet wider than 200 m (Barnegat, Absecon, Great Egg) is not caught.
- Compared with C-T on the 2012 bed: C-T changes 0.065 km², 0.062 of it throat or channel; D_open100 changes
  0.139 km², 0.026 of it throat or channel.
- **A more defensible line, if D is wanted, was not among the four the follow-up tried:** the **COLREGS demarcation
  lines (33 CFR part 80)**, the published legal boundary between inland waters and the sea. § 80.501(a) reads "A
  line drawn across the seaward extremity of Shark River Inlet" (checked today on law.cornell.edu). The plug starts
  at the jetty tips, so that line would exclude all of it, with no radius to choose. Not verified: the geometry
  (NOAA's layer is not on disk) and § 80.502 for the inlets south of Barnegat.
- D at any line stops using topobathy lidar below high water landward of it, including the 2017–2022 lidar that is
  the best picture of the unjettied inlets' shoals in the 2026 bed.
- So D_open100 is a fair third choice: acceptable, measured, but resting on a tuned geometric proxy. It is not a
  substitute for a rule about what to do when lidar and a survey disagree.

## Was the F2 fix right?
- **Right for ENC and BlueTopo.** A chart band's shallowest depth and a compiled surface should not dig a beach the
  lidar measured. Keep that.
- **Too broad for eHydro.** The audit's only eHydro evidence was one row, "Belmar / Avon, 0.31 km², eHydro + ENC",
  which mixed this inlet throat, the beach-fill survey and ENC. The audit said so itself ("if eHydro in inlets
  should still win over lidar, say so in the rule and exempt only eHydro"); the exemption was not taken up.
- **The real gap is the missing check.** The 12-19 design said R2's shoreface rule was to be "checked by the unpave
  printout" (lidar won, in water, more than 1 m above a CUDEM bed below −1 m; "should be ~0 after R2"), and listed a
  tide-range check as "the first number to read". Neither ran on the 2012 bed. I ran the unpave test at the throat:
  it flags the plug wall to wall (22–37 of 23–38 water pixels per transect). The audit's hand version (2026 bed
  only, +3 m) found 2.1 km² and read it as shoal change.
- The existing test `test_soundings_never_act_where_r2_painted` uses an eHydro value 3.5 m below the lidar; under
  C-T that case flips, so the test must be rewritten (a chart tier, or a gap under 2 m), not deleted.

## Hereford and the three river gauges
- **Hereford is a different thing and no option here should try to "fix" it.** Its lidar is textured (−1.5 to
  −2.5 m, spread 0.3–1.1 m), flown 2017–2022, in an unjettied inlet that migrates: it reads as real shoals, not a
  water surface. The tide behind it is right (1.22 vs 1.21 m observed). It is a vintage question for the 2012 bed
  (a post-Sandy shoal), which the vintage table should state. It also shows why the plain "lidar above CUDEM" test
  cannot be a rule: it flags Hereford as loudly as Shark.
- **Greenwich (1.24 obs / 0.93), Christina at Newport (1.41 / 0.76), Sluice Creek (1.06 / 0.62)** are river and
  creek reaches. R2's shoreface zone is the sea polygon only, so F2 never acts there and none of A–E changes them.
  They belong to R4 / R5 (assumed sections, the 2 km anchor gap). Their bearing on this choice: do not stretch the
  Shark rule into rivers, and they are what the second check below would also list.

## Checks to add (warn, never gate)
1. **Inlet throat section, per bed, at build time.** For each inlet axis (the 17 in
   `logs/inlet_throats_2026-12-21/inlets.py` are a start), print the smallest area below 0 m NAVD88 in the composed
   bed beside the same number from an independent bed (the deeper of eHydro and CUDEM). Flag a ratio under 0.5.
   Shark today: 1.6 / ~360 = 0.004. Hereford: 643 / 1,789 = 0.36, flagged for one look, which is correct.
2. **Tide-range ratio at every gauge, per run.** `tide_mod_range / tide_obs_range` is already in `metrics.csv`;
   print the gauges under 0.7. Today's list would be Shark River 0.18, Murderkill at Frederica 0.52, Christina at
   Newport 0.54, Sluice Creek 0.58, Waretown 0.64 (the last four are also low or similar in the 2.0 twin). This is the independent source: it needs no bed product at all.
3. **The owed unpave printout, with a flatness column** (spread of the lidar within the flagged patch). Shark:
   0.03–0.17 m at +0.1 m NAVD88; Hereford 0.3–1.1 m. Two sites only, so a column to read, not a threshold.
4. **A unit test for the rule itself:** lidar +0.1 / eHydro −7 in water → −7; lidar −1.8 / eHydro −2.3 → −1.8;
   lidar +0.5 / ENC −3 → +0.5.

## What I did not do
No composer run, no model run, no rebuild. C-T's numbers come from `f2_pixels_<date>.npz` (topobathy-lidar pixels in
mapped water, 9 m² each) and from `abfix.csv`. The modelled tide after the fix is inferred from the 2.0 twin, whose
throat matches the survey (1.53 m against 1.54 observed).
