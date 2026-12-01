# First read of the 2.1.0 paper runs (2026-12-01)

The read itself is [READ_sandy.md](READ_sandy.md) (2.1.0 premier vs 2.0.1 vs null; pairs, gauges, hm0 spikes). Scripts:
`pair_read.py`, `run_pairs_serial.sh`, `gauge_compare.py`, `p26_rows.py`, `hm0_spikes.py`; outputs `*.txt` / `*.csv`.
Ran on a holder allocation (64624958, cancelled by the user when done). Summary in `docs/STATUS.md` ("Read + decisions
12-01"). The remaining lanes (64604376_2/_3, the SLR array 64604378) are read when they finish.
