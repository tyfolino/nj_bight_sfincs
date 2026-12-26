# The Delaware wave spike and the hour-48 long-wave drop (2026-12-23)
Started as the agreed "one engine attempt": a steepness ceiling. **Pre-check on saved output (`out/precheck.txt`, `out/spikes_all.txt`): the ceiling would not touch the spike in
the 12-22 baseline cut (11 s waves, ceiling 33 m) nor at hour 47 of the premier or its rain-off twin; it removes most of the premier's hour 48 (3-6 s waves).** So the energy
grows first and the period collapses later; the ceiling can only bound the last stage.

**Two suspects found in the solver** (`snapwave_solver.f90`):
1. *Freeze scale.* A node stops updating (incident AND long waves) once its change is < crit x the largest energy ANYWHERE. Mid-call blow-ups (error up to 29 x) inflate that
   scale. At hour 48 88 % of nodes are frozen by iteration 2, against 74-76 % at hours 44-47 (`freeze_log.py`).
2. *Lagged long-wave source.* `snapwave_iterative_srcig = 0` (default) builds the long-wave source from the PREVIOUS call, an hour old here.

**Bench** (`bench2.slurm`, `list2.txt`): start at hour 47 from the level the baseline's wave solver used, two calls (47, 48). Not the original trajectory: call 47 has no earlier call to
take its long-wave source from. So first question: does `b_m4` show the hour-48 drop at all?
Reading rules, written before any result:
- `b_m4` must equal `b_m2` (switches off = same engine), else stop.
- Baseline to beat, line median long-wave height at hour 48 off Monmouth: 0.31 m in the original cut; hours 47 / 50 are 1.39 / 1.30.
- A switch "fixes the drop" if hour 48 comes out >= 1.0 m; the freeze scale is the cause if `ref1` or `ref2` does it, the lag if `iter` does it. If the base replay does not drop, the bench cannot decide.
- The trace lines give where the blow-ups start, how deep, which period, and wind input against propagation.

## Runs
- 65789265, 65789476: all failed in staging (my `inp_set` call was wrong; not smoke-tested). No solver ran. Half-made link folders stay in the scratch folder; runs go to `r2/`.
- 65790525 (`out/smoke.txt`): staging and engine OK, stopped by its own 7-minute limit inside the first call. **Trace, call 47, switches off:** the largest energy cycles with period 3
  iterations among the same few nodes of the Delaware channel (21-45 m deep; 3 -> 15 -> 4.5 m, period 6 <-> 11-14 s) and never settles; at those moments the domain maximum is 1.4-2.1e6
  against 6.06e4 in the quiet iterations, so the freeze scale is 4-35 x too large. Wind input and turning are small there; the change comes in with the arriving energy.
- 65790846 (`list2.txt`, all eight finished; `out/bench2_65790846_*.out`, `read_bench.py` -> `out/read_bench.txt`).

## Result (2026-12-23)
`b_m4` = `b_m2` byte for byte in every float field: with the switches off the test engine is the premier's engine.
| replay | long waves at the line off Monmouth, h47 / h48 (m) | Delaware faces > 11 m, h47 / h48 | max h48 (m) |
|---|---|---|---|
| base | 0.19 / 0.22 | 6,660 / 0 | 6.7 |
| freezeref 1 | 0.19 / 0.22 | 6,780 / 7,709 | 28.3 |
| freezeref 2 | 0.19 / 0.22 | 6,780 / 15,896 | 18.9 |
| steepcap | 0.19 / 0.22 | 5,776 / 7,669 | 21.7 |
| steepcap + freezeref 2 | 0.19 / 0.22 | 4,890 / 0 | 9.6 |
| iterative source | 1.22 / 0.98 | 6,917 / 0 | 6.9 |
| iterative source + freezeref 2 | **1.61 / 1.69** | 6,854 / 3,031 | 17.8 |
| (original cut, for scale) | 1.39 / 0.31 | 0 / 1,686 | 17.3 |

**Long waves.** The source is proportional to sqrt(long-wave energy of the PREVIOUS call), so with the default setting long waves build up over several hourly calls, and anything that breaks the chain
shows an hour later. Computed inside the call they are there at once. By the rule written before (hour 48 >= 1.0 m): iterative + freezeref 2 passes, iterative alone just misses (0.98) and still falls from
hour 47, freezeref alone does nothing HERE. ⚠️ But the base replay has no history, so it shows no "drop", only absence: by the same rules the bench cannot say what broke the chain at hour 48 in the
original, nor clear freezeref alone. That needs a cut with history (from the kept 10-29 12:00 restart).
⚠️ Iterative + freezeref 2 also gives MORE long wave at hour 47 than the original (1.61 against 1.39 m), and long waves here already read high against the literature (FINDINGS): it would move every
ocean shore, not only Monmouth. It is not a repair of one hour.

**Spike: NOT fixed by any switch, the steepness ceiling included.** In every replay the domain maximum still swings by a factor 7-40 in the last 15 iterations; whether the output holds a spike depends
on which phase iteration 50 stops in (base and freezeref differ only in when nodes freeze, and give 0 / 7,709 / 15,896 faces at hour 48). The agreed one attempt at a ceiling has failed.
Not tried: the damping already in the engine (`snapwave_nj_relax`, upstream uses 0.25), which is the usual cure for a solver that cycles.
