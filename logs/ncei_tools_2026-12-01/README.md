# NOAA NCEI / CIRES DEM toolkit: fetchez, transformez, globato, IVERT (scouted 2026-12-01)

The question: should any of the four open-source tools from the Amante et al. webinar
(`docs/upstream/Coastal Coupling Webinar_Amante_04162026.pdf`; code at
https://github.com/continuous-dems) become part of how we build the two beds (the 2012 bed and
the December 2026 bed) once, from one recipe? Read-only for the repo: nothing in `nj_sfincs/`,
`data/`, `scripts/`, `docs/`, `hpc/` or `experiments/` was touched, no SLURM job was submitted.

**Short answer.** fetchez is worth using now, as a *listing and download* tool, and it found the
most useful thing in this scout: ready-made pre-Sandy 1/9″ land DEMs for almost all of New Jersey
(below). globato works on our own local rasters and writes per-source masks, but it is too young
to trust with the production merge yet; treat it as an option for the "source-index raster" open
item, not a replacement for the bed builder. transformez adds nothing we do not already have and
would not run here without extra build steps. IVERT needs a NASA Earthdata login and can only
check the present-day bed's land, so it is low priority.

## Environment

* `/scratch/tpj8/envs/cudem` — micromamba env (Python 3.12.16, GDAL 3.13.3, rasterio 1.5.2,
  pyproj 3.8.0, numpy 2.5.5) from conda-forge, then `pip install fetchez==0.13.3
  transformez==1.0.1 globato==0.5.0 ivert==0.7.1 boto3`. The project's `sfincs` env is untouched.
* `source /scratch/tpj8/ncei_tools_scratch/env.sh` before use. It sets `PROJ_DATA` (without it,
  GDAL in this env fails with `Open of …/share/proj failed`) and points `HOME` at
  `/scratch/tpj8/ncei_tools_scratch/home`, because the tools keep caches and config in
  `~/.fetchez`, `~/.ivert` and similar. That also keeps them away from the real `~/.netrc`.
* Scratch outputs and logs: `/scratch/tpj8/ncei_tools_scratch/` (`fetchez_runs/`, `inventory/`,
  `globato_test/`, `transformez_test/`, `datums/`, `src/` = git clones of the four repos).

Install problems, in the order they appeared:

1. **globato 0.5.0 from PyPI does not start** with fetchez 0.13.3 (the newest release, which
   pip picks): `ImportError: cannot import name 'truncate_string' from 'fetchez.utils'`. fetchez
   moved that function in 0.13.2. It is fixed on globato's `main` branch. I installed commit
   `2251d12` (`globato 0.5.1.dev23`) with `--no-deps`.
2. **`libgdal-netcdf` is needed but is not a declared dependency.** Both transformez and globato
   read a Dist2Coast NetCDF and fail without GDAL's netCDF driver. Added it with
   `micromamba install libgdal-netcdf`.
3. **transformez needs NGS HTDP, compiled from Fortran source**, for every NY/NJ tidal transform
   it chose (see transformez below). `transformez htdp install` failed here (`make all
   FC=gfortran` exit 2, system gfortran 11.5; the tool hides the compiler output). I did not
   build it by hand.
4. Downloads from the compute node ran at about 60 to 200 kB/s (vdatum.noaa.gov, cdn.proj.org).

**Version churn is real.** fetchez and globato both had commits on the day of this scout, and
the slides' commands from April are already out of date (`fetchez -R roi ehydro -l` is now
`fetchez build -R roi list-only ehydro`; `--min_year` is now `--min-year`; `transformez grid` is
now `transformez build`; the README's `transformez plan -R` is rejected). Anything we adopt must
be pinned to exact versions or commits and recorded in the input manifest.

## fetchez: finding and downloading data

**What it does.** One command line (and Python API) for about 110 public data sources, with
caching, spatial filtering, a written "receipt" of each run, and YAML recipes. It needs no
logins for the sources we use. MIT licence.

