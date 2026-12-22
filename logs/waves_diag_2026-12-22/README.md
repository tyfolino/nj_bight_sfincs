# Why the 3.0 waves-on Sandy run scores worse than 2.1.0 (2026-12-22)

Runs: job 65680919 on `nj3r_bed2012b` (premier, rain-off twin, waves-off) vs 2.1.0's premier and its waves-off twin
on `nj2w_bed2012_final`. Read-only diagnosis; no solver run. Marks: median estimator, 50 m, n 163.

## Answer

**The spikes explain the gauge gap, not the mark gap. The mark gap is seven to nine marks, and most of it is
waves that no longer top the Monmouth beach berm, at the hour the wave solver does worst.**

| what | share of the mark gap (squared error) | gauge gap |
|---|---|---|
| A. The hour-48 wave-height spike in the Delaware Bay mouth | 5 % (3 marks; RMSE 0.374 → 0.371 without it) | nearly all: gauge RMSE 0.337 → 0.185 without it (2.1.0: 0.152, its null copies 0.160–0.176) |
| B. Lost wave overtopping at 4 Monmouth marks (6121, 6124, 6123, 6122) | 78 %, of which mark 6121 alone 62 % | none |
| C. Keansburg 6154 + 6155 (not waves; known) | 26 % | none |
| D. Newark Bay + rivers (old chart rule) | 4 % | small |
| the other 138 marks | 3.0 slightly BETTER: 0.276 vs 0.287 m, 68 better / 70 worse | |

(Shares add to more than 100 % because other marks improved: Breezy Point 6398 −9 %, 6130 −8 %.)
Paired gap: all marks +0.057 [+0.000, +0.138]; without 6121 +0.023 [−0.006, +0.058]; without A + B + C
−0.007 [−0.026, +0.012]. So there is no broad waves-on loss in 3.0.

**Smallest next step:** one job, three 18 h cuts (hours 36–54, from the 10-29 12:00 restart) of the 2012b premier,
side by side: as is / `snapwave_niter = 400` / `snapwave_nj_miche = 1`. About 3–4 h on 64 cores. Read: wave height
in the Delaware mouth at hours 46–49, the Cape May and Brandywine series, IG height at the wavemaker line at hour 48,
and the level at 6121 / 6124. That tells whether the iteration cap is behind both problems before the 2012c premier
is spent on the same setup.

## Evidence (measured)

1. **Split of the per-mark difference** (`per_mark4.py`, `decompose.py`; self-check RMSEs 0.3740 / 0.3167 / 0.4747 /
   0.4726 vs published 0.3772 / 0.3167 / 0.4751 / 0.4725). Per mark, 3.0 − 2.1.0 waves-on = the waves-off difference +
   the difference in what waves add. Median wave part +0.013 m, median waves-off part −0.016 m; |wave part| > 0.1 m at
   20 marks, |waves-off part| > 0.1 m at 13. Order-dependent RMSE split: waves-off part +0.002 to +0.021, wave part
   +0.037 to +0.056.
2. **Mark 6121** (flagged "runup", obs 4.18 m): waves add 2.01 m in 2.1.0 and 0.00 m in 3.0 (level 3.83 → 2.14 m).
   The same mark carried 62 % of the gammax-1.0 loss in FINDINGS §64 (e). 6124 (a lake behind the berm): waves add
   2.25 m in 2.1.0, 1.33 m in 3.0. Cross-shore strips: `south_coast.txt`.
3. **It is not the engine patch.** The mask + flux run on the 2.x mesh (retired; its per-mark table
   `logs/snapwave_score_2026-12-17/out/pair_maskflux_vs_v210_marks.csv`) keeps 6121 (−0.335 vs −0.343 m) and
   6124 (−0.078 vs −0.022).
4. **IG wave height at the wavemaker line collapses at hour 48, the peak-surge hour, and more so in 3.0**
   (`ig_line.txt`, 1,581 line points): median 0.37 m in 3.0 and 0.69 m in 2.1.0, against 1.2–1.4 m in both at hours
   44–47 and 50–51; Monmouth 0.31 vs 0.72 m. Hour 49: 0.67 vs 0.78. The incident wave height is the same in both
   (4.30 vs 4.27 m) and the boundary forcing is smooth through hour 48 (`bnd_h48.txt`). The twin has the same IG
   values as the premier.
5. **The solver is at its iteration cap all through the storm in 3.0** (`calls.txt`): 43 of 73 calls not converged
   (twin 40; 2.1.0 25). Hours 36–49 are all capped in 3.0 with last errors 0.5–4; 2.1.0 is capped too but with
   errors ~0.1 until hour 46.
