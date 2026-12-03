# SnapWave short-period spikes (2026-12-01)

Why SnapWave produces hm0 of 10–38 m at tp 1.1–1.6 s in sheltered deep channels, and a switchable fix.
- [CODE.md](CODE.md) — code reading (no steepness limit `Hmx = γh`; cold start at the 1 s floor; saturating sink; force
  from the spike). [PHYSICS.md](PHYSICS.md) — physics, literature, upstream.
- [PATCH.md](PATCH.md) — the nj-miche-2 patch (6 switches, defaults = production), builds, test plan T0–T8, upstream
  issue draft (HOLD until T1–T3 are read).
- [T1_flux_pump.md](T1_flux_pump.md) — data-only test of the audit's "flux pump" (B1): not passed, not falsified.
- **RESULT (job 64635812 COMPLETED 12-02 00:44, hal0302; read 12-02):** **T0 STRICT** — miche-2 all-off is
  bit-identical to production on every field (zs, zsmax, hm0, tp, hm0ig, wavdir), 19 / 19 SnapWave calls, same
  iteration counts. **T3 FAIL as a no-op test, partial fix as a cure** — `snapwave_nj_fluxform = 1` cuts faces ever
  steeper than 0.14 with hm0 > 1 m from 26,705 to 3,267 (−88 %; 1,453 in both), hm0 max 20.24 → 7.33 m; zs differs up
  to 5.8 m at single faces (p90 0.02 m); wall 2,467 → 2,890 s (+17 %). PATCH.md's bar (B1 holds if the count drops to
  ~0) is met only in part. Next: the niter-400 read, then pick the fix (STATUS PICK UP).
- **Was queued: job 64635812 `sw_t0t3`** ([t0t3.slurm](t0t3.slurm), md5 guard `t0t3_expected.md5`), held by
  `--dependency=after:64604376:64604378` until every paper task has started (user 12-01). Three 18 h solves of the 2.1.0
  2012-bed rain-off premier in `/scratch/tpj8/engine_gate/snapwave_t0t3_2026-12-01/`: production, miche-2 all-off (**T0**,
  must be bit-identical), miche-2 `snapwave_nj_fluxform = 1` (**T3**, do the hour 15–18 spikes go?). Results →
  `t0t3/` (`T0_compare.txt`, `T3_compare.txt`, `T3_spikes.txt` from [t3_spikes.py](t3_spikes.py)).
- Other helpers: `floor_census.py`, `lagged_sink.py` and their `.txt`.
