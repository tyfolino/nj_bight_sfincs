# Sandy, waves off, `nj30b` = nj30 + 16 closed Cape Henlopen boundary cells + Fairmount Dam, 2026-12-27
**User 12-27: "Boundary fix and dam".** Same storm, mesh, beds and settings as `logs/sandy_nj30_2026-12-26/`; two changes only (`logs/henlopen_2026-12-27/`, `logs/fairmount_dam_2026-12-27/`).
Run dir `/scratch/tpj8/sandy_nj30b_2026-12-27/`, outside `experiments/`: nothing registered or frozen; the rebuild's own mesh files are untouched. Fingerprint: `fingerprint.txt`. Levee links expected: 5813.
🔴 The 16-cell fix failed here (8.0 m/s at the cape, h 25): this run is read for the DAM; its Lewes and lower-bay levels are not final.
**Look at:** the jet gone through the storm (`flow.py`: 2.x stays under 3.2 m/s); the pool above the dam against the USGS gauge; Lewes, Philadelphia, Burlington, Newbold; anything else that moved.

## Result (COMPLETED 4 h 10 min, hal0292, not a halk node, no restart; 72 h read; `sandy_65964285.out`)
- **Overall the same as `nj30`:** gauge peak RMSE 0.279 m (nj30 0.277, n 47); tide range error 0.084 (0.087, n 37), within 10 % at 28 of 37 (25); marks 0.348 (0.348, cell levels within 100 m, n 163).
- **Dam:** the tide no longer passes it; the pool peaks 0.7 m too high because the weir passes too little (`logs/fairmount_dam_2026-12-27/README.md`). Philadelphia, Burlington, Newbold peaks 0.01-0.02 m lower than nj30.
- **Cape:** 10.9 m/s at h 48. The 16-cell fix is dropped.
