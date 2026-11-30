# A1 — beds and data sources: reviewer audit (Fable, 2026-11-30)

(Returned as text by the reviewer, whose Write tool was refused; saved verbatim by the main session. Files beside this
report: `c1_catalog.py` → `c1_catalog.txt` (every tier of both final2 recipes with its catalog entry);
`c2_tier_shares.py` → `c2_tier_shares_{2012,2026}.txt` / `.csv` (replay of each recipe at 40,000 random points,
area-weighted over active faces). Nothing tracked or in `experiments/` was touched. No rebuild, no solve.)

## Compact summary (ranked)

1. **The beds are sound enough to adopt, and much simpler than the lists suggest.** My replay reproduces the built bed within 0.5 m at 98.5 % (2012) / 98.3 % (2026) of 40,000 points, median difference 0.000 m. The 2012 bed is 86.5 % CUDEM 1/9″ by active area; the other 40-odd entries together set about 2 %, and all hand fixes together about 0.1 %.
2. **The 47 / 55 list entries reduce to 3 base rules + 4 correction principles**, with no rebuild. Only two changes to the bed itself would make the rules cleaner: one water rule for both beds, and the dune-notch overlay.
3. **(a) Before adoption:**
   - final2 is two subgrid tables, not registered domains: the wave bed is stale and no paper number exists on it.
   - Decide the 22 dune / seawall notches now, since the re-run is being paid anyway.
   - Only 15 of 63 input entries have an md5, and the inputs sit on purgeable scratch.
   - 13 of 16 overlay builders I sampled are not in git.
4. **(b) Before submission:**
   - Upper Hackensack / Raritan beds are 1915–1988 charts in both beds, and the tide is still 0.6–1.0 of the observed range after the fixes.
   - "2026 − 2012" is partly a method difference (a lower-only water rule exists in the 2026 recipe only; 50 km²).
   - The promised single fix table does not exist.
   - The find / fix / judge rule did not govern most fixes and is circular for the river paints, though no value was fitted.
   - MODEL.md and the catalog contradict the build in several places.
5. **(c) Limitations to state:** the vintage table for "circa-2012"; "2026" is really "2020s"; assumed beds; NJ-only buildings and roughness; fixed bed; uneven QA on the DE / PA banks.

---

# Full report

Beds audited as built: `experiments/nj2w_bed2012/_subgrid_nj2_2012_final2` and `experiments/nj2w_bed2026/_subgrid_nj2_2026_final2` (their `provenance.txt`, `data/data_catalog.yml`, the build code, the 11-29 job outputs).

## 1. Inventory: every source and every choosing rule, as built

Counted from `provenance.txt` (`elevation_list`), not from the docs.

| | 2012 bed | 2026 bed |
|---|---|---|
| list entries | **47** = 16 base tiers + 31 overlays (12 paint, 19 lower-only `:min`) | **55** = the same 16 base tiers + 39 overlays (22 paint, 17 `:min`) |
| roughness entries | 4 (NLCD 2012 + 3 overlays) | 5 (NLCD 2012 base, NLCD 2025 over it, + 3) |
| distinct source products | about 10 | about 10 + 15 lidar projects + BlueTopo + 166 eHydro surveys + 2 footprint sets |
| site-specific hand fixes | about 14 | about 12 |

### 1a. Share of the active area each entry sets (my replay; 11,253 km² active)

2012 bed, final winner per point. The third column is the share of ground between −5 and +5 m NAVD88, where flooding happens.

