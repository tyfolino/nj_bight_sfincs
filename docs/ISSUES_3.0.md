# Model 3.0: known issues and possible fixes

**PLAN approved (user 2026-12-22):** wave test and river test → one rebuild → independent review → freeze (user) → Sandy. Edit in place; delete a row when it closes (its fact goes
to FINDINGS). "Same in 2.x" = not caused by 3.0. Errors are model − observed, m. Sandy waves-off = run 3 (`nj3r_bed2012c`), waves-on = the
older 2012b bed; mark RMSE = median, 50 m, n 163: waves off 0.475 (2.x 0.473), waves on 0.377 (2.1.0 0.317).

## A. Changes the Sandy result

| # | issue | size | possible fix | state |
|---|---|---|---|---|
| A1 | **Wave spike in the Delaware Bay mouth at the peak hour**: ~16 m waves of ~6 s in ~40 m of water, far too steep to be real. The breaking rule limits height by depth only, so it never acts there. SnapWave stops at its iteration cap in 43 of 73 calls (25 in 2.1.0). 2.1.0 has a smaller spike | Cape May +1.43; gauge RMSE 0.337, 0.185 without it (2.1.0 0.152); also upsets the river up to Newbold (A3) | (a) steepness-limited breaking (`miche`), the direct fix; (b) 400 iterations: both in 65733947. (c) If neither: the same steepness limit in the solver's final height cap, one attempt, then state it | test queued |
| A2 | **Waves no longer top the beach at 4 Monmouth marks** (6121–6124) | 78 % of the waves-on mark gap, 6121 alone 62 % | Two suspects, not separated: long waves at the shore drop at hour 48 (A1's test reads it); the 25 m dune is 0.6 m higher than 2.x's 50 m one. If it is the dune: state it, do not tune | test queued |
| A3 | **Upper Delaware peaks low** (Philadelphia → Newbold) | waves off 0.08–0.14 below 2.x (Newbold −0.36 vs −0.26); waves on 0.24–0.42 below 2.1.0, of which the twin without the hour-48 spike recovers 0.09–0.26 | Waves-on part: A1. Waves-off part opens at Philadelphia (km 40–57) and is NOT channel size, roughness or storage (`logs/creek_sills_2026-12-22/README.md`); energy lost to the waterfront sloshing (C1) fits, not shown | open; re-read on the final Sandy run |
| A4 | Atlantic City too high | +0.42 (2.x +0.44) | none: the NACCS forcing is +0.43 high 3 km away | state it |
| A5 | Keansburg marks 6154 / 6155; Monmouth lakes 6121 / 6122 | known, single marks | none by rule; already flagged | state it |

## B. Changes tides and sea-level-rise maps, hardly Sandy's peak

| # | issue | size | possible fix | state |
|---|---|---|---|---|
| B1 | **Unsurveyed tidal rivers too shallow**: flat 1.2 m below low tide, or the middle of a chart's depth range taken as a depth (most of the Cohansey) | 225 km² of tidal water with < 80 % of its range; Greenwich 0.67 of observed (2.x 1.08), Newport 0.63 (0.71), Frederica 0.60 (0.67), Sluice Creek 0.59 (0.27) | 2.x's sloping, rounded channel as a rule for every tidal river; floor 1.2 m or by width. **Coded, off by default (`--r5-mode slope` / `slope_width`); small-area build checked** | tide test 65743696 queued |
| B2 | **Dammed lakes treated as tidal** | 610 lakes, 10.3 km² (Union Lake: water +8.1, bed −0.2) | tidal only if its surveyed level ≤ MHHW + 0.25 m. **Coded, takes effect at the next lake build** | user said yes 12-22 |
| B3 | Bridges could dam the deepened rivers: rule R7 lowers a deck only to the bed BEFORE the river rule | would appear with B1 | R7 reads the final channel. Coded with B1 | with B1 |
| B4 | Lakes and creeks outside the river map kept at a flat 0.0 m | 15.3 km² | partly B2; the rest needs mapping | state it |
| B5 | Banks or roads above low water that hold creeks back | 45 km² behind 8,042 links; 82 % by area is marsh, dike or road | none by rule: mostly real, some unmapped culverts | state it |
| B6 | Barnegat Light 0.74, Waretown 0.65 of the observed range | same in 2.x at the Light; Waretown 0.75 | Waretown: untraced, check it on B1's test | open |

## C. Mesh

| # | issue | size | possible fix | state |
|---|---|---|---|---|
| C1 | **Water sloshes where 25 m cells stop at the waterfront** | 0.90 % of steady water; Burlington 0.41, Great Kills 0.19 | 100 m buffer, bed −20…+1 m (tested untrimmed: 0.12 %) | adopted, not meshed |
| C2 | Streaky 25 m patches along the coast | 284 loose patches; looks only | smoothed band | adopted, not meshed |
| C3 | **The mesh rules read a bed from before the chart fix** | `bed25`, Step 1 arrays of 12-20 | rebuild in order: beds → `bed25` + Step 1 → refinement → mesh → tables. The frozen area also used a cached bed from earlier on 12-20 (area +30 / −2.4 km² of 15,764 when re-run on the current bed) | in the rebuild script (`logs/rebuild_nj30_2026-12-22/`) |
| C4 | Small holes of 50 m cells inside 25 m areas | 2,317 pockets, 18.7 km² | fill pockets under 4 ha; cosmetic | optional |
| C5 | Straight 6 km edge of the coastal band across bays | 96 km of edge | none needed; cosmetic | state it |

## D. Set-up and scoring

| # | issue | possible fix | state |
|---|---|---|---|
| D1 | New Castle's gauge point sits on a bank cell that cannot drain (reads 1.33 of a 1.57 m tide; peak unaffected). The Battery's cell was fixed by the 2012c bed | New Castle moved 160 m for `nj30` (`logs/gauge_points_2026-12-22/`) | coded; re-check on the new mesh |
| D2 | Rain ponds inland count as false flooding (52.8 km² on ground 2.x never had) | read flood extent on rain-off runs only | decided 12-21 |
| D3 | First 3 h: rivers fill from a flat start, 10 % of water noisy | skip in scoring; storm peaks unaffected | state it |
| D4 | Hereford Inlet partly filled by lidar (643 vs 1,789 m² in 2.x) | none needed: the tide behind it is right | state it |
| D5 | Upper Hackensack, Raritan: beds from 1915–1988 charts | no newer public survey found | state it |
| D6 | Low water before the storm 0.1–0.3 m too low; Delaware mouth low water | NACCS forcing, same in 2.x | state it |
| D7 | No 2026-bed domain; tide-map scripts not ready for the rotated grid | after the freeze | later |

## Suggested order (one rebuild)
1. Read the wave test (A1, A2). 2. Desk check of the upper Delaware (A3). 3. River tide test on the current mesh (B1, with B2 and B3). 4. ONE rebuild: B1–B3,
C1–C3, D1, C4 if wanted. 5. The 6 h slosh check, then freeze. 6. Sandy once, waves off and on, on the frozen model.

## When 3.0 is frozen (user 2026-12-22)
**The gauges are the test**; the marks are reported beside them.
1. **Tide, waves off, before the storm:** the range at every gauge that is good today stays as good; the damped creeks improve or are explained.
   This is the test of channels and depths, with no wave noise in it.
2. **Sandy's peak, waves on:** the coast and back-bay gauges, where waves are needed, at least as good as 2.1.0; the Delaware and the harbour no worse
   than waves off, with no impossible waves in Delaware Bay.
3. **Marks:** waves off level with 2.x (within about 0.01 m); any remaining waves-on gap comes from a few named marks we can explain (A2, the dune).

**Order for the wave fix (user 2026-12-22):** (1) the steepness limit (`miche`) if 65733947 supports it; (2) else one attempt at the same limit in the
solver's final height cap; (3) else look at ending the wave area at the Delaware Bay mouth (what Cape May loses is unchecked).
**Upstream (read 12-22):** 15–20 m spikes are reported on draft PR #465 (comment of 12-17, the 5.2 M-face case); no issue or PR was found that
proposes a steepness limit. The steepness formula sits commented out for ordinary waves in `snapwave_solver.f90` on `main` and on
`Enh/stable_snapwave_version` (2c4301b6), but is used for IG waves; their only guard is `gammax` x depth. They are reworking SnapWave's stability now
(draft PR #465). On our 2.x mesh their stock build made larger spikes than ours (`logs/engine_upstream_2026-12-21/README.md` §7c).

Gauge peak error now, RMSE in m, 47 protocol gauges (`logs/waves_diag_2026-12-22/gauge_groups.py`):
| water | n | 3.0 waves off | 3.0 waves on | on, twin without the spike | 2.1 off | 2.1 on |
|---|---|---|---|---|---|---|
| NJ coast + back bays | 22 | 0.327 | 0.205 | 0.242 | 0.340 | 0.257 |
| Delaware | 16 | 0.224 | **0.412** | 0.208 | 0.209 | 0.163 |
| NY harbor / Raritan | 9 | 0.216 | 0.187 | 0.188 | 0.191 | 0.175 |

Waves are needed on the coast and in the back bays; the damage is one event at the Delaware mouth.