**Modules that matter for New Jersey:** `ehydro` (USACE channel surveys), `nos_hydro` (NOAA NOS
surveys, BAG and XYZ), `bluetopo`, `charts` (ENC), `dav` (NOAA Digital Coast lidar and DEMs,
including CUDEM and CoNED through `cudem` / `coned`), `tnm`, `3dep`, `stac_3dep`, `ned` (USGS
3DEP: point clouds, 1 m, 1/9″ and 1/3″ DEMs), `usiei` (the interagency lidar inventory, with
collection dates), `gmrt`, `vdatum` (VDatum grids), `tides` (CO-OPS), `osm`, `bing`, and
`3dep_cp` (USGS 3DEP ground checkpoints: an independent land check that needs no login, not
tried yet). There is no NHD-specific module, but `tnm` serves NHD / NHDPlus HR.

**Date filters.** `--min-year` / `--max-year` on `ehydro`, `nos_hydro`, `dav`, `bluetopo`,
`usiei`; `--date-start` / `--date-end` on `tnm`. Three cautions:

* The year filter is a calendar year. `--max-year 2012` keeps the post-Sandy November 2012
  surveys and lidar. For "before 29 October 2012" pass an SQL `--where` (eHydro, NOS) or read
  `usiei`'s collection dates.
* `tnm`'s date filter is on the product's *publication* date, not the survey date.
* `ehydro` makes one ArcGIS query and does not page. The service returns at most 2,000
  records and our domain box has 1,927. A larger box would be cut short without any warning.

**What worked.** `fetchez build -R -75.6/-73.75/38.75/40.95 list-only ehydro --max-year 2012`
returned the 14 surveys in 2 s (the same as a direct query). `dav --datatype lidar --max-year
2012` listed 9,346 LAZ tiles from 37 projects in about 10 minutes. It downloads each project's
small tile index to do this. `tnm --datasets 4` listed the 1/9″ DEM tiles for the whole domain
in under a minute.

**What did not.** `nos_hydro` did not finish in 50 minutes and I stopped it. It opens each
survey's NCEI directory page one by one (656 surveys), and `data.ngdc.noaa.gov` sometimes
failed to resolve, which set off its retry back-off. The same inventory came from the
FeatureServer it queries, in 2 s (`inventory/nos_domain_list.csv`).

**What it would replace or add.** Our bed inputs come from about 15 hand-written download
scripts. A fetchez recipe per source family, with the year window as an argument, would replace
them and leave a receipt for each download, which fits the "input manifest with md5" open item.
It does not process anything that we rely on.

## Pre-October-2012 inventory for the domain (listing only, nothing bulk-downloaded)

Files are in `inventory/`. Areas are from USIEI. "Easy" means a ready-made gridded DEM in
NAVD88 that fetchez lists and downloads directly.

