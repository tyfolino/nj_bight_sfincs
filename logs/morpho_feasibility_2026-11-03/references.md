# References: morphology feasibility memo (2026-11-03)

How each entry was read:

- **read**: full text or the methods section was read. This covers the two PDFs extracted with pypdf, the
  XBeach tutorial and the NHESS papers.
- **abstract**: the record page or the abstract was read.
- **cited**: the citation is known but was not re-opened in this session. Check it before quoting.

## Coupling, morphodynamic models, precedents

| ref | used for | link | read |
|---|---|---|---|
| Roelvink, D. et al. (2009). Modelling storm impacts on beaches, dunes and barrier islands. *Coastal Eng.* 56, 1133–1152 | what XBeach is | https://doi.org/10.1016/j.coastaleng.2009.08.006 | cited |
| XBeach manual: "Hindcast hurricane impact Sandy" tutorial (Bay Head, NJ) | grid, forcing and cost figures (1 M cells × 1 h ≈ 3.66 h on one core) | https://xbeach.readthedocs.io/en/stable/tutorials/sandy/index.html | read |
| Smallegan, S.M., Irish, J.L., van Dongeren, A.R., den Bieman, J.P. (2016). Morphological response of a sandy barrier island with a buried seawall during Hurricane Sandy. *Coastal Eng.* 110, 102–110 | Bay Head XBeach: 2–50 m grid, morfac 10, sECOM + USGS bay gauge forcing, BSS 0.86, bias −0.65 m | https://repository.library.noaa.gov/view/noaa/33123 (accepted MS) | read |
| Beever, M.A., Irish, J.L., Weiss, R., Mandli, K.T., Jeffries, C.R. A sensitivity analysis of barrier island breaching (ICCE) | Mantoloking XBeach study, "ongoing" | https://par.nsf.gov/servlets/purl/10415745 | read (short) |
| de Vet, P.L.M., McCall, R.T., den Bieman, J.P., Stive, M.J.F., van Ormondt, M. (2015). Modelling dune erosion, overwash and breaching at Fire Island (NY) during Hurricane Sandy. *Coastal Sediments 2015* | XBeach over-erodes by default; tuning | https://research.tudelft.nl/en/publications/modelling-dune-erosion-overwash-and-breaching-at-fire-island-ny-d | abstract |
| van der Lugt, M.A., Quataert, E., van Dongeren, A., van Ormondt, M., Sherwood, C.R. (2019). Morphodynamic modeling of the response of two barrier islands to Atlantic hurricane forcing. *Estuar. Coast. Shelf Sci.* 229, 106404 | breach locations wrong; ±10 % boundary conditions cause regime shifts | https://doi.org/10.1016/j.ecss.2019.106404 | abstract |
| van Ormondt, M. et al. Morphodynamic modelling of the Wilderness Breach, Fire Island, Part I | post-breach evolution (Delft3D calm + XBeach storms) | https://pubs.usgs.gov/publication/70208927 | abstract |
| Gharagozlou, A., Dietrich, J.C., Karanci, A., Luettich, R.A., Overton, M.F. (2020). Storm-driven erosion and inundation of barrier islands from dune- to region-scales. *Coastal Eng.* 158, 103674 | 32 km XBeach box (2100 × 420 cells, 3 m / 15 m), skill 0.59; XBeach bed fed into ADCIRC improves flooding | https://ccht.ccee.ncsu.edu/wp-content/uploads/sites/10/2020/04/Gharagozlou-2020-CE.pdf | read |
| Gharagozlou, A. et al. (2021). Formation of a barrier island breach and its contributions to lagoonal circulation. *Estuar. Coast. Shelf Sci.* 262, 107593 | breach raises lagoon levels up to 1.5 m, 10–13 km in; static vs updated vs dynamic bed scenarios | https://ccht.ccee.ncsu.edu/yecss-2021-breach/ | abstract |
| Sherwood, C.R. et al. (2022). Modeling the morphodynamics of coastal responses to extreme events: what shape are we in? *Annu. Rev. Mar. Sci.* 14, 457–492 | review of the field | https://doi.org/10.1146/annurev-marine-032221-090215 | abstract |
| Jeffries, C.R., Weiss, R., Irish, J.L., Mandli, K. (2025). Impacts of barrier-island breaching on mainland flooding during storm events applied to Moriches, New York. *NHESS* 25, 3125–3139 | prescribed (non-morphodynamic) breach lowering in a flood model; NACCS storms; width matters more than depth | https://nhess.copernicus.org/articles/25/3125/2025/ | read |
| NHESS 26, 811 (2026), LISFLOOD-FP with a "Failure Water Depth" dune-collapse rule + Stockdon swash (Cesenatico) | a binary in-run dune removal in a reduced flood model | https://nhess.copernicus.org/articles/26/811/2026/ | read |
| Yang, Z., Herran, N., Gutierrez-Barcelo, D., Erikson, L., Vitousek, S., Reguero, B. (2026). Morphodynamic controls on the performance of dune-based coastal flood mitigation under sea-level rise. *Coastal Eng.* | static vs erodible dune flood estimates differ by up to 54 %, in either direction | https://doi.org/10.1016/j.coastaleng.2026.105050 | abstract |
| Gaido-Lassarre, C. et al. (2024). SFINCS coupled with 1D XBeach on reef-lined coasts. *Ocean Modelling* | SFINCS–XBeach-1D vs 2D: 92 % hit rate, ~100× faster | https://doi.org/10.1016/j.ocemod.2024.102358 ; https://pubs.usgs.gov/publication/70253037 | abstract |
| NOPP FHICS update (Nederhoff, 2022-07-18) | HurryWave → SFINCS → "hundreds of 2D XBeach" models, one-way | https://nopphurricane.sofarocean.com/updates/fhics-forecasting-hurricane-impacts-on-coasts-model-system-v1-0-ready | read |
| Deltares/USGS storymap "Forecasting Hurricane Impacts on U.S. Coasts" | CoSMoS/FHICS chain | https://storymaps.arcgis.com/stories/7384e6551be54d9393d64d9564ec1c7b | not readable by fetch |
| Barnard, P.L. et al. (2014). Development of the Coastal Storm Modeling System (CoSMoS). *Nat. Hazards* 74, 1095–1125 | Delft3D → XBeach transects → flooding (California) | https://doi.org/10.1007/s11069-014-1236-y | cited |
| O'Neill, A.C., Nederhoff, K., Erikson, L., Thomas, J., Barnard, P. (2024). A dataset of two-dimensional XBeach model set-up files for northern California. *Data* 9(10), 118 | CoSMoS moving from 1D to 2D XBeach | https://pubs.usgs.gov/publication/70259561 | abstract |
| SFINCS documentation, overview | no morphology; Delft3D-FM recommended "including morphology" | https://sfincs.readthedocs.io/en/latest/overview.html | read |
| SFINCS source, v2.3.3 (`091f531`) and `main` checkout | `drnfile` controlled gates (types 4, 5); BMI `zb` / `update_zbuv` (regular bed only) | `~/nj_sandy_sfincs/SFINCS-src/source/src/sfincs_discharges.f90`, `~/nj_sandy_sfincs/SFINCS-src-main/source/src/sfincs_bmi.f90`, `sfincs_domain.f90` (`compute_zbuvmx`) | read |
| Kobayashi, N. and CSHORE papers, e.g. Kobayashi & Jung (2012) *J. Waterway Port Coastal Ocean Eng.* 138(4) | 1D dune erosion / overwash model | https://ascelibrary.com/doi/10.1061/%28ASCE%29WW.1943-5460.0000147 | abstract |
| Larson, M., Kraus, N.C. (1989). SBEACH. CERC TR-89-9; ERDC Beach-fx note | 1D storm profile model; USACE practice | https://apps.dtic.mil/sti/pdfs/AD1107118.pdf | abstract |
| Harter, C., Figlus, J. (2017). XBeach and CSHORE on Hurricane Ike (Bolivar) | 1D/2D comparison | https://www.researchgate.net/publication/311448923 | cited |

