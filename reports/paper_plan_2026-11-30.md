# Paper plan: NJ-SFINCS 2.0.x — model documentation, Sandy hindcast, SLR (2026-11-30)

Supersedes `reports/paper_plan_2026-11-24.md`. **Scope (user 11-30):** paper 1 = the model's documentation + the
Sandy hindcast (2012 bed) + a small SLR set (present-day bed). **Out of paper 1:** energy / power-site exposure and
Delft-FIAT (the AGU poster shows the energy results separately), flood days per year, the per-asset threshold ladder.
Basis: the pre-paper audit `logs/paper_audit_fable_2026-11-30/SYNTHESIS.md` and decisions D1–D4; criterion: every method
is a short rule + a small exceptions table (`docs/MODEL.md` is written that way). Model = **2.1.0** (final beds, being
built) — every number in the paper is re-made on it in ONE run set; 2.0.1 numbers below are placeholders that show size.
HWM numbers: **median of wet pixels, ±16-pixel (≈ 100 m) window ("50 m"), q ≤ 2, native 3.125 m floodmap, n stated**.

## 0. Before the paper runs (order)

| item | owner | state 11-30 |
|---|---|---|
| final beds (D1): `nj2w_bed2012_final` / `nj2w_bed2026_final`, new face `z`, fingerprints | FB, `logs/final_beds_2026-11-30/` | building |
| scoring protocol frozen as id lists (D4) | E, `data/validation_nj2/protocol_2026-11-30/` | id lists written (163 marks, 47 gauges, lake flag 5 + 3, MOTF normally-dry mask spec) |
| run set registered + job scripts (not submitted) | FR, `logs/paper_runs_2026-11-30/` | SLR boundary files written (`data/nj2_design/tide_slr_2026-11-30/`, six rungs); Sandy instantaneous-discharge builder drafted |
| version label + tag, `MODEL_VERSION`, CHANGELOG 2.1.0 | coordinator + user | CHANGELOG 2.1.0 written; beds frozen 11-30 |
| md5 manifests of every input; builders and cited READMEs under git; CITATION draft | D, `data/manifests/` | in progress |
| docs: MODEL.md, BED_QUALITY.md fix + vintage tables, FINDINGS corrections | G | done 11-30 (2.1.0 cells filled 11-30) |

## 1. Outline

| § | section | items |
|---|---|---|
| 1 | Introduction (compound flooding; fast models; the first SFINCS model covering the NJ coast from Cape May to the Hudson incl. the tidal Delaware — cite the sub-regional SFINCS models) | — |
| 2 | Model: domain, mesh, forcing, structures, engine — each as rule + exceptions | F1, T1, T2 |
| 3 | Beds: three base rules + four corrections, two dates | T3, F2; S-fix, S-vintage |
| 4 | Validation protocol and Sandy results | T4, F3, F4, F5, T5 |
| 5 | What each process is worth; robustness | T6, T7 |
| 6 | Holdouts: the 41 harbour marks, Irene, 23 Dec 2022 | T8 |
| 7 | Sea-level rise: one configuration, five levels | F6, F7, F8, T9 |
| 8 | Discussion: limits (boundary bias, SnapWave caps, lakes, fixed bed), speed, reproducibility | — |
| S | Supplement | S1–S14 |

## 2. Figures and tables

Status: **have** = exists on the current model (2.0.1) and only needs the 2.1.0 re-make; **partly** = data or figure
missing a piece; **need** = runs or code missing.

