# AGU26 poster text (44 × 44 in), the ONE place to edit

> Read by `build_poster.py` (same folder). Rebuild:
> `/scratch/tpj8/envs/pptx/bin/python reports/agu_2026-12/build_poster.py --render`
> Format: each `## key` section is one slot on the poster. Lines starting with `>` are notes and are
> NOT printed. `**bold**`, `^1^` = superscript. `{name}` = a value from `## values` (an empty value is
> printed as a magenta `{name}` so it cannot be missed). In list sections, `-` items are `left | right`.
>
> 12-01 (user): an ACADEMIC poster like the Rutgers one (reports/poster_2026-11-13), not a sales pitch:
> abstract, methods TABLE, results, conclusions; ~500 body words (Rutgers was ~850). No number tiles, no
> FEMA percentage (surge-only map vs a compound model: the map tells the story). Nithila off the author
> list (her FIAT work is not shown). Take-home: a new NJ SFINCS model, open to collaboration; on today's
> ground (rebuilt dunes, new defences) a Sandy repeat still puts water on 52 power sites.
> Framing from the user's AGU abstract (sea level > 2x the global rate; > $1 billion utility hardening).
> CAUTION kept in the text: "water on site" is not "fails" -- site hardening (raised equipment, walls) is
> not in the model, and that is where much of the $1 billion went.
>
> Numbers: Model 2.0.1. 2012 bed = run
> `experiments/nj2w_bed2012/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`; today's ground =
> `experiments/nj2w_bed2026/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright`.
> HWM: scores/hwm_rainon.json (n 163, RMSE 0.318, bias -0.043, 94.5 % within 0.5 m, median flooded level in
> the scorer's 50 m window). Gauges: scores/gauges_rainon.json (n 47, peak RMSE 0.222, 85 % within 0.25 m).
> Power sites: reports/poster_2026-11-13/exposure/v201_{2012,2026}bed_assets.csv, NJ, 186 computed: 62 / 52.
> Higher sea: fig_slr.py (still water MHHW + 0.61 / 1.22 m, today's ground): 15 / 31 of 186.

## values

## title

> The AGU abstract's title, verbatim (user 12-01).
Threats to New Jersey Electric Infrastructure from Coastal
Flooding and Sea-Level Rise Quantified using SFINCS

## authors

**Tyler P. Janoski^1^**, James B. Shope^1^, Robert Mieth^2^, Terence Ahn^3^

## affiliations

^1^Department of Environmental Sciences, ^2^Department of Industrial and Systems Engineering, ^3^Department of Electrical and Computer Engineering, Rutgers University

## qr

> The QR code's target (drawn by build_poster.py with segno, saved as qr_site.png).
https://tyfolino.github.io/nj-sfincs/

## contact

**Tyler P. Janoski**
tyler.janoski@rutgers.edu
tyfolino.github.io/
nj-sfincs

## abstract

> The novelty sentence is the user's, verbatim and UNHEDGED (11-16). Never add "To our knowledge".
> 12-02 (James, verbal): more technical coastal-flooding terms (inundation only where 'flood' reads simplistic;
> another collaborator found "New Jersey's sea level" odd: user chose plain "Sea level along the New Jersey coast", NOT "relative").
> 12-02 Fable copy-edit (user picked the text fixes, the notes split and the figure regeneration; NOT 'protect few
> power sites' / 'counts as flooded' / 'high tide alone'). 12-02 (James's PDF notes): SFINCS spelled out once; "along the open coast" added (scope, not a hedge).
Sea level along the New Jersey coast has risen more than twice as fast as the global average, and after Hurricane Sandy (2012) the state's utilities spent more than $1 billion hardening or moving flooded substations. Few studies say which sites remain at risk. NJ-SFINCS is the first SFINCS (Super-Fast INundation of CoastS) model to cover the New Jersey coast as a whole: the open coast from the Narrows to Cape May, and up Delaware Bay. It simulates compound flooding from storm tide, wave setup, wind, rainfall and river discharge, and reproduces Sandy at USGS high-water marks (RMSE 0.32 m) and tide gauges (0.22 m). On current topography, with rebuilt dunes and new flood defenses, a Sandy repeat would flood 52 of 186 New Jersey power plants and substations, versus 62 on 2012 topography.

## methods

> Table rows: label | text.
- Model | SFINCS v2.3.3 (Leijnse et al. 2021) via HydroMT-SFINCS (Eilander et al. 2023)
- Grid | 4.3 million cells, 25 m at the shore to 200 m; 3 m subgrid topobathymetry; levees and buildings
- Topobathymetry | 2012 (pre-Sandy) and current (2015–2024 lidar, rebuilt dunes, new flood defenses)
- Storm tide | NACCS water levels at the open boundary (Cialone et al. 2015)
- Waves | SnapWave: setup and infragravity waves (Roelvink et al. 2025)
- Meteorology | NACCS wind and pressure fields blended into ERA5; NOAA AORC rainfall with curve-number infiltration
- Rivers | USGS discharge at 61 river inflows
- Runs | Sandy (28–31 Oct 2012), 2012 and current topobathymetry; high tide (MHHW) + 0.6 and 1.2 m sea-level rise, no storm
- Validation | 163 USGS high-water marks (McCallum et al. 2013), 47 tide gauges, FEMA MOTF storm-surge extent
- Speed | ~3 h per 72 h storm on one 64-core node

## caption_model

**Fig. 1** NJ-SFINCS: (a) cell size, open (storm-tide) boundary, levees, river inflows and gauges; (b) New York Harbor.

## results_1_heading

Results 1: Sandy hindcast

## caption_hwm

**Fig. 2** Model vs USGS high-water marks.

## caption_gauges

**Fig. 3** Storm tide at four gauges far from the open boundary (dashed: model without waves).

## results_1

- **High-water marks** (Fig. 2): RMSE 0.32 m, bias −0.04 m; 94.5 % within ±0.5 m (n = 163). The two largest misses (−1.9 m) are at coastal lakes where Sandy breached the dunes; the model does not simulate dune breaching.
- **Tide gauges** (Fig. 3): peak storm-tide RMSE 0.22 m at 47 NOAA and USGS gauges (observed peaks 1.2–4.2 m NAVD88); 85 % within ±0.25 m. At Philadelphia, ~150 km up-estuary from the open boundary, the peak error is −0.18 m.
- **FEMA MOTF storm-surge extent** (Fig. 4): the model inundates the same back bays and barrier islands (B); most disagreement is on the industrial Newark Bay waterfront (A), where FEMA maps inundation farther inland.

## caption_fema

**Fig. 4** Inundation extent vs FEMA MOTF Sandy storm-surge extent on normally-dry NJ land.

## results_2_heading

Results 2: Power plants and substations

## caption_power

**Fig. 5** NJ power plants and substations flooded by Sandy: (a) 2012 topography, (b) current topography, (c) Newark Bay and Hudson waterfront on current topography.

## caption_slr

> 12-02 (James): "high tide flooding"; lead with SSP2-4.5. STAP 2025 Table 1, intermediate (SSP2-4.5), above 1995-2014:
> 2070 ~50 % = 1.9 ft (0.58 m); 2100 <17 % chance (83rd pct) = 3.8 ft (1.16 m). Ours above 1983-2001 MHHW (+0.059 m
> to the STAP baseline): +0.61 m = 0.55 m, +1.22 m = 1.16 m above 1995-2014. James's "17th" = the 17 % exceedance row.
**Fig. 6** Sites flooded by Sandy, and by high tide flooding with sea-level rise. Sea-level rise from the SSP2-4.5 New Jersey projection (Kopp et al. 2025): +0.6 m by ~2070 (50th percentile), +1.2 m by 2100 (83rd percentile).

> 12-01 (James): the Results 2 text bullets are dropped; Figs 5-6 carry the numbers.

## conclusions_heading

Conclusions

## conclusions

1. **NJ-SFINCS reproduces Sandy** across the whole of the New Jersey coast, from the open ocean and back bays to harbors and Delaware Bay, with ~0.3 m RMSE, in ~3 h per simulation.
2. **Post-Sandy dunes and defenses do not afford much protection:** a Sandy repeat on current topography still floods 52 of 186 power sites, only 10 fewer than on 2012 topography. Of the 27 substations among them, at least 5 have since been raised.
3. **Sea-level rise alone becomes a threat:** with 1.2 m of sea-level rise, high tide floods 31 sites without a storm. **Next:** per-site sea-level thresholds, grid impacts (PJM) and damage costs (Delft-FIAT).

## footnotes

High-water marks: model peak = median flooded water level within 50 m of each mark. Power sites (preliminary): OpenStreetMap outlines, 186 NJ sites in the model; a site counts as inundated when the inundation depth is ≥ 0.15 m on any part of its normally-dry ground; equipment raised or walled on site is not modeled, so a flooded site need not fail. Sea-level rise: still-water level at mean higher high water (MHHW, 1983–2001) plus 0.6 or 1.2 m, hydraulically connected to the sea, current topobathymetry. The FEMA MOTF extent is surge only, so it is compared with the model without rain.

## references

Cialone, M.A., et al. (2015). NACCS Coastal Storm Model Simulations: Waves and Water Levels. USACE ERDC/CHL TR-15-14.
Copernicus Climate Change Service (C3S). ERA5 hourly data on single levels. doi:10.24381/cds.adbb2d47.
Eilander, D., et al. (2023). A globally applicable framework for compound flood hazard modeling. Nat. Hazards Earth Syst. Sci. 23, 823–846. doi:10.5194/nhess-23-823-2023.
FEMA Modeling Task Force (MOTF) (2012). Hurricane Sandy storm-surge extent, final field-verified (11 Nov 2012).
Kopp, R.E., et al. (2025). New Jersey's Rising Seas and Changing Coastal Storms: Report of the 2025 Science and Technical Advisory Panel. Rutgers University, for NJDEP, Trenton, NJ.
Leijnse, T., van Ormondt, M., Nederhoff, K., van Dongeren, A. (2021). Modeling compound flooding in coastal systems using a computationally efficient reduced-physics solver. Coastal Engineering 163, 103796. doi:10.1016/j.coastaleng.2020.103796.
McCallum, B.E., et al. (2013). Monitoring storm tide and flooding from Hurricane Sandy along the Atlantic coast of the United States, October 2012. USGS Open-File Report 2013-1043. doi:10.3133/ofr20131043.
Roelvink, D., et al. (2025). SnapWave: fast, implicit wave transformation from offshore to nearshore. Geosci. Model Dev. 18, 9469–9495. doi:10.5194/gmd-18-9469-2025.

## credits

**Data:** USACE (NACCS, eHydro, National Levee Database, NCMP lidar) · NOAA (CO-OPS, CUDEM, CORA, AORC) · USGS (high-water marks, discharge, 3DEP, CoNED) · ECMWF / Copernicus (ERA5) · FEMA (MOTF) · NJ OGIS / NJDEP (lidar DEM, building footprints) · USDA NRCS (SSURGO) · MRLC (NLCD) · GMRT (CC BY 4.0) · power sites © OpenStreetMap contributors (ODbL). **Computing:** Rutgers Amarel (OARC). **Fonts:** PT Serif, Source Sans 3 (SIL OFL).