## Empirical / reduced methods

| ref | used for | link | read |
|---|---|---|---|
| Sallenger, A.H. (2000). Storm impact scale for barrier islands. *J. Coastal Res.* 16(3), 890–895 | swash / collision / overwash / inundation regimes | https://www.jstor.org/stable/4300099 | cited |
| Stockdon, H.F., Holman, R.A., Howd, P.A., Sallenger, A.H. (2006). Empirical parameterization of setup, swash, and runup. *Coastal Eng.* 53, 573–588 | R2%; bias −17 cm, RMS 38 cm | https://doi.org/10.1016/j.coastaleng.2005.12.005 ; https://pubs.usgs.gov/publication/70030520 | abstract |
| USGS Total Water Level and Coastal Change forecast; storm-induced coastal change forecast archive | operational B-type method | https://www.usgs.gov/data/storm-induced-coastal-change-forecasts-archive-individual-storm-events ; https://www.usgs.gov/centers/spcmsc/news/new-usgs-study-assesses-skill-total-water-level-and-coastal-change-forecast | abstract |
| USGS Hurricane Sandy assessment of potential coastal change impacts, NHC advisory 29 (2012-10-29) | the real-time Sandy forecast (98 % of NJ dunes likely to erode) | https://cmgds.marine.usgs.gov/catalog/spcmsc/Sandy_PCOI_line_metadata.html | abstract |
| National Assessment of Hurricane-Induced Coastal Erosion Hazards: Mid-Atlantic (OFR 2013-1131, v2) | per-km probabilities | https://cmgds.marine.usgs.gov/catalog/spcmsc/OFR20131131_MA_erosion_hazards_v2_metadata.html | abstract |
| Plant, N.G., Stockdon, H.F. (2012). Probabilistic prediction of barrier-island response to hurricanes. *JGR* 117, F03015 | Bayesian network for dune change | https://doi.org/10.1029/2011JF002326 | abstract |
| Larson, M., Erikson, L., Hanson, H. (2004). An analytical model to predict dune erosion due to wave impact. *Coastal Eng.* 51, 675–696 | dune retreat / volume | https://doi.org/10.1016/j.coastaleng.2004.07.003 | abstract |
| Kriebel, D.L., Dean, R.G. (1993). Convolution method for time-dependent beach-profile response. *J. Waterway Port Coastal Ocean Eng.* 119(2), 204–226 | time-dependent erosion | https://doi.org/10.1061/(ASCE)0733-950X(1993)119:2(204) | cited |
| Kraus, N.C. (2003). Analytical model of incipient breaching of coastal barriers. *Coastal Eng. J.* 45(4), 511–531 | exponential breach growth (gate ramp) | https://erdc-library.erdc.dren.mil/jspui/handle/11681/1964 | abstract |
| FEMA "540 rule" (44 CFR 65.11), plus the ICCE 2018 paper on updating it | removed-vs-retreated dune criterion; known to under-predict at Seaside Park, NJ | https://www.ecfr.gov/current/title-44/chapter-I/subchapter-B/part-65/section-65.11 ; https://icce-ojs-tamu.tdl.org/icce/index.php/icce/article/view/8821 | abstract |
| EurOtop (2018) | the overtopping arm already in the repo | (repo: `logs/overtopping_2026-10-17/`) | — |

