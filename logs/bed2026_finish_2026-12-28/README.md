# Finishing the December 2026 bed on the frozen mesh (2026-12-28)
Same mesh `nj30`; only the ground and the structures are dated. User 12-28: anything to start for the 2026 bed while the 2012 scores run?

## 1. Long Slip fill (Hoboken): DONE in the bed layers
**DECISION (user 12-01): paint the fill.** The canal was filled by June 2023. The 2024 lidar (`usgs_nj_ne6county`) shows it as ground at 1.6 / 1.8 / 2.7 m (p5 / 50 / 95); rule R2 refused it because the water map still has a canal.
`slip_fix.py` takes that lidar inside the refused canal patch (16,164 m²; before -1.14 m median) and clears 8 R7 crossing pixels in it. Before / after: `slip_fix.png`.
- Applied to `bed_rules_nj30/products/2026` only (`LONG_SLIP.txt` there). `r2_lidar*` were links to nj3r's products and are now nj30's own files; nj3r is untouched.
- 🔴 This is a hand exception, not in `build_bed_rules.py`: a rebuild of the 2026 products must run `slip_fix.py` again.
- Tables: `tables.slurm` (66004211) → `experiments/nj30/_subgrid_nj30_2026`, tables only, no ground rasters; 60 cells changed against the 12-24 tables, all at Long Slip.

## 2. Pond Creek berms (Higbee Beach, Cape May): IN
**Route from NJDEP's slides of 2024-02-08, sent by the user 12-28** (https://dep.nj.gov/wp-content/uploads/nrr/higbee-beach-public-meeting-presentation20240208.pdf ; the site blocks scripts).
- **Fit** (`pond_fit.py`, `.png`): the slide map on OSM roads and shoreline, 367 shoreline points, median miss 4 m, p90 10 m.
- **Lines** (`pond_trace.py`, `pond_build.py`): main berm along the marsh's east and south sides, 1,858 m; northern berm across the north finger, 274 m, off slide 10. Ends run on to the nearest ground at crest height (15, 67, 41, 0 m).
- **Check on length:** both 6,992 ft against NJDEP's 6,861 ft berm system (+2 %); northern 898 against 851 ft.
- **Check on closure (2018 lidar):** water gets behind the main berm at 0.79 m without it and 2.29 m with it (its crest). It gets behind the northern berm at 1.83 m, over low ground beside its east end, below its 1.98 m crest.
- **Crests:** 7.5 ft (2.286 m) and 6.5 ft (1.981 m), quoted by a web search from NJDEP's project page. 🔴 **Datum not stated: NAVD88 ASSUMED.** The page itself was not read; the slides give no height (user).
- **Five one-way culverts** (land → marsh, both gate states): 4 × 48 in (Q = 3.10 √Δh) + 1 × 72 in (6.98). Positions from slide 10; which one is the 72 in is ASSUMED; inverts not found.
- **Not in the bed:** the 2024 dredging of the Pond Creek main channel and the new inlet (no survey found). The restored marsh may take less tide in the model than it does today.

## 3. Structure files: DONE
`data/nj30_design/structures/sfincs_registry_2026-12-31_{shut,open}_nj30.{weir,drn}`: 66 / 75 lines, 14 / 13 drain lines, from the registry (rows 68 and 70 are Pond Creek). The 2012 files compose unchanged; registry regression passes.
Predicted `structure u/v points found` on the 2026 bed: **6293 shut, 6282 open** (Pond Creek 95; `links.py`).
Every valve end lies in an active cell of its own (`valves.txt`, 27 of 27). `logs/nj30_freeze_2026-12-28/structures_2026/draft_*` is superseded.

## 4. Registered
`nj30_bed2026`: `faces=7591091 boundary_edges=4416 sha=bfaf7e64c26def02` (`face_z.log`). No arms and no runs yet. Ground rasters not built.
