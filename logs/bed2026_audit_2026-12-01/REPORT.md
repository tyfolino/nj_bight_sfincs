# Are the post-Sandy flood defences in the 2026 bed? Independent audit (2026-12-01)

Independent Fable auditor, read-only. Web inventory by three parallel research agents plus four searches of the auditor's
own (1 Dec 2026). Saved here by the main session from the auditor's hand-back (the harness refused the subagent's own
Write). Helper files in this dir: `check_bed.py` / `check_bed.txt`, `check_bed2.py` / `check_bed2.txt`, `check_longslip.txt`.

Audited: the paper's 2026-bed run, `experiments/nj2w_bed2026_final/p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright` (its `sfincs.weir`, `subgrid/dep_subgrid_merged.tif`, `sfincs_subgrid.nc`), against the 2012 twin in `nj2w_bed2012_final`. Sandy levels are `zsmax` from the finished 2026-bed premier in `experiments/nj2w_bed2026/`.

## Verdict

**No, not all of them, but the list of real gaps is short.**

- **The ocean dunes, the big post-Sandy change, are in the bed.** The bed raster carries the new dune at design height where measured: 6.7–6.9 m at Mantoloking, Brick, Ortley Beach, Brant Beach and Beach Haven, against a design of +22 ft = 6.7 m.
- **Only three post-Sandy hard structures block flow:** the two Sea Bright–Monmouth Beach seawall lines and the North Wildwood bulkhead. Every other line in the 53-line weir file stood in 2012.
- **One stale record.** The 11-04 note that Hoboken is "outside the active model" was true on v4. On the 2.0 mesh Hoboken is computed at 25 m and floods to 3.2 m in the 2026-bed Sandy run. Leaving the Resist wall out is still right (not closed until summer 2027), but it is now a dated choice, not a domain limit.

## Top gaps, ranked by consequence for a Sandy repeat

1. **PVSC Newark Bay plant perimeter floodwall: missing, add as a weir.** A 2.4–2.5 mile closed ring with gates, reported complete in May 2026. The model has ground at 2.5 m (median) and Sandy at 3.54 m there, so it floods the plant about 1 m deep where the wall should hold. Never looked at in the repo. Crest not published: needs the contract B203 drawings or a call to PVSC.
2. **PSE&G Energy Strong: a gap for the power-asset product, not the bed.** PSE&G raised or rebuilt 26–42 substations to FEMA 1 % + 1 ft, or Sandy + 1 ft. A raised station on flooded ground still reads "flooded" on a depth map. Station list in BPU dockets EO18060629 / GO18060630 (not opened).
3. **Long Slip fill at Hoboken Terminal: only partly in the 2026 bed.** West reach filled to 1.6–2.3 m, with leftover holes at −0.5 m. About 300 m at the east end (−74.0305 to −74.027, near 40.7333 N) is still water at −0.3 to −1.9 m, pixel-identical to the 2012 bed. Likely cause: `build_modern_land.py` refuses land lidar where the older bed holds water. The 11-12 "filled, no change" record confirmed the real fill, not the bed. Needs one imagery check (how far east the 2023 fill reaches). Minor for Sandy (yard ground below 3.3 m either way); matters for the MHHW + 2 / 4 ft maps.
4. **Port Monmouth built lines:** known and in hand (gate-shut run 64634425). The paper's weir has none of the five lines designed 11-12. Expect little change (Compton Creek side open).
5. **Small utility ring walls: missing, a few cells each.** MCUA Sayreville pump station (built ~2021, "21 ft above sea level", datum unstated; model Sandy 4.09 m) and MCUA Edison; JMEUC plant, Elizabeth (completion not confirmed; a related pump station still out to bid March 2026); Jersey City Medical Center wall (listed "in place" 10-28, no weir line). Add only if the site is on the asset list or the poster. "MCUA Electric Power Generating Facility" (p357) is on the list; not checked whether it sits inside a wall.
6. **Absecon Inlet seawall, Atlantic City (2018, "16.4 ft above mean sea level"): not resolved as a barrier.** Raster crest 1.3–2.9 m, no weir. Note only: the bay side floods the same blocks (consistent with the 11-04 Atlantic City decision).
7. **Dune crest on the mesh: one cheap check.** The stand-in for the solver's sill (highest face `z_zmin` along a cross-shore line) reads only 2.8–4.6 m where the raster holds 6.7 m. The new dunes do raise it (Mantoloking 2.53 → 3.78 m, Brant Beach 2.91 → 3.99 m, against Sandy offshore ~2.7 m). It is a lower bound: the real `uv_zmin` is higher; u/v points were not mapped to faces in the time. Same on the 2012 bed, so a mesh fact, not a 2026-bed omission.
8. **Note only:** Manhattan works built since the 2017 NYC lidar (ESCR Area 2, South Battery Park City, The Battery wharf), Living Breakwaters, New Castle dikes, Heislerville. No weirs; none affects NJ water much.

