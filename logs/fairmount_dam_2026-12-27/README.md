# Fairmount Dam (ISSUES C8), 2026-12-27

**Crest 3.07 m NAVD88, not the +1.5 to +2 m the review guessed.** One structure line; no mesh or bed change. In both beds (dam of 1822, NID PA00897).
- **Crest** (`crest.py`): USGS 01474500 stands 150 ft above the dam, which is its control. Stage against flow, Aug-Oct 2012 + Irene + Sandy, fits Q = C (H - H0)^1.5 with H0 = 5.52 ft gauge
  (n 115 below 5,000 cfs, log error 0.8 %); gauge zero 4.54 ft NAVD88 (USGS site file) -> 10.06 ft = 3.07 m. Independent check: lidar (2010, 2015) reads 2.9-3.2 m along the whole crest (`lidar.py`).
  No published crest height was found.
- **Line** (`build.py`, `fairmount_dam.weir`): OSM way 46141890 (330 m weir) + the Mound Dam to the Water Works, abutments 6.6-9 m as in the lidar. Weir coefficient 1.2 on this line only (0.6 on every other; see below).
- **Seal** (`seal.py`, engine's own link rule, nj30 2012 tables): water below reaches the pool at -2.88 m without the line, at 3.07 m with it. 26 links.
- **Why it matters** (`read_dam.py`): during Sandy the gauge above the dam read 3.29-4.29 m; nj30 without the dam had -0.5 to 2.6 m, following the tide.
- `henlopen_closed_cells.csv`: the 16 boundary cells closed in the same run dir (cause: `logs/henlopen_2026-12-27/`).
- 🔴 **Result of the Sandy run (65964285): the dam holds the tide out, but the pool rises too high.** Pool / gauge at h 24, 36, 48, 60: 3.33 / 3.33, 3.51 / 3.37, 4.06 / 3.80, 5.02 / 4.29 m. The coefficient is the cause:
  the engine's weir law is Q = Cd x 1.705 x L x h^1.5, so the 0.6 used on every other line passes about half the gauge's rating. The two heads (1.95 against 1.22 m) ask for **Cd ~1.2 on this line**.
  **Tested on a cut of the river (`coef_test.py`), pool against the USGS rating at 354 / 813 m3/s (3.77 / 4.29 m):** 0.6 gives 4.19 / 5.01, 1.1 3.82 / 4.34, **1.2 3.79 / 4.32**, 1.3 3.75 / 4.22. `fairmount_dam.weir` now says 1.2.
- **Confirmed in the full Sandy run `nj30c` (65983878):** pool 3.27 / 3.35 / 3.73 / 4.32 m at h 24 / 36 / 48 / 60, gauge 3.33 / 3.37 / 3.80 / 4.29.
- **To do at the freeze:** the row in the structure registry (`logs/structures_registry_2026-12-01/`), shut and open sets, both beds.
Sources: USGS NWIS instantaneous values and site file 01474500; OpenStreetMap contributors (ODbL).
