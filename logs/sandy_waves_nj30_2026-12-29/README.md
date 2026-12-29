# Model 3.0 Sandy with waves ON: rain on and rain off (2026-12-29)
User 12-28: the winner of the wave comparison runs the full Sandy, rain on and rain off. Winner: `up-2c4301b6-seeds-swomp-flux-1-gf11` (`../wave_engines_2026-12-28/README.md`, Results). `nj30_bed2012`, 72 h from a cold start, no spin-up file.
- **Arms** (registered in `nj_sfincs/experiments.py`): `p4-premier+river-iv+struct-registry2012` and `p4-premier+rain-off+river-iv+struct-registry2012`. The rain-off one is the official MOTF extent score (user 12-21).
- **Staged and checked** (`stage.py`, `out/stage.log`): against the waves-off run (66005496) every shared input is identical and only the wave keys differ; the rain-off arm also has no rain and no soil files. Against the comparison's staged model everything is identical but 259 wave flags near Cape Henlopen (the redrawn wave area).
- **Job** `run.slurm`: both solves side by side, 32 cores each, then scores. It resumes after a preemption, but a resumed waves-on run is a different run and its soil restarts dry: re-run it then. It leaves a `snapwave.upw` (about 9 GB, rebuildable) in each run folder: delete by hand afterwards.

## How it will be read (written before submitting)
1. **False waves:** no cell above 11 m landward of the forced line in any hourly map (`read.py`). If there are any, name the place and hour before reading a score there.
2. **Marks:** RMSE and bias (median, 50 m, n 163), paired against waves off (0.465 m, -0.216) and against 2.1.0. Expected from the peak-hours cuts: better than waves off, mostly at Monmouth marks 6121-6124.
3. **Gauges:** peak error by water body. Watch the ocean front and inlets that ran high in the cuts: Atlantic City +0.56, Point Pleasant Canal +0.46, Sea Bright +0.34 m.
4. **Extent:** CSI / POD / FAR of the rain-off run, beside `motf_km2_excluded_boxes`.
5. **Limit:** one draw of the random long waves. A second draw (another compiler) moved Sea Bright by up to 0.84 m at one moment (`../gpu_waves_2026-12-28/README.md`), so a single ocean-front value is not a verdict.

## Results (66051577, COMPLETED 12-29 15:02, hal0335, no restart, both outputs WHOLE, 5,813 levee links as predicted)
Solve 9.3 h (rain on) / 8.3 h (rain off) at 32 cores each, side by side.
1. **False waves: none**, in either run (highest in Delaware Bay 6.8 m; highest anywhere 10.6 m at sea, hour 50).
2. **Marks** (RMSE / bias, median, 50 m, n 163): **0.285 / -0.013 m**, waves off 0.465 / -0.216, 2.1.0 0.317 / -0.048.
   - Against waves off -0.180 m [-0.304, -0.058]: real. Against 2.1.0 -0.031 [-0.133, +0.064]: not shown.
   - Without the four Monmouth marks (n 159, `resid.py`): 0.278, waves off 0.377 (-0.10 [-0.20, -0.03]), 2.1.0 0.279. So the lead over 2.1.0 is those four marks.
   - 6121 / 6122 / 6123 / 6124: -0.31 / -0.13 / +0.11 / +0.91 m (2.1.0 -0.34 / -1.95 / -0.04 / -0.02). Water now gets over at 6122 and at 6130 (-2.57 waves off, +0.74 now: too high).
   - New York bays lean worse than 2.1.0 (n 49: 0.351 vs 0.272, +0.079 [-0.022, +0.176]), open coast and back bays lean better; no interval excludes 0.
3. **Gauges, peak error RMSE** (n 47): **0.242 m**, waves off 0.289, 2.1.0 0.214 (difference +0.029 [-0.014, +0.071], bootstrap over gauges).

   | water | n | 3.0 off | 3.0 on | 2.1.0 off | 2.1.0 on |
   |---|---|---|---|---|---|
   | Delaware | 16 | 0.254 | 0.248 | 0.209 | 0.163 |
   | NJ coast + bays | 22 | 0.326 | 0.250 | 0.340 | 0.257 |
   | NY harbor | 9 | 0.246 | 0.213 | 0.191 | 0.175 |

   - **2.1.0's Delaware score leans on false waves** (`cape_may.py`, `out/cape_may.txt`): 1,701 / 3,585 cells above 11 m at hours 49 / 50, up to 15.2 m. They add ~0.2 m at Cape May at the crest and a pulse of up to
     +0.85 m (hourly mean) at Philadelphia at hour 51. 3.0 has neither; its waves add 0.03-0.05 m at Cape May. How 2.1.0 would score without them is not known. 2.0.1 (poster, site) has no pulse at Philadelphia, a smaller bump at Cape May (+0.17 m).
   - The rest of the Delaware gap is there with waves off (Burlington -0.39 vs -0.24): ISSUES A3, open. New York harbor's too (0.246 vs 0.191).
   - High: Atlantic City +0.56 (+0.42 waves off), Point Pleasant Canal +0.47 (+0.07 off), Sea Bright storm-tide sensor +0.36 (-0.67 off). As in the cuts.
4. **Extent, rain off:** CSI 0.820 / POD 0.841 / FAR 0.031, `motf_km2_excluded_boxes` 3,441. 2.1.0 rain off: 0.815 / 0.841 / 0.036, boxes 2,522, so not the same area. Rain on: 0.771 / 0.866 / 0.124, FAR 0.041 for water connected to the sea.
5. **One draw of the random long waves**, so single ocean-front values are not a verdict.