| winner | % active area | % of −5…+5 m | what it is |
|---|---|---|---|
| `cudem_nj_v3` + `cudem_delaware_v4` | 86.5 | 91.0 | NOAA CUDEM 1/9″ topobathy |
| `nj_10ft_dem_v4` | 7.9 | 3.8 | NJ statewide 10 ft lidar DEM (product `Statewide_10ft_DEM_2021`, `scripts/download_3dep.py:54`; the catalog gives 2014–2019 lidar) |
| `bed_buildings_v4_cap10` | 2.5 | (above the band) | NJDEP footprints, ground + 10 m |
| `usace_nj_2010_v3` | 1.1 | 2.2 | 2010 USACE NCMP topobathy lidar (pre-Sandy beach / dune) |
| `riverbeds_hierarchy_v4e` + `riverbeds_v4` | 0.7 | 1.4 | the river-bed hierarchy (40 reaches) |
| `coned_sw_raritan` | 0.43 | 0.39 | USGS CoNED, one clipped box (Ward Point) |
| all eHydro entries (11) | 0.5 | 0.6 | USACE channel surveys |
| `dep3_v4`, `gmrt_v4` | 0.12, 0.05 | — | 3DEP (non-NJ land), GMRT |
| lakes / pools (4 entries) | 0.1 | 0.2 | |
| every other overlay (deck fixes, relevance fixes, NYC carves, piers, six channel paints, creek beds, unpave) | about 0.1 in total | | each ≤ 0.035 % |
| `cudem13_v3` (CUDEM 1/3″) | **0 of 40,000 points** | | a dead tier on this domain |
| no tier valid (hydromt IDW fill) | 0.000 | | |

2026 bed:
- `modern_land_paint_nj2` 57.2 % (77.7 % of 0–5 m land) + `modern_land_lower_nj2` 4.4 %.
- CUDEM 29.8 % (water).
- `bluetopo_newer_nj2` 2.9 %; `ehydro_latest_2026` 2.0 %; buildings 2.6 %; river hierarchy 0.7 %.
- Everything else together under 0.7 %. The seven 2012-era eHydro tiers that the 2026 recipe re-overlays set 0.03 % after `ehydro_latest_2026`.

The long lists overstate the complexity by two orders of magnitude in area. But the small entries are the ones that open or close flow paths, so they cannot simply be deleted; they have to be described by principle.

### 1b. Source products (2012 bed)

1. NOAA CUDEM 1/9″ (NJ "northeast_sandy" + Delaware tiles). Compiled 2014–2019; surveyed 61 % pre-Sandy, 36 % 2014 on.
2. USACE NCMP 2010 topobathy lidar (pre-Sandy), ocean strip.
3. NJ statewide 10 ft lidar DEM (post-Sandy; land only, `zmin` 0.001).
4. USGS 3DEP 1/3″ (PA / DE / NY land; ≤ 0 m blanked).
5. GMRT (~100 m; in m MSL, merged with no datum offset).
6. USGS CoNED 2015 (one box, lon −74.312…−74.232, lat 40.464…40.534).
7. USACE eHydro channel surveys: about 40 surveys, 2011-10 … 2020-05, plus one 2024 survey at Little Egg.
8. NOAA hydrography and charts: NOS H03725 (1915), H05647 (1934), H10042 (1982), H12597 (2014), D00081, D00223; ENC soundings, dredged-area (DRGARE) and depth-area (DEPARE) polygons; BlueTopo as the gridder of H03725 and for two plugs; crowdsourced soundings on the Cohansey.
9. NJDEP building footprints (NJ only).
10. Geometry and datum helpers: NHD, NBI / OSM bridges, NID dams, VDatum and CO-OPS datums.

Listed but unused: CUDEM 1/3″.

The 2026 bed adds 15 lidar projects 2015–2024 (`scripts/build_modern_land.py` `SOURCES`), BlueTopo tiles of 2026-07…10 (named surveys newer than the CUDEM cut-off only), 166 newest eHydro surveys (147 from 2024–26), USA Structures + Microsoft footprints, and NLCD 2025.

### 1c. Every rule that chooses between sources

