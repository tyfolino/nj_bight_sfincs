# MODEL — NJ-SFINCS 2.0.x (model card)

**Current: Model 2.0.1** (adopted 2026-11-27; `MODEL_VERSION` in `nj_sfincs/premier.py` is set by the version-freeze
pass). One mesh (`nj2`), two bed options: the **2012 bed** (`nj2w_bed2012`, the Sandy hindcast) and the **estimated
present-day bed** (`nj2w_bed2026`, called "2026" in names; its land is 2015–2024 lidar, so "present-day (2020s)" in
text). This card is written from the **staged 2.0.1 run directories** (`sfincs.inp`, `sfincs.log`, `engine.txt`,
`provenance.txt`, the forcing files' own attributes), not from the 1.x text. What changed and when: [CHANGELOG.md](../CHANGELOG.md).
The 1.x cards: `git show v1.1.0:docs/MODEL.md`, `git show v1.0.0:docs/MODEL.md`.

> **2.1.0 — final beds FROZEN 2026-11-30 (user); paper runs submitted (jobs 64604376 / 64604377 / 64604378).** Both
> beds built by one method: the final2 channel paints on both; on the 2012 bed the dune / seawall notch overlay
> (raise-only) and the water rule A (inside NHD-mapped water only, a lower 2015–2024 lidar value replaces the DEM's flat
> water surface, lower-only, under every date-matched survey; 87.8 km²), so the two beds differ only by survey dates (§3).
> Sandy river inflow from USGS 15-min values (54 of 61 gauges; 7 daily means at local noon). Job 64603171 (hal0406):
> built table = prediction on every face and link; river gates pass.
>
> | domain | bed table | fingerprint | status |
> |---|---|---|---|
> | `nj2w_bed2012_final` | `_subgrid_nj2_2012_final3` | `faces=5181372 boundary_edges=4367 sha=71c9af048f8e2e02` | FROZEN |
> | `nj2w_bed2026_final` | `_subgrid_nj2_2026_final2` | `faces=5181372 boundary_edges=4367 sha=9f29b7aa86148b43` | FROZEN |
>
> Every paper number is re-made on 2.1.0 in one run set (`logs/paper_runs_2026-11-30/`). Until it is read, the numbers
> below are 2.0.1's; none of them is a 2.1.0 number. `MODEL_VERSION` moves to 2.1.0 (and the tag) when the run set is
> read and adopted.

**What it is.** A SFINCS (v2.3.3, patched) compound-flood hindcast of Hurricane Sandy, 28–31 Oct 2012, on the New Jersey
coast from Cape May to New York Harbor (the Upper Bay, the Kill van Kull, the Hudson to 40.860 N and the East River to
Hell Gate) plus Delaware Bay and the tidal Delaware, the Raritan, Newark Bay and the Arthur Kill, with the far banks
(DE / PA / Staten Island / Brooklyn / Manhattan) computed. Compound = NACCS storm tide at a drawn sea boundary and two
harbour cuts + SnapWave waves with infragravity (IG) energy put in the water by a wavemaker + wind + pressure + rain with
curve-number infiltration + 61 gauged river inflows, together in one run. Validated against USGS high-water marks, NOAA /
USGS gauges and the FEMA MOTF surge extent (§9); the same model, calm and raised, gives the sea-level-rise runs (§10).

Each method section below is **one rule paragraph + an exceptions table**: the rule is what a paper states; the table
lists everything that is not an instance of it (user criterion 11-30: "simple, defensible rules").

## 1. Identity (2.0.1, as staged and run)

| | 2012 bed | present-day (2026) bed |
|---|---|---|
| domain | `nj2w_bed2012`: `faces=5181372 boundary_edges=4367 sha(z,mask)=0f87265091209585` | `nj2w_bed2026`: same counts, `sha=f63e8ff0a984c598` |
| mesh | `nj2` (frozen 2026-11-15, `5759f6fa6cca6826`) + the J3 leak walls (`nj2w`, `668a7f853d6801e1`); face `z` = the bed's subgrid mean ground on 4,273,668 faces (`setup_face_z.py`) | same, face `z` from the 2026 bed |
| premier arm | `p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright` | `p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright` |
| flow bed (subgrid table) | `_subgrid_nj2_2012` (47-entry recipe incl. 16 base tiers; `provenance.txt`) | `_subgrid_nj2_2026` |
| weir file (md5) | `…dikes_levees_cohansey_seabright_nj2.weir` (`bd4cec78`), 52 polylines, **3,994** engine u/v | `…dikes_levees_cohansey_nwbulkhead_seabright_nj2_bed2026.weir` (`65925c6e`), 53 polylines, **4,057** u/v |
| drainage | `cohansey_bacons_neck_gate_checkvalve.drn` (`8ea24f65`), 1 check valve | same |
| wavemaker | `nj2_wavemaker_2012bed_5m_mhw_snapbeach.wvm` (`d24e0828`), 8 polylines, **7,934** u/v | the same file (the 2026 bed shares the line, user 11-16) |
| engine | `bin:v2.3.3-winddir-igk-igseed-wmseed-swomp-2-gf11@dd78d82a` (= `hpc/production_engine.txt`; gfortran 11.5, `-fopenmp -O3`) | same |
| premier run | job 64341533, `hal0307` (icelake), 64 threads, `restart_count 0`, solve 11,182 s, mean Δt 0.840 s | job 64523107, `hal0433` (emeraldrapids), 64 threads, uninterrupted, 9,361 s, mean Δt 0.726 s |
| twins | rain-off 64270363 (7,796 s); waves-off 64562158 (4,936 s); both uninterrupted | waves-off `p4-nowaves+…+weir-nwbulkhead+weir-seabright` |
| SnapWave calls capped | 21 of 73 (hours 0, 1, 13, 14, 17, 20, 25, 35–38, **42–49**, 55, 62); lowest %ok 89.0 (h 48) | 22 of 73; lowest %ok 89.8 (h 48) |
| window, CRS | `tstart` 2012-10-28 00:00 → `tstop` 10-31 00:00 (72 h), `tspinup` 3600 s; EPSG:32618; levels m NAVD88 | same |
| output | his 600 s (55 obs points + cross-sections incl. `hudson_cut` / `hell_gate_cut`), map 3600 s, `zsmax` blocks 21,600 s, restart 21,600 s (removed at finish) | same |

**Verify the fingerprint** (reads `z` and `mask` from the run's `sfincs.nc`, checks obs points and output):

```bash
NJ_DOMAIN=nj2w_bed2012 python -m nj_sfincs.premier "experiments/nj2w_bed2012/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
```

Trust neither a name nor a count: the bed domains on this mesh share face and edge counts and only the sha tells them
apart. The fingerprint covers `z` and `mask` only: a weir, boundary or bed-TABLE change does not move it (the 11-28
normal-weather weir swap re-defined arm names without a fingerprint change), which is why every `metrics.csv` row also
records the weir md5, the `subgrid` key@hash and the engine label. Read nothing before `output WHOLE`.

## 2. Domain and mesh

**Rule.** The model covers all ground that the NACCS Sandy peak + 3 m reaches from the sea, ending landward on high
ground. Each river is cut at the first dam or fall line at or above today's head of tide; where it has neither inside the
Sandy + 3 m reach, where that reach ends. Water level is imposed along a line through NACCS save points seaward of the
surf zone and across two short harbour sections, using every save point within 2 km that stays wet and, on the open
coast, lies deeper than 8 m. The landward edge is open only for rain runoff; where the +2 / +3 m test runs showed water
reaching it, and at every river cut, it is closed. Cells are 25 m where the bed lies between −8 and +3 m along the ocean
shore, inlets and bay margins and within 50 m of channels narrower than 50 m; 50 m over the remaining floodable land and
bays; 100–200 m on the shelf. Lower, Raritan and Sandy Hook Bays and New York Harbor are computed, because an
interpolation between gauges outside a bay cannot produce its interior tidal maximum (FINDINGS part 2; argued from
geometry, not from the score).

As built (`sfincs.log`, `domain.py`, the NACCS file's attributes):

| item | value |
|---|---|
| faces / active | 5,181,372 / **4,300,646** active (200 m 51,621; 100 m 250,041; 50 m 2,234,014; 25 m 1,764,970); quadtree 4 levels, base 200 m, rotation 0.925°; 16 subgrid pixels per cell (3.125 m), 10 levels |
| ring | `data/nj2_design/region_nj2_vertices.csv`, 201 named vertices (hand-edited, checked by `scripts/audit_region_v4.py`) |
| sea line | `data/nj2_design/waterlevel_line_nj2.csv` (99 vertices, v4's line south of the Narrows byte for byte; arms `delaware_mouth`, `ocean`, `lower_bay_entrance`, `rockaway_inlet`, + the C&D canal) |
| harbour cuts | `hudson` (40.860 N, 1,941 m, `cut_hudson_nj2.csv`) and `hell_gate` (684 m, `cut_hell_gate_nj2.csv`) |
| forced cells / support points | 4,450 `mask 2` cells, **244** NACCS save points (max gap 3.96 km, 97.7 % of cells within 2 km of one) |
| outflow faces | 4,282 (`mask 3`); mean-ground 1st percentile 5.5 m, median 15.0 m, none below 3 m (audit A2) |

**Exceptions** (full lists: supplement tables; `nj_sfincs/domain.py` holds every one with its reason):

| exception | why |
|---|---|
| Jamaica Bay outside the domain (7.9 km wall) | out of scope; Rockaway Inlet is forced |
| Cohansey and Neshaminy keep the +3 m reach; Maurice cut on the Union Lake dam crest | the fallback clause of the river rule (no dam / fall line inside the reach) |
| 13 named river cuts, Christina on a bent line | instances of the river rule; listed with their gauge |
| 31 named wall boxes (13 river cuts, 11 gate-found leak walls, Cape Henlopen ×2, Jamaica, 4 at Hell Gate / Astoria / Millville) | instances of the edge rule, each found by the +0 / +2 / +3 m waves-off gate runs |
| Hell Gate cut | NACCS at the cut peaks 3.60 m against the Battery's 3.44 (low by ~0.1 m before the storm); not corrected (§7) |
| 1,532 refinement polygons under 13 names (1,501 from the narrow-channel rule) | the named urban waterfronts go in a supplement table |
| no NY buildings; Manhattan / Brooklyn / Queens computed coarse | NJDEP footprints are NJ-only (a data limit) |

## 3. Beds

**Rule (audit A1 §3).** Each bed starts from one topobathymetric DEM (NOAA CUDEM 1/9″), with the open-coast beach and
dune taken from the last lidar flown before the storm (2012 bed) or the newest lidar (present-day bed), land outside
CUDEM from state and national lidar, and the outer shelf from GMRT. Four corrections follow, each lower-only or
raise-only and confined to mapped water or mapped structures: (1) a lidar water surface is not a bed — wherever the DEM
holds the water surface, soundings replace it, in the order channel survey nearest the target date, then NOAA survey or
chart, then an assumed section (flagged); (2) lakes stand at their pool; (3) bridge decks and pile-supported piers are not
ground; (4) buildings are raised 10 m. Barriers narrower than a cell are weirs, not bed (§5).

**Which survey (the date rule).** For every source family the 2012 bed takes the survey nearest to — and, where one
exists, before — October 2012; the present-day bed takes the newest; where only one survey exists, both beds share it.

| rule | source | why | share of active area, 2012 bed (2026 bed) | entries |
|---|---|---|---|---|
| B1 topobathy | NOAA CUDEM 1/9″ (NJ + Delaware tiles) | the only seamless land-to-shelf DEM | 86.5 % (29.8 %) | 2 |
| B2 beach and dune | USACE NCMP 2010 topobathy lidar (2012); 15 lidar projects 2015–2024, newest wins (present-day) | Sandy and later nourishment reshaped the beach | 1.1 % (61.5 % with all modern land) | 1 (2) |
| B3 gaps | NJ 10 ft lidar DEM; USGS 3DEP 1/3″; GMRT; CoNED (one box) | land CUDEM does not tile; deep shelf | 8.5 % (0.3 %) | 4 |
| C1 water | eHydro → NOS survey / ENC → assumed section (2026 adds BlueTopo where a named survey is newer than CUDEM, and the newest eHydro) | DEM water surfaces block channels | ~1.5 % (~5.6 %) | most of the list |
| C2 lakes | NHD outline + lidar pool level; NID dams | fake pits and fake storage | 0.1 % | 4 |
| C3 decks, piers | OSM / NBI bridges; eye-checked pile-pier list | lidar puts decks on the bed | < 0.05 % | 5 |
| C4 buildings | NJDEP footprints (2012); USA Structures 2025 + Microsoft (present-day) | sub-grid blockage | 2.5 % (2.6 %) | 1 |

Shares: replay of each recipe at 40,000 random points over the active faces (`logs/paper_audit_fable_2026-11-30/a1_beds/c2_tier_shares_*.csv`;
reproduces the built bed within 0.5 m at 98.5 % / 98.3 % of points). All hand fixes together set ~0.1 % of the area,
but they are the entries that open or close flow paths. Every entry, its rule, how it was found, its independent source
and its measured effect: the **fix table**; every source with its survey dates: the **vintage table**
([BED_QUALITY.md](BED_QUALITY.md), `logs/docs_2026-11-30/`). Merge mechanics: hydromt merges the 16 base tiers (first
valid wins); overlays are painted nearest afterwards (`scripts/rebuild_subgrid.py --overlay`), `:min` = lower-only.

**Named exceptions** (not instances of a rule):

| exception | bed(s) | why |
|---|---|---|
| CoNED box at Ward Point (lon −74.312…−74.232, lat 40.464…40.534) | both | CUDEM draws real land as bay there; 0.43 % of the area |
| upper Hackensack (NOS H03725 1915 via BlueTopo, 1971 dredged depth, Route 3 floor −6.0 m) and upper Raritan (dredged areas 1956 / 1962 / 1988 + two constructed links) | both (final2) | no modern survey; without them the tide loses a further 30–45 % of its range |
| Big Timber slot, Cooper River dredged depth (1980) | both (final2) | a deck and a flat water surface across a tidal creek |
| upper Gowanus (2012: assumed −2.69 m; 2026: the −3.20 m design cap) | both | no survey |
| assumed creek and head-of-tide beds (52 Delaware Bay creeks at the NJ DEM fill constant −1.067 m; heads of tide 1.2 m below MLLW; above-falls reaches at 3DEP surface − 1.20 / 0.55 m) | both | C1's last tier; flagged ASSUMED |
| developed-land Manning n 0.04 in NJ only (NY / PA / DE keep NLCD n 0.10–0.13) | both | a **calibrated** value: found from the Newark MOTF miss, accepted on MOTF CSI 0.771 → 0.779 (1.1.0). The state-line split is a data limit (buildings are burned in NJ only) |

**Departures from the date rule** (state as limitations): in the 2012 bed the back bays, the bay side of the barriers
and NE NJ land are 2013–14 surveys (nothing earlier exists; ~36 % of CUDEM's area), inland NJ land is 2014–2019 lidar
(7.9 % of the area), Little Egg channel is 2014 / 2024, the Gowanus 2020 survey lies under the 2013 one; the river paints
and assumed beds are 1915–1988 in **both** beds. In 2.0.1 the lower-only water rule and the BlueTopo rule exist in the
2026 recipe only, so "2026 − 2012" is partly a method difference (~50 km² of creek / marsh connect 0.5–1.3 m higher in
the 2012 bed) — 2.1.0 removes that (D1). Roughness: NLCD 2012 (2012 bed), NLCD 2025 over it (2026 bed), `manning_water_v4`
(0.02 on lakes / non-tidal rivers), `manning_channel_v4e` (0.02 in surveyed channels). The engine ignores `manningfile`
when a subgrid file is given ("manningfile input will be ignored", `sfincs.log`): roughness lives in the subgrid table.

**Wave bed.** SnapWave never reads the subgrid; its whole bed is the mesh face `z`, which the flow never reads (§63 (a)–(b)).
Face `z` = the flow bed's subgrid mean ground (`z_zmax − z_volmax / area`), which includes the building burn. In 2.0.1 the
face `z` is the BASE bed's: the final2 bed tables (`_subgrid_nj2_{2012,2026}_final2`) exist but carry the old face `z`,
which is why 2.1.0 registers new domains.

## 4. Forcing

**Rule.** Storm tide is NACCS (USACE CHS ADCIRC + STWAVE, storm 001) used as published with a datum conversion only, no
bias correction; wind is NACCS where it has over-water save points, ERA5 elsewhere, blended over 15 km, with ERA5
pressure; rain is AORC; all USGS-gauged tributaries enter as discharge at the cut, scaled by drainage area; SnapWave runs
wherever ocean swell can reach and is off in the sheltered harbour, forced by NOAA CORA SWAN wave parameters, and
infragravity motion enters through a wavemaker near the −5 m contour. Every physical parameter is the engine default
unless listed in §6.

| process | as staged (2.0.1, both beds) | file / source |
|---|---|---|
| storm tide | NACCS "Validations_BaseConditions+1Tide, ADCIRC ST_Validations, SimB1HT, Post0, storm 001"; 244 points × 15 min, padded 10-24 → 11-01; MSL(1992) → NAVD88 per point by NOAA VDatum (LMSL→NAVD88); `-99999` dry flags never interpolated; CHS +0.155 m steric already in the product; NACCS INCLUDES offshore wave setup (seaward of the line; SnapWave shoreward, no double count, §22–23) | `data/gtsm/naccs_sandy_nj2.nc` (support sha `9b154eb454808555`) → `netbndbzsbzifile` |
| boundary weighting | the engine takes the two nearest support points with inverse-distance weights (`sfincs_boundaries.f90` l. 545–579, read in the production source) | — |
| wind, pressure | NACCS ADCIRC01 save-point wind (1,901 points) linear-Delaunay, blended into ERA5 (bilinear) with a 15 km half-cosine taper; pressure ERA5; 500 m grid, 30 min; written in the engine's corner convention; `baro 1`, `pavbnd 0` (NACCS already carries the inverse barometer) | `netamuv`, `netamp`; `scripts/build_wind_naccs_blend.py` |
| wind drag | `cdnrb 3`, `cdwnd 0 / 28 / 50 m s⁻¹` → `cdval 0.001 / 0.0025 / 0.0025` (flat above 28 m s⁻¹; exceeded in 0.02 % of grid-time) | `sfincs.inp` |
| rain | NOAA AORC v1.1 hourly APCP (zero over the open shelf: AORC's land mask) | `netampr` |
| infiltration | `cnb` (curve number with recovery), AMC factor 1.5 (ERA5-Land; bracketed by 1.0 and 2.38 runs on 1.0.0); CN from NLCD × SSURGO HSG, ksat from SSURGO | `sfincs_cnb.nc` |
| rivers | 61 inflows, USGS **daily-mean** discharge stamped at 00:00 and interpolated linearly (4 steps; totals 550 / 1,188 / 2,205 / 1,634 m³ s⁻¹), area-scaled outside the ring (ratio ≤ 1.5 → ratio; > 1.5 → ratio^0.8), placed ~150 m inside the cut in the channel | `netsrcdisfile` (`usgs_sandy_discharge_v4_refreeze`) |
| waves | CORA SWAN (NOMAD mesh v1e) Hs / Tp / direction at 69 points, spread a constant 30°; the engine reduces the imposed directions to one Hs-weighted mean per call (upstream design) | `data/waves_v4/cora_waves_v4.nc` (built 2026-09-29) → `snapwave.b*` |
| infragravity | Herbers IG at the wave boundary (`snapwave_igwaves 1`); the water gets IG only through the wavemaker line (8 pieces, 7,934 u/v, MHW − 5 m snapped seaward of the beach, 600 m inlet setback; §45, §62) | `sfincs.wvm` |
| start | `zsini 0` + a binary regional start: the Overpeck pool held at −1.005 m on 10,700 faces (`sfincs_ini_regional.bin`, real*4, 4,300,646 values); 49 h before the NY peak (a cold start needs ~36 h) | template |

**Exceptions:** SnapWave off over the Upper Bay / Hudson / East River and Newark Bay (two boxes); inflows moved by
hand into their channel (audit A2 counts 4, A6 12 + 4: *reconcile*) and three gauges summed at Bound Brook; NACCS's 8 m depth screen applies seaward of
northing 4,476,000 only. **Known consequences** (state, do not correct): the boundary is 0.13–0.30 m low before the
storm at 11 of 13 NOAA gauges (mean −0.19 m; the product's 1992 MSL epoch; the +0.115 m epoch term runs as a
sensitivity pair, D2); the daily-mean river flow leads by ~12 h; the blend's marine-exposure wind reads 1.33–1.44× over
land at Bergen Point / Delaware City.

## 5. Structures

**Rule.** Flood-control structures narrower than a cell are weir lines (coefficient 0.6): federal levees at their NLD
crest, seawalls and dikes at the lidar crest along the line; gates closed for storms, open for normal weather; failure
is not modelled.

| structure (2.0.1) | bed | crest source | note |
|---|---|---|---|
| Keansburg levee system (4 pieces) + the Pews gap closed | both | NLD centreline / crest | stop logs in, gates held (§38) |
| Overpeck tidal dam **open**; the bypass sill kept | both | — | exception: the dam does not hold a 3 m surge (valley 0.93 → 2.37–2.44 m vs NACCS 2.25 on 1.1.0) |
| Elizabeth River South (right + left bank), Rahway South Branch (right bank), the 85 m Bayway wall, 3 tie-ins, 11 ground guards | both | NLD crest; lidar ridge for the guards | gates closed; no observation inside the leveed areas |
| Delaware bayshore / back-bay dikes and levees (24 structures, 25 lines; found by a leveed-area / daily-tide over-reach audit, `logs/weirs_dikes_levees_2026-11-12/`) | both | levees (e.g. Rohm & Haas, Chester, Henby): NLD crest; dikes: lidar maximum within 30–60 m ("locators, not surveyed dike lines") | Port Penn gate **open** (exception); Pennsauken levees skipped (exception) |
| Cohansey Bacons Neck tide gate | both | line + `sfincs.drn` check valve (drains seaward only) | exception |
| Sea Bright – Monmouth Beach seawall (2 polylines, 40.309–40.395 N) | both | the 2012 bed's transect crest, notches capped to the intact neighbours | Edgewater club frontage left open (a real gap) |
| North Wildwood beachfront bulkhead (2nd → 16th Ave, 1,164 m, 18 vertices) | 2026 only | 3.66 m NAVD88 (city code ch. 178) | built after 2012 |

Engine u/v: **3,994** (2012) / **4,057** (2026). The engine drops a point whose crest is ≤ the link's `uv_zmin`, so the
count is per bed; predict it with `logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py`. Measured effect on the
Sandy marks (paired, median, 50 m): dike set ΔRMSE −0.0003 [−0.0007, +0.0001] (waves off, n 163), Elizabeth / Rahway
+0.0000 (1.1.0, n 119), Sea Bright −0.0007 [−0.0058, +0.0022] (n 98, outside the NY-bay noise band). Structures are the one
cluster that does not compress to a rule: the supplement lists each line with its crest source and the observation
that prompted it. The **normal-weather** file used by the calm runs (§10) is a separate set (closures open, Overpeck
shut, dike gates shut, Port Penn open, Cohansey valve): `…modern_normalweather_dikes_levees_cohansey_nwbulkhead_seabright_nj2.weir`
(`5e535d1a`, 61 polylines, 4,108 u/v on the 2026 bed).

## 6. Engine and numerics

**Rule (audit A3 §3.3, with 2.0.1's numbers).** Simulations use SFINCS v2.3.3 (subgrid quadtree, first-order upwind
advection, α = 0.5) coupled to its stationary wave solver SnapWave, with wind growth, 5° directional bins over 360° and
hourly wave updates. Infragravity energy is generated at the wave boundary following Herbers and introduced to the flow
along a wavemaker line near the 5 m contour. Four source changes were made: a correction to the direction of the imposed
boundary spectrum when wind growth is active (reported merged upstream, Deltares PR #371, 2026-10-08 — *verify before
writing "merged"*), two corrections taken from v2.4.0 (infragravity wavenumber; wavemaker orientation — *equivalence to
v2.4.0 not diffed*), and fixed seeds for the two random-phase draws, so that a run repeats exactly and represents a
single realisation of the infragravity signal. The wave solver's directional sweep was parallelised without changing
its output. The wave solver reached its iteration limit in **21 of 73** hourly calls of the 2012-bed premier, including
hours 42–49 (the peak surge), with at least **89.0 %** of its 3,386,040 nodes converged; wave heights are therefore not
interpreted individually. All runs were uninterrupted.

| patch (`hpc/patches/`) | kind | what it changes | evidence |
|---|---|---|---|
| `nj-winddir-fix-1` | bug fix | with `snapwave_wind = 1` the boundary spectrum was rotated to the mean WIND direction (0 of 73 h correct); now centred on the imposed mean direction | §43 |
| `nj-igk-fix-1` | backport | IG wavenumber from the IG frequency; wavemaker angle factor `max(−sin φ, 0)` | §47, §49 |
| `nj-igseed-1` | reproducibility | fixed seed before the Herbers draw, every call | §44 (a)–(d) |
| `nj-wmseed-1` | reproducibility | fixed wavemaker seed; phase in closed form from model time (real*8) | §44 (j) |
| `nj-swomp-1`, `nj-swomp-2` | speed | OpenMP over per-node loops; level-by-level Gauss–Seidel sweep | §20 |
| hydromt `quadtree_mixin_pad2` | builder fix | pads a one-cell-wide chunk to two cells | — |

**Non-default settings** (the premier's `sfincs.inp`; everything else is the v2.3.3 default — *each key's default not
re-checked against the source table*):

| group | settings |
|---|---|
| waves | `snapwave 1`, `snapwave_wind 1`, `snapwave_dtheta 5`, `snapwave_sector 360`, `snapwave_gamma 0.78`, `snapwave_alpha 1`, `snapwave_fw 0.01`, `snapwave_niter 200` (logged cap: 50), `snapwave_hmin 0.01`, `snapwave_igwaves 1`, `dtwave 3600` |
| flow | `alpha 0.5`, `advection 1`, `coriolis 1` (`latitude 39.86`), `viscosity 1` / `nuvisc 0.01`, `huthresh 0.01`, `btfilter 60`, `tspinup 3600`, `rhoa 1.25`, `rhow 1024` |
| meteo | `baro 1`, `pavbnd 0`, `dtwnd 1800`, `cdnrb 3`, `cdwnd 0 28 50`, `cdval 0.001 0.0025 0.0025` |
| other | `infiltration_type cnb`; binary `inifile`; subgrid 10 levels at 3.125 m; `weirfile`, `drnfile`, `wvmfile` |

**Reproducibility, and where it was measured.** The production binary's sha256 (`dd78d82a…`) matches `BUILD_INFO` and
every run's `engine.txt`; applying the tracked patches to upstream `091f531a` reproduces the production source with 0
differing lines (audit A3). **Bit-identity of the parallel build was measured on the v4 mesh** (the 1.0.0 premier, full
72 h, map + his, 16 and 64 threads, with a negative control; `logs/snapwave_fullrun_2026-11-01/`) — **not yet on nj2, and
never across CPU types with swomp-2** (the 2012 premier ran on icelake, its twins on emeraldrapids). Seeded runs repeat
bit for bit across nodes on the pre-swomp engine (§44 (d)). `NJ_SWOMP_WAVEFRONT` and `OMP_NUM_THREADS` are not yet in
`engine.txt`. Planned: one exact repeat of the 2012 premier on the other CPU type, inside the nj2 null set.

## 7. Known limits, and what is OUT

Mark residuals: model − observed, **median estimator, 50 m (a ±16-pixel ≈ 100 m square window), q ≤ 2, native 3.125 m
floodmap**; 2.0.1 2012 bed unless stated.

- **SnapWave does not converge through the peak** (§1, §6). Irene caps 58 of 100 calls (lowest %ok 84.0), the 23 Dec
  2022 run 70 of 103 (84.8) (`logs/paper_tables_2026-11-30/out/t2_snapwave_caps.txt`). Peak `hm0` reaches 15.7–18.3 m at hours 40–46 on 10–320 faces; 1,200–3,400 faces have
  `hm0` > 1.5 × depth each hour. Never publish an unclipped `hm0` map; report the wave contribution through water levels.
- **Waves-on runs carry a noise band, not yet measured on nj2.** On the v4 mesh (two `rhoa` × 1.00008 copies, 1.0.0):
  gauge peak band median 2.1 cm, max 10.4 cm; per mark p90 8.3 cm, max 18 cm. On nj2 single waves-on pairs moved the 21
  Raritan Bay marks by a median −0.185 m (2026 bed, Sea Bright weir added): treat the NY-bay band as ~0.1–0.2 m until the
  nj2 null set is run. Bed and structure effects are measured on **waves-off** pairs (`zsmax` p99 0.18 mm).
- **Monmouth coastal lakes.** The five `lake_outlet_blocked` marks (6121, 6122, 6124, 6129, 6130) carry nearly half
  the squared error (46 %): RMSE 0.318 with them, 0.237 without (n 158). Only 6122 and 6130 are among the largest
  misses (ranks 1 and 2 of 163; 6129 12th, 6121 17th, 6124 147th; 2.0.1 premier, median 50 m, 12-02). Their outlets are closed at the modelled peak (dune breach
  and overwash at Wreck Pond / Deal Lake are not modelled); 6124 and 6129 lean on the wavemaker (measured on 1.0.0). Do not use these lakes' peaks. The flag is computed from
  the bed, so the 2026 bed flags 3 marks (6121, 6122, 6124), not 5 (`data/validation_nj2/protocol_2026-11-30/lake_flag.csv`).
- **Boundary low before the storm** (§4): −0.13…−0.30 m at 11 of 13 NOAA gauges in the quiet window; peak bias at
  complete NOAA records −0.05…−0.24 m, +0.50 at Atlantic City (NACCS +0.43 high 3 km away).
- **Hell Gate forcing high at the peak** (2.0.0 test): a −0.25 m arm moves the East River bias +0.106 → +0.022 and the rest
  of the harbour and Raritan Bay ~3 cm; not adopted (an offset fitted to Sandy is tuning). On 2.0.1 `east_river` bias
  +0.116 (n 13). The harbour is bracketed by three forced sections of one product, so harbour skill is not an
  independent test of the boundary.
- **Delaware.** Few marks (2 river, 1 bay shore); NOAA peak errors Lewes −0.19, Philadelphia −0.18, Newbold −0.19 m;
  storm lows miss by −0.4…−1.0 m (measured on 1.x; the growth upriver is unexplained).
- **Upper Hackensack / Raritan beds are 1915–1988 charts** in both beds; after the final2 paints the 2026-bed spring tide
  reaches 0.99 of the Battery's range at Hackensack (NOAA 1.33) and Raritan M2 / NOAA 0.62–0.83. Bed vs friction undiagnosed.
- **Present-day bed checked on tides only** (and the Dec 2022 run): high water within 2–3 cm of NOAA on the coast,
  harbour and bays; low by 0.14–0.18 m in the upper Delaware (with base flow), 0.18 m on the Passaic, 0.14 m on the
  Raritan above Sayreville, 0.18 m on the Great Egg Harbor River.
- **New York Harbor** is computed coarse away from its narrow channels, with no NY buildings and no waves. FEMA MOTF is
  NJ-only, so NY extent is judged by its 31 marks alone.
- **MOTF agreement vs 1.1.0** (2.0.0, `logs/csi_dip_2026-11-18/`, Experiment 1 `logs/csi_dip_design_2026-11-22/`): CSI 0.795
  vs 0.803; the loss is POD in the Hackensack Meadowlands and Newark Bay. In the harbour's own water the dip is the
  computed harbour boundary (5–7 cm lower peaks); up the Hackensack and on the marsh the finer mesh is ~60–65 % of it.
- **Inflow pile-ups on coarse faces** (Ridley, Chester, Frankford, Red Clay, White Clay, Christina, Salem at Woodstown:
  metres above a ~0 m bed; measured on an earlier configuration of this mesh). Do not read depths there.
- **Buildings:** NJ only, ground + 10 m; overtopping at large SLR uncounted.

| not represented | consequence | evidence |
|---|---|---|
| morphology: dune erosion, breaching, overwash (fixed bed) | Wreck Pond / Deal Lake stay closed; a breach arm reaches 6130 and overshoots 6129 | part 4 (h), (j) |
| wave run-up, splash, overtopping (still-water model) | oceanfront run-up marks are upper bounds | part 4 (h) |
| storm drains, outfalls, culverts | closed-basin lakes fill by rain and drain nowhere | §59 |
| structure failure | weirs hold all run | §38 |
| wave diffraction; per-point boundary direction | one mean boundary direction per call (up to 25° from individual points at h 48) | §43, §48 |
| rivers above today's head of tide | out by design | part 4 |

## 8. Behaviours a user must know

- **A resumed run is not the run.** A restart file holds `zs`, `q` and the boundary `uvmean` only (not the SnapWave
  field, advection velocities, `zsm`, the wavemaker filter or `cna` soil state). Every 2.0.1 Sandy run is uninterrupted
  (`restart_history.txt`: `segments: 0`); check it before pairing.
- **Wave forcing from a capped call is held for the hour** while the surge rises; on v4 a capped call once put a ~1 m
  pulse into the Delaware River (§44 (h)).
- **Rain ponding depends on the window**: closed coastal lakes still rise at `tstop`.
- **Meteo files are in the engine's corner convention** (`nj_sfincs/meteo_grid.py`); use `meteo_grid.true_centres`.
- **Maps:** "flood depth" is water above the PIXEL ground on normally-dry land only; peak water level (`zsmax`) is a
  separate map (CLAUDE.md §6). The floodmap bleeds onto inactive ground: screen with `validate.simulated_mask`.
- **`provenance.txt` forcing labels are stale** (it says `cora_waves_nj`, `naccs_blend`, `aorc_sandy_nj`): trust `sfincs.inp`,
  the arm and the forcing files' own attributes (quoted in §4).

## 9. Validation

**Protocol (audit A4 §C, adopted and frozen as id lists, decision D4; implementation `data/validation_nj2/protocol_2026-11-30/`,
`logs/scoring_protocol_2026-11-30/`, agent E).** Sandy is scored against three kinds of observation, with no observation
removed on the basis of model performance. (1) **High-water marks:** all USGS STN marks for Sandy inside the model domain
that USGS rates Excellent or Good (n = 163). The modelled peak at a mark is the median over flooded pixels (depth ≥ 0.15 m)
in a 100 m × 100 m window on the 3.125 m flood map; a mark the model leaves dry is scored at the lowest ground in the
window. Report median |error|, the share within ±0.25 and ±0.5 m, bias, and RMSE with a block-bootstrap interval. One
subset is reported beside the total: marks on water bodies that the fixed bed keeps closed to the sea at the modelled peak,
identified from the bed alone. (2) **Gauges:** every NOAA and USGS gauge and storm-tide sensor in the domain whose record,
or USGS's published crest, contains the peak (n = 47); distance to the forced boundary is tabulated, not used to exclude.
(3) **Flood extent:** FEMA's MOTF surge extent, on normally dry land (ground ≥ MHHW) inside New Jersey where FEMA's grid has
data, as a consistency check, with a bathtub baseline beside it.

| kept rule (exception to "nothing removed") | why |
|---|---|
| the lake-outlet-blocked subset (5 marks, 2012 bed) — reported beside, never instead | a rule computed from the bed; names a process out of scope |
| Salem marsh gap box; MOTF valid on NJ land only | missing data in FEMA's own grid |
| Great Kills series −0.34 m; Christina gauges NGVD29 → NAVD88 | instrument / datum facts with independent evidence |
| published crests where the archive has the storm-day hole; pre-failure reads; 30-min mean for storm-tide sensors | like-for-like comparison rules |

Dropped from the headline under the protocol: the "noted" marks (post hoc), one-sided weir reads, the four Newark Bay
MOTF boxes, the "40 fair gauges" and the creek-not-resolved list, the rain-off twin as the extent reference (it is a
sensitivity row). Two details of the scorer to state: the window is a ±16-pixel square, and a pixel counts only if its
ground ≤ observed + 0.5 m (`GROUND_CAP`; touches 2 of 163 marks).

**Scores of 2.0.1, 2012 bed** (both runs uninterrupted, production engine; `experiments/nj2w_bed2012/metrics.csv`,
`logs/paper_audit_fable_2026-11-30/a4_validation/`). 2.1.0 numbers replace these when the run set is read.

| target | n | value |
|---|---|---|
| HWMs, all | 163 | median \|error\| **0.105 m**; 85 % within ±0.25 m, **94.5 %** within ±0.5 m; bias **−0.043**; RMSE **0.318** (2.0.0 iid CI [0.22, 0.42]) |
| HWMs, without the 5 lake-blocked | 158 | median \|error\| 0.103; bias −0.015; RMSE 0.237 |
| HWMs, the four harbour basins new in 2.0 (a spatial holdout: added 11-03/04, first scored after the freeze) | 41 | median \|error\| 0.097; bias +0.069; RMSE 0.164 |
| NACCS nearest always-wet save point, no SFINCS (forcing baseline) | 163 | RMSE 0.364, bias +0.018 (SFINCS 0.322 / −0.032 on 2.0.0); without the lakes 0.342 vs 0.242; Raritan Bay 0.50 vs 0.25 |
| gauges, peak | 47 | RMSE **0.222**, bias −0.075, 85 % within ±0.25 m; 21 of 29 timed peaks within ±60 min |
| gauges, waves off | 47 | RMSE 0.280, bias −0.187 |
| MOTF, all NJ land > 0 m (current scorer keys) | — | CSI 0.794 / POD 0.858 / FAR 0.085 (rain-off twin 0.810) |
| MOTF, normally-dry NJ land | — | 1.1.0: CSI 0.718 (rain off 0.743); **2.0.x to compute** (38 % of the all-land hits lie below MHHW) |
| Irene (out of sample; 2012 bed, 2.0.0 structures — no Sea Bright line) | 38 gauges | peak error RMSE 0.281, mean −0.145, median −0.209 m (waves on) |

**Sensitivities on 2.0.1 / 2.0.0** (paired, median, 50 m, n 163): waves off − on ΔRMSE +0.149 [+0.055, +0.250] iid,
[+0.024, +0.303] basin blocks — **+0.040 without the 5 lake marks**; rain off − on +0.010 [+0.001, +0.019]; 2026 − 2012 bed
+0.044 [−0.003, +0.123] (+0.018 without the lakes; partly a method difference, §3). Not yet run on nj2: wind off / ERA5
wind, rivers off, wavemaker off (measured on 1.0.0 only: −0.077 [−0.145, −0.021], −0.005 without the lake marks), the
epoch +0.115 m pair (D2), the null set. All are in the paper run set.

## 10. Sea-level-rise (calm) runs

**Rule (audit A5, recommended design; D3).** One configuration, five sea levels: the present-day bed, structures as
operated on an ordinary day, astronomical tide for one lunar month, raised by one uniform offset at every boundary
point; nothing else moves (no wind, pressure, rain, waves or infiltration). Products per level: depth at the spring tide
(month maximum) and at mean higher-high water, on normally-dry land (ground ≥ VDatum MHHW 1983–2001), area ≥ 0.15 m by
region and land cover; area as a curve against sea level, read at any STAP year or percentile by interpolation.

Boundary files (one uniform offset on the B tide file, plus the +0 validation rung `p000`):
`data/nj2_design/tide_slr_2026-11-30/` (`logs/paper_runs_2026-11-30/slr/make_tide_slr_paper.py`).

| level (m above the 1983–2001 datum) | name |
|---|---|
| **0.233** (STAP 2025 central, Atlantic City, linear between 2020 and 2030: 0.12 + 0.6 × (0.21 − 0.12) = 0.174 above 2005, + 0.059 NTDE → 2005) | present (D3) |
| 0.459 | STAP 2050 central |
| 0.61 | +2 ft |
| 0.939 | STAP 2100 central, SSP2-4.5 |
| 1.22 | +4 ft (= STAP 2100 SSP2-4.5 upper likely bound 1.229, within 1 cm) |

The pipeline, reduced from 20 steps (A5) to the ones a paper states:

| step | statement |
|---|---|
| boundary | EC2015 harmonics at all 244 points, NOAA harmonics at the two NY cuts (boundary **B**, long-period terms kept) + the offset |
| window | 32 days; the first 2.5 d dropped (spin-up) |
| rivers | the Oct–Nov median base flow (322 m³ s⁻¹ over 61 sources; Delaware at Trenton 200) — *or rivers off; FR / user to confirm the stated rule (A5 #11: "sources ≥ 5 m³ s⁻¹")* |
| structures | the normal-weather weir file (§5) |
| start | sea-connected fill through sills and weirs; the Overpeck pool kept |
| level per face | highest water of each tidal day (24.84 h) from 3 h `zsmax` blocks; mean over the month; month max |
| depth | face level minus 3.125 m pixel ground, on normally-dry land, inside the simulated mask |
| bathtub row | the model's own present-day high-water surface + the offset, sea-connected (dynamics only); the VDatum + offset bathtub as a second row ("what NOAA's viewer shows") |

Dropped for the paper: per-gauge "today" offsets (`msl2026` step file), per-gauge STAP arms, the bank-face de-noise, the
"wet ≥ half the days" rule and the noisy-face list, the 6.5-day spring windows and the 16-rung ladder, boundary A.
**Every SLR / tide run on disk predates this configuration** (old weir file, boundary A, rivers off, base bed) and the
arm names `*+weir-normalweather` now mean the new weir file: re-run before quoting. Limits to state: not flood
frequency (no weather or seasonal levels), uniform Atlantic City offset (Battery / Philadelphia 0.06 m (2050) and 0.09 m
(2100) high), fixed bed / marsh / structures, river shores 0.1–0.2 m low.

## 11. Cost

| | |
|---|---|
| 72 h waves-on Sandy, 64 threads | 11,182 s (3.1 h, icelake) / 9,361 s (2.6 h, emeraldrapids); SnapWave 30.5 %, momentum 42.2 % of simulation time (2012 bed) |
| waves-off twin | 4,936 s |
| disk per run | `sfincs_map.nc` 11.0 GB, native floodmap 2.5 GB, inputs ~6.4 GB (`sfincs.nc` 2.4, `sfincs_subgrid.nc` 1.7, `roughness.nc` 1.9 — ignored by the engine, meteo 0.36); staging needs ~25 GB free |
| scoring memory | validate ~200 G (3.125 m scoring bed); paired bootstrap ~85–90 G per process, run pairs serially |
| build | mesh freeze 4 h 39 / 72 GB (v4); a subgrid rebuild ~6.8 h |

## 12. Reproduce a 2.0.x run (nj2)

1. **Environment:** `env/sfincs-linux-64.lock.txt` + `env/pip-extra.txt` (hydromt-sfincs editable at `d8514d64` — an
   unreleased commit that reports 2.0.0rc2 — + `quadtree_mixin_pad2.patch`). `hpc/environment.yml` disagrees with the lock: the lock wins.
2. **Engine:** upstream SFINCS `091f531a` + `git apply hpc/patches/snapwave_igseed_wmseed_v2.3.3.patch`, then in `source/`:
   `patch -p1 < hpc/patches/snapwave_swomp_v2.3.3.patch` and `patch -p0 < hpc/patches/snapwave_swomp2_on_swomp1_v2.3.3.patch`;
   `hpc/build_sfincs_native.sh v2.3.3-winddir-igk-igseed-wmseed-swomp-2-gf11 --src <checkout>`. Compare `.text` sha256
   (`objcopy -O binary --only-section=.text`, `b08b73ea03e6…`): a rebuild under another path changes the file hash, not the code.
   Jobs refuse to run unless exactly one of `SFINCS_BIN` / `SFINCS_SIF` is set; use `SFINCS_BIN=$(cat hpc/production_engine.txt)`.
3. **Data:** `data/data_catalog.yml` + `data/manifests/` (md5 manifests, agent D); bulk data on `/scratch` (90-day purge)
   with a desktop pull. The frozen mesh (`data/frozen_mesh_nj2`), the sealed templates and the bed tables are data, not
   rebuilt by one command (hand steps: CLAUDE.md §5); deposit them.
4. **Bed table + wave bed:** the bed table is `experiments/<domain>/_subgrid_nj2_<bed>`; face `z`:
   `NJ_DOMAIN=nj2w_bed2012 python scripts/setup_face_z.py --from nj2w --bed _subgrid_nj2_2012` (prints the new sha; a new
   sha is a new domain in `nj_sfincs/premier.py`).
5. **Stage, solve, score** (inside an allocation, CLAUDE.md §4; the pattern of `logs/v2_0_1_2026bed_2026-11-27/run_201.slurm`,
   which also checks the staged weir file, the inp against the twin and the engine weir / wavemaker counts):

```bash
export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD NJ_DOMAIN=nj2w_bed2012
ARM="p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
python run_experiments.py --experiments "$ARM" --check              # the ONLY read-only mode
python -c "import sys, run_experiments as rx; from nj_sfincs.config import BaseConfig; print(rx.prepare_experiment(sys.argv[1], BaseConfig()))" "$ARM"
python -m nj_sfincs.premier "experiments/nj2w_bed2012/$ARM"         # fingerprint OK on the staged copy
SFINCS_BIN=$(cat hpc/production_engine.txt) bash hpc/sfincs_run.slurm "experiments/nj2w_bed2012/$ARM"
python -m nj_sfincs.premier "experiments/nj2w_bed2012/$ARM"         # wait for "output WHOLE"; restart_history: segments 0
python run_experiments.py --experiments "$ARM" --validate-only
```

🔴 Staging (and `--no-run`, `--inputs-only`) deletes an existing run dir of that name. Expect `3994 structure u/v points
found` and `7934` wavemaker u/v in `sfincs.log` (4,057 on the 2026 bed). With the same engine and inputs a run should
repeat bit for bit; that is proven on v4, not yet on nj2 (§6).

## 13. Starting a new experiment from the premier

An arm is a delta of the premier in the registry: add it to the `nj2w_bed2012` / `nj2w_bed2026` block of
`nj_sfincs/experiments.py` with `dataclasses.replace(<premier arm>, name=…, description=…, <field>=…)`; changeable fields are
`Experiment` in `nj_sfincs/config.py`. Name it the premier + `wave-` / `tide-` / `solver-` / `mask-` / `bed-` / `weir-` /
`struct-` deltas, unions joined by `+` in alphabetical order (CLAUDE.md §6).
- A **mask or boundary-depth** change is a new DOMAIN, not an arm (CLAUDE.md §2).
- A **bed or roughness** change needs a new `_subgrid_*` (`scripts/rebuild_subgrid.py --overlay`); with waves on it also
  needs a new face `z`, and so a new domain (`setup_face_z.py`). A bed-table arm on the old face `z` (the `bed-final*`
  arms) is valid waves-off only.
- A **discharge or template-file** change reaches no run until the template is re-staged (CLAUDE.md §5).
- A **weir** change keeps the fingerprint: predict its engine u/v count on each bed before submitting.
- Measure a non-wave sensitivity on a waves-off pair; quote a waves-on Δ beside the measured null band.

## 14. Data sources: vintages, versions, licences

US federal products are public domain in the US (cite them); the other terms are the publisher's stated policy and are
marked *verify* where the repo does not record them. Bed vintages per source: the vintage table ([BED_QUALITY.md](BED_QUALITY.md)).

| data | version / vintage as used | publisher | used for | licence |
|---|---|---|---|---|
| NACCS / CHS, storm 001 Sandy | "Validations_BaseConditions+1Tide, ADCIRC ST_Validations, SimB1HT, Post0"; MSL epoch 1992; +0.155 m steric applied; CHS release / download date **not recorded (verify)** | USACE ERDC CHL (Coastal Hazards System) | storm tide, wind | US federal |
| ERA5 single levels | hourly, doi 10.24381/cds.adbb2d47; retrieval date not recorded | ECMWF / Copernicus C3S | background wind, pressure | Copernicus licence, attribution required |
| AORC | v1.1, hourly APCP | NOAA OWP | rain | US federal |
| CORA waves | GEC native-grid SWAN, NOMAD mesh v1e (`s3://noaa-nos-cora-pds/cora_gec/…`), read 2026-09-29; whether it predates the v1.1.1 (Jun 2026) wave recompute is **unknown (verify / rebuild)** | NOAA NOS (AWS Open Data) | wave boundary | US federal |
| USGS NWIS discharge | daily mean (approved) for Sandy; 15-min IV used for Irene | USGS | rivers | US federal |
| USGS STN Sandy HWMs (event 24) + storm-tide sensors | fetched from `api.waterdata.usgs.gov/stnservices`, byte-identical re-fetch 2026-11-03; 276 in-ring marks; SIR 2016-5085 / OFR 2013-1043 crests | USGS | validation | US federal |
| NOAA CO-OPS water levels, datums, harmonics; VDatum | 6-min; NTDE 1983–2001 | NOAA | validation, datums, tide runs | US federal |
| FEMA MOTF Sandy surge extent | as received via Rutgers; NJ only | FEMA | extent check | US federal (*verify the Rutgers copy's terms*) |
| NOAA CUDEM 1/9″ | NJ "northeast_sandy" + Delaware tiles, compiled 2014–2019 (surveys 61 % pre-Sandy) | NOAA NCEI | bed | US federal |
| USACE NCMP 2010 topobathy lidar | 2010, NOAA ID 9456 | USACE / NOAA | 2012 beach + dune | US federal |
| NJ 10 ft DEM | `Statewide_10ft_DEM_2021` (lidar 2014–2019) | NJ OGIS (`njogis-elevation` bucket) | land outside CUDEM | NJ terms (*verify*) |
| USGS 3DEP 1/3″; CoNED NJ/DE topobathy (compiled 2015) | tiles n39–41 w074–076 | USGS | non-NJ land; Ward Point box | US federal |
| GMRT | GridServer ~100 m, MSL (merged with no offset) | Lamont-Doherty / IEDA | deep shelf | CC BY 4.0 |
| USACE eHydro | 2012 bed: survey nearest Sandy (2011-10 … 2020-05, + 2024 at Little Egg); 2026 bed: newest of 166 (2013-06 … 2026-10) | USACE | channels | US federal |
| NOS surveys / ENC / BlueTopo | H03725 1915, H05647 1934, H10042 1982, H12597 2014, D00081, D00223; ENC DEPARE / DRGARE; BlueTopo tiles 2026-07…10 | NOAA OCS | channels, river beds | US federal |
| crowdsourced bathymetry (CSB) | Cohansey | IHO DCDB / NOAA NCEI | one river bed | per contributor (*verify*) |
| modern lidar (2026 bed) | 15 projects 2015–2024 (`scripts/build_modern_land.py` `SOURCES`) | USGS 3DEP / NOAA / states | present-day land | US federal / state (*verify per project*) |
| building footprints | NJDEP (2012 bed; ~56 % 2014 vintage); USA Structures 2025 + Microsoft release 2 (2026 bed) | NJDEP; FEMA / ORNL; Microsoft | buildings | NJ terms (*verify*); USA Structures (*verify*); Microsoft ODbL |
| OpenStreetMap | bridges, piers, walls (locators) | OSM contributors | decks, structures | ODbL (attribution) |
| National Levee Database | levee lines + crests, queried 2026-11-05 … 11-16 (*exact dates: verify in the build logs*) | USACE | weirs | US federal |
| NBI, NID, NHD HR, NLCD (Annual 2012 C1 v1; 2025 C1 v2), SSURGO | as named | FHWA, USACE, USGS, USGS / MRLC, USDA NRCS | crossings, dams, water, roughness, CN, ksat | US federal |
| NJ STAP 2025 (Kopp et al. 2025) | Table B2, Table 4, App. B | Rutgers / NJDEP | SLR levels | report (cite) |

Engine: SFINCS (Deltares, GPL-3; any fork we distribute is GPL-3 too). hydromt / hydromt-sfincs (Deltares; MIT, *verify*; cite the commit, unreleased).