**Correctly absent (not finished in Dec 2026):** Hoboken Resist, Union Beach levees and gates, Staten Island seawall, Highlands, Passaic Tidal, Rahway Tidal, South River barrier, the Wildwoods dune, any Meadowlands berm, NJ Back Bays barriers, Eastwick.

## How the bed represents a structure (what was verified)

- **Lidar epochs** (`logs/modern_bed_2026-10-30/modern_land_sources.json`): NE6County 2023–25 for Monmouth to Bergen; USACE topobathy 2017 / 2020 / 2022 on the ocean beach strip; south NJ 2019, DE 2023, PA 2024, Philadelphia 2022; **NYC 2017** for Manhattan, Brooklyn and Staten Island (the 2022 NY tile contributed 0 km²). Anything built in New York City after 2017 is not in the bed.
- **Land lidar is refused where the older bed holds water** (`scripts/build_modern_land.py`). Right for rivers; it is why a canal filled since 2012 can stay open (Long Slip).
- **Narrow walls:** the 11-04 inventory showed the flow bed passes water through 77 of 78 levee lines unless a weir is drawn (accepted, not repeated).
- **Dunes** (`check_bed2.txt`). Each value is the lowest of 11 cross-shore lines 30 m apart, buildings masked. Flow-bed proxy = highest face `z_zmin` along the line.

| site | raster crest 2012 → 2026 (m NAVD88) | design (m) | flow-bed proxy 2012 → 2026 | Sandy offshore |
|---|---|---|---|---|
| Mantoloking | 5.56 → 6.72 | 6.7 (+ buried steel wall) | 2.53 → 3.78 | 2.72 |
| Brick / Normandy | 5.48 → 6.77 | 6.7 | 2.98 → 3.28 | 2.74 |
| Ortley Beach | 3.81 → 6.75 | 6.7 | 2.67 → 2.85 | 2.73 |
| Seaside Heights | 3.12 → 3.54 (median 6.37 → 7.22) | 5.5 (+18 ft) | 2.80 → 3.06 | 2.72 |
| Pt Pleasant Beach | 3.80 → 5.05 | 5.5 | 3.05 → 3.57 | 2.71 |
| LBI Brant Beach | 5.28 → 6.89 | 6.7 | 2.91 → 3.99 | 2.73 |
| LBI Beach Haven | 4.77 → 6.70 | 6.7 | 2.92 → 3.63 | 2.64 |
| Margate | n/a → 3.97 | 3.89 (+12.75 ft) | 2.16 → 2.13 | 2.43 |
| Sea Isle | 3.49 → 4.46 | 4.5 | 2.10 → 3.11 | 2.32 |
| Strathmere | 3.16 → 4.37 | 4.5 | 2.19 → 2.53 | 3.18 |
| Union Beach (−74.170) | 2.92 → 3.47 (median 5.33 → 5.68) | 4.9 (+16 ft) | 2.11 → 2.06 | 3.73 |
| Port Monmouth | 5.08 → 4.51 | 4.57 | 2.09 → 2.05 | 3.54 |

The flow-bed proxy is the weak number: read it as a floor. The 25 m mesh holds the new dunes at at least 2.8–4.6 m, not 6.7 m — above Sandy's ocean still water at most sites, margin 0.1–1.5 m.

## Inventory

Confidence H / M / L. "Not found" = no published number found; nothing guessed. USACE fact-sheet pages refused every fetch (403); statuses rest on municipal pages, SAM.gov, NJDEP releases, trade press and the repo's 10-28 / 11-04 / 11-12 research.

### A. Built after 2012 and standing in Dec 2026

