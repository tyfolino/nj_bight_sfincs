# Model 3.0: known issues and possible fixes

**PLAN approved (user 2026-12-22):** tests → one rebuild → independent review → freeze (user) → Sandy. Edit in place; delete a row when it closes (its fact goes
to FINDINGS). "Same in 2.x" = not caused by 3.0. Errors are model − observed, m. Sandy waves-off = run 3 (`nj3r_bed2012c`), waves-on = the
older 2012b bed; mark RMSE = median, 50 m, n 163: waves off 0.475 (2.x 0.473), waves on 0.377 (2.1.0 0.317).

## A. Changes the Sandy result

| # | issue | size | possible fix | state |
|---|---|---|---|---|
| A1 | ✅ **CURED 12-29** by the newer engine + our flux fix (0 cells > 11 m, `logs/sandy_waves_nj30_2026-12-29/`). Was: **Wave spike in the Delaware Bay mouth at the peak hour**: 13–20 m waves in 25–45 m of water, period 3–12 s depending on the run. 2.1.0 has it too. **Cause seen 12-23:** the solver cycles over a few channel cells (3 → 15 → 4.5 m every 3 iterations) and never settles, so a spike appears or not depending on where the last iteration stops | Cape May +1.43; gauge RMSE 0.337, 0.185 without it (2.1.0 0.152); also upsets the river up to Newbold (A3) | Tried, none cures it: `miche`, 400 iterations, new breaking formulas, the steepness ceiling in the final cap (12-23, `logs/steepness_cap_2026-12-23/`). The solver's own damping (`snapwave_nj_relax` 0.25) FAILS too (12-24, `logs/wave_storm_2026-12-23/`): still cycling, spikes larger | open, no candidate left; user's call: state it, or end the wave area at the bay mouth |
| A2 | ✅ **Water tops the beach again 12-29** (−0.31 / −0.13 / +0.11 / +0.91 m; 6124 now too high; one random wave draw). Was: **Waves no longer top the beach at 4 Monmouth marks** (6121–6124) | 78 % of the waves-on mark gap, 6121 alone 62 % | **Mostly not the dune (12-23, `logs/dune_marks_2026-12-23/`):** the land is the same in both beds (pass at 6121 3.94 / 3.95 m on the pixels; 3.88 in 3.0's cells, 3.78 in 2.1.0's). The water peak in front is lower: 3.86 against 4.12 m, 2 cm short of getting over. Long waves off Monmouth drop at hour 48 (1.39 → 0.31 m; on the 2.x mesh too). Suspects: their source comes from the previous hourly call; the cycling of A1 makes cells count as finished too early. ⚠️ The fix raises long waves on the whole coast **Cause shown (12-24, `logs/wave_storm_2026-12-23/`):** building the long-wave source inside the call removes the drop (0.31 → 1.69 m) and the water gets over at 6121 (4.30 m), but coast-wide long waves rise and the spike gets worse | not adoptable before A1 is cured |
| A3 | **Upper Delaware peaks low** (Philadelphia → Newbold) | waves off 0.08–0.14 below 2.x (Newbold −0.36 vs −0.26); waves on 0.24–0.42 below 2.1.0, of which the twin without the hour-48 spike recovers 0.09–0.26 | Waves-on part: A1. Waves-off part opens at Philadelphia (km 40–57) and is NOT channel size, roughness or storage (`logs/creek_sills_2026-12-22/README.md`); energy lost to the waterfront sloshing (C1) fits, not shown | open; re-read 12-29: waves on, Philadelphia −0.33, Burlington −0.38, Newbold −0.37 (waves off the same). Part of 2.1.0's lead was a false-wave pulse |
| A4 | Atlantic City too high | +0.42 (2.x +0.44) | none: the NACCS forcing is +0.43 high 3 km away | state it |
| A5 | Keansburg marks 6154 / 6155; Monmouth lakes 6121 / 6122 | known, single marks | none by rule; already flagged | state it |

## B. Changes tides and sea-level-rise maps, hardly Sandy's peak

