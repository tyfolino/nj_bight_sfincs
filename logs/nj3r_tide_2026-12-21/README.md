# Model 3.0 tide-only boundary, head start (2026-12-21)

The calm-tide (no storm) water-level boundary for `nj3r_bed2012`, offset 0, built so that registering the tide-only arm
is a small step. Nothing was registered, staged or submitted. No tracked file was edited.

## Built

| file | md5 |
|---|---|
| `/scratch/tpj8/nj_bight_sfincs_data/modern_2026/derived/tide/nj3r/sfincs_netbndbzsbzifile_tide_noaacuts_nj3r_p000.nc` | `33aae3410b86095bdd4ed0514d123cba` |

- Script `make_tide_nj3r.py` (log `make_tide_nj3r.log`, summary `make_tide_nj3r.json`). A re-run is a no-op ("exists and
  matches: kept"). Tables: `points_246.csv` (every point: arm, chainage along the sea line, EC2015 M2, VDatum offset, a
  least-squares M2/S2/N2/K1/O1/M4 fit of the written series), `new_point_neighbours.csv`.
- The format is nj2's: `zs(time, stations)` float64, `x`, `y`, `stations`, `spatial_ref`. Time is minutes since
  2012-10-12 00:00, every 15 min, to 11-13 00:00 (3,073 steps). `x` / `y` / `stations` / `spatial_ref` come from the
  STAGED nj3r boundary (`experiments/nj3r_bed2012/p4-nowaves+river-iv+struct-registry2012/sfincs_netbndbzsbzifile.nc`).
  `calm.install_tide_boundary` needs them array-equal, and they are.
- Columns:
  - **244 shared points:** nj2's "boundary B" p000 (`nj2_noaacuts/…_noaacuts_nj2_p000.nc`, md5 `3935d95b`). That is
    EC2015 at the 215 sea points and NOAA at the 16 Hell Gate + 13 Hudson cut points. It is also the source of the
    paper's 0 ft rung. The columns are copied and asserted array-equal. The paper's netCDF4 copy in
    `data/nj2_design/tide_slr_2026-11-30/` has identical values.
  - **2 new points:** EC2015 (37 constituents + 10 inferred minors, no Sa/Ssa) + VDatum LMSL→NAVD88 from the offline
    grids. The code path is make_tide_nj2.py's, with `locate` / `infer` / `grid_offsets` copied verbatim. **Checked
    first:** re-run at all 246 points, it reproduces nj2's EC2015 p000 at the 215 shared sea points to 1.1e-15 m.
- zs −1.210 … +1.169 m, no NaN. Mean over 10-14 12:00 → 11-13 = −0.0772 m. Mean VDatum offset over 246 = −0.0768
  (nj2's 244: −0.0767), so the arm's `level_m` = **−0.077**, the same as nj2's `_NJ2_TIDE_MEAN_OFFSET`.
- ⚠️ **"p000" = the NTDE 1983–2001 mean sea level, not 2012's.** 2012 MSL is about +0.115 m higher (the
  `tide-epoch0115` arm; NOAA Sandy Hook 0.130 m, the Battery 0.100 m). p000 is the right level to compare against
  NOAA / VDatum datums, which use the same epoch. A 2012-level twin would need `support_point_epoch_nj2.csv`
  re-issued with 246 rows: the coordinate match would refuse the 2 new points.

## 1. nj3r's 246 points vs nj2's 244

- **244 coincide exactly:** same NACCS save points, lon/lat bit-equal, staged x/y array-equal (distance 0 m), same
  relative order, same arms on nj3r's boxes.
- **2 new**, at nj3r columns 55 and 218:
  - **sp 11325** (−74.0331, 39.7317), ocean. It was inserted into the line between sp_5751 and sp_5754, off the
    Barnegat Inlet ebb shoal (user 12-19). It sits about 5 km seaward of those two, at 14.6 m depth. It is the NEAREST
    point for 93 forced cells and 2nd-nearest for 6 (71.5 cell-equivalents of weight), paired with 5751 / 5754.
  - **sp 5475** (−75.1070, 38.8091), at Cape Henlopen, just beyond the SW end of the delaware_mouth line (chainage
    0). It lies outside every arm box; the nearest box is delaware_mouth. The 2 km rule admitted it on nj3r's mask. It
    is nearest for 0 cells and 2nd-nearest for 90 (20.4 cell-equivalents): 86 Delaware-mouth cells paired with 7171,
    and the **4 C&D Canal cells** (at 96 km, weight about 1 %).
- **The cuts are the same points.** Hell Gate has 16 points; its 8 cells are forced by 19080 + 11877, as in nj2 (10
  cells there). Hudson has 13 points; its 27 cells are forced by 4481 / 4471 / 4487 + 4459 (1 cell), against 28 in
  nj2. Every cut point carries its cut's single NOAA series, so the small cell-count changes do not matter.