## Sandy data (NJ)

| ref | link | read |
|---|---|---|
| Wright, C.W., Fredericks, X., Troche, R.J., Klipp, E.S., Kranenburg, C.J., Nagle, D.B. (2014). EAARL-B coastal topography, eastern New Jersey, Hurricane Sandy, 2012: first surface. USGS DS 767, v1.1 | https://doi.org/10.3133/ds767 | abstract (data local) |
| USACE post-Sandy topobathy, NY–NJ 2012 (Digital Coast 9012) | s3://noaa-nos-coastal-lidar-pds/dem/USACE_post-sandy_NY-NJ_2012_9012/ | data local |
| USGS lidar-derived dune crest, toe and shoreline for U.S. sandy coastlines (DOI 10.5066/F7GF0S0Z); pre-Sandy 2012 NY/NJ; post-Sandy EAARL-B NJ (12LTS04); post-Sandy NCMP 2012 | https://usgs.gov/data/lidar-derived-beach-morphology-dune-crest-dune-toe-and-shoreline-us-sandy-coastlines ; https://cmgds.marine.usgs.gov/catalog/spcmsc/12LTS04_morphology_metadata.html ; https://catalog.data.gov/dataset/2012-pre-sandy-new-york-and-new-jersey-usgs-lidar-derived-dune-crest-toe-and-shoreline | abstract |
| USGS Lidar-derived beach volumes and shoreline change for NJ and NY | https://usgs.gov/data/lidar-derived-beach-volumes-and-shoreline-change-new-jersey-and-new-york | abstract |
| USGS, Enhancing evaluation of post-storm morphologic response using aerial orthoimagery from Hurricane Sandy | https://pubs.usgs.gov/publication/70143988 | abstract |
| USGS Hurricane Sandy response: storm impacts and vulnerability of coastal beaches | https://www.usgs.gov/centers/spcmsc/science/hurricane-sandy-response-storm-impacts-and-vulnerability-coastal-beaches | abstract |
| Stockton University CRC, Hurricane Sandy project archive (county reports, Dec 2012) | https://stockton.edu/coastal-research-center/project-archive/hurricane-sandy.html ; e.g. https://stockton.edu/coastal-research-center/njbpn/documents/reports/mon2012.pdf | abstract |
| Barone, D.A., McKenna, K.K., Farrell, S.C. (2014). Hurricane Sandy: beach-dune performance at New Jersey Beach Profile Network sites. *Shore & Beach* 82(4) | (journal; no open link found) | abstract via search |
| "Barnegat Bay storm surge elevations during Hurricane Sandy and sources of surge flooding within the bay" (unsigned technical note; cites the CRC's 2012-11-05 Mantoloking survey; hosted by Berkeley Township) | https://www.berkeleytownship.org/DocumentCenter/View/417 | read (grey literature) |
| NJDOT Route 35 reconstruction impacts (Mantoloking breaches, repair timeline) | https://www.nj.gov/transportation/commuter/roads/rt35reconstruction/impacts.shtm | abstract via search |
| USGS image: pre- and post-Hurricane Sandy elevation maps, Mantoloking | https://www.usgs.gov/media/images/pre-and-post-hurricane-sandy-elevation-maps-mantoloking-nj | abstract |

## Repo sources (read-only)

- `docs/MODEL.md` §4–§9 (limits, behaviours, cost, how to start an arm).
- `docs/FINDINGS.md`: §45–47 (wavemaker), §54 (bed vintages), §57 (back bays), and part 4 (h)–(j) (lakes, breach,
  overtopping).
- `logs/dune_lever_2026-09-23/` (step 0: pre/post crest change, `reaches_2km.csv`, `transects.csv`), plus
  `data/elevation/raw/{usgs_eaarlb_ds767,usace_post_sandy_2012_9012,dune_step0}/PROVENANCE.md`.
- `logs/breach_picker_2026-10-15/polygons_final_2026-10-15.csv` and `data/elevation_v4/breach/*.json`.
- `logs/swz_read_2026-11-01/out/{basins.csv,pair_wk0_p4_marks.csv}`.
- `reports/literature_review_2026-10.md`.
- STATUS 2026-09-23 (git `5103c40`): the step-0 verdict.