| project | what, where | crest (as published) | status Dec 2026 | in the 2026 bed? | how checked | Sandy repeat | source |
|---|---|---|---|---|---|---|---|
| **PVSC Newark Bay plant** | 2.4–2.5 mi perimeter floodwall + gates + pump station, 40.714 −74.125 | not found ("500-yr + sea-level rise"; varies by segment) | **built, complete May 2026** (H) | **MISSING**: no weir | weir names + bbox; ground p50 2.53 m, Sandy 3.54 m | **large, local:** ~1 m over a 140-acre plant the wall should keep dry | https://stvinc.com/insight/designing-beyond-surge-more-resilient-psvc-wastewater-plant/ ; https://nj.gov/pvsc/home/forms/pdf/Contract%20B203%20-%20PVSC%20Construction%20of%20Perimeter%20Floodwall,%20Stormwater%20Pumping%20Station,%20and%20Stormwater%20Collection%20System.pdf |
| **MCUA Sayreville pump station** | ~1,630 ft perimeter floodwall, 40.478 −74.355 | "21 feet above sea level" (datum unstated) | built ~2021 (M-H) | **MISSING** | Sandy 4.09 m; 50 m cells | local: a ring of 3–5 cells | https://www.nj.gov/dep/newsrel/2015/15_0088.htm ; https://www.nj.gov/treasury/pdf/HurricaneSandy/2020/October2020-KPMGMCUA.pdf |
| MCUA Edison pump station | ~650 ft floodwall, ~40.49 −74.38 | "23 feet above sea level" (datum unstated) | built 2020 (M-H) | MISSING | not located on the mesh | local, tiny | same |
| Jersey City Medical Center wall | flood wall | "18 ft", datum unstated (repo 10-28) | built 2024 per the repo's 10-28 list; not re-verified | MISSING: no weir line | weir names | local; ring or not unknown | `logs/modern_bed_2026-10-28/structures_2026.md` |
| **Long Slip fill** (NJ Transit) | canal ~1,760–2,000 ft × 100 ft, 40.7335 −74.031 | "above the FEMA BFE"; number not found | Phase 1 fill done June 2023 (H) | **PARTLY**: west reach 1.6–2.3 m with −0.5 m holes; **east ~300 m still water, identical to 2012** | `check_longslip.txt` | small for Sandy; **matters for MHHW + 2 / 4 ft maps** | https://www.njtransit.com/press-releases/nj-transit-advances-sandy-resilience-long-slip-project-hoboken-yards ; https://www.nj.gov/treasury/pdf/HurricaneSandy/2026/October2026QuarterlyReportingRSMLongSlipFillandRail.pdf |
| **Port Monmouth** built parts | Pews Creek gate + pump (C2, 2020), Port Monmouth Rd floodwall + roller gate (C3, 2019), Rt 36 raise (C4a), dune (2015) | +13 ft NAVD88 = 3.96 m; dune +15 ft | built (H); C5 ongoing, C4b to ~2028: **open on the Compton Creek side** | dune + C5 earthwork in the lidar; **gate and walls MISSING from the paper's weir** | weir names; dune transect min 4.51 m | small as built (door 1.50 m vs Sandy 3.5–3.7) | `logs/portmonmouth_2026bed_2026-11-12/README.md` |
| Sea Bright–Monmouth Beach seawall | rock wall rebuilt, gaps closed (2019) | not found | built (H) | **IN, weir**: two lines, 9.7 km, crest median 4.6–4.7 m | weir bbox | captured | https://www.nj.gov/dep/oclup/case-studies-projects/nj-ecol-solution-projects.html |
| North Wildwood bulkhead | steel sheet pile, 2nd–16th Ave | "+12 ft", datum unstated | built in stages 2019–2026; April 2026 stage unconfirmed (M) | **IN, weir**: 1,164 m at 3.66 m | weir bbox; raster min 4.24 m | captured | `logs/nw_bulkhead_2026-11-24/` ; https://6abc.com/post/emergency-construction-set-begin-severe-beach-erosion-north-wildwood/18844014/ |
| Manasquan → Barnegat dune + Mantoloking / Brick steel wall | +22 ft dune (2017–19), buried wall (2014) | dune 22 ft; wall +15 or 16 ft NAVD88 (sources conflict) | built (H) | **IN, lidar** | transects | large and captured, with the mesh caveat | https://www.nj.gov/dep/newsrel/2017/17_0053.htm |
| Long Beach Island dune | +22 ft whole island (2015–16) | 22 ft | built (H) | IN, lidar | transects | captured | https://www.nj.gov/dep/newsrel/2016/16_0033.htm |
| Margate / Longport dune | +12.75 ft (2017–18) | 12.75 ft | built (H) | IN, lidar (Margate 3.97 m) | transect | small; flow bed holds ~2.1–2.5 m vs Sandy 2.4 | https://www.nj.gov/dep/newsrel/2016/16_0080.htm |
| Ocean City S / Strathmere / Sea Isle dune | ~+13–15 ft (2015–16) | ~15 ft | built (H) | IN, lidar (4.4–5.5 m) | transects | captured | https://www.nj.gov/dep/newsrel/2015/15_0097.htm |
| Elberon–Loch Arbour fill | berm (2015–16) | not found | built (M) | in the lidar by date | epoch | minor | https://www.nj.gov/dep/newsrel/2015/15_0006.htm |
| Union Beach Phase 1 dune | beach + dune (2023–24) | +16 ft (repo 10-28) | built (M) | IN, lidar, mostly (median 5.68 m, one 3.47 m low line) | transect | none: the town floods through the creeks | https://dredgewire.com/usace-awards-weeks-marine-first-50-million-union-beach-coastal-storm-risk-reduction-project |
| **Absecon Inlet seawall**, Atlantic City | rock / sheet-pile wall 1,740 ft (2018) | "16.4 ft above mean sea level" | built ~2018 (M) | **NOT RESOLVED**: raster 1.3–2.9 m, proxy 1.4–1.8 m, no weir | transects at 39.370 / 39.374 | small: bay side floods the same blocks | https://enr.com/articles/42503-atlantic-city-fights-storm-surge-with-1740-ft-of-new-seawall |
| Atlantic City bay bulkheads; Baltic Ave canal gates + pumps | ≥ 8.5 ft NAVD88 rule, parcel by parcel | 2.59 m | piecemeal (M) | missing | not checked | marginal; **note only, 11-04** | https://ecode360.com/34966230 |
| Manhattan: ESCR Area 2, South Battery Park City, The Battery wharf | floodwalls, gates, raised parks | ESCR +16.5 ft NAVD88; others not found | built 2024 / Sep 2026 / Jun 2026 (H) | **MISSING**: NYC lidar is 2017, no weir | point checks (same on both beds) | none for NJ; flanked until 2027 | https://www.nyc.gov/assets/escr/downloads/pdf/ESCR_PA1_Factsheet_EN_July2026v2.pdf ; https://media.bpca.ny.gov/wp-content/uploads/2026/08/06091907/BPC-Resiliency-Update-July-27-2026.pdf |
| Living Breakwaters, Tottenville | offshore breakwaters (2024) | not found | built (H) | missing (2017 data) | epoch | waves only | https://www.governor.ny.gov/news/governor-hochul-announces-completion-111-million-coastal-resiliency-project-staten-island |
| New Castle DE dikes | rehabilitated 2013–15 | 8.5 ft NAVD88 | built (M-H) | crest in the 2023 lidar; **no weir** (the `dbay_de_newcastle` lines are farther south, 39.43–39.53) | weir bbox | would hold (Sandy ~2.0 vs 2.6 m); **note only, 11-04** | https://dnrec.delaware.gov/coastal-programs/planning-training/resilient-communities/new-castle |
| Heislerville dike repair (2018); Oakwood Beach (Elsinboro) berm +6 ft (2015); Prime Hook / Fowler Beach (2016); Broadkill dune (2016) | Delaware Bay | as listed | built | in the lidar by date; **not measured**; no weirs | epoch only | minor; Delaware not a focus (11-04) | NJDEP / DNREC / USFWS pages |
| Meadowlands: West Riser gate (2014), Losen Slote second pump station (~2025), berm repairs | gates, pumps | not found | built / probably built | pumps not modelled anywhere; berms repaired, not raised | not checked | none: Sandy overtopped the 1.5–1.7 m berms | https://www.constructionequipmentguide.com/project-raises-resilience-in-meadowlands/68159 |

