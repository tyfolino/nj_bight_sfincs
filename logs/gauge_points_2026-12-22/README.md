# Gauge points that misread low water (2026-12-22)

**Result: one point moves for the rebuilt 3.0 (`nj30`): New Castle, 160 m, to -75.58703, 39.64996** (`domain.NJ30_MOVED_GAUGES`, applied by
`domain._nj30_gauge` when `nj30` is registered). The Battery stays at its published spot.

Tide in run 3 (bed 2012c, waves off, hours 12-36, hourly map; `check_points.py`); "deep" = nearest cells below -5 m:
| | cell bed | range at the published point | moved point | deep water | Sandy peak, published / deep |
|---|---|---|---|---|---|
| New Castle | -0.52 | 1.33 m (low stops at -0.08) | **1.57 m** | 1.57 m | 1.83 / 1.83 |
| Battery | -2.76 | 1.77 m | 1.77 m (60 m off) | 1.83 m | 3.23 / 3.30 |

- **New Castle:** the bank cell is cut off from the river at low water and holds a pool. Observed range 1.55 m. The peak is not affected.
- **Battery:** the finding in `logs/nj3r_tide_2026-12-21/README.md` was on bed 2012b, where its cell was at -0.86 m and dried. The chart fix in 2012c
  lowered it to -2.76 m. Its range is still 0.84 of observed in run 3, like 2.x (0.84) and Bergen Point (0.86): the model, not the point.
- Bergen Point, South Amboy and the Arthur Kill mouth also dried on 2012b (`find_wet.py`); on 2012c they read the deep water within 0.02 m.
- Left alone: the Great Bay sensor (bank, model-only, peak unaffected).
- `find_wet.py` = the search (nearest cell reading the full spring tide, 0.3 m or more deep at its low water), on the 2012b tide-only run.
- **After the rebuild:** `python check_points.py <first nj30 run>`; the cells along the waterfront change.
