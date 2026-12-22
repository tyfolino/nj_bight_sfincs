# Why four creek gauges have too little tide in 3.0 (2026-12-22, read-only trace)

**No sill. The channel bed is an ASSUMED shallow depth over many km, so friction eats the tide.** `trace.py` → `routes.txt`, `route_*.csv`
(calm day 2012-10-16 of the tide-only run on bed 2012b; bed / sills of 2012c on the same mesh). Column `area0` is not reliable (route steps over cell corners): do not use.

| gauge | where the low water is lost | bed there |
|---|---|---|
| Greenwich (Cohansey) | upper 6 km: low −1.16 m at km 6.4, −0.11 at the gauge | measured −5…−8 m up to km 6.4 (468636, 4355456), then −1.89 (chart band) / −2.19 (R5: MLLW − 1.2) |
| Sluice Creek | upper 10 km: −1.26 → −0.13 | −2.26 everywhere (R5) |
| Murderkill Frederica | 0.65 m in the last ~150 m at the mouth (465600, 4323290), the rest over 13 km | −2.09 (R5) / −1.79 (chart band) |
| Christina Newport | lower 5 km loses little; −0.65 → −0.11 in the upper 5 km | −2.6…−3.3 (chart); in 2012b also ~−0.83 crests at km 0.7–1.8, gone in 2012c |

2.x had the Cohansey deeper (gauge face −4.6 m): its bed sloped from the last measured section (3.5 m below MLLW) to 1.2 m at the head of tide
(`logs/cohansey_fix_2026-10-23/`). 3.0's R5 steps straight to 1.2 m, and the 12-22 chart rule put −1.89 where R5 had −2.19 (range 0.93 → 0.83 m; Newport improved 0.75 → 0.88).

**It does not hurt Sandy's peaks:** waves-off peak error 3.0 (run 3) vs 2.x: Greenwich −0.07 / −0.36, Newport −0.17 / −0.38, Frederica +0.12 / −0.10,
Sluice +0.11 / −0.40 m. It does matter for calm high tides (Greenwich high water 0.84 m against 1.24 at the river mouth that day), so for tide / SLR maps.

**Wider than four creeks** (Fable review 12-22, `logs/fable_review_2026-12-22/REPORT.md` B1): 225 km² of always-wet tidal water has < 0.8 of the open-water
range before the storm (2012c); R5 bed is 107 km² of it, ~104 km² in channels wider than 50 m. A taper from the last measured section (my first
idea) helps only rivers with a measured lower reach, so the proposal is a depth by WIDTH.

**Which depth?** The review's 1.8 / 2.9 m are MID-channel depths; R5 paints bank to bank. `section_depth.py`, the rectangle that passes the same flow, undredged
surveyed channels, median (p25–p75) below MLLW: 100–200 m wide **1.5** (0.9–2.8), 200–400 m **1.7** (0.7–3.2), > 400 m **2.6** (1.4–4.2). No usable
tiles under 100 m: keep 1.2. The spread is large, so it is a class median, not a prediction for one river.

**How 2.x did it** (user question 12-22; `logs/refreeze_2026-10-05/bed_hierarchy/README.md`, `logs/cohansey_fix_2026-10-23/`): 39 hand-listed reaches. Survey → real CUDEM →
chart / NOS / crowd soundings → else a SLOPE from the last measured section mean to 1.2 m below MLLW at the head of tide (1.2 m = a floor, not the whole river), on a
SHAPED section, d = d_c (1 − (1 − ξ)^1.5), so the middle is 1.67 × the mean. 36.8 of 56.6 painted km² was that slope guess. 3.0's R5 kept only the 1.2 m,
flat bank to bank; R4 lowers sills between two measured points but does nothing upstream of the last one.

Pre-storm range / observed, 3.0 (2012c) | 2.x final: Greenwich 0.67 | 1.08, Newport 0.63 | 0.71, Frederica 0.60 | 0.67, Sluice 0.59 | 0.27, Burlington 0.95 | 1.02, Philadelphia
0.95 | 1.00, Wilmington 0.97 | 0.99. Gauges below 0.8: 7 | 8. So 2.x was clearly better at Greenwich (slightly over, and early) and a little better on the Delaware, not everywhere.

**PROPOSED, not adopted, not tested (replaces the flat width classes):** the 2.x rule, applied to every mapped tidal river instead of a list: slope from the last measured
depth to the floor at the head of tide, 2.x's shaped section. Test two floors side by side on the frozen mesh, calm tide, against the gauges: (a) 1.2 m, as 2.x;
(b) by width, 1.2 / 1.5 / 1.7 / 2.6 m.

## Upper Delaware peaks (12-22, second pass; no run)
Waves-off Sandy peaks at Philadelphia → Newbold are 0.08–0.14 m below 2.x.
- **Where the gap opens** (`delaware_buffer.txt`): none up to ~km 40 (the profile starts near Delaware City), then −0.03 at km 40, −0.13 at km 55–60
  (Philadelphia), about −0.1 to Newbold.
- **Not the channel:** 3.0's flow area and conveyance at 0 m are equal or larger in every 2.5 km (`delaware_section.txt`; +3–6 % at Philadelphia). Roughness is
  0.020 in both; storage between 0 and 2 m is within a few % on most of the river.
- **Waterfront buffer:** in the 6 h cuts it changes nothing at Philadelphia and below; Burlington and Newbold move +0.04 m on average, but the maxima go
  −0.02 / +0.04 and the river is still spinning up. Not evidence either way.
- **Open.** The gap starts where the waterfront sloshing is worst, which fits energy lost at the 25 / 50 m jumps but is not shown. Re-read on the final Sandy run.
