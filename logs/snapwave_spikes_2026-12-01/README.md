# SnapWave short-period spikes (2026-12-01)

Why SnapWave produces hm0 of 10–38 m at tp 1.1–1.6 s in sheltered deep channels, and a switchable fix.
- [CODE.md](CODE.md) — code reading (no steepness limit `Hmx = γh`; cold start at the 1 s floor; saturating sink; force
  from the spike). [PHYSICS.md](PHYSICS.md) — physics, literature, upstream.
- [PATCH.md](PATCH.md) — the nj-miche-2 patch (6 switches, defaults = production), builds, test plan T0–T8, upstream
  issue draft (HOLD until T1–T3 are read).
- [T1_flux_pump.md](T1_flux_pump.md) — data-only test of the audit's "flux pump" (B1): not passed, not falsified.
- **Queued: job 64635812 `sw_t0t3`** ([t0t3.slurm](t0t3.slurm), md5 guard `t0t3_expected.md5`), held by
  `--dependency=after:64604376:64604378` until every paper task has started (user 12-01). Three 18 h solves of the 2.1.0
  2012-bed rain-off premier in `/scratch/tpj8/engine_gate/snapwave_t0t3_2026-12-01/`: production, miche-2 all-off (**T0**,
  must be bit-identical), miche-2 `snapwave_nj_fluxform = 1` (**T3**, do the hour 15–18 spikes go?). Results →
  `t0t3/` (`T0_compare.txt`, `T3_compare.txt`, `T3_spikes.txt` from [t3_spikes.py](t3_spikes.py)).
- Other helpers: `floor_census.py`, `lagged_sink.py` and their `.txt`.
