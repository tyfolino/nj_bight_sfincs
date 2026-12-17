# In-domain wave check for SnapWave: the USGS Sandy wave sensors (2026-12-17)

Why: the NDBC buoys (44065, 44025, 44009) all lie OUTSIDE the SnapWave domain (44065 is ~10 km seaward of the wave
boundary; the others 30+ km outside the mesh), so they test the CORA boundary input (FINDINGS §21), not SnapWave.
The only in-situ waves inside the domain are USGS's Sandy "WV" sensors. Found by a research agent (read-only) from
USGS OFR 2013-1043 (McCallum et al., Table 1 + `Table3_Sandy.xlsx`) and SIR 2016-5085 (Suro et al., Table 4,
figs 7–8); extracts here: `tables.tsv` (OFR tables), `sir_t4.tsv`, `fig7.png` / `fig8.png` (Sea Bright wave stats).

All WV sensors: pressure transducers strapped to shoreline structures (groins, seawalls, piers), sampled every 2 s,
de-watering in wave troughs away from high water (Sea Bright: lowest recordable ~9 ft NAVD88). They test the wave
height the shallow water AT THE SHORE supports — the "too-large waves" question — not offshore Hs. 2 s sampling cuts
periods below ~4 s. Sensor ground elevation is not published (STN site sheet or our bed).

| sensor | place | lat, lon | inside SnapWave (12-17 mask+flux run) | published Hs/Tp |
|---|---|---|---|---|
| SSS-NJ-MON-003WV (instr 2259) | Sea Bright / Monmouth Beach, ocean surf zone | 40.37222, −73.97304 | yes (452 wave faces ≤ 300 m, zb −8.5…+4.3) | **Hs ~1.16 m at 10-30 00:28 GMT, Tp 5.5–7.1 s** (SIR 2016-5085 figs 7–8) |
| SSS-NJ-MON-002WV (instr 2258) | same spot, twin | same | yes | no |
| SSS-NJ-OCE-001WV (instr 2260) | Barnegat Inlet, south side | 39.763611, −74.104167 | yes (402) | no |
| SSS-NJ-CPM-035WV (instr 2247/2248?) | Cape May ocean front | 38.936389, −74.865556 | yes (453) | no; repo copy ends 10-29 17:12 — may miss the peak |
| SSS-NY-RIC-001WV | South Beach, Staten Island (Lower Bay; the ONLY bay wave sensor) | 40.593884, −74.059845 | yes (186) | no |

Outside the domain: SSS-NY-NAS-004WV, SUF-017WV, SUF-023WV (Long Island). SSS-DE-KEN-002WV recorded nothing.
No other wave measurement inside Raritan / Lower / Upper NY Bay, Delaware Bay or the NJ back bays was found.

Raw 2-s files: STN Flood Event Viewer, browser only (scripted access 403s): https://stn.wim.usgs.gov/FEV/ → event
"Sandy" → sensor → Data files. Our repo kept only 6-min products (`data/gtsm/sandy_storm_tide_*.nc`). User downloads
go to `data/validation_nj2/sandy_wave_sensors/`.

⚠️ Side finding (not investigated yet): the scored Sea Bright storm-tide gauge `usgs_stormtide_sea_bright` reads
instrument **2258 (MON-002WV)**, 30-min mean peak 3.47 m; its co-located twin **2259 (MON-003WV)** reads 4.97 m, and
USGS published only MON-003WV (filtered peak 16.91 ft = 5.15 m, SIR 2016-5085 Table 4). A sensor that de-waters in
troughs biases a mean of its wet samples HIGH, so the higher unit is not automatically right; the 2-s files settle it.

Plan: Hm0 / Tp from the 2-s records (spectral, with wet-sample handling and a depth-attenuation check) vs SnapWave hm0
/ tp at the sensor's face, for production 2.1.0, mask + flux, and mask + flux + warm (`logs/snapwave_score_2026-12-17/`).
Result: the 2-s files are UNREACHABLE for now (12-17): every `stn.wim.usgs.gov` URL (FEV, STNDataPortal,
STNServices) now 301-redirects to `https://apps.usgs.gov/stnweb`, which answers **"Access forbidden!" (403) to
everyone** (also from Amarel); no ScienceBase release of the 2012 files was found. Retry later / ask USGS.

## First result from the PUBLISHED Sea Bright statistics (`sea_bright_published.txt`, 12-17)

USGS: Hs ~1.16 m at 10-30 00:28 GMT, Tp 5.5–7.1 s at MON-003WV (sensor on the seawall, lowest recordable 2.74 m).
Model (2.1.0 and mask + flux identical within cm): faces 16–60 m from the sensor carry **hm0 2.4–2.9 m, tp ~13 s**
at 00:00, in SnapWave depths of 0.8–1.8 m: **hm0 / depth up to 2.83 = the `snapwave_gammax` 2.0 clip (Hrms ≤ 2 h)**
— the height is set by that clip, not by breaking (Baldock γ 0.78). Physically saturated surf stays near hm0/h ≲ 1.
Domain-wide at the peak (10-29 23:00 → 10-30 01:00): ~1 % of wave faces (20–29 k) have hm0 > depth, 0.4 % (~9 k)
sit at the clip, ~4 k of them with hm0 > 1 m — a thin shoreline band, the same in both runs (the mask + flux fix
does not touch it). History: `snapwave_gammax` default 2.0 (upstream raised it from 0.6); FINDINGS §47: on the
newer engine the clamp was what stopped an offshore explosion. One site, one published number, a sensor in 0.7 m of
water at the crest: a pointer, not a validation — but it is the user's "unphysical waves" criterion, measured.