| # | what it shows | source / runs | status | work |
|---|---|---|---|---|
| **F1** | domain, ring, forced line + two NY cuts, quadtree levels, 61 inflows, weirs, wavemaker, gauges, marks | staged premier (`sfincs.nc`, `.weir`, `.wvm`, `.obs`); poster map scripts (P2, `reports/agu_2026-12/maps/`) | partly | redraw on nj2 |
| **T1** | setup: identity, mesh counts, forcing, structures, non-default settings, engine patches, cost | `docs/MODEL.md` §1–§6, §11 (written from the staged 2.0.1 files) | have | swap in 2.1.0 u/v counts, u/v counts, solve times |
| **T2** | domain / forcing rules + the ~8 exceptions that need a sentence (Jamaica Bay out, NY cuts + Hell Gate, SnapWave off in the harbour, Overpeck open, Cohansey valve, Port Penn, engine patches, NOAA tide at the cuts for calm runs) | MODEL.md §2, §4, §5; audit A2 §4.2 | have | — |
| **T3** | bed rules: 7 rows with area shares, both beds; named exceptions; the date rule and its departures | MODEL.md §3; BED_QUALITY §1; `a1_beds/c2_tier_shares_*.csv` | have (2.0.1 shares) | re-run the 40,000-point replay on the final beds |
| **F2** | which source sets the bed (source-index raster), both beds; 2026 − 2012 difference | — | need | per-pixel winner raster per bed (`c2_tier_shares.py` logic over the grid); light-moderate |
| **T4** | Sandy scores under the frozen protocol: HWM median \|error\|, ±0.25 / ±0.5 m, bias, RMSE + block-bootstrap CI; lake-flag subset beside; gauges (47); MOTF on normally-dry NJ land + bathtub row | protocol (E); premier 2012 final bed | have on 2.0.1 (A4: 0.105 / 85 % / 94.5 % / −0.043 / 0.318, n 163; gauges 0.222 / −0.075) | re-score on 2.0.2 with E's code; MOTF normally-dry + bathtub need the class raster (~200 G) |
| **T5** | **forcing-product baseline**: NACCS nearest save point / nearest boundary point vs SFINCS, by basin and by distance from the forced line | H `t1_forcing_baseline.py`; audit A2 / A4 | partly (2.0.0 / 2.0.1 numbers: NACCS 0.364 vs SFINCS 0.322; Raritan Bay 0.50 vs 0.25) | H: scorer's estimator; re-make on 2.0.2 |
| **F3** | HWM residual map + obs-vs-model scatter by region; lake-flag marks marked | per-mark table; P1 `fig_validation*` | partly | ~6 named regions (fix the first-match basin boxes, A4 #10) |
| **F4** | MOTF extent: hit / miss / false alarm on normally-dry land; insets | E's `motf_mask.json`; class raster | need | class raster on 2.0.2 |
| **F5** | hydrographs incl. the pre-storm day (Battery, Sandy Hook pre-failure, Bergen Pt, Atlantic City, Cape May, Lewes, Philadelphia, a back-bay sensor); NACCS at the nearest support point drawn | premier `sfincs_his.nc`; boundary file | partly | add NACCS line + pre-storm window; whole-series RMSE / bias table (A4 #6) |
| **T6** | **sensitivity rows** (paired, median, 50 m, n 163, iid + basin-block CI; gauges beside): waves off; rain off; wind off or ERA5 wind; rivers off; wavemaker off; epoch +0.115 m (waves off + on, D2); 2026 − 2012 bed; each also without the lake marks | the Sandy run set (§3) | partly (waves +0.149 / +0.040 without lakes; rain +0.010; bed +0.044 on 2.0.0 / 2.0.1) | runs (§3) |
| **T7** | **null band**: run-to-run spread of 4 waves-on copies (`rhoa` × 1.00008) — headline, per-region bias, gauges, CSI; one copy a cross-CPU byte repeat | the null set (§3) | need | runs; never interpret a waves-on Δ below the band |
| **T8** | holdouts: 41 harbour marks (spatial holdout: added 11-03/04, first scored after the freeze); Irene 38 gauges (+2 marks); Dec 2022 15 gauges (HRRR + ERA5 wind); each with its forcing-product baseline | Irene / Dec 2022 runs on 2.0.x | partly (harbour 0.097 / +0.069 / 0.164; Irene RMSE 0.281, mean −0.145) | re-run on 2.0.2 if FR registers them; CORA-forced Dec 2022 needs the product-alone row (A2 F8) |
| **F6** | flooded area (≥ 0.15 m, normally-dry land) vs sea level, five rungs, split wetland / developed and by region; STAP 17 / 50 / 83 % years read off it | SLR set (§3) | need | runs + `mhhw_maps` area split by land cover (new code) |
| **F7** | maps at 0.459 m (STAP 2050) and 0.939 m (2100 SSP2-4.5): depth at mean higher-high water and at the spring tide | SLR set | need | runs |
| **F8** | dynamic vs bathtub: the model's own present-day high-water surface + s (dynamics only) and the VDatum + s row; tidal range change up the Delaware | SLR set + `calm.connected_start` per-face level | need | code change for the model-surface bathtub (A5 #2) |
| **T9** | present-day tide validation: model MHHW / M2 vs NOAA at gauges (16 with MHHW on NAVD88; constituents where available), stations used to locate a bed fix flagged | `p000` / present rung | partly (32-day run on `final_cooper`, 11-28: coast and bays within 2–3 cm; upper Delaware −0.14…−0.18 m) | re-make on the final 2026 bed |
| S1 | spin-up (36 h is enough; premier 49 h) | `logs/spinup_test_2026-11-23/` | have | figure from csv |
| S2 | **SnapWave caps** per run (calls, capped, lowest %ok, capped hours) | H `t2_snapwave_caps.txt` | have on 2.0.1 (2012 premier 21 / 73, 89.0 %; Irene 58 / 100; Dec 2022 70 / 103) | recount on 2.0.2 |
| S3 | capped hours vs where marks / gauges / MOTF peak: share of scored targets whose `zsmax` was set in a capped hour | H `t3_capped_peak_overlap.py` | in progress | — |
| S4 | estimator / radius sensitivity (median, nearest, max, p25 / p75 at 25 / 50 / 100 / 150 m; with / without `GROUND_CAP`) | H `t4_estimator_radius.py`; FINDINGS method 1 | in progress (2.0.0: 0.322 / 0.322 / 0.331) | — |
| S5 | wave contribution by region and at gauges (not only RMSE) | H `t5_waves_contribution.py` | in progress | — |
| S6 | pre-storm offsets: NACCS − gauge and model − gauge, quiet day + peak | H `t6_prestorm_offsets.py`; A2 `prestorm_bias.out` (mean −0.19 m at 13 NOAA gauges) | in progress | — |
| S7 | **bed fix table** (54 rows: rule, how found, independent source, vintage, assumed, size, Sandy / tide effect) | `logs/docs_2026-11-30/bed_fix_table.csv` | have (draft) | add the 2.0.2 TBD cells; cross-check how-found with the user |
| S8 | **bed vintage table** (source family, survey dates, pre / post Sandy, share of each bed) | `logs/docs_2026-11-30/bed_vintage_table.csv` | have (draft) | re-run shares on the final beds |
| S9 | structures: each weir line with crest source and the observation that prompted it; paired effects | MODEL.md §5; weir files | partly | compile from the weir files (names per line) |
| S10 | river cuts, wall boxes, refinement areas (the three domain supplement lists) | `nj_sfincs/domain.py` | partly | export to tables |
| S11 | NY-cut tide A / B | `logs/noaa_cuts_2026-11-23/` | have | — |
| S12 | gauges: all 47 with distance to the forced line, peak error, timing (other-tide peaks listed), Great Kills −0.34 m shown uncorrected once | protocol `gauges.csv`; metrics | partly | — |
| S13 | data sources: versions, vintages, licences | MODEL.md §14 | partly | pin NACCS release, CORA version, NLD query dates; verify the *verify* cells |
| S14 | reproducibility: engine source, binary hash, deposit, what is bit-reproducible and where it was shown | MODEL.md §6, §12; D's manifests | partly | deposit; the cross-CPU repeat (T7) |

## 3. The run set (FR registers; coordinator submits after E's code is final)

All on the 2.0.2 domains, production engine, uninterrupted, seeded; SnapWave cap count recorded per run. Names and job
scripts: `logs/paper_runs_2026-11-30/` (FR).

| group | runs | bed | purpose |
|---|---|---|---|
| Sandy core | premier (waves + rain on); rain-off twin; waves-off twin | 2012 final | T4, F3–F5, T6 |
| Sandy present-day | premier | 2026 final | T6 bed row ("if Sandy happened on today's ground") |
| null set | 4 waves-on copies with `rhoa` × 1.00008 (one an exact repeat on the other CPU type at 16 threads, byte-compared) | 2012 final | T7, S14 |
| sensitivities (waves off unless stated) | wind off or ERA5 wind; rivers off; wavemaker off (waves on); epoch +0.115 m (waves off + waves on) | 2012 final | T6 |
| inflow | Sandy rivers from USGS instantaneous values instead of daily means at 00:00 (candidate for the premier itself) | 2012 final | A2 F5 |
| holdouts | Irene; 23 Dec 2022 (HRRR, + ERA5-wind twin) — *FR / user to confirm they are re-run on 2.0.2* | 2012 / 2026 final | T8 |
| SLR | six 32-day calm runs: p000 (validation), 0.233, 0.459, 0.61, 0.939, 1.22 m; boundary B; normal-weather weirs; base flow (or rivers off, as decided) | 2026 final | F6–F8, T9 |

Compute (2.0.1 pace): waves-on Sandy ~2.6–3.1 h at 64 threads, waves-off ~1.4 h; 32-day calm runs 11–16 h each.

## 4. Numbers in hand (2.0.1; to be replaced by 2.0.2)

| quantity | value | conditions / source |
|---|---|---|
| Sandy HWMs, 2012 bed | median \|error\| 0.105 m; 85 % within ±0.25, 94.5 % within ±0.5; bias −0.043; RMSE 0.318 | median, 50 m, q ≤ 2, native, n 163; job 64341533 |
| … without the 5 lake-blocked marks | 0.103 / −0.015 / 0.237 | n 158 |
| harbour spatial holdout | 0.097 / +0.069 / 0.164 | n 41 |
| gauges, peak | RMSE 0.222, bias −0.075, 85 % within ±0.25 m | n 47 (protocol) |
| MOTF | all NJ land > 0 m: CSI 0.794 (rain-off 0.810); normally dry: 0.718 / 0.743 on 1.1.0, 2.0.x to compute | |
| waves worth | ΔRMSE +0.149 [+0.055, +0.250] iid, [+0.024, +0.303] basin blocks; +0.040 without the lakes; gauges 0.280 → 0.222 | paired, n 163 |
| NACCS baseline | nearest save point 0.364 vs SFINCS 0.322 (0.342 vs 0.242 without lakes) | A2 |
| SnapWave caps | 21 / 73 calls (h 42–49), lowest 89.0 % | 2012 premier |
| speed | 11,182 s on 64 threads (icelake), 9,361 s (emeraldrapids); 4,300,646 active cells | `sfincs.log` |
| SLR | every on-disk SLR run is stale (old weir, boundary A, rivers off, base bed) | re-run (§3) |

**Poster (AGU, 12-02) quotes 2.0.1 and energy results; the paper quotes 2.0.2 and no energy results.** Say which once;
never mix them.

## 5. Risks a reviewer will raise, and the handling

| risk | handling |
|---|---|
| boundary 0.13–0.30 m low before the storm; waves (with IG 2–3× literature) close the peak bias | rule "NACCS as published"; epoch pair (D2) read on gauges first; pre-storm table S6; hydrographs with NACCS drawn |
| headline RMSE and "waves worth 0.15 m" lean on 2–5 lake marks | lead with median \|error\| and % within; RMSE with CI and the lake subset beside; process effects also at gauges and by region |
| SnapWave unconverged through the peak | S2 + S3; wave maps clipped / not shown; wave effect via water levels |
| waves-on noise band never measured on nj2 | T7 null set; non-wave effects on waves-off pairs |
| no true holdout; scoring rules set after residuals | frozen protocol (D4) stated as fixed before the 2.0.2 runs; "model development and what was looked at" paragraph with the count of scored configurations; harbour marks + Irene + Dec 2022 as holdouts |
| MOTF inflated by intertidal ground; a bathtub matches it | normally-dry scoring + bathtub row; MOTF called a consistency check, not in the abstract |
| bed choices look arbitrary; fixes found from the data they are judged on | rules + fix table (how found, source, effect); BED_QUALITY §2 honest record; one calibrated value named |
| "2012" and "2026" beds mislabelled | "circa-2012" / "present-day (2020s)" + vintage table |
| Hell Gate forcing high at the peak | stated limit; −0.25 m test as sensitivity; harbour bracketed by one product's three sections |
| SLR runs are not sunny-day flooding | named "inundation at mean higher-high water / spring tide"; no frequency claims |
| uniform SLR offset | stated: harbour / upper Delaware 0.06 / 0.09 m high in 2050 / 2100 |
| patched engine, bit-identity shown on v4 only | MODEL.md §6 paragraph; the cross-CPU repeat; file the two upstream issues |
| cannot rebuild from the record | deposit staged inputs + outputs + engine source with sha256 (D, A3 F4) |
