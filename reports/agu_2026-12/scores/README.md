# AGU 2026 poster: Sandy validation numbers (Model 2.0.1, 2012 bed)

Made 2026-11-30 by agent P1. Every number is in `numbers.json` with its conditions and source.
Runs (both uninterrupted, `restart_history.txt`: segments 0, production engine):

- premier, rain on: `experiments/nj2w_bed2012/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`
- rain-off twin: `experiments/nj2w_bed2012/p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`
- waves-off twin (gauges only): `experiments/nj2w_bed2012/p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`

## Self-checks (all passed)

| what | reproduced | metrics.csv row |
|---|---|---|
| HWM premier: n / RMSE / bias / within ±0.5 m | 163 / 0.31796 / −0.04306 / 0.9448 | identical (Δ 0, 0, −9e−17, 0) |
| HWM rain-off: same | 163 / 0.33351 / −0.10164 / 0.9509 | identical |
| MOTF premier, all land > 0 m: CSI / POD / FAR / km² excluded | 0.794364 / 0.857919 / 0.085302 / 2534.19 | identical (Δ 0) |
| MOTF rain-off, all land > 0 m | 0.810421 / 0.834563 / 0.034465 | identical (Δ 0) |
| gauges, 47 | RMSE 0.222 / bias −0.075 | the a4 audit's figures (the row's own `gauge_peak_*` summary is empty for these arms) |

## High-water marks (premier, rain on)

Conditions: USGS STN Sandy marks inside the model ring rated Excellent/Good (q ≤ 2), n 163, 0 dry;
modelled level = median of flooded pixels (depth ≥ 0.15 m, ground ≤ obs + 0.5 m) in the scorer's
"50 m" window (a ±16-pixel square, ~100 × 100 m) on the native 3.125 m floodmap; model − observed.

| set | n | median \|err\| | within ±0.25 m | within ±0.5 m | bias | RMSE |
|---|---|---|---|---|---|---|
| all | 163 | **0.105 m** | 84.7 % | **94.5 %** | −0.043 | **0.318** |
| without the 5 lake-outlet-blocked | 158 | 0.103 | 86.7 % | 95.6 % | −0.015 | 0.237 |
| rain-off twin, all | 163 | 0.105 | 78.5 % | 95.1 % | −0.102 | 0.334 |

Lake-outlet-blocked (the row's `hwm_lake_outlet_blocked_ids`, rule `validate/lake_flag.py`):
6121, 6122, 6124, 6129, 6130 (Deal Lake / Wreck Pond area); drawn hollow in the figure.
Per region (poster regions, the scorer's basin boxes regrouped; 6130 moved by position to Monmouth):
`numbers.json` → `hwm.premier_rain_on.by_region`. Per mark: `hwm_per_mark_rainon.csv`
(lon/lat, quality, obs, model, residual, basin, region, lake flag, note_kind).

## Gauges (peak water level)

The a4 audit's simple protocol: every gauge whose record or USGS published crest holds the peak,
n 47 = 29 full record + 15 published crest (OFR 2013-1043) + 3 pre-failure records that outlive the
crest. Nothing dropped for its error (Atlantic City +0.50 m, the two "creek not resolved" gauges stay).
Values are the metrics.csv `peak_err_*` keys.

| run | n | RMSE | bias | median \|err\| | within ±0.25 m |
|---|---|---|---|---|---|
| premier | 47 | **0.222** | −0.075 | 0.152 | 85.1 % |
| rain-off | 47 | 0.251 | −0.105 | 0.181 | 76.6 % |
| waves-off | 47 | 0.280 | −0.187 | 0.208 | 63.8 % |

Timing (premier): 21 of 29 full-record peaks within ±60 min; five gauges peak on a different tide
(Cape May, Reedy Point, Delaware City, Murderkill Frederica, Christina Newport).
Not scored: Sandy Hook, Brandywine Shoal and New Castle (record ends without the crest, no published crest),
and five harbour points without an observed record.

## FEMA MOTF extent on NORMALLY-DRY NJ land

Conditions: FEMA MOTF Sandy surge extent on its 15 m grid; model sampled at each MOTF pixel centre
(nearest) on the native 3.125 m floodmap; model wet = peak depth ≥ 0.15 m, FEMA wet = any depth;
scored only on the run's simulated faces, on the NJ validity raster and outside the four exclude
boxes (2,534 km² removed — the scorer's screens unchanged). **Normally dry** = the project's one rule
`nj_sfincs.normal_surface.normally_dry` (CLAUDE.md §6): not NHD mapped water, not a lake pool,
ground ≥ VDatum MHHW (`data/normal_surface_v4`) where defined, else ground ≥ 0 m. Ground = the scoring
bed at the pixel.

| scored land | run | CSI | POD | FAR | hit / miss / FA km² |
|---|---|---|---|---|---|
| **normally dry** | **premier (rain on)** | **0.717** | **0.790** | **0.114** | 724 / 193 / 94 |
| normally dry | rain-off twin | 0.733 | 0.760 | 0.046 | 696 / 220 / 34 |
| all land > 0 m (current keys) | premier | 0.794 | 0.858 | 0.085 | 1201 / 199 / 112 |
| all land > 0 m (current keys) | rain-off | 0.810 | 0.835 | 0.034 | 1169 / 232 / 42 |
| the removed part (0 < ground, normally wet) | premier | 0.950 | 0.987 | 0.037 | 478 / 6 / 19 |
| ground ≥ MHHW only (the a4 audit's rule) | premier | 0.708 | 0.791 | 0.128 | 746 / 197 / 110 |
| normally dry, model wet ≥ 0.05 m | premier | 0.703 | 0.822 | 0.172 | 753 / 163 / 156 |

So 478 of the 1,201 km² of hits (40 %) were normally-wet marsh/flats; on normally-dry land CSI is
0.72 (rain on) / 0.73 (rain off), as the audit predicted from 1.1.0 (0.718 / 0.743). Scored area
4,367 km² of normally-dry land (525 km² of normally-wet land removed). MHHW is defined on 68 % of the
scored land; the rest falls back to ground ≥ 0 m (inland, where it does not bind).

**Poster strip:** `fema_pod` = **79 %** (premier, normally-dry). **Map:** the premier (rain on).
Why: it is the run the marks, gauges and power-site counts come from (the audit's §C rule: score
the model being described, rain-off as a sensitivity). The Rutgers poster (11-16) showed the rain-off
twin because rain ponding inland books false alarms against a surge-only map; on normally-dry land
that costs FAR 0.11 vs 0.05 but gains POD 0.79 vs 0.76, and CSI differs by 0.016. Rain-off map
variant: `../fig_validation_fema_rainoff.png`.

## Files

| file | what |
|---|---|
| `hwm_table.py` → `hwm_per_mark_{rainon,rainoff}.csv`, `hwm_*.json` | per-mark table + stats (windowed reads, ~2 G) |
| `gauge_table.py` → `gauge_per_gauge_*.csv`, `gauges_*.json` | per-gauge peak table from the metrics rows |
| `motf_dry.py` → `motf_{rainon,rainoff}.json`, `motf_class_*.tif` | MOTF scores + class raster (uint8, 15 m; codes in the tif tags), ~13 G peak, ~4 min per arm |
| `build_numbers.py` → `numbers.json` | the collected numbers |
| `env.sh`, `logs/` | environment and run logs (holder 64596621) |

Figures (in `reports/agu_2026-12/`): `fig_validation_hwm`, `fig_validation_fema` (rain on),
`fig_validation_fema_rainoff`, `fig_validation_gauges` — PNG 300 dpi + PDF, drawn at print size.