| # | rule (as built) | entries | principle or exception? |
|---|---|---|---|
| 1 | Base order: eHydro → `riverbeds_v4` → 2010 lidar → CoNED box → CUDEM 1/9″ → NJ 10 ft → (CUDEM 1/3″) → 3DEP → GMRT; first valid wins | 16 | Principle, but not the effective order: overlays later put CUDEM back over the 2010 lidar (#6) and surveys over CUDEM (#7–#11). State the effective order |
| 2 | eHydro rasters keep water only (z < −1 m), inside the survey footprint; sign and plane read per survey | 11 | Principle |
| 3 | 2012 bed takes the eHydro survey nearest Sandy; 2026 the newest | 11 / 1 | Principle, the cleanest in the build |
| 4 | NJ 10 ft: drop values < 0.001 m; 3DEP: drop ≤ 0 m | 2 | Principle ("a hydro-flattened surface is not a bed"), crude: it also drops real ground at or below 0 m, which then falls to GMRT (hence `gmrt_gap_fix_v4`) |
| 5 | CoNED only inside one box | 1 | Area exception (CUDEM draws Ward Point as bay). 0.43 % of the area: the largest single exception |
| 6 | "Unpave": CUDEM painted back where the 2010 lidar did not penetrate (> −0.8 m over CUDEM < −1 m, by > 1 m), only inside 14 declared boxes | 2 | A principle applied by box. Looks arbitrary: the same defect outside the boxes got its own fix (`barnegat_flat_fix_v4`, a different threshold) |
| 7 | River-bed hierarchy per tidal reach: eHydro → CUDEM where the fill test says it is a real bed → NOS / ENC soundings → assumed sloping section to 1.2 m below MLLW (`scripts/build_riverbeds_hierarchy_v4.py` docstring) | 2 (40 reaches) | Principle, well stated. The opt-in survey checks and Cohansey crowdsourced points are reach-specific |
| 8 | Harbour / creek / Hudson eHydro overlays, `ehydro_fill_v4` (9 tiles), NYC creek carves | 5 | Same principle as #7 tier 1, added in separate passes |
| 9 | Sayreville margins (IDW of 3 sources); Little Egg channel (2014 multibeam / 2024 eHydro) | 2 | #7 by other means. Little Egg is labelled "OPTIONAL, POST-SANDY" in the catalog and is in the 2012 bed |
| 10 | Five "relevance" fixes (Raritan mouth, Great Egg plug, Barnegat flat, GMRT gap, NJ 36 recut), each with its own threshold | 5 (3 are 2012-only) | Site exceptions of #4 / #7 / #13; 0.3–14 ha each |
| 11 | Six channel paints 11-23…11-29: H03725 1915, DRGARE 1971 (+ a 140 m extension), Route 3 flat −6.0 m, Raritan DRGAREs + a 60 m corridor + a slot, Cooper DRGARE 1980, Big Timber slot | 6 | #7 tier 3 applied by hand to four rivers. The two links and the slot are constructed geometry, not data |
| 12 | Assumed beds: 52 Delaware Bay creeks at the NJ DEM's fill constant (−1.067 m), upper Gowanus (−2.69 / −3.20 m), heads of tide at 1.2 m below MLLW, above-falls reaches at 3DEP surface − 1.20 / 0.55 m | 3 + parts of #7 | Assumptions, flagged "ASSUMED" in the catalog; must be flagged in the paper |
| 13 | Decks and piers: deck pixels lowered to the bank (588 of 597 wet crossings, automatic); 8 + 18 NBI crossings; 29 / 62 pile-supported piers | 4–5 | Principle ("a deck is not ground"); unit lists eye-checked |
| 14 | Lakes: 85 lakes + 2 rivers at the polygon-median lidar surface; Alloway / Silver raised to pool; 14 coastal lakes lowered to the NJ lidar | 4 | Principle + 16 named lakes |
| 15 | Buildings at ground + 10 m, NJ only | 1 | Principle; NJ-only is a data limit |
| 16 | 2026 only: lidar 2015+, newest wins on land; lidar may only lower inside water of either epoch and in bridge corridors; dry-dock cap dropped; lakes exempt (`split_modern_land.py`) | 2 | Principle with 4 sub-rules and 3 thresholds |
| 17 | 2026 only: BlueTopo only where a named survey is newer than the CUDEM cut-off, z < −1 m, not under modern land | 1 | Principle ("newest survey wins; interpolation never") |
| 18 | Merge mechanics: hydromt merges the base tiers; overlays painted nearest afterwards (`scripts/rebuild_subgrid.py` `install_overlay_merge`); `:min` = lower-only; gaps IDW-filled (0.000 % of area) | — | Mechanics |

Honest count: 18 rule families. About 9 are general principles, 4 are principles applied to named areas, 5 are site exceptions or assumptions. Thresholds in use across the overlays: 0.1, 0.2, 0.25, 0.3, 0.5, 0.8, 1.0, 2.0 m. They are guards, not tuned parameters, but nobody could defend each separately. Do not list them; say "lower-only, inside mapped water".

## 2. Findings, ranked by consequence for the paper

### (a) Before the beds are adopted

**A1. final2 is two subgrid tables, not two models, and no paper number exists on it.** (confidence: high)
- Evidence: no `final2` in `nj_sfincs/domain.py` or `premier.py`. Both `provenance.txt` carry the old domain fingerprints (`0f87265091209585`, `f63e8ff0a984c598`), which are shas of face `z` from the base beds.
- Face `z` is SnapWave's whole bed; it is stale on the ~1,900 painted faces (2012 `z_zmin` down by up to 13.6 m, `out/diff_final2_2012.txt`).
- Runs on final2 so far: one waves-off Sandy pair (2012) and one 6.5-day spring tide (2026). No waves-on premier, no MOTF score, no 32-day tide, no SLR arm.
- Reviewer: "which bed produced Table 3?"
- Fix (already listed under "Not done here" in the fix README): `setup_face_z.py` → two new fingerprints → `set_template_cn.py` again on 2026 → re-run both Sandy premiers + rain-off twin, the 32-day tide, the SLR set. Decide everything else that needs a rebuild (A2, B2) before this step.

**A2. Decide the dune / seawall notch overlay now.** (high)
- Evidence: `logs/seawall_fix_2026-11-22/README.md`. The 2010 lidar tier "dives to ~0 m over its last ~30 m before NoData"; 23 stretches of the 2012 bed have a notch in the dune / seawall line (Monmouth Beach crest 2.99 m vs 5.10 m intact, Brant Beach 4.17 vs 5.91, Atlantic City 3.43 vs 4.62).
- The raise-only overlay was built and verified ("the overlay is correct … costs nothing measurable anywhere else") and not adopted (user 11-23); Sea Bright became a weir.
- Reviewer: "you left a known merge artefact in the pre-storm dune line of a Sandy hindcast."
- It moves no Sandy score (HWM ΔRMSE −0.0009 [−0.0043, +0.0021], median, 50 m, n 163, waves on), so it is not a correctness blocker. Its only cost was "re-run both premiers", which A1 pays anyway.
- Fix: either add it (one more overlay, raise-only, 8.6 ha) or write the 22 notches into the limitations. I would add it.

**A3. Input provenance is too thin to freeze on.** (high)
- Evidence: of the 63 catalog entries the two recipes use, 15 carry an md5 (the 11-04…11-29 ones); no base tier has one (`c1_catalog.txt`). `provenance.txt` records keys, and a key can be re-pointed.
- Nearly all tier files are on `/scratch` (no backup, 90-day purge, over the soft quota). eHydro and BlueTopo are living services: the raw downloads cannot be fetched again as they were.
- Fix (about an hour): one manifest per bed (path, size, md5) of every file both recipes read, VRT members included, kept in git; confirm the desktop pull holds them.

**A4. The builders of the beds are not under version control.** (high)
- Evidence: `logs/` is gitignored. `git ls-files` shows 0 tracked for 13 of the 16 builders / build dirs I checked: the H03725 overlay, the relevance fixes, `deck_fix_v4b`, `nbi_open_v4`, the v4e river beds, the modern-land split, `ehydro_latest`, `draft_overlay.py` (inland water), the Route 3 and Raritan overlays, `build_overlays_v2.py`, `build_final2.sh`, `reach_screen_2026-11-27/`. Tracked: only parts of `nj2_bed2026` / `nj2_freeze`.
- A code-availability statement cannot point at these.
- Fix: `git add -f` the builder scripts and READMEs (the user commits).

### (b) Fix or test before submission

**B1. Upper tidal rivers: century-old beds, and the tide says they are still wrong.** (high on the facts; medium on the cause)
- Hackensack above lat 40.751: H03725 (1915 lead line; horizontal datum "undetermined" in NCEI's header) as gridded by BlueTopo, a 1971 dredged-area depth, chart soundings of 1910–1934 (`logs/hackensack_fable_2026-11-23/bed/README.md` §1).
- Raritan above Crab Island: H05647 (1934) + DRGAREs of 1956 / 1962 / 1988 + two constructed links. Both beds get the same rasters.
- After the fixes, 2026 bed, 6.5-day spring tide (`results/f2/summary*.txt`):
  - Hackensack range / Battery: 0.99 at Hackensack and Carlstadt vs NOAA 1.33 and 1.26 (was 0.69 / 0.72). High water at Hackensack +0.06 m above the Battery's vs NOAA +0.24.
  - Raritan M2 / NOAA: Sayreville 0.83, New Brunswick 0.62, South River 0.74 (were 0.68 / 0.45 / 0.58). New Brunswick high water −0.33 m.
- Reviewer: "four hand paints later the model still loses the river's amplification; is depth even the cause?" STATUS 11-24 says of the Raritan: "no sill → channel bed or friction, undiagnosed". Section width on 25–50 m faces, channel n, marsh storage and base flow are untested alternatives.
- What helps: the silted variant scored the same as the central one (Σ|ratio − NOAA| 0.758 vs 0.755, STATUS 11-28), so the result does not hang on the 1915 depths. And charted depths are if anything deeper than today's unmaintained channel, yet the tide is still short: the paint is not over-fitted.
- Fix: (1) state the chart-era bed and the remaining range deficit in the paper; (2) mask or flag SLR first-flood results in those reaches (high water is 0.2–0.3 m low, the size of decades of SLR); (3) one friction-sensitivity tide run (channel n 0.02 → 0.015 in the two rivers) would tell bed from friction for one 6-day run.

**B2. "2026 bed − 2012 bed" is partly a difference of method.** (high)
- Evidence: 11-29 audit §5. The 2012 bed connects 50 km² of tidal creek / lagoon / marsh to the sea 0.5–1.3 m higher than the 2026 bed because CUDEM / NJ 10 ft hold a flat water surface where the 2020s lidar reads lower: "mostly a source correction, not 2012 → 2026 change".
- The lower-only water rule (#16) and the BlueTopo rule exist in the 2026 recipe only.
- For Sandy the effect is small (peak differs < 0.15 m at 37 of 45 clusters). It matters if the paper presents "2026 bed vs 2012 bed" (ΔRMSE +0.044 [−0.003, +0.123]; "Barnegat +0.10 m: today's inlet") as twelve years of landscape change.
- Fix: cheapest is the caveat. The proper fix is to apply the same lower-only rule to the 2012 bed inside mapped water (one more `:min` overlay; rebuild + re-run). I would take the cheap route unless the user wants one rule for both beds while A1's rebuild is open.

**B3. The one fix table that BED_QUALITY promises does not exist.** (high)
- BED_QUALITY §2 promises one table (place, class, feature, source, fix, before / after); paper plan T2 says "not compiled anywhere". The information is spread over ~15 log READMEs and catalog notes.
- Fix (about a day, no real compute): generate the table from the catalog (`c1_catalog.txt` is most of the way), with one column for which principle each entry is an instance of. Add a per-pixel source-index raster per bed (which entry won); `c2_tier_shares.py` shows the replay is accurate enough. It is the figure that makes 47 entries explainable.

**B4. Describe the fixes by what actually governed them.** (high)
- BED_QUALITY (11-07): observations find, independent sources fix, held-out observations judge; "no fix is made because it improves a score". Against the record:
  - Fixes before 11-07 (most of the list: unpave, river hierarchy, lakes, decks, NBI, eHydro fill, relevance fixes) were found by source-vs-source audits, a deck sweep and eye checks, not by observations. Fine, but the paper must not claim the rule for them.
  - River paints after 11-07 (Hackensack, Raritan, Cooper, Christina) were found from tide-station ranges and judged on the same stations. That is circular as a test. It is not tuning: the values come from charts, none was fitted, and the variants tied.
  - Genuinely held out: the Sandy marks for the river paints (final2 − base, 2012 bed, waves off: ΔRMSE −0.0000 [−0.0008, +0.0008], median, 50 m, n 163; Newark Bay bias −0.034 → +0.010, `out/hwm_pair_bed2012_wavesoff.txt`), and Irene / Dec 2022 for the model as a whole.
  - `manning_developed_v4` (n 0.04 on NJ developed land; catalog note "TEST … ASSUMED value") was found from the Newark MOTF miss and accepted on MOTF CSI (0.771 → 0.779) and the marks. That is calibration; call it that.
- Fix: write the method as "values from independent sources, never fitted; diagnosed and checked with tide stations; Sandy marks and two other storms held out", and list the calibrated numbers.

**B5. Documentation that contradicts the build.** (high; cheap)
- `docs/MODEL.md` is the 2.0.0 card: no 2.0.1 structures, none of the six channel paints; its Bed section lists `riverbeds_hierarchy_v4c`. It is the paper's T1 / T2 source.
- Catalog header (lines 7–60) still documents the v1 five-layer merge.
- Production tiers are labelled `TEST` (`manning_developed_v4`, `manning_channel_v4e`) or `OPTIONAL` (`littleegg_channel_v4`).
- `gmrt_gap_fix_v4` calls the NJ 10 ft DEM "pre-Sandy"; elsewhere the catalog gives 2014–2019 lidar. MODEL §10 calls the vintage unpinned, but `download_3dep.py:54` names the product.
- `provenance.txt` says `reproj_method: nearest`. CLAUDE.md §5 says hydromt forces bilinear on every base tier but the first; I did not test this.
- `bluetopo_newer_nj2.vrt` has no CRS of its own (from the 11-29 audit; not re-checked).

### (c) State as limitations in the paper

- **C1. "Circa-2012" needs its vintage table.** (high)
  - Pre-Sandy as intended: ocean beach and dune (2010 lidar), the Delaware estuary, 61 % of CUDEM.
  - Post-Sandy in the "2012" bed: back-bay floor and bay side of the barriers (Nov 2013 – Jun 2014), NE NJ / NYC land (2013–14), inland NJ land from the state DEM (7.9 % of active area, 5.9 % of land below 5 m), buildings (FINDINGS §55: 56 % of v3's footprints are 2014 vintage), channel surveys to 2020 (Hackensack 2018, Passaic 2015, Shrewsbury 2015, Gowanus 2020 under 2013), Little Egg (2014 / 2024).
  - The existing handling (FINDINGS §54 (m)) would satisfy a reviewer if the table is in the paper. The CUDEM dates are inferred (NCEI published no per-pixel metadata for these tiles); say so.
- **C2. "2026 bed" over-states its date.** (medium) Land is lidar of 2015–2024; 30 % of the area is still CUDEM (water, 2014 and older); channels are 2024–26 where eHydro goes and 1915–1988 where it does not. "Present-day (2020s) bed" is the defensible name. Its only observational checks are tides and one storm.
- **C3. Assumed beds.** 52 Delaware Bay creeks at a DEM fill constant, heads of tide, above-falls reaches, upper Gowanus, three constructed links, the Route 3 flat floor. One sentence and a column in T2.
- **C4. New Jersey-only buildings and developed-land n 0.04.** NY / PA / DE keep NLCD n 0.10–0.13 and no buildings; with 31 scored marks now in New York this is a state-shaped discontinuity.
- **C5. Fixed bed**, no erosion or breaching.
- **C6. QA is uneven.** Hand fixes are concentrated in NJ; the 11-29 audit did not check the DE / PA banks or the 300+ small clusters. GMRT is in MSL with no offset (about 0.1 m on 0.05 % of the area).

### (d) A reviewer may ask; have the answer ready

- **eHydro sign and datum:** per-survey detection, plane from each survey's header or VDatum, CO-OPS datums south of Barnegat. Cross-checks on record: CUDEM vs eHydro Philadelphia → Trenton median −0.09 m; ENC 2025–26 soundings vs BlueTopo 5 cm.
- **1915 / 1934 MLW → NAVD88:** 2.9 mm/yr from 1992, which gives −0.22 m for 1915.
- **Why 10 m buildings, decks to the bank, z < −1 m clips:** each has a one-line reason in the catalog.
- **Is the 2010 lidar pre-Irene and pre-nourishment?** It is 2010; nothing newer pre-Sandy exists coast-wide.
- **`z_level` "up" on 235 faces** in the final2 lower-only check (`diff_final2_2012.txt` prints "⚠️ violations … — read"): I found no written reading of it. One line in the fix README would close it.
- **The 11 Route 3 side-pocket faces:** storage only.

## 3. A simple rule set the paper can state

> Each bed starts from one topobathymetric DEM (NOAA CUDEM 1/9″), with the open-coast beach and dune taken from the last lidar flown before the storm (2012 bed) or the newest lidar (present-day bed), land outside CUDEM from state and national lidar, and the outer shelf from GMRT. Four corrections follow, each lower-only or raise-only and confined to mapped water or mapped structures: (1) a lidar water surface is not a bed — wherever the DEM holds the water surface, soundings replace it, in the order channel survey nearest the target date, then NOAA survey or chart, then an assumed section (flagged); (2) lakes stand at their pool; (3) bridge decks and pile-supported piers are not ground; (4) buildings are raised 10 m. Barriers narrower than a cell are weirs, not bed.

| rule | source | why | share of area, 2012 bed | entries it covers |
|---|---|---|---|---|
| B1 topobathy | NOAA CUDEM 1/9″ | the only seamless land-to-shelf DEM; 3 m | 86.5 % | 2 |
| B2 beach and dune | USACE 2010 lidar (2012); lidar ≥ 2015, newest wins (present-day) | Sandy and later nourishment reshaped the beach | 1.1 % (2026: 61.5 % with all modern land) | 1 (2026: 2) |
| B3 gaps | NJ 10 ft lidar; 3DEP; GMRT | land CUDEM does not tile; deep shelf | 8.1 % | 3 (+ CoNED box) |
| C1 water | eHydro → NOS / ENC → assumed | DEM water surfaces block channels | about 1.5 % | most of the list: all eHydro, river hierarchy, unpave, Sayreville, Little Egg, creek beds, relevance fixes, NYC carves, the six paints; 2026 adds BlueTopo and newest eHydro |
| C2 lakes | NHD + lidar pool level, NID | fake pits and fake storage | 0.1 % | 4 |
| C3 decks, piers | OSM / NBI bridges; eye-checked pier list | lidar puts decks on the bed | < 0.05 % | 5 |
| C4 buildings | NJDEP (2012); USA Structures + Microsoft (present) | sub-grid blockage | 2.5 % | 1 |

That is 7 rows and about 8 source families in place of 47 entries, and it is the same bed. The full list goes in the supplement with the source-index raster.

### Named exceptions that must stay

| exception | why |
|---|---|
| CoNED box at Ward Point | CUDEM draws real land as bay there; 0.43 % of the area, beside Raritan Bay marks |
| Upper Hackensack (1915 survey, 1971 depth, Route 3 floor) and upper Raritan (DRGAREs + 2 links) | no modern survey; without them the tide loses a further 30–45 % of range |
| Big Timber slot, Cooper DRGARE | a deck and a flat fill across a tidal creek |
| Upper Gowanus (assumed / design depth) | no survey; a canal that floods Brooklyn marks |
| Assumed creek and head-of-tide beds | C1's last tier; without them ~50 creeks sit above mean tide |
| Sea Bright wall and levees as weirs | a 25–50 m cell averages them away |

### What could be dropped or folded

| entry | action | effect where it matters | rebuild + re-run? |
|---|---|---|---|
| `cudem13_v3` | drop from the description | none: 0 of 40,000 points | no |
| the 7 base eHydro tiers re-overlaid in the 2026 recipe | describe as "newest survey wins" | they set 0.03 % | no |
| `gmrt_gap_fix_v4` (0.3 ha), `nj36_deck_recut_v4` (0.29 ha), `barnegat_flat_fix_v4` (4 ha), `greategg_plug_fix_v4`, `raritan_mouth_fix_v4` | fold into C1 / C3 in the text | — | no |
| unpave "14 boxes" | describe as the rule, applied at inspected inlets and channels | — | no; making it box-free touches surf-zone bathymetry and is not worth it |
| `littleegg_channel_v4` in the 2012 bed | keep, and say "2014 survey" | 4.51 km² painted only where > 1 m deeper than CUDEM (p50 −6.29 m); its tide test was a tie | dropping = rebuild + re-run |
| the eight guard thresholds | do not list | — | no |
| the one-bed-only water rule (B2) | one rule for both beds | 50 km² connect 0.5–1.3 m lower in the 2012 bed; Sandy peaks < 0.15 m at most clusters | yes, if done |
| dune / seawall notches (A2) | fold into B2 as "tier edges trimmed" | 8.6 ha raised to the pre-storm crest; no score moves | rides on A1's re-run |

## 4. Can "which bed" be one rule?

**The rule that fits what was built:** for every source family, the 2012 bed takes the survey nearest to — and where one exists, before — October 2012; the present-day bed takes the newest; where only one survey exists, both beds share it. This is true for eHydro, the beach lidar, footprints, land cover and CN.

| departure | bed | size | handling |
|---|---|---|---|
| back bays, bay side of barriers, NE NJ land: 2013–14 surveys (nothing earlier exists) | 2012 | 36 % of CUDEM's area | covered by "nearest"; limitation C1 |
| inland NJ land from 2014–2019 lidar | 2012 | 7.9 % of area | limitation; inland ground barely changed |
| Little Egg: 2024 eHydro where the 2014 multibeam does not reach | 2012 | part of 4.5 km² | say "2014–2024" |
| Gowanus: 2020 survey under the 2013 one | 2012 | ~1 km of canal | say so |
| lower-only water rule and BlueTopo rule in one bed only (B2) | 2026 only | 50 km² | the one real break of "same method, different dates" |
| three fixes "2012 BED ONLY" | 2012 | < 5 ha | consistent: the 2026 sources are already right there |
| Hackensack / Raritan / Cooper / Big Timber paints, river hierarchy, assumed beds: identical in both | both | ~0.7 % | consistent with "only one survey exists", but these are 1915–1988, neither era |
| 30 % of the area (water) still CUDEM ≤ 2014; land lidar 2015–2024 | 2026 | 30 % | call it "present-day (2020s)" |
| NLCD 2012 kept as the base under NLCD 2025 | 2026 | none where 2025 has data | mechanics; describe as NLCD 2025 |

## 5. Sound, and worth documenting

- **The bed is reproducible from the catalog at point level:** 98.5 % / 98.3 % of 40,000 points within 0.5 m, median 0.000 m, 0 points with no tier.
- **No silent tier drops between the beds** (11-29 audit §4; I re-read both lists).
- **Every final2 paint is lower-only, confined and checked after the build:** 1,910 faces changed, all within 35 m of a painted pixel, 91.5 % within 60 m of the NHD Hackensack / Raritan polygons. The post-build gate reads the built sills (Raritan −2.50, Hackensack S2 −3.44, Big Timber −1.24 m) and fails the previous bed, as it should.
- **The final2 paints do no harm to Sandy:** ΔRMSE −0.0000 [−0.0008, +0.0008] (median, 50 m, n 163, waves off, paired).
- **The pre-storm dune choice and the CUDEM date analysis** (`logs/modern_bed_2026-10-28/cudem_survey_dates.md`) are careful and worth showing.
- **The river-bed hierarchy** is a properly stated rule with a testable criterion (the fill test).
- **The silted-vs-central Hackensack tie:** the tide result does not depend on trusting 1915 depths.

## 6. Proportionate ways to make the bed work more robust

1. Source-index raster + fix table (B3): the largest gain in explainability for almost no compute.
2. Input manifest with md5, and builders into git (A3, A4): about an hour.
3. One friction-sensitivity tide run in the two rivers (B1).
4. Fold the notch overlay into the adoption rebuild (A2).
5. A cold-rebuild test of one small overlay from its raw downloads (for example `cooper_drgare1980_v1`). A full cold rebuild of the beds is not proportionate: publish the merged DEMs instead.

## 7. Not checked

- No rebuild and no solve; the built subgrid tables were not re-derived (the 11-29 audit did that at engine level).
- The replay used 40,000 points with one seed, the same points for both beds. Shares below ~0.01 % are not resolved; "0 of 40,000" for CUDEM 1/3″ bounds it at roughly under 1 km², not at zero.
- Raw survey files were not re-read; sign and datum handling was judged from builder docstrings, catalog notes and the cross-checks on record.
- Roughness and infiltration were read at recipe level only.
- Weirs, drains, wavemaker and structure crests are A2's area.
- Licences: MODEL §10 is still "terms (verify)"; I did not verify them.
- The 91.5 % "in river" and 35 m confinement figures are from the 2012 diff file; I did not open the 2026 one.