| # | issue | size | possible fix | state |
|---|---|---|---|---|
| B1 | **Narrow and unsurveyed tidal rivers damped** | 225 km² of tidal water with < 80 % of its range; Greenwich 0.67 of observed (2.x 1.08), Newport 0.63 (0.71), Frederica 0.60 (0.67), Sluice Creek 0.59 (0.27) | Two causes. (a) Assumed beds too shallow: 2.x's sloping channel as a rule (`--r5-mode slope`; ties with `slope_width` in 65743696 and is simpler). M2 range score: Greenwich 0.63 → 0.99, Sluice Creek 0.69 → 1.35 (too much); Newport and Frederica do not respond. (b) C6 | `slope` IN the rebuild (user 12-23; built 12-24, 65818123); watch Sluice Creek (too much tide), South Amboy noise, the time step |
| B2 | **Dammed lakes treated as tidal** | 610 lakes, 10.3 km² (Union Lake: water +8.1, bed −0.2) | tidal only if its surveyed level ≤ MHHW + 0.25 m. **Coded, takes effect at the next lake build** | user said yes 12-22 |
| B3 | Bridges could dam the deepened rivers: rule R7 lowers a deck only to the bed BEFORE the river rule | would appear with B1 | R7 reads the final channel. Coded with B1 | with B1 |
| B4 | Lakes and creeks outside the river map kept at a flat 0.0 m | 15.3 km² | partly B2; the rest needs mapping | state it |
| B5 | Banks or roads above low water that hold creeks back | 45 km² behind 8,042 links; 82 % by area is marsh, dike or road | none by rule: mostly real, some unmapped culverts | state it |
| B6 | Barnegat Light 0.74, Waretown 0.65 of the observed range | same in 2.x at the Light; Waretown 0.75 | Waretown: untraced, check it on B1's test | open |

## C. Mesh

| # | issue | size | possible fix | state |
|---|---|---|---|---|
| C1 | **Water sloshes where 25 m cells stop at the waterfront** | 0.90 % of steady water; Burlington 0.41, Great Kills 0.19 | 100 m buffer, bed −20…+1 m (tested untrimmed: 0.12 %). Without it, `nuviscfac` 1 leaves 0.25 % (limit 0.2), so the buffer stays (12-23) | adopted, not meshed |
| C2 | Streaky 25 m patches along the coast | 284 loose patches; looks only | smoothed band | adopted, not meshed |
| C3 | **The mesh rules read a bed from before the chart fix** | `bed25`, Step 1 arrays of 12-20 | rebuild in order: beds → `bed25` + Step 1 → refinement → mesh → tables. The frozen area also used a cached bed from earlier on 12-20 (area +30 / −2.4 km² of 15,764 when re-run on the current bed) | in the rebuild script (`logs/rebuild_nj30_2026-12-22/`) |
| C4 | Small holes of 50 m cells inside 25 m areas | 2,317 pockets, 18.7 km² | fill pockets under 4 ha; cosmetic | optional |
| C5 | Straight 6 km edge of the coastal band across bays | 96 km of edge | none needed; cosmetic | state it |
| C6 | **The engine multiplies viscosity by 100 at every change of cell size** (`nuviscfac`, default), and our 25 m creek rule switches on and off along the same creek | 3,685 switches along tidal channel; with factor 1, first 13 h, Newport's range 0.54 → 0.77 m, Frederica's high water 0.36 → 0.47 m (observed 0.66) | 25 m cells wherever a named channel's 1 km median width is < 100 m: 226 switches (desk count), +0.9 % cells. **Works (12-23): Newport 0.51 → 0.67, Frederica 0.45 → 0.75, no other gauge worse by > 0.02.** Newport's rest is untraced. Changing the factor is out (12-23): over 38 h it helps (Newport 0.51 → 0.65, Frederica 0.45 → 0.67) but breaks the Battery (0.91 → 2.39) | IN the rebuild (user 12-23; built 12-24, 65818123) |
| C7 | **False jet at Cape Henlopen** (−75.0898, 38.8025): up to 13.8 m/s into the bay all the time, water 3–4 m low in its core | ~0.07 km²; shifts Lewes by up to 0.08 m; also on nj3r, not in 2.x | cause found 12-27: the forced line runs up the beach. Close its 16 cells above −8 m: jet gone in a 6 h bay test (`logs/henlopen_2026-12-27/`). Mask only: same mesh, new fingerprint | 🔴 **the 16-cell fix FAILS in the storm run (8 m/s)**; moving the line's shore end down the beach works on the storm cut (1.5 km 2.6, 3 km 2.4 m/s; 2.x 3.9), mask only; **3 km (user 12-27)**, run `nj30c`: **works in the full run (1.6 m/s)**. Related: jumps up to 0.10 m in the forced level at ~10 places, also in 2.x: levels now interpolated along the line (`logs/boundary_levels_2026-12-27/`), same run; currents there fell too (Sandy Hook 7.3 → 3.5 m/s). **CLOSED 12-28: mask and levels are in the registered `nj30`** |
| C8 | **Fairmount Dam missing**: tide ran ~10 km up the Schuylkill (−75.1835, 39.9675); pool −0.5 to 2.6 m in Sandy against 3.29–4.29 m at the gauge | same on nj3r; 2.x stopped at the dam | one weir line at 3.07 m NAVD88 from the USGS gauge (`logs/fairmount_dam_2026-12-27/`); seals on the mesh | **ADOPTED (user 12-27)**; the storm run 65964285 keeps the tide out, but the pool peaks 0.7 m too high: coefficient 0.6 → 1.2, within 0.03 m of the USGS rating on a cut; **in `nj30c` the pool peaks at 4.32 m, gauge 4.29**. Left for the freeze: the structure registry row |
| C9 | **Creek mouths on the Delaware too deep**: the sloping-river rule starts in the main channel (Chester, Pennypack, Ridley, Crum) | ~80 km of channel < 50 m wide given > 4 m | start each profile where the creek leaves the river; bed tables only | open (review 12-26) |
| C10 | Riverbank State Park (Manhattan) at +0.67 m on the 2012 bed, +19 m on the 2026 bed | 0.086 km² of false flood; feeds nothing | dry-land box or the later lidar there; bed tables only | open (review 12-26) |
| C11 | Chart rule digs a canal above Trenton from +17 to −3.2 m | 0.11 km², isolated pits, no effect on Sandy | skip chart cells above ~+5 m; bed tables only | open (review 12-26) |

