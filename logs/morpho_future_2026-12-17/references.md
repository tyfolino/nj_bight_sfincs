# References: future-storm morphology coupling memo (2026-12-17)

This list adds to the 11-03 memo's [references.md](../morpho_feasibility_2026-11-03/references.md). Entries already
listed there are cited by short name only and are not repeated here.

How each entry was read:

- **read**: the page or text was opened this session.
- **search**: only a search-engine summary was read (abstract-level, and the wording may be paraphrased).
- **cited**: known citation, not opened in this session.
- **11-03**: see the 11-03 list for how it was read then.

## SFINCS, coupled systems, operational precedents

| ref | used for | link | read |
|---|---|---|---|
| Leijnse, T., van Ormondt, M., Nederhoff, K., van Dongeren, A. (2021). Modeling compound flooding in coastal systems using a computationally efficient reduced-physics solver. *Coastal Eng.* 163, 103796 | what SFINCS is | https://research.vu.nl/en/publications/modeling-compound-flooding-in-coastal-systems-using-a-computation/ | search |
| van Ormondt, M. et al. (2025). Subgrid corrections for the linear inertial equations of a compound flood model: a case study using SFINCS 2.1.1 Dollerup release. *GMD* 18, 843–861 | subgrid tables (offline-built) | https://gmd.copernicus.org/articles/18/843/2025/ | search |
| Leijnse, T. et al. (2025). The importance of waves in large-scale coastal compound flooding: Hurricane Florence (2018). *Coastal Eng.* 199, 104726 | SFINCS + SnapWave precedent; setup handling | https://www.sciencedirect.com/science/article/pii/S0378383925000316 | read earlier in the repo (`reports/literature_review_2026-10.md`); 403 this session |
| Van Dongeren, A., De Goede, R., Van Ormondt, M., Athanasiou, P., Quataert, E. (2025). Forecasting hurricane impacts on US coasts. EGU25-2869 | SFINCS (surge + flood) + HurryWave + XBeach + FIAT, operational; feedback not stated | https://meetingorganizer.copernicus.org/EGU25/EGU25-2869.html | read |
| Quataert, E., van Ormondt, M., de Goede, R., van Dongeren, A., Athanasiou, P., van Asselt, K., Nederhoff, C.M. (2025). Forecasting hurricane impacts on the US coast. NCK Days 2025, Book of Abstracts | "700+ XBeach domains" (2D), seasons 2022–2024 | https://www.nck-web.org/boa-2025/forecasting-hurricane-impacts-on-the-us-coast | search |
| NOPP FHICS v1.0 update (Nederhoff, 2022) | one-way HurryWave → SFINCS → XBeach | https://nopphurricane.sofarocean.com/updates/fhics-forecasting-hurricane-impacts-on-coasts-model-system-v1-0-ready | 11-03 |
| Gaido-Lasserre, C., Nederhoff, K., Storlazzi, C.D., Reguero, B.G., Beck, M.W. (2024). *Ocean Modelling* 189, 102358 | SFINCS + XBeach-1D: 92 % hit rate, ~100× faster than 2D | https://doi.org/10.1016/j.ocemod.2024.102358 | search |
| SFINCS source v2.3.3 (`091f531`) and `main` (`eaf1283`) | weir crest `structure_parameters(1,:)` read every step (`sfincs_structures.f90` l.625–690); gates type 4/5 (`sfincs_discharges.f90` l.410–520); BMI variables (`sfincs_bmi.f90` l.95–129) and `update_zbuv` → `compute_zbuvmx` (`sfincs_domain.f90` l.1746); subgrid arrays (`sfincs_data.f90` l.575–588); run-up gauges (`sfincs_runup_gauges.f90`); BMI history: commits `53ff1b0` (#187, HurryWave roughness), `daf49f3` (#165, RTC / qext) | `~/nj_sandy_sfincs/SFINCS-src/`, `~/nj_sandy_sfincs/SFINCS-src-main/` | read |

## Runtime subgrid regeneration (option G, §3.6): precedent search

| ref | used for | link | read |
|---|---|---|---|
| Volp, N.D., van Prooijen, B.C., Pietrzak, J.D., Stelling, G.S. (2016). A subgrid based approach for morphodynamic modelling. *Adv. Water Resour.* 93 | nearest precedent: coarse subgrid hydrodynamics + morphodynamics on the fine bed grid (research code) | https://repository.tudelft.nl/record/uuid:60ac95a5-ffab-4f8d-a7fd-c3fb63e79277 | search (journal details from memory, verify) |
| BAW (2020). SediMorph improvement, final report B3955.03.04.70178, §3.11 "Subgrid-Morphodynamik" | UnTRIM² / SediMorph may update subgrid bathymetry; content not read | https://www.vliz.be/imisdocs/publications/ocrd/300563.pdf | search (TOC snippet only) |
| Woodruff, J.L., Dietrich, J.C., Wirasaet, D., Kennedy, A.B., Bolster, D., Silver, Z., Medlin, S.D., Kolar, R.L. (2021). Subgrid corrections in finite-element modeling of storm-driven coastal flooding. *Ocean Modelling* 167; Woodruff et al. (2023), *Nat. Hazards* | ADCIRC subgrid: lookup tables precomputed; no runtime regeneration found | https://ccht.ccee.ncsu.edu/wp-content/uploads/sites/10/2021/11/Woodruff-2021-OCEMOD.pdf ; https://waterinstitute.github.io/adcirc-subgrid/scientific_background.html | search (author list from memory, verify) |
| 3Di documentation: breaches | a subgrid model handling breaches with a 1D growth link (Verheij–vdK), not table regeneration | https://docs.3di.lizard.net/h_breaches.html | search |
| SFINCS source v2.3.3: `sfincs_continuity.f90` l.313–319, 535–567 (`z_volume` prognostic, `zs` from the table); `sfincs_subgrid.F90` l.20–962 (read once, table arrays l.139–148, initial volumes); `sfincs_momentum.f90` l.99, 725–727 (`min_dt` each step); `sfincs_structures.f90` l.285–300 (weir snap at read); `sfincs_openacc.f90` l.18–20, 48–50 | option G facts | `~/nj_sandy_sfincs/SFINCS-src/source/src/` | read |
| repo: `nj_sfincs/subgrid_parallel.py` (bit-identical to hydromt) + `tests/test_subgrid_parallel.py` | test oracle for a Fortran port | repo | file names checked, code not re-read |

## Morphodynamic coupling with flood models

| ref | used for | link | read |
|---|---|---|---|
| Passeri, D.L., Bilskie, M.V., Plant, N.G., Long, J.W., Hagen, S.C. (2018). Dynamic modeling of barrier island response to hurricane storm surge under future sea level rise. *Climatic Change* 149, 413–425 | SLR → more overwash, longer; seaward transport on recession; static over-predicts vs dynamic (companion study) | https://doi.org/10.1007/s10584-018-2245-8 ; https://pubs.usgs.gov/publication/70199099 | search |
| NC State CCHT (Gharagozlou, Dietrich et al.), ADCIRC Users Group 2019 / ASBPA 2019 slides | ADCIRC Time-Varying Bathymetry updated hourly from XBeach ("dynamic" vs "static"); XBeach widens rather than deepens breaches | https://ccht.ccee.ncsu.edu/wp-content/uploads/sites/10/2019/05/Alireza_ADCIRC_UGM_2019_Final.pdf | search |
| Gharagozlou et al. 2020 (*Coastal Eng.* 158); 2021 (*ECSS* 262) | XBeach bed into ADCIRC; breach raises lagoon up to 1.5 m | 11-03 list | 11-03 |
| Yang, Z., Herran, N., Gutierrez-Barcelo, D., Erikson, L., Vitousek, S., Reguero, B. (2026). *Coastal Eng.* | static vs erodible dune flood estimates differ up to 54.3 %, either direction | https://www.usgs.gov/publications/morphodynamic-controls-performance-dune-based-coastal-flood-mitigation-under-sea-level | search + 11-03 |
| Jeffries et al. 2025 (*NHESS* 25, 3125) | prescribed breaches + NACCS storms; width matters more than depth | 11-03 list | 11-03 |
| *NHESS* 26, 811 (2026) | LISFLOOD-FP dune-collapse rule + Stockdon swash | https://nhess.copernicus.org/articles/26/811/2026/ | 11-03; search |
| Smallegan et al. 2016; de Vet et al. 2015; van der Lugt et al. 2019; Sherwood et al. 2022; Roelvink et al. 2009 | XBeach skill at Bay Head / Fire Island; reviews | 11-03 list | 11-03 |

## Empirical, breach and reduced models

| ref | used for | link | read |
|---|---|---|---|
| Birchler, J., Palmsten, M., Doran, K.S., Karwandyar, S., Pardun, J., Oades, E., Mulligan, R., Whitehead-Zimmers, E. (2024). Skill assessment of a total water level and coastal change forecast during the landfall of a hurricane. *Coastal Eng.* 193, 104590 | USGS TWL&CC skill (Isaias): overwash MAE 0.14–0.4; waves 52 % of peak TWL | https://doi.org/10.1016/j.coastaleng.2024.104590 ; https://www.usgs.gov/centers/spcmsc/news/new-usgs-study-assesses-skill-total-water-level-and-coastal-change-forecast | search |
| USGS "Forecasting Coastal Change" programme page | Matthew/Irma validation: 3 skilful cases, 3 poor | https://www.usgs.gov/programs/cmhrp/science/forecasting-coastal-change | search |
| USGS, Extratropical Storm March 2018 Assessment of Potential Coastal Change Impacts (2018-03-02) | real-time regime forecast for a NJ nor'easter (2014 NOAA lidar morphology) | https://cmgds.marine.usgs.gov/catalog/spcmsc/March_2018_PCOI_line_metadata.faq.html | search |
| Sallenger 2000; Stockdon et al. 2006; Plant & Stockdon 2012; Larson et al. 2004; Kriebel & Dean 1993; Kraus 2003; FEMA 540 rule | regimes, run-up, erosion, breach growth | 11-03 list | 11-03 |
| Verheij, H.J., van der Knaap, F.C.M. (2002/2003). Modification breach growth model in HIS-OM (WL Delft Hydraulics) | breach growth (deepen, then widen), standard in Dutch practice and D-HYDRO / SOBEK; known insensitivity to timing | https://docs.3di.lizard.net/h_breaches.html ; https://www.utwente.nl/en/et/cem/research/wem/education/msc-thesis/2024/denhertog.pdf | search (original report not opened) |
| Vellinga, P. (1986). Beach and dune erosion during storm surges. PhD thesis, TU Delft (DUROS; Dutch D++) | Dutch empirical dune-erosion profile | — | cited |
| Kobayashi CSHORE; Larson & Kraus SBEACH | 1D process models | 11-03 list | 11-03 |
| Cohn, N., Ruggiero, P. et al. (2019). Windsurf: a coupled numerical model for coastal foredune development. *Environ. Model. Softw.* | decadal dune growth (between-storm state) | — | cited, details unverified |
| Reeves, I.R.B., Moore, L.J., Murray, A.B., Anarde, K.A., Goldstein, E.B. (2021). Dune dynamics drive discontinuous barrier retreat. *GRL*, 10.1029/2021GL092958 (Barrier3D) | reduced-complexity barrier with storm overwash | https://csdms.colorado.edu/wiki/Model:Barrier3D | search |
| Lorenzo-Trueba, J., Ashton, A.D. (2014). Rollover, drowning, and discontinuous retreat. *JGR Earth Surface* 119 | barrier evolution under SLR | — | cited |

## Surrogates and machine learning

| ref | used for | link | read |
|---|---|---|---|
| Santos, V.M. et al. (2019). Surrogate model development for coastal dune erosion under storm conditions (USGS pub 70203690); companion "Combining numerical and statistical models to predict storm-induced dune erosion" | XBeach on 100 synthetic storms, Dauphin Island; MARS best, Mielke 0.81 for crest; location poor | https://pubs.usgs.gov/publication/70203690 | search (author list not confirmed) |
| Athanasiou, P. et al. (2022). *NHESS* 22, 3897 | NN meta-model of XBeach dune erosion volume, Dutch coast; skill 0.82; 10³–10⁴× faster | https://nhess.copernicus.org/articles/22/3897/2022/ | search |
| Beuzen, T., Goldstein, E.B., Splinter, K.D. (2019). Ensemble models from machine learning: an example of wave runup and coastal dune erosion. *NHESS* 19, 2295–2309 | GP run-up → dune-erosion ensembles; ~85 % of erosion variability (Narrabeen) | https://nhess.copernicus.org/articles/19/2295/2019/ | search |

## Storms, forcing and data

| ref | used for | link | read |
|---|---|---|---|
| Cialone, M.A. et al. (2015). North Atlantic Coast Comprehensive Study (NACCS) coastal storm model simulations: waves and water levels. ERDC/CHL TR-15-14 | 1,050 synthetic TCs + 100 XCs, with WAM/STWAVE waves; CHS | https://apps.dtic.mil/sti/pdfs/ADA621343.pdf | search (TOC only) |
| Nadal-Caraballo, N.C., Melby, J.A. et al. (2015). NACCS coastal storm hazards from Virginia to Maine. ERDC/CHL TR-15-5 | JPM-OS storm weights | — | cited |
| PNNL (2024). North Atlantic synthetic tropical cyclone track, intensity and rainfall dataset. *Sci. Data* (s41597-024-02952-7) | synthetic TC rain for ensembles | https://www.pnnl.gov/publications/north-atlantic-synthetic-tropical-cyclone-track-intensity-and-rainfall-dataset | search (authors not confirmed) |
| Stockton University CRC annual reports, 2015–2016 (Brigantine, North Wildwood, Avalon, Stone Harbor, Ocean County) | Jonas (Jan 2016) and 2015 storm impacts on engineered beaches and dunes | https://www.stockton.edu/coastal-research-center/documents/BrigFinal2016.pdf ; https://stockton.edu/coastal-research-center/documents/NWWFinal2016.pdf ; https://stockton.edu/coastal-research-center/njbpn/documents/reports/OceanCo2016.pdf | search |
| Barone, McKenna, Farrell (2014), *Shore & Beach* 82(4) | Sandy: 20 of 37 non-engineered NJBPN profiles had dune failure | 11-03 list | 11-03 |
| USGS DS 767 (EAARL-B pre/post Sandy), USACE CZMIL 2012, USGS crest/toe products (DOI 10.5066/F7GF0S0Z) | Sandy morphology truth | 11-03 list | 11-03 |

## Repo sources (read-only)

- `logs/morpho_feasibility_2026-11-03/README.md` (options A–G, breach and overtopping arm results, gates).
- `logs/dune_lever_2026-09-23/step0.txt`, `transects.csv`, `reaches_2km.csv` (crest and volume change, MOTF bands).
- `logs/bed2026_audit_2026-12-01/REPORT.md` (design dunes 6.7–6.9 m; mesh proxy 2.8–4.6 m; buried wall).
- `logs/wave_sensors_2026-12-17/README.md` (Sea Bright: hm0/depth 2.83 clip vs USGS Hs ~1.16 m; STN 403).
- `docs/MODEL.md` §1 (weirs outside the fingerprint), §3 (beds), §10 (SLR runs, fixed-bed limit), §11 (cost).
- `docs/STATUS.md` 12-17 (SnapWave mask + flux candidate, gammax tests, the 3.0 plan, holdout storms).
- `docs/FINDINGS.md` NACCS parsing section (the CHS files carry the historical validation storms; the synthetic storms
  come through the same portal).
- `data/power_infra/{plant,substation}_polygons.geojson` with `transects.csv`: the distance counts in §1.4, computed for
  this memo (polygon centroid → nearest transect point, EPSG:32618; the script was not saved).
- CLAUDE.md §4–5 (restart contents, weir read-time drop rule, the 50 m scoring trap near weirs).
