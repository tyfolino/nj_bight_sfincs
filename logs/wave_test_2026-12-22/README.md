# Wave test at the storm peak on the 3.0 mesh (2026-12-22)

**DECISION (user 2026-12-22): "Submit it"** — one job comparing the current settings, 400 iterations and the other
wave-breaking setting, after `logs/waves_diag_2026-12-22/README.md`.

**Job 65733947** (`test.slurm`, 64 cores, 240 G, 14 h limit), submitted 12-22.

**Question.** Do more iterations, or a breaker height that knows about steepness, stop (a) the wave spike in the Delaware Bay
mouth and (b) the drop in infragravity (IG) height at the wavemaker line at hour 48?

## Setup
Source: the waves-on premier on the OLD 2012b bed (`nj3r_bed2012b/p4-premier+river-iv+struct-registry2012`, job 65680919),
its own engine (miche-2). Two changes from what was proposed to the user:
- **A 36 h spin-up runs first.** The proposal said "from the 10-29 12:00 restart", but the premier's restart files were
  removed when it finished. So the job is ~8 h (estimate), not 3–4.
- **A fourth cut, `null`** (`rhoa` 1.2501). One run per setting cannot be read alone: the rain-off twin lacks the hour-48 spike
  with the same wave settings.

| cut (hours 36–54, one restart file, 16 threads, side by side) | change |
|---|---|
| `asis` | none |
| `null` | `rhoa` 1.2500 → 1.2501: the size of the noise |
| `niter400` | `snapwave_niter` 200 → 400 (the log prints niter / 4) |
| `miche` | `snapwave_nj_miche = 1`: breaker height 0.88/k·tanh(γkh/0.88) instead of γh |

A resumed waves-on run is not its uninterrupted twin (CLAUDE.md §4), so compare the cuts with each other, not with the premier.

## What is already known
- `niter400` on the 2.1.0 mesh over the full storm (`logs/snapwave_niter400_read_2026-12-14/`): a third fewer spike faces, not a
  cure (hm0 max 20.19 m), 23 vs 25 calls at the cap, marks unchanged, gauge RMSE 0.214 → 0.228. That was without the flux form.
- `snapwave_nj_miche` has never been run on a real domain. It also lowers the breaker height of the validated open coast
  (−16 % at 30 m / 14 s, by formula), so a win here still needs an open-coast check.

## What to read (`out/read_cuts.txt`), written before the run
1. Calls at the cap, hours 36–54. In the premier hours 36–49 are all capped.
2. Face-hours with hm0 > 11 m in the Delaware mouth. A setting helps only if it is well below BOTH `asis` and `null`.
3. IG height at the wavemaker line at hour 48 against hours 47 and 50 (premier: 0.37 m against 1.28 and 1.08). If it drops the same way
   in every cut, the iteration cap is not the cause.
4. Cape May and Brandywine Shoal: peak, lowest level, largest 10-minute change.
5. The four Monmouth marks (highest face within 50 m; not the published estimator).

`out/selfcheck.txt` = the script on the finished premier and rain-off twin, hours 47–49: same spike counts as the diagnosis.
⚠️ It also shows the IG height at the line is the SAME in both (1.28 / 0.37 / 0.67 m) although only the premier has the hour-48
spike, so that drop does not look like a chaotic, unconverged answer; reading 3 decides.

## Disk
`/scratch/tpj8/engine_gate/wave_test_2026-12-22/`, ~20 GB (estimate). The inputs are hard links to the premier's. All of it can go
after the read.
