# Level-4 (12.5 m) quadtree support for Model 3.0.0: inventory + plan (2026-12-14)

Read-only inventory by an agent (nothing edited, no job), saved by the main session. Design of the refinement itself:
`logs/refine_rivers_2026-12-01/README.md` (A12: 57 channels, 239 km, +138 k faces). NHDPlus HR now in `data/nhdplus_hr/`.

## Bottom line

Neither the engine nor hydromt caps the number of quadtree levels. Only a few places in OUR code stop at level 3:
- **The merged-bed builder** (serial and parallel) hard-codes `LEVELS = (3, 2, 1, 0)` and silently skips
  `dep_subgrid_lev4.tif`. The one real silent-wrong.
- **The scorer's fallback** to `dep_subgrid_lev3.tif` is no longer "the finest level" on a 5-level mesh.
- **The A12 refinement file** is 48 of 57 MultiPolygons; hydromt crashes on those unless exploded first (and a
  `geom_type == "Polygon"` filter would silently drop 48 channels: the CLAUDE.md §5 polygon-list trap).

Everything else derives sizes from `level` / `nr_levels` (generic) or only uses `floodmap_hmax_lev3.tif` as a
filename (consistent everywhere; keep it). Facts:
- hydromt writes the per-level tifs BLOCK by block (whole 2000×2000 px blocks wherever a block holds ≥ 1 cell of that
  level; `subgrid_quadtree_builder.py` ~l.755–770; nj2's lev3 tif 13.5 GB = 765 blocks). The
  `build_merged_subgrid_dep.py` docstring ("only under faces refined to level L") is inaccurate.
- `nr_levels` means two things: quadtree levels in `sfincs.nc` (4 → 5) vs the 10 vertical table bins in
  `BuildParams.nr_levels` / `--nr-levels`. Never search-and-replace it.

## (a) Inventory

| file:line | assumption | breaks with lev4 | severity | fix |
|---|---|---|---|---|
| `scripts/build_merged_subgrid_dep.py:50` (`LEVELS=(3,2,1,0)`), used :162–171, :192, :307 | finest = 3 | lev4 ignored; strips take lev3 2×2 mean where a lev3 block covers them, else coarser, else NaN (holes → marks off-grid, MOTF dry). No error. | **silent-wrong** | discover levels from `dep_subgrid_lev*.tif`, require 0..L contiguous, cross-check `nr_levels` in the sibling `sfincs.nc`, refuse on mismatch; `--base-level` choices from the discovered levels |
| `nj_sfincs/subgrid_parallel.py:1532–1561` (`build_merged_parallel` uses `bm.LEVELS`) | same | same; the PRODUCTION path (`rebuild_subgrid_parallel.py:205`) for both 3.0 beds | **silent-wrong** | share the helper |
| `build_merged_subgrid_dep.py:107–132` (`_spot_check`, 4000 random base pixels) | finer level covers much of the rectangle | lev4 ≈ 1.4 % of the rectangle → ~50 checks, possibly 0; "0 of 0 wrong" passes | weak guard | sample where the finer level has data; refuse below N |
| `build_merged_subgrid_dep.py:1–35`, `:309` | "lev3 = finest" | misleading | cosmetic | rewrite (block coverage; lev4 4×4-meaned onto base) |
| `nj_sfincs/validate/core.py:794–806` (`subgrid_dep` → `dep_subgrid_lev3.tif`) | lev3 = finest | no merged raster on 5 levels: whole-rectangle lev3 1.56 m (75 GB) OOMs; windowed callers silently read a lev3-only bed | crash / silent | fall back only when finest ≤ 3 (v1.5 bit-for-bit); else raise "build merged" |
| `nj_sfincs/plots.py:126–131`; `gallery.py:384–387, 1094–1096`; `scripts/v4_first_results.py:411–414` | copies of that fallback | same | silent | route through `core.subgrid_dep` |
| `run_experiments.py:174–195` (`missing_merged_dep`); `tests/test_bed_arms.py:75` | message "lev3-only bed" | guards fine; text wrong | cosmetic | reword |
| `nj_sfincs/domain.py:538–544` (`merged_dep_base_level: int = 3` default); `:2906` (v4 = 2, inherited by nj2) | a Domain not built by `replace` from v4/nj2 gets 3 | 1.56 m merged raster, 75 GB, OOM | crash | define 3.0 via `replace(nj2…)`; pin with a test; optionally refuse a merged lattice > ~10 Gpx |
| hydromt `quadtree_builder.py:229` (`polbuf.exterior`); ours `scripts/build_refinement_nj2.py:536` already explodes | Polygon rows only | A12 = 48 MultiPolygon + 9 Polygon (1 hole) → `AttributeError`; filter-without-explode drops 48 channels | crash / silent | explode, then diff channel names (57 must survive) |
| A12 rows `zmin/zmax = ±100` | "ungated" | hydromt still runs `get_bathymetry_min_max` for zmin > −20000 | cost only | ±99999 or NaN |
| `logs/refine_rivers_2026-12-01/s4_select.py:22–30` (depth floor −4.5 m on the 25 m MEAN bed, +1 m water) | mean bed = channel depth; +1 m water | mean bed reads shallow over a narrow deep channel; Sandy's crest +2.5–4 m | dt-cost risk | re-check on the pixel bed at crest, or measure (step 9) |
| floodmap filename (`core.py:863,889`; `gallery.py:1178,1184`; `report.py:109`; `metrics.py:1248–1270`; `run_experiments.py:363`; `paired_hwm_bootstrap.py:152–157`; `retire_arm.py:108–117,249`; `export_share_floodmap.py:5–9,301`; `build_site_v2.py:23,84,390`; `check_buildings_adequacy.py:108`; `desktop_pull_backup.sh:44,186,221`; 4 tests) | `*_hmax_lev3.tif` = the floodmap | nothing (name only; lattice read from the merged dep) | cosmetic | KEEP the name; document as historical |
| `hpc/merge_subgrid_dep.slurm:9–15`; `hpc/stage_and_submit_v3.slurm:53–56` | — | lev4 window per tile 8192² (268 MB), ~1 GB/process: fits | none | comments |
| `scripts/burn_building_footprints.py:66` (`PIX = 3.125`) | comment | fine | cosmetic | reword |
| `tests/test_merged_dep.py` (4-level fixtures) | 4 levels | pass after the fix; no 5-level coverage | — | add a 5-level fixture |
| Already generic (checked): `subgrid_parallel.py:270–345, 958, 1240–1248`; `rebuild_subgrid_parallel.py`; `rebuild_subgrid.py` overlay; `sea_level.py:178–199`; `engine_snap_f32.py:11–41`; `weir_on_mesh.py`; `snapwave_domain.py:95,231`; `tide_surface.py:379`; `setup_face_z.py:75–79`; `export_share_floodmap.py:98`; `relocate_coarse_inflows.py:103`; `build_wavemaker_line.py:279`; `probe_mesh_size.py:108`; `premier.py`; `freeze_mesh.py`; dedupe / retire / backup | — | — | — | re-run weir u/v on the 3.0 mesh (Elizabeth / Rahway levees and the Cohansey gate cross A12 strips) |

The 11-14 probe already built a 5-level hydromt grid on this domain (`logs/nj2_refinement_2026-11-14/probe_v4_p3r2_inlets12.txt`:
184,168 faces at 12.5 m, 22 min, 13 GB RSS) — grid only.

## (b) Sizes and memory

- nj2 frame: mmax 936, nmax 1230, dx 200 m. Nominal lev4 tif 239,632 × 314,896 px (75.5 Gpx; 302 GB dense float32),
  written sparse by block. A12 touches ~264 lev4 blocks (±10 %; vs 765 lev3) → ~4.6 GB dep + 1.4 GB Manning per bed.
- Build: ~+3 min at 16 workers (parallel builder); lev4 tif + overview 5–10 min; the serial hydromt subgrid in
  `freeze_mesh.py` +1–1.5 h on its 6–9 h.
- Merged bed at base 2: lattice unchanged (59,920 × 78,736), de-rotated scorer rasters ~19 GB each; lev4 block-meaned
  4×4 onto 3.125 m; ~1 GB per merge process. Base 3 = 75 GB (OOM), base 4 = 302 GB.
- `nr_subgrid_pixels` is one value for every level in hydromt and our builder: lev4 pixel 0.78 m oversamples the best
  ~3 m tiers ~4× per axis; harmless, cheap (~12 km²). **Keep 16 px.**

## (c) Engine (`src-swomp-2`)

- No level cap: `quadtree_nr_levels` is `integer*1`; per-level arrays from it (`sfincs_quadtree.F90:104–111, 154–155,
  688–691`); nm ~3e8 < 2³¹ at level 5; subgrid reader per face / uv; structure snapping and SnapWave neighbours generic.
- Time step: per uv `min_dt = alfa / (max(√(g·hu), |u|) · dxuvinv)`, global min (`sfincs_momentum.f90:727`), hu = link
  average depth. A 12.5 m link stays ≥ 0.83 s only if hu ≤ 5.8 m. **At +1 m water the note's claim holds** (slowest
  new cell 0.918 s). **At Sandy's crest it does not:** deepest A12 cell at +3 m → hu ≈ 6.7 m → ~0.77 s (today's Cape May
  Inlet limiter also drops to ~0.80 s at crest) → a few crest hours ~5–10 % slower, a few % overall.