| region / gap in today's 2012 bed | pre-Sandy source found | dates | easy? |
|---|---|---|---|
| **NE NJ land** (Hudson, Essex, Union, Bergen, Middlesex, Somerset, Raritan bayshore) — today post-Sandy CUDEM 2015v1 / NJ 10 ft | **USGS NED 1/9″ `nj_northeast_2007`** (17 tiles, n40.25–41.0, w74.0–75.0) = the *2006–07 NGA Metro New Jersey* lidar (bare earth, 0.7 m spacing, 18 cm RMSE). Also NJ Highlands 2006–07 (LPC), Middlesex 2006 and Somerset 2008 (DAV) | Dec 2006 – Feb 2007 | **yes** (`tnm --datasets 4`) |
| **Atlantic back-bay marsh, barrier bay side, Atlantic / Ocean / S Monmouth mainland** — today CUDEM = NGS Nov 2013 – Jun 2014 | **USGS NED 1/9″ `nj_3coastalcounties_2011`** (17 tiles) = *2010 USGS/FEMA ARRA lidar*, 4,251 km² (also DAV 4868 as LAZ, 8.7 billion points) | 1–10 Apr 2010 | **yes** |
| Cape May, Cumberland, Salem (bay side) | NED 1/9″ `nj_south_2008` (13 tiles); DAV 541/542/543 | Apr 2008 | yes |
| Mercer, Gloucester, Hunterdon, Camden / Burlington, Salem (west) | NED 1/9″ `nj_mercerco_2008`, `nj_gloucesterco_2007`, `nj_hunterdonco_2006`, `nj_camdenburlington_2001`, `nj_salem_west_2008`; FEMA Burlington & Camden 2011 (USIEI) | 2001–2011 | yes |
| DE and PA banks | NED 1/9″ `de_kent_newcastle_2007`, `de_sussexco_2005`, `pa_east_2006`; PAMAP 2006–08, DNREC 2011 Bombay Hook, Philadelphia 2008 / 2010 (USIEI) | 2005–2011 | yes (most already in CUDEM 2014v1) |
| Barrier beach and dune | USACE NCMP 2010 (in use); USGS EAARL-B *Pre-Sandy NJ*, first surface only, unclassified (DAV 3658) | Aug–Sep 2010; 26 Oct 2012 | in use / no (needs classifying) |
| Staten Island, NYC shore | NYSDEC Coastal NY 2011–12 (DAV 1408, labelled "Pre Hurricane Sandy"); USGS ARRA Northeast 2010–11; NYC 2010 lidar (restricted) | Nov 2011 – Apr 2012 | LAZ only |
| **Back-bay floor** (Barnegat to Cape May) | **no pre-Sandy survey that covers it.** NOS has 11 surveys from 2000–2012 on the NJ Atlantic side, but they are inlets and nearshore ocean. USGS DS-937 Barnegat swath sonar 2011–13 (> 1.5 m depth only) is not a fetchez source | — | **no** |
| **Federal channels, NY district** | eHydro: **9 surveys before 29 Oct 2012**, all Feb–Sep 2012 (Hudson, Raritan Reaches, Raritan River, Newark Bay Port Newark / Pierhead, Arthur Kill, Sandy Hook Channel, NJ Pierhead, East River); 5 more in Dec 2012 | 2012 | yes |
| **Federal channels, Philadelphia district** | eHydro: **none** before Sep 2013 (the earliest CENAP survey in the service is 2013-09-12) | — | no |
| Open-water soundings | NOS: 49 surveys 2000–2012 (NY Harbor 2004–09 BAGs, Raritan Bay entrance 2008 BAG, Arthur Kill 2007 BAG, Delaware River 2009–10 multibeam BAGs H12148–H12152 and F00594, Delaware Bay 2000–02, NJ inlets 2003–06), and 4 post-storm response surveys 31 Oct – 6 Nov 2012 (F00623 / F00626 NY Harbor, F00624 Delaware Bay and River, F00627 Jamaica Bay). By decade, all eras: see `nos_domain_list.csv` | 1834–2012 | yes (BAG) / slow (XYZ) |

**Headline.** For the 2012 bed's *land*, easy pre-Sandy data does exist: USGS 1/9″ DEMs from
2006–2010 lidar cover NE NJ, the three Atlantic counties and the rest of the state, and fetchez
lists them in one command. These would replace the post-Sandy CUDEM land in NE NJ and the back-bay
marsh, and the post-Sandy NJ 10 ft land inland. For the back-bay *floor* and the Delaware-side
channels there is no easy pre-Sandy source. That ground stays post-Sandy (or older NOS) and
should be named that way.

Caveats before using the NED 1/9″ tiles. They are hydro-flattened, so rule C1 (replace a
water surface with soundings) still applies. They are on older geoid models (GEOID03 / 09), a
few cm from GEOID18. The year in a tile name is the *product* year, not the flight
(`3coastalcounties_2011` was flown in April 2010). Check each tile's metadata before using it.

## transformez: vertical datum grids

**What it does.** It builds a spatially varying shift grid between any two vertical references
(VDatum tidal datums, NAVD88, ellipsoid, global mean sea surface) and applies it to a raster.
Outside VDatum it falls back to FES2014 / DTU global models offshore. Inland it fades the tidal
shift to zero over a set distance (`--decay-distance`, `--buffer-distance`;
`--no-inland-decay` turns the fade off; `--use-stations` uses tide-station interpolation).
MIT licence. NCEI reports 3–7 cm RMSE against CO-OPS stations (Chesapeake Bay 6.7 cm, 104
stations).

**What happened here.** I did not get a grid for any station.