6. **The spikes** (`spikes.txt`; hm0 above 11 m, i.e. above the largest boundary wave): all in the deep channel of
   the Delaware Bay mouth, 24–49 m deep, on uniform 50 m cells (no size change within 1.5 km of the worst face),
   3–14 km inside the wave-area edge and 5–22 km from the nearest boundary point, with the period collapsed to 2–8 s
   (forcing 15 s). Faces: 198 at hour 46, 6,449 at 47, 11,726 at 48, 9 at 49, 1,669 at 71. The twin has hour 47
   (6,870 faces) and 71 but NOT hour 48. 2.1.0 has the same spike in the same channel at hours 49–50 (1,701 and
   3,585 faces, to 15.2 m): it is not new in 3.0 and the flux form does not remove it here. What 3.0 did remove: 2.1.0's spike at the
   Sandy Hook–Rockaway entrance (hours 15 and 46, to 18.4 m, 100 m from its wave-area edge) and the Highlands
   start-up flood (mark 6140: +0.38 → −0.04 m).
7. **Only hour 48 moved the water much** (`his_series.txt`, `reach.txt`). Wave force at the worst faces ~750–1,100
   at hour 48 against 1–45 in every other spike hour of any of the three runs (period 3.6 s vs 6 s). In the next 80 minutes Cape May goes
   1.25 → 3.23 → −0.60 m and Brandywine Shoal 0.87 → −2.79 m; the twin and the waves-off run pass smoothly through
   1.2–1.5 m. Peak level premier − twin above 0.25 m over 380 km² of open water, above 1 m over 168 km², in the
   bay mouth and lower bay. Marks touched: 6075 (+0.56 m), 6067 (+0.23), 6068 (+0.09).
8. **Gauges** (`gauges.txt`, 65 peak-error keys): RMSE 0.298 (3.0) vs 0.234 (2.1.0); without NOAA Cape May 0.242
   vs 0.236. The published 47-gauge key: premier 0.337, twin 0.185, 2.1.0 0.152.
9. **South_coast is not a spike effect.** The spike ADDS water, in Delaware Bay; the south_coast marks are in
   Monmouth County and LOSE water.

## Inferred, not measured

- That the hour-48 IG collapse is why the berm is no longer topped. It fits (same hour, same coast, half the IG), but
  3.0 also has 25 m land cells where 2.1.0 had 50 m behind the dune at 6121, which keeps the crest higher (4.1–4.5 m
  against 3.5–3.8 m lowest-pixel bed). The two causes are not separated.
- That the IG collapse comes from the iteration cap. The call is capped and the forcing is smooth, but no run with
  more iterations exists on this mesh.
- That the hour-48 spike was triggered by rain (the twin lacks it). More likely a chaotic difference: the same spike
  moves between hours from run to run.

## Not established

- When each mark's peak happened: the peak-level map is stored in 6 h blocks (146 of 163 marks peak in hours 48–54),
  so "within an hour of a spike" cannot be read. The premier − twin contrast was used instead. The twin is not
  spike-free: its hour-47 spike already lowers Cape May and Brandywine by 0.1–0.4 m against the waves-off run.
- Whether the bay differences under ~0.1 m (upper bay +0.06, NJ back bays) are real; STATUS says not resolved.
  Three harbour marks differ premier vs twin by 0.2–0.3 m (6343, 6105, 6371); the twin has its own harbour spike at
  hours 50–51 (6.4 m), not chased.
- Whether `snapwave_nj_miche` cures the Delaware spike; it has never been run on a full domain.
- 6052 (Absecon, waves add 0.60 m vs 0.17 in 2.1.0, 2 % of the gap): not explained.

## Files

Order: `per_mark4.py` → `decompose.py` → `spikes.py 15,46,47,48,49,50,51,71` (writes `cache/geom_*.npz`, ~600 MB,
deleted after use: rebuild takes ~1 min) → `reach.py` → `attribute.py`; `gauges.py`, `his_series.py <station…>`,
`south_coast.py <mark…>`, `ig_line.py <hours…>` (the last three lines of `ig_line.txt`, labelled "twin", are the same
script with the rain-off twin in place of the premier), `calls.py`, `bnd_h48.py`. All need `NJ_DOMAIN` set only for
`per_mark4.py`. Each runs in under 2 minutes on a compute node; the map reads take up to ~3 G.
