# The tide score for the first Sandy run on the rebuilt 3.0 mesh (DRAFT, 2026-12-26)

**BACKGROUND ONLY (12-26): the user prefers a quick look, did any good gauge break. Not a test to pass.** Written before any tide or storm run on `nj30`. The older runs' results were known when it was written.

## The score
> At each permanent gauge, R = modelled / observed range of the main twice-daily tide (M2), in the day before the storm.
> **The score is the mean of |R − 1| over the gauges. 0 is perfect; 0.10 means the range is off by 10 % at a typical gauge.**

| choice | rule | why |
|---|---|---|
| run | Sandy, waves OFF | no wave noise |
| window | hours 13–38 (28 Oct 13:00 – 29 Oct 14:00 UTC), two tides | skips most of the flat start, stops before the main surge |
| fit | mean + straight trend + M2, least squares, same for model and gauge | the trend takes up the slowly rising water; one odd sample cannot set the range, as it can with highest − lowest |
| gaps | model read only at the observed times, nothing filled | filling made Bivalve 1.69 instead of 1.11 |
| gauges | permanent NOAA / USGS gauges with >= 40 samples over >= 12.4 h and an observed range >= 0.2 m: **37** | decided from the observations alone |
| beside it | highest level in the window, model − observed | the audit's second number; reported, not in the score |

Left out by the gauge rule: the storm sensors (put out for the peak, several miss the low waters), Mantoloking (0.10 m) and Point Pleasant Canal
(0.17 m), where a few cm make a huge ratio. Frederica and Sluice Creek stay IN although other summaries drop them: this test is about creeks.

## What it gives on finished runs
Computed from the rounded table in `../creek_mesh_2026-12-23/read_creek.txt` (same fit, same window):

| run | score | within 10 % | |
|---|---|---|---|
| run 3 = `nj3r_bed2012c` | **0.108** | 27 of 37 | **the reference** |
| creek mesh | 0.095 | 26 | Newport and Frederica gain |
| sloping rivers | 0.102 | 27 | Greenwich gains, Sluice Creek flips from too little to too much |
| viscosity factor 1 | 0.133 | 23 | rejected 12-23 because it breaks the Battery; the score sees it |

2.1.0's waves-off run has this fit at 14 gauges only, so it has no score yet.

## How `nj30` will be read
1. **Overall:** score no higher than run 3's 0.108.
2. **No good gauge lost:** none ends more than 0.05 further from 1 than in run 3. (The creek mesh moved untargeted gauges by at most 0.02.)
3. **The four creeks,** named one by one: Newport 0.51, Frederica 0.45, Greenwich 0.65, Sluice Creek 0.69 in run 3. Closer to 1, or explained.

A miss is a flag to explain before the freeze, not an automatic stop: the user decides the freeze.

**Expected, if the two changes simply add up (never run together):** Newport ~0.65, Frederica ~0.65–0.75, Greenwich ~1.0, **Sluice Creek ~1.35, so it will
probably miss line 3**: its assumed bed is now too deep. New Castle should rise from 0.83 to about 1 because its gauge point moved, not because the
model improved, which alone lowers the score by ~0.004.

## What it cannot tell us
- **Absolute accuracy.** One windy day from a flat start; the creeks are still filling (from hour 20 Frederica reads 0.29, not 0.46). The 28-day tide-only run is the
  absolute test (13 of 14 NOAA stations within 0.93–1.01, on the older 2012b bed).
- **Timing.** The lag is not scored (Barnegat Light runs ~43 min early in run 3).
- **Mean level.** High water is ~0.24 m low on average in run 3, a known forcing offset (ISSUES D6); the range does not see it.
- **Creeks without a gauge.** Only a handful of gauges sit up narrow rivers.

## Status of the script
`tide_score.py` is written and compiles. **It has NOT been run**: this session was on a login node and no job was to be submitted. First use = run 3, which must
give 0.108 over 37 gauges (small differences from rounding), with 2.1.0 beside it.