* A 6 × 6 km MLLW→NAVD88 box at Sandy Hook pulled **12 VDatum regional packages**, about
  250 MB of zips and 1.5 GB unpacked. That included the Rhode Island / Connecticut ones.
* It then chose the newest packages (`NYNJhbr34`, `NYgr8bay34`, `RICTbis44`), which are tied to
  IGS frames and need HTDP. The HTDP build failed (see the install list above).
* A Delaware Bay box (Bivalve, MHHW→NAVD88) started a 208 MB `xGEOID20B` download at 70 kB/s,
  and I stopped it.

The station table I had ready (17 CO-OPS stations with published NAVD88 ties, 1983–2001 epoch,
`transformez_test/coops_stations_navd88.txt`) is there for a re-run on a machine where HTDP
builds.

**Do we need it?** Not much. We already have what it would give us:

* `data/normal_surface_v4/mhhw_navd88_v4.tif` is VDatum MHHW on 25 m pixels. Its
  `station_check_v4.csv` shows a Δ of 2.6 cm or less at 28 CO-OPS stations, Trenton Marine
  Terminal included. Above VDatum it uses an along-water fill up the tidal reaches, which is a
  physical rule, not transformez's distance fade.
* The eHydro, BlueTopo and NOS builders already convert MLLW to NAVD88 with the local VDatum
  grids, and use the nearest station outside them.

Where VDatum stops (the Delaware above Trenton falls, the upper Raritan, Passaic and
Hackensack), transformez fades the tidal component toward zero inland, or extends it without
limit if asked. Neither is better than our fill, and both are worse on a tidal river that a
coarse coastline calls land. The one use I can see: a cross-check on our MLLW→NAVD88 offsets
for the eHydro surveys, once HTDP is available.

## globato: merging sources into one DEM

**What it does.** It turns every source into points, bins them into a statistical stack on a
grid (per pixel: weighted z, count, weight, uncertainty, standard deviation, x, y), combines
sources by weight, fills gaps with a multi-resolution interpolation, and writes provenance.
Recipes are YAML: `modules:` (each with `args: {path, weight, data_type}` and per-module
`hooks:`), then `global_hooks:` (usually the preset `mr-globato`, with `multi_stack`,
`side_stack`, `stack_combine`, `ms_binary_cudem`, `provenance`, `source_masks`), plus
`modifiers:`. The stacking choices are `mean`, `weighted_mean`, `supercede` (the
higher-weight source replaces the lower) and `mixed` (weight tiers: a higher tier replaces,
an equal tier averages). It ships NCEI's own CUDEM and CRM recipes. MIT licence.

**Test** (`globato_test/hudson_recipe.yaml`, ROI −74.04/−74.01/40.70/40.72, Jersey City and
the Hudson). Two LOCAL rasters: our CUDEM 1/9″ crop (NAD83 + NAVD88) at weight 1, and our
eHydro 2026 overlay (UTM 18N, 5 m) at weight 3. Supercede stacking, output 1/3″ in
EPSG:4269+5703. It ran in 85 s. Result (`globato_test/check_output.txt`):

* Where eHydro has data (33,428 px), the DEM equals eHydro: median 0.000 m, p5/p95 ±0.04 m,
  which is resampling. Off eHydro (36,556 px) it equals CUDEM exactly. The weights did what
  they say.
* **Source tracking:** each file gets its own coverage mask with its name and weight in the
  tags (`*_sources_temp_masks/*.tif`, gathered in `*_sources.vrt`). The stack's `weight` band
  says which source won each pixel, as long as every input has its own weight. The
  `provenance` bitmask is per *module*, so two local files share one bit and it cannot tell
  them apart. It also holds only 32 bits, and our bed lists have 47 / 55 entries. Under
  `supercede`, `stack_provenance` refuses to run ("cannot be reconstructed").
* A raster with no vertical CRS (our UTM eHydro) was given a zero vertical shift without a
  warning. Every input must carry an explicit compound CRS.
* It reached the internet even for this local-only recipe (Dist2Coast, for its coastline
  barriers).

**Could it replace hydromt's merge?** For the *base layers* (B1–B3: CUDEM, beach and dune
lidar, the land gap fill, GMRT), yes, in principle. One explicit weighted merge per bed date,
with per-source masks, would avoid hydromt's bilinear-on-later-tiers and first-tier-lattice
problems (CLAUDE.md §5). Then one DEM goes to hydromt-sfincs subgrid. But:

1. Our corrections are not weighted means. C1 / C3 are "lower-only inside mapped water", C2
   sets lake pools, C4 raises buildings by 10 m, and barriers become weirs. globato's stacking
   can replace or average, not take a minimum or add an offset, so these stay as our own
   overlay pass after the merge.
2. Its native grid is geographic (arc-seconds, NAD83). We would need to either output UTM
   (possible through the CRS option, not tested) or accept one more resampling.
3. It is not proven at our scale. NCEI runs it in 0.25° tiles; our domain is about 2° × 2° at
   1/9″. That means tiling and checking the seams.
4. It is young (0.5.x, and the PyPI release was broken on the day of this scout).

The cheaper way to the "source-index raster" open item is our own merge script writing an
index band. globato's design (a per-pixel winner, a per-source mask, a receipt) is the
template for it.

## IVERT: checking a DEM against ICESat-2

**What it needs.** A free NASA Earthdata Login in `~/.netrc` (`ivert setup` offers to write
it). Downloads go through NASA Harmony into a local photon database under `~/.ivert`. No AWS
account, no server. I did not create an account or enter any credentials, so nothing was
downloaded or validated.

**What it can do.** It validates any GDAL raster (GeoTIFF, VRT, NetCDF and so on) in any CRS:
`-p EPSG:32618 -V navd88` for ours. It converts the photons' datum with transformez, which
may hit the same HTDP requirement. It writes bias, RMSE, NMAD, percentiles, a per-cell error
GeoTIFF / GeoPackage, plots, and a manifest that reproduces the run. Photons are classed as
ground, canopy, building, water and seafloor (ATL24).

**Fit.** ICESat-2 flies from October 2018 and ATL24 bathymetry runs only to November 2024, so
IVERT can check only the **present-day bed**, and mostly its land. Turbid NJ back bays will
give few seafloor photons. On land our 2015–2024 lidar is already more accurate than ICESat-2.
IVERT would catch gross faults (a lidar water surface left as ground, unburned buildings,
vegetation), but the 3DEP checkpoints (`fetchez 3dep_cp`) and our tide and mark checks are
cheaper and need no login. It does nothing for the 2012 bed.

## Recommendation

| tool | adopt? | how | first step | risks |
|---|---|---|---|---|
| **fetchez** | **Yes, for listing and downloading** | One recipe per source family, with the bed's date window as an argument; keep the receipts in the input manifest. Pin `fetchez==0.13.3`, or newer after testing. | List and fetch the NED 1/9″ pre-Sandy land tiles (`nj_northeast_2007`, `nj_3coastalcounties_2011`, `nj_south_2008`, county tiles) for the 2012 bed and compare them with today's 2012-bed land | Weekly releases; ehydro does not page; calendar-year filters; NOS module slow |
| **transformez** | No (not now) | Keep our VDatum MHHW + along-water fill and our MLLW→NAVD88 per source | If HTDP ever builds here: one run of the 17-station table as an independent check | Needs HTDP (Fortran) + libgdal-netcdf; downloads hundreds of MB per box; the inland fade is not the physics we want on tidal rivers |
| **globato** | Not for the production merge; maybe later | Use its idea: a single merged base DEM per bed plus a per-source index raster, written by our own merge. Revisit globato after 1.0 | Optional: one tile of the 2012 bed base layers through `mr-globato` (supercede, explicit compound CRS on every input) and diff it with our replay | 0.5.x API churn (PyPI release broken); provenance is per module, max 32 sources; no lower-only / pool / building rules; geographic grid |
| **IVERT** | Low priority | Only for the present-day bed, if the group has an Earthdata account | — | Needs a login; 2018+ data only; little signal in turbid back bays |

Files: `inventory/` (eHydro, NOS, Digital Coast ≤ 2012 with bounds, USIEI ≤ 2012, TNM 1/9″ and
NE-NJ point-cloud listings), `globato_test/` (recipe, check script, its output, receipt),
`transformez_test/` (the station datum table).