## D. Set-up and scoring

| # | issue | possible fix | state |
|---|---|---|---|
| D1 | New Castle's gauge point sits on a bank cell that cannot drain (reads 1.33 of a 1.57 m tide; peak unaffected). The Battery's cell was fixed by the 2012c bed | New Castle moved 160 m for `nj30` (`logs/gauge_points_2026-12-22/`) | coded; re-check on the new mesh |
| D2 | Rain ponds inland count as false flooding (52.8 km² on ground 2.x never had) | read flood extent on rain-off runs only | decided 12-21 |
| D3 | First 3 h: rivers fill from a flat start, 10 % of water noisy | skip in scoring; storm peaks unaffected | state it |
| D4 | Hereford Inlet partly filled by lidar (643 vs 1,789 m² in 2.x) | none needed: the tide behind it is right | state it |
| D5 | Upper Hackensack, Raritan: beds from 1915–1988 charts | no newer public survey found | state it |
| D6 | Low water before the storm 0.1–0.3 m too low; Delaware mouth low water | NACCS forcing, same in 2.x | state it |
| D7 | Tide-map scripts not ready for the rotated grid (the 2026-bed domain is registered, 12-28) | `core.north_up_grid` | later |

## Suggested order (one rebuild)
1. Read the storm test (A1, A2; the creek mesh test is read). 2. Desk check of the upper Delaware (A3). 3. The creek and river rules are picked (12-23). 4. ONE rebuild, built 12-24 (65818123, all checks pass): B1–B3,
C1–C3, C6, D1, C4 if wanted. 5. The 6 h slosh check, then freeze. 6. Sandy once, waves off and on, on the frozen model.

## When 3.0 is frozen (user 2026-12-22)
**The gauges are the test**; the marks are reported beside them.
1. **Tide, waves off, before the storm:** the range at every gauge that is good today stays as good; the damped creeks improve or are explained.
   This is the test of channels and depths, with no wave noise in it.
2. **Sandy's peak, waves on:** the coast and back-bay gauges, where waves are needed, at least as good as 2.1.0; the Delaware and the harbour no worse
   than waves off, with no impossible waves in Delaware Bay.
3. **Marks:** waves off level with 2.x (within about 0.01 m); any remaining waves-on gap comes from a few named marks we can explain (A2).

**Order for the wave fix (user 2026-12-22, updated 12-23):** steps 1 (`miche`) and 2 (the steepness limit in the final height cap) are done and failed. Now: one storm test of the damping and of
long waves built inside the call (user 12-23, 65793320): both read 12-24, neither cures the spike. Left: state it, or look at ending the wave area at the Delaware Bay mouth (what Cape May loses is unchecked).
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