### B. Under construction or uncertain in Dec 2026 (the in / out table of the 12-01 decision)

| project | status | in the bed | suggested call |
|---|---|---|---|
| Hoboken / Weehawken / Jersey City **Resist** wall (8,800–9,900 ft, 26 gates) | under construction since Oct 2023, target **summer 2027**; no reach reported finished; crest not published | nothing (correct) | OUT, with the date; fix the stale "outside the model" wording |
| Port Monmouth C4b, C5 | C4b to 2026–2028; C5 "ongoing" | C5 earthwork as ground | OUT until the line closes; built C2 / C3 lines IN |
| **JMEUC plant, Elizabeth** (40.640 −74.200) | funded 2019–2023, 730-day contract; related pump station out to bid March 2026; **completion not confirmed** (L) | nothing; ground 2.8 m, Sandy 3.64 m | find out; if finished, same case as PVSC |
| ESCR Area 1, BMCR, North / West Battery Park City, Red Hook | 2027–2030 | nothing | OUT |
| Union Beach levees, floodwalls, gates, pump stations | not built; no construction award found | nothing | OUT |
| Staten Island South Shore seawall (+21.4 ft), Oakwood levee | not built, construction 2028–29; drainage contract terminated June 2026 | nothing | OUT |
| Atlantic City Baltic Ave canal rebuild | under construction since July 2024 | nothing | note |

