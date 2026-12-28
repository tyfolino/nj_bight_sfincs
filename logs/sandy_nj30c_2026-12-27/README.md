# Sandy, waves off, `nj30c`, 2026-12-27
**User 12-27: "Im cool with 3 km!"** `nj30` (same mesh and beds) with three changes against `logs/sandy_nj30_2026-12-26/`:
1. The ocean line's shore end at Cape Henlopen moved 3 km down the beach (`mask_shift3000.csv`; 498 cells on, forced 4817 -> 4757). `logs/henlopen_2026-12-27/`, `logs/fable_henlopen_2026-12-27/`.
2. Forced levels interpolated along the ocean line (`logs/boundary_levels_2026-12-27/`). A forcing repair, coast-wide.
3. Fairmount Dam at flow number 1.2 (`logs/fairmount_dam_2026-12-27/`).
Run dir `/scratch/tpj8/sandy_nj30c_2026-12-27/`, nothing registered or frozen. Levee links expected: 5813. The 498 new cells have wave flag 0: set it before any waves-on run.
**Look at:** cape and ring speeds; the currents beside the old jumps (Sandy Hook 7.3, LBI 5.8, Barnegat 5.1 m/s before); the pool against the gauge; Lewes, Cape May, the upper Delaware; anything else that moved.

## Result (65983878, COMPLETED 4 h 42 min, hal0346, no restart, 72 h whole; `sandy_65983878.out`, `after.txt`)
**The boundary and dam repairs work. The scores are slightly worse, because the old false currents pushed extra water into New York harbor.**
- **Boundary currents (`line_scan.py`, every cell within 1 km of the WHOLE forced line, h 18-60):** cells ever above 4 m/s 1008 (`nj30`) -> 34; 2.x 478. Above 5 m/s: 438 -> 0; 2.x 150.
  Cape Henlopen 13.8 -> 1.6 m/s, Sandy Hook N 7.3 -> 3.5, Sandy Hook S 6.3 -> 1.8, LBI 5.8 -> 1.7, Barnegat 5.3 -> 1.7. Left: 4.7 m/s at the Rockaway inlet (-73.9131, 40.5731), above 3 m/s for at most 3 h, same as before; its levels were not changed.
- **Dam:** pool at h 24 / 36 / 48 / 60: 3.27 / 3.35 / 3.73 / 4.32 m, gauge 3.33 / 3.37 / 3.80 / 4.29 (`nj30b` peaked at 5.02). It starts empty and fills by about h 24.
- **Gauge peaks, RMSE (n 47):** 0.289 m; nj30b 0.279, nj30 0.277, run 3 and 2.x 0.276. Mean -0.20 (nj30 -0.18). NY harbor (n 9) 0.220 -> 0.246, Delaware (n 16) 0.235 -> 0.253, NJ coast + bays (n 22) 0.322 -> 0.326. Lewes -0.14 -> -0.23, the same as 2.x.
- **Tide range error (n 37):** 0.085 (nj30 0.087, run 3 0.108, 2.x 0.115); within 10 % at 28 of 37 (25). Sluice Creek further out, 1.40 -> 1.51 of observed; Lewes 1.01, Reedy Point 1.00.
- **Marks (cell levels within 100 m, n 163, not the published score):** RMSE 0.356 (nj30 0.348, 2.x 0.391), mean -0.177 (-0.152).
- **Why the harbor fell 3-5 cm (`harbor.py`, against nj30b):** the forced peak at the harbor mouth did NOT fall, it rose 0.01-0.04 m, yet Lower Bay, Narrows and Battery peak 0.036-0.037 m lower. So the old level steps at Sandy Hook drove extra water in.
  Read from the runs, not isolated: three changes went in together (the cape and the dam are ~200 km away).
- **Not covered:** waves, the 2026 bed, the published mark score and the flood extent.