- Injection: 51 sources now inject into 156 m² cells (from 100–200 m cells), dry start above tide: worst
  velocity-limited case 0.625 s; the single-face zsmax spike grows (CLAUDE.md §5 source proximity). Verify with
  `timestep_analysis = 1` and the logged average time step on the first 3.0 window.

## (d) Implementation plan

1. **Merge level discovery** (`build_merged_subgrid_dep.py`): `levels_in(sg)` + `nr_levels` cross-check wherever
   `LEVELS` is used; docstring. Test: 5-level fixture in `tests/test_merged_dep.py` (res 0.5/1/2/4/8, base 2): lev4 4×4
   mean wins over lev3, lev3 fills lev4 NaN, partial blocks counted, stray lev4 beside a 4-level `sfincs.nc` refused,
   4-level outputs unchanged.
2. **Same in `subgrid_parallel.build_merged_parallel`** (shared helper). Test: parallel == serial on the 5-level fixture.
3. **Stronger spot check** (sample where each finer level has data; minimum count). Test: < 1 % lev4 coverage gets > 0
   checks; a planted wrong pixel fails.
4. **`core.subgrid_dep`**: fall back only when finest ≤ 3, else raise; route `plots.py` / `gallery.py` through it;
   reword `run_experiments`. Tests: lev0–4 without merged raises; lev0–3 still returns lev3.
