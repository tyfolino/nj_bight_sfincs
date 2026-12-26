# Storm test: long waves built inside the call, and solver damping (2026-12-23)
**Job 65793320** (array 1-3, 12 h limit). User 12-23: "Submit it." Follows `logs/steepness_cap_2026-12-23/README.md`. Test engine miche-4 (switches off = the premier's engine, checked byte for byte); production engine untouched.

Hours 36-54 of the 2012b waves-on premier, from the kept restart file (10-29 12:00, `wave_test_2026-12-22/spin`), 16 threads each, so WITH wave history from hour 36 on.
| cut | change |
|---|---|
| `asis` (exists, 12-22) | none |
| `relax` | `snapwave_nj_relax = 0.25` (upstream's value) |
| `iterref` | `snapwave_iterative_srcig = 1`, `snapwave_nj_freezeref = 2` |
| `iterref_relax` | all three |
All three print the trace. The first call of every cut (hour 36) starts without a previous call, `asis` too.

## How it will be read (written before submitting)
1. **Spike fixed** = in the calls of hours 44-50 the domain's largest energy no longer cycles (last 15 iterations within a factor 1.5; now 7-40) AND no Delaware face > 11 m in any hour. A cut without a
   spike but still cycling is luck, not a fix (the 12-22 null did that).
2. **Long waves fixed** = line median off Monmouth at hour 48 >= 1.0 m and no dip below both neighbours by > 0.2 m (asis: 1.39 / 0.31 / 0.81 at hours 47 / 48 / 49).
3. **Which is the smaller change:** if `relax` alone meets 1 and 2, prefer it; the long-wave formula then stays the default one.
4. **Side effects**, against `asis`: long waves on the whole line at hours 44-47 and 50-51 (before / after the dip) should move < 10 %; more means a coast-wide change that needs the full-storm score and the
   open-coast check before any adoption. Peak at each gauge: report every |change| > 0.05 m.
5. Sea-side peak in front of 6121 (asis 3.86 m, pass 3.88 m; 2.1.0 4.12 m): does the water get over? Report, do not tune to it.
6. Cost: SnapWave seconds per call against asis.
One storm window on the old 2012b bed: enough to choose or drop a candidate, not to adopt one.

## Result (read 12-24; `read_storm.txt`, `levels.txt`): no cut may be adopted; the long waves are explained, the spike is not cured
All three finished without a restart. Hours count from 10-28 00:00.
| rule | asis | relax | iterref | iterref_relax |
|---|---|---|---|---|
| 1 Delaware mouth faces > 11 m, by hour | 1,686 (h48) | 7,142 (h48), 1,833 (h49) | 6,864 (h47), 8,007 (h49) | 178 (h46), 11,602 (h47), 10,062 (h50) |
| 1 highest wave | 17 m | 24 m | 26 m | 23 m |
| 1 still cycling, hours 44-50 (factor, last 15 iterations; pass <= 1.5) | no trace | 5-56 (h50 settles) | 4-21 | 5-117 |
| 2 long waves off Monmouth at hours 47 / 48 / 49 (pass >= 1.0 at 48, no dip) | 1.39 / 0.31 / 0.81 | 1.43 / 0.31 / 0.81 | **1.61 / 1.69 / 1.79** | **1.61 / 1.69 / 1.79** |
| 4 long waves, whole line, hours 44-47 and 50-51 against asis | - | 0 to +2 % | +6 to +13 %, +41 %, +10 % | same |
| 5 water in front of 6121 (pass 3.88 m) | 3.86 | 3.90 | **4.30, gets over** | **4.30, gets over** |
| 6 time in the wave solver | 3,141 s | 5,840 s | 9,423 s | 11,327 s |
- **Rule 1 FAILS everywhere, and worse than asis.** Damping does not stop the cycling, not even with the long-wave change.
- **Rule 2 passes with the long-wave source built inside the call:** the hour-48 drop comes from taking it from the PREVIOUS hourly call. Median wet level within 50 m of 6121 goes 2.95 -> 3.62 m (observed 4.18), 6124 2.52 -> 3.58 (3.20: now above).
  The +41 % at hour 50 is mostly asis still recovering from its drop; +13 % at hour 47 is not. So it is a coast-wide change (rule 4), not a local one.
- **New harm:** `iterref` also makes a spike in the New York Bight at hour 50 (1,579 faces, up to 15 m): South Amboy +0.96, Keansburg +0.93, Battery +0.54 m. `iterref_relax` lifts Bivalve by 4.87 and Sluice Creek by 2.03 m near hours 41-44.
- Both wave fixes would have to come together: without a cure for the spike the long-wave change cannot be scored.
One storm window, old 2012b bed. Read by `read_storm.py` and `logs/dune_marks_2026-12-23/levels.py` (its asis gives the known 3.86 m).