- ⚠️ **The "C&D second point" fix (forcing REPORT, "fixed at build") was NOT made.** `cd_canal` still has 1 point
  (10810). Its second-nearest is now 5475, 96 km away, instead of nj2's Delaware-mouth point 98 km away. The effect is
  about 1 cm, by inference. 5475 is not a C&D point. The README of the first runs lists the new points as "11325 +
  5475", which is right, but that is not the C&D fix.

## 2. The new points against their neighbours

M2 below is from a least-squares fit of the written series. Its phase is a lag on the window's own clock, so use it
only for comparing neighbours.

| point | M2 amp (m) | M2 lag (°) | mean (m) | neighbours |
|---|---|---|---|---|
| 11325 | 0.5621 | 266.85 | −0.0564 | 5751 0.5628 / 267.09 / −0.047; 5754 0.5659 / 267.12 / −0.048 |
| 5475 | 0.6065 | 298.02 | −0.1135 | 7171 (2.3 km) 0.5952 / 294.96 / −0.114; 5486 (9.2 km) 0.6253 / 290.04 / −0.111 |

- **11325:** amplitude 0.7 mm below its neighbours and phase 0.2° earlier. That is what a point 5 km further seaward
  should show. Its mean is 0.9 cm lower: that is the VDatum grid's own smooth seaward gradient (5751 → 11325: −0.047,
  −0.050, −0.051, −0.053, −0.055, −0.056). The consecutive-point M2 steps around it are 0.7 / 3.8 mm and 0.24 / 0.28°.
  The whole sea line has median 1.0 mm / 0.05°, max 30 mm (7171 → 5486) / 9° (14192 → 3928, at the Rockaway corner).
- **5475** is an end point, so it has neighbours on one side only. Its M2 phase continues the gradient toward the bay
  side: EC2015 constants 5486 15.7° → 7171 20.7° → 5475 23.7°, and NOAA **Lewes 8557380, 3.1 km away, 31.2°**.
  Amplitude: 0.597 against Lewes 0.588 and 7171 0.586. Datum: VDatum −0.113 against Lewes's published MSL − NAVD88
  of −0.121 (8 mm).
- **Coverage:** EC2015 locates both points inside a fully wet element (nearest wet node 0.17 / 0.79 km). VDatum
  covers both: DEdelbay22 for 5475, NJncstemb11 for 11325. Both agree with the NACCS nj3r build's VDatum cache to
  ≤ 1e-5 m. **No coverage gap, so nothing was improvised.**

Check script: `check_new_points.py` (log `check_new_points.log`; read-only: engine two-nearest weights, Lewes, VDatum
gradient).

## 3. How the nj2 tide-only arms were declared

- **The paper's 0 ft rung** (`nj2w_bed2026_final`, `_paper_slr` in experiments.py):
  `river-baseflow5+tide-0ft-noaacuts+weir-normalweather` = the 2.0.1 2026-bed premier with these changes:
  - `subgrid_from` = the final bed
  - `waves=WaveConfig(use_waves=False)`
  - `weir_from=_NJ2_NW_WEIR`, normal weather: closures OPEN, Overpeck tidal dam SHUT, dike notches shut
  - `meteo_from=None`, `rain=False`, `infiltration=False`, `cnb_effective=None`
  - `calm=CalmForcing(0.0, <noaacuts p000>, "20121012 000000", "20121113 000000", level_m=-0.077, dtmapout=3600,
    dtmaxout=10800, baseflow=BIGRIVERS_CSV)`. BIGRIVERS_CSV gives constant flow on the five sources whose Oct–Nov
    median is ≥ 5 m³/s and 0 elsewhere.

  `calm.apply` then sets tref = tstart = 10-12 00:00, tspinup 3600, baro 0, zsini = level_m. It drops the
  wind / pressure / rain files, keeps the source file only for baseflow, and installs the tide file. Read from
  10-14 12:00 (2.5 d spin-up).
- **Earlier calm arms** (`nj2w_bed2026` `tide-*+weir-normalweather`, 11-22) are the same apart from: rivers off (no
  baseflow), `dtmapout` 21600, EC2015 at every point.