### C. Not built (correctly absent)

Highlands floodwall (voted down Nov 2024); USACE South River barrier; Rahway Tidal; Passaic Tidal (Ironbound); NY & NJ Harbor and Tributaries; RBD Meadowlands berm (only pumps funded); the Wildwoods dune (collapsed Nov 2025); NJ Back Bays barriers; Eastwick levee; the NJ and Delaware bay-beach dredged-material fills; Tottenville berm; Cape May seawall raise; any Gibbstown levee raising (none found).

## Recommended actions

1. **PVSC floodwall: add as a weir.** Trace the alignment on imagery (a clickable-picker job); crest from the B203 drawings or PVSC. Predict the u/v count per bed with `engine_snap_f32.py`.
2. **Energy Strong: a note in the exposure product.** Decide the poster wording before showing "energy sites flooded on the 2026 bed". Known so far: Sewaren raised; Hoboken stations rebuilt with equipment 10 ft above ground; Constable Hook (Bayonne) dropped from Phase 2.
3. **Long Slip: one imagery check at 40.7333 N, 74.0290 W.** If −74.0305 to −74.027 is land today, paint the fill there.
4. **Port Monmouth:** already running (64634425).
5. **Small utility rings (MCUA ×2, JMEUC, Jersey City Medical Center):** add only if on the asset list or the poster; otherwise one line each in the in / out table.
6. **Absecon Inlet seawall:** note only.
7. **Dune sill:** read `uv_zmin` along the USGS 2022 dune-crest line once, to replace the proxy.
8. **Manhattan / Brooklyn works, Living Breakwaters, New Castle, Heislerville:** note only.

## Already decided in the repo (choices, not omissions)

| decision | date | where |
|---|---|---|
| Port Monmouth: note now, complete line a 2.x scenario | 11-04 | STATUS "Walls"; `logs/walls_inventory_2026-11-04/` |
| Hoboken Resist: later 2.x scenario (reason then: outside the active model; **no longer true on nj2**) | 11-04 | same |
| Delaware Bay / River dikes: note only (some later added via `weir-dikes-levees`) | 11-04, 11-12 | same; `logs/weirs_dikes_levees_2026-11-12/` |
| Atlantic City bulkheads: note only | 11-04 | same |
| Elizabeth + Rahway levees as weirs, all closures and pipe gates shut | 11-05 | STATUS |
| Keansburg weir unchanged; Waackaack gate and Pews stop logs shut | 10-23, 11-04 | `logs/waackaack_gate_check_2026-11-12/` |
| Long Slip "filled in the 2026 bed, no change" (the real fill was confirmed; the bed was not checked) | 11-12 | `logs/v2_bed_inputs_2026-11-12/README.md` line 251 |
| Sea Bright seawall weir on both beds | 11-27 | STATUS |
| North Wildwood bulkhead weir, 2026 bed | 11-24 | `logs/nw_bulkhead_2026-11-24/` |
| "December 2026 bed": as built, with an in / out table; gates shut for storms, open for inundation runs | 12-01 | STATUS |

Never recorded anywhere in the repo: the PVSC, MCUA and JMEUC walls; Energy Strong; the Manhattan works on the 2.0 mesh; the Absecon Inlet seawall as a flow barrier.

## What could not be verified

- **Crests not found:** PVSC wall, JMEUC wall, Hoboken Resist, Sea Bright seawall design, Long Slip fill. Datum unstated for North Wildwood, Absecon Inlet seawall, Jersey City Medical Center and MCUA.
- **Status uncertain:** JMEUC (L); Port Monmouth C5; the 2026 North Wildwood stage; Union Beach dune completion; Losen Slote pump station; Jersey City Medical Center wall (from the repo's 10-28 list).
- **Long Slip:** the bed evidence is solid; how far east the real fill reaches needs the imagery check.
- **The solver's true dune sill** (`uv_zmin`); the proxy is a lower bound.
- **Delaware Bay and Delaware-side items** judged by lidar date only.
- **Not searched, or no results:** Secaucus pump stations and tide gates, Bayonne, Liberty State Park, Kearny Point, Harrison, PATH / Holland Tunnel / NJ TransitGrid barriers, Newark Airport and Port Newark, Bayway refinery, Tremley Point, Perth Amboy and Carteret waterfronts, Staten Island's Arthur Kill shore, Salem County dikes, Pennsville, Burlington / Florence, Trenton, Philadelphia airport and Navy Yard, Delaware City, Port Penn. Absence here is not evidence that nothing was built.
- **No USACE fact sheet was read directly** (all 403).