5. **Domain + refinement**: 3.0 domain via `replace(nj2…)` (base level 2); A12 as a level-4 band, exploded, names
   diffed (57), ±99999 gating; inputs into `data/<nj3>_design/`. Tests: base level 2; all rows Polygon; max refinement
   level 4; channel-name set == A12's.
6. **Toy 5-level end-to-end** (~1 min): synthetic plane + channel DEM, level 1–4 polygons, subgrid at 4 px with tifs;
   assert `nr_levels == 5`, tifs nest, parallel == serial at 5 levels, merged finite under every active face,
   `downscale_floodmap_native` works; optional engine smoke run. (`scripts/make_snapwave_reproducer.py` builds a toy
   quadtree.)
7. **Probe** `probe_mesh_size.py` (`skip_subgrid`) on the 3.0 recipe: expect ~5.32 M faces, ~130 k at level 5.
8. **Freeze + beds**: freeze; both beds with `rebuild_subgrid_parallel`; diff the frozen-mesh file list vs nj2;
   `bed_audit`; weir u/v per bed; `source_proximity.py`.
9. **Engine gate**: short crest window per bed with `timestep_analysis=1`: dt, limiting cells, injection spikes.
10. **Cosmetic**: comments / docstrings; one line in CLAUDE.md §5 that lev3 is no longer the finest level.

Effort: steps 1–6 ≈ 2–3 days of code + tests; then the freeze (6–9 h serial), ~2.5 h per bed, gate runs.

**Scoring:** keep `merged_dep_base_level = 2` (3.125 m); lev4 strips block-meaned 4×4 (an 11 m creek ≈ 3–4 pixels).
0 of the 163 p26 marks lie in an A12 strip, 1 within 50 m. A native 0.78 m local product (e.g. a Vincentown inset)
from `dep_subgrid_lev4.tif` only if wanted, never scored. Expect a small non-bit-identical change to the merged bed in
the ~264 lev4 blocks (~645 km²): lev4 block data takes precedence over lev3 there.

## (e) Open questions (user)

1. Keep the `*_hmax_lev3.tif` name? (Recommended: yes.)
2. 3.125 m scoring for 3.0; a native 0.78 m local map for site / poster insets?
3. Missing merged bed raises for every domain from v3 on (lev3 fallback only for v1.5)?
4. Depth floor: re-derive on the pixel bed at Sandy-crest water, or accept a few % crest-hour runtime and measure (step 9)?
5. Freeze: serial hydromt subgrid in `freeze_mesh.py` (+1–1.5 h) or the bit-identical parallel builder?
6. Sources injecting into 12.5 m cells: baseflow wet start above tide in place, or gate injection transients first?

## Progress

- **2026-12-14: steps 1–3 DONE.** `scripts/build_merged_subgrid_dep.py`: `LEVELS` removed; `levels_in(sg)` finds
  `dep_subgrid_lev*.tif`, requires 0..L without a gap, and refuses when the sibling `sfincs.nc` has another `nr_levels`;
  `--base-level` validated against the found levels. `nj_sfincs/subgrid_parallel.build_merged_parallel` uses the same
  helper. `_spot_check` now samples half uniformly, half where the fine level has data (decimated read), refuses on
  fewer than `SPOT_MIN` = 20 checks when the level has data, and skips pixels a FINER level covers (`above`): with two
  finer levels the old check would have compared lev3 against pixels lev4 had won (caught by the new test, 1866 of
  2957 "wrong"). `tests/test_merged_dep.py` `TestMergedDepFiveLevels` (discovery, 4x4 lev4 means, partial block, lev3
  fill, stray-level refusal, gap refusal, parallel == serial): 11 tests OK. Cosmetic: the parallel builder's spawned
  workers print empty `Error in sys.excepthook` lines at shutdown (output identical; the existing parallel tests do
  not use the merged builder). Pre-edit copies: none needed (git has them).
- Next: step 4 (`core.subgrid_dep` fallback + `plots` / `gallery` routed through it), then 5 (3.0 domain + A12 band).