- **There is NO 2012-bed nj2 tide arm** (no `nj2w_bed2012*` calm arm). So an nj3r_bed2012 tide run has no same-bed nj2
  twin. Its references are the NOAA / USGS tidal datums (as the 0 ft rung's validation), and the nj2w_bed2026_final
  0 ft rung only across beds.

## 4. Proposed arm (TEXT ONLY: not in experiments.py)

To go after the `_NJ3R_BED12` block. The name follows the paper rung, with the registry token of the first nj3r arm.

```python
# ── nj3r tide-only (calm) arm: logs/nj3r_tide_2026-12-21/README.md ──
_NJ3R_TIDE_P000 = _TIDE_DIR / "nj3r" / "sfincs_netbndbzsbzifile_tide_noaacuts_nj3r_p000.nc"  # md5 33aae341…
_NJ3R_WEIR_2012_OPEN = DATA / "nj3r_design" / "structures" / "sfincs_registry_2012-10-29_open_nj3r.weir"  # NEW (C4)
_NJ3R_DRN_2012_OPEN = DATA / "nj3r_design" / "structures" / "sfincs_registry_2012-10-29_open_nj3r.drn"    # NEW (C4)
_NJ3R_BIGRIVERS = DATA / "nj3r_design" / "baseflow" / "baseflow_normalweather_bigrivers_nj3r.csv"          # NEW, 65 rows
if _NJ3R_BED12 in EXPERIMENTS_BY_DOMAIN:
    _b = EXPERIMENTS_BY_DOMAIN[_NJ3R_BED12]["p4-nowaves+river-iv+struct-registry2012"]
    _t = replace(
        _b,
        name=_paper_name("river-baseflow5", "struct-registry2012", "tide-0ft-noaacuts", "weir-normalweather"),
        description="MODEL 3.0 TIDE-ONLY (calm): nj3r_bed2012, 246 points = nj2 boundary B p000 at the 244 shared "
        "(NOAA at the Hell Gate / Hudson cuts, EC2015 elsewhere) + EC2015 at sp 11325 / 5475; VDatum LMSL->NAVD88, "
        "offset 0 (NTDE 1983-2001); 10-12 -> 11-13 (2.5 d spin-up), zs hourly, zsmax 3 h; the registry's 2012-10-29 "
        "structures, gates OPEN; base flow on the sources with median >= 5 m3/s. Recipe = nj2w_bed2026_final/"
        "river-baseflow5+tide-0ft-noaacuts+weir-normalweather. logs/nj3r_tide_2026-12-21/README.md.",
        waves=WaveConfig(use_waves=False),   # already off in _b
        weir_from=_NJ3R_WEIR_2012_OPEN,
        drn_from=_NJ3R_DRN_2012_OPEN,
        meteo_from=None,
        rain=False,
        infiltration=False,
        cnb_effective=None,
        discharge_from=None,                 # the calm baseflow rewrites the template's source file
        calm=CalmForcing(0.0, str(_NJ3R_TIDE_P000), _CALM_T0, "20121113 000000", level_m=-0.077,
                         dtmapout=3600.0, dtmaxout=10800.0, baseflow=str(_NJ3R_BIGRIVERS)),
    )
    EXPERIMENTS_BY_DOMAIN[_NJ3R_BED12][_t.name] = _t
```

The arm keeps `waterlevel_geodataset="naccs_sandy_nj3r"` and `n_waterlevel_support=246` from the first arm. Staging
rebuilds the NACCS boundary at the same x/y, and `calm.apply` swaps the tide file in.

A **rivers-off variant** needs no new table: `baseflow=None`, name without `river-baseflow5`. That matches the
pre-11-27 nj2 calm arms, but not the paper rung.

### Inputs nj3r lacks

1. **Gates-open 2012 weir / drn set.** `data/nj3r_design/structures/` holds only the storm set (`…_shut_nj3r`, =
   registry composition C1 byte for byte). The registry already composes the open set. Re-composed today, it is
   byte-identical to `logs/structures_registry_2026-12-01/composed/C4_2012-10-29_open_era_bed2012.weir` (md5
   `7c2f63a9…`, 54 polylines). Its drn is identical to the shut drn (`ffb7399c…`: the Cohansey gate/valve + the 7
   Gloucester culverts). Against the shut set it splits the Waackaack levee at its open gate and adds the Overpeck
   tidal dam (SHUT in normal weather, per the registry rule).
   - ⚠️ The composer warns of 3 FALLBACKS: the Elizabeth RB / LB South and Rahway SB closures have open-gate variants
     only on 2026 ground, so the 2012 set uses those.
   - It needs copying in as `sfincs_registry_2012-10-29_open_nj3r.{weir,drn}`, plus an engine u/v prediction on the
     nj3r 2012 bed (`engine_snap_f32.py`, as `weir_predict_bed2012/`).
2. **nj3r base-flow table** (only if baseflow is wanted). nj2's CSV is keyed to nj2's 61 sources, and
   `write_baseflow` refuses another row count or positions. nj3r has 65 sources at its gauges; 57 of them have an nj2
   median. Four of those are ≥ 5 m³/s: Passaic 01389890 (11.6), Delaware 01463500 (200.2), Schuylkill 01474500
   (42.2), Brandywine 01481500 (6.5). **Eight gauges have no median yet:** 01376534, 01376558, 01378500 Hackensack at
   New Milford, **01403060 Raritan below Calco Dam** (the nj3r Raritan inflow, replacing nj2's 01400500 at 8.7 m³/s:
   it will clear 5), 01403400, 01403540, 01405400 Manalapan, 01475850 Crum. These need an NWIS daily pull,
   1990–2025, Oct 12 – Nov 13, as `logs/baseflow_check_2026-11-29`.
3. **Durability.** The tide file sits on /scratch (90-day purge, no backup), like nj2's tide dirs. On adoption, copy it
   into `data/nj3r_design/tide/`, as nj2's went to `data/nj2_design/tide_slr_2026-11-30/`. The EC2015 source
   `_ec2015/ec2015_box.npz` is also on scratch only.
4. **Other rungs.** The SLR rungs, or a 2026-bed twin, are this file + s (`make_tide_slr_paper.py`'s arithmetic). They
   were not built.

## 5. Registered + submitted (12-21 pm; user: "Tide-only arm")

- **Arm** `river-baseflow5+struct-registry2012+tide-0ft-noaacuts+weir-normalweather` on **`nj3r_bed2012b`** (the C-T
  bed, not `nj3r_bed2012` as §4 drafted), = §4's text on run 2's arm; `discharge_from` kept (the calm base flow
  rewrites the staged source file, `calm.write_baseflow` checks positions).
- **Gates-open set** copied in: `data/nj3r_design/structures/sfincs_registry_2012-10-29_open_nj3r.{weir,drn}` = C4
  (`7c2f63a9…` / `ffb7399c…`, the drn identical to the shut set).
- **Base flow** `data/nj3r_design/baseflow/baseflow_normalweather_bigrivers_nj3r.csv` by `make_baseflow_nj3r.py`
  (log `make_baseflow_nj3r.log`): the nj2 rule (window median Oct 12 – Nov 13, 1990–2025, kept when ≥ 5 m³/s); the 8 new
  gauges' daily values pulled from NWIS into `nwis/`. Kept: Passaic 01389890 11.6, **Raritan 01403060 9.4** (replaces
  nj2's 01400500), Delaware 01463500 200.2, Schuylkill 01474500 42.2, Brandywine 01481500 6.5 — 269.9 m³/s, the same
  five rivers as nj2's.
- **Job 65685012** (`tide.slurm`, production engine, 64 c, 20 h; checks = the paper rung's: boundary = p000 at all 246
  points, base flow on the 5, no meteo / SnapWave, open weir byte-equal, engine weir u/v predicted on the staged dir).
  2.0's 32-day rung took ~4.7 h on 64 cores; expect ~7–10 h. Read: tidal datums / ranges at the NOAA + USGS gauges
  vs their published datums (same epoch), and vs run 2's pre-storm ranges (`scripts/tide_range_flags.py`).

Moved 12-21 (wrap-up) from the repo root: `engine_snap_river-baseflow5+…+weir-normalweather.json` and `sfincs.weir.crests.npz` (written 13:33 by the engine weir-snap prediction for this arm).

## Result (2026-12-22, resume 65732920, 1 h 02 min)
Output WHOLE, weir u/v 5,372 as predicted, one splice at 11-12 00:00 with no jump beyond a gauge's own 10-min noise. Bed = 2012b (old chart rule).
`read_tide.py` → `read_tide.txt/.csv`; `near_gauge.py` → `near_gauge.csv`; NOAA harmonic predictions in `noaa_pred/` (not in git).
- **NOAA stations, 28 days, model / predicted range:** 13 of 14 between 0.93 and 1.01 (Delaware mouth 1.00–1.01, Sandy Hook 0.96, falling to
  0.94 / 0.93 at Burlington / Newbold); timing within 18 min; RMSE 3–16 cm. The 14th is the Battery, 0.85: a gauge-point problem.
- **Two gauge points sit on cells that dry at low water:** the Battery (bed −0.86) and New Castle (bed −0.52). Water that stays wet within 400 m
  has the full tide (2.04 m at both on 10-16, against 1.68 / 1.29 at the points). (Later 12-22: the 2012c bed fixed the
  Battery's cell; only New Castle moves, `logs/gauge_points_2026-12-22/`.)
- **Tide really too small, calm weather, at the gauge AND around it:** Christina Newport, Greenwich, Murderkill Frederica, Sluice Creek; Waretown
  mildly. The low water stays near −0.1 m (Frederica +0.1) and does not drain. Run 3 (2012c bed, storm) shows the same ratios, so the new
  chart rule did not fix them. Greenwich was fine in 2.x (1.08 of observed; 0.67 in 3.0). Cause not found; a sill downstream is the first suspect.
- No 2.x tide-only run is left on disk, so there is no like-for-like 2.x comparison.
