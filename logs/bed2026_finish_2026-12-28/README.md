# Finishing the December 2026 bed on the frozen mesh (2026-12-28)
Same mesh `nj30`; only the ground and the structures are dated. User 12-28: anything to start for the 2026 bed while the 2012 scores run?

## 1. Long Slip fill (Hoboken): DONE in the bed layers
**DECISION (user 12-01): paint the fill.** The canal was filled by June 2023. The 2024 lidar (`usgs_nj_ne6county`) shows it as ground at 1.6 / 1.8 / 2.7 m (p5 / 50 / 95); rule R2 refused it because the water map still has a canal.
`slip_fix.py` takes that lidar inside the refused canal patch (16,164 m²; before -1.14 m median) and clears 8 R7 crossing pixels in it. Before / after: `slip_fix.png`.
- Applied to `bed_rules_nj30/products/2026` only (`LONG_SLIP.txt` there). `r2_lidar*` were links to nj3r's products and are now nj30's own files; nj3r is untouched.
- 🔴 This is a hand exception, not in `build_bed_rules.py`: a rebuild of the 2026 products must run `slip_fix.py` again.
- Tables: `tables.slurm` (66004211) → `experiments/nj30/_subgrid_nj30_2026`, tables only, no ground rasters; 60 cells changed against the 12-24 tables, all at Long Slip.

## 2. Pond Creek berm (Higbee Beach, Cape May): NEEDS THE ROUTE
The one 2026 structure without a line (`pond_creek_marsh_wcs_2026`). Not in any of our lidar here (2017-2020; built 2024-26).
- Found by web search, quoted from NJDEP's page, page itself not read: eastern berm 6,861 ft, top at 7.5 ft; northern berm 851 ft, top at 6.5 ft; **datum not stated**. Read on WSP's page: 4 × 48 in check valves + 1 × 72 in flap gates.
- Route: NJDEP's slides of 2024-02-08, https://dep.nj.gov/wp-content/uploads/nrr/higbee-beach-public-meeting-presentation20240208.pdf (the old nj.gov address is a 404), linked from https://dep.nj.gov/nrr/restoration/active-restoration-projects/higbee-beach/ . The site blocks scripts; it needs a person's browser.
- A structure does not change the bed's fingerprint, so this does not hold up the registration.

## 3. Structure files
`logs/nj30_freeze_2026-12-28/structures_2026/draft_*`: the registry composes for 2026-12-31, gates shut (64 lines) and open (73), Fairmount Dam included, Pond Creek missing. Drafts, not installed.

## 4. Registered
`nj30_bed2026`: `faces=7591091 boundary_edges=4416 sha=bfaf7e64c26def02` (`face_z.log`). No arms and no runs yet: they wait for the structure set. Ground rasters not built.
