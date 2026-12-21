# Where are nj3r run 1's extra MOTF false alarms? (2026-12-21)

Side check (user 12-21: MOTF is surge-only, read extent on RAIN-OFF runs; nj3r's rain-off twin comes with the
waves-on premier). `fa_where.py` via `fa_where.slurm`, job 65679570 (hal0408, 15 min, 108 GB). Both runs rain-on,
waves-off: nj3r_bed2012 run 1 vs nj2w_bed2012_final twin. `result.json`, `fa_disc_density.png`.

| km² | nj3r | nj2w |
|---|---|---|
| scored land | 8,310 | 4,870 |
| hits / misses | — | 1,141 / 238 |
| FA sea-connected | 32.7 | 29.6 |
| FA disconnected, on ground BOTH score | 63.0 | 53.7 |
| FA disconnected, on ground only this run scores | 52.8 | 2.5 |

Read: ~46 % of nj3r's disconnected FA (52.8 km²) is on ground 2.0 never simulated (inland south-Jersey catchments,
ground median 15.8 m, rain ponds 0.15–0.6 m deep: Maurice / Cohansey / Great Egg uplands, −75.2…−74.7, 39.4–39.6).
On shared ground nj3r has +9 km² more (63.0 vs 53.7; same depth / ground medians), half of it where 2.0 was
wet too. Not an extent verdict: the fair one is the rain-off pair.
