# Pre-paper audit: synthesis of the six reviews (2026-11-30)

Six independent Fable reviewers, one area each (`a1_beds/` … `a6_lineage/`, each a `REPORT.md` + check scripts). This
page is the main session's merge: where reviewers agree, what is new, what each finding costs, and what the user must
decide. Paper scope (user 11-30): model documentation + the Sandy hindcast + some SLR runs; FIAT and assets out.
Criterion added by the user: SIMPLICITY — methods a paper can state as a few rules.

## Verdict

The model is in good shape scientifically. Three reviewers reproduced headline numbers independently from files (HWM
RMSE to 4 dp; the bed at 98.5 % of 40,000 points; the engine source from the tracked patches, 0 differing lines). Sandy
marks are matched to a median |error| of 0.105 m under every estimator, radius and subset, and SFINCS clearly beats its
own boundary product (A2, A4). **No current headline number comes from a voided run** (A6).

What is NOT ready is the *frame*: the version is not frozen or described, several design choices were made with scores
in view and are not yet presented that way, the archive cannot support an availability statement, and the SLR products
are labelled as something they are not. Most of it is cheap, and the bed adoption rebuild pays for the expensive part.

## Where independent reviewers converged (highest confidence)

| # | theme | reviewers | class |
|---|---|---|---|
| 1 | **Version not frozen / docs describe older models.** `MODEL_VERSION` 2.0.0 vs 2.0.1 arms; MODEL.md body is 1.x/2.0.0 (241 pts, Upper Bay not computed, 412 weir pts); §8 Reproduce is the 1.1.0 recipe; final2 beds are tables, not domains (stale wave bed); arm names re-pointed to new weir file | A1 A2 A3 A6 | **(a)** |
| 2 | **SnapWave hits its iteration cap through the peak** — 21 of 73 calls in the 2012 premier, hours 42–49 consecutively, 89 % of nodes converged at h 48; Irene 58/100, Dec 2022 70/103. MODEL.md says "not recounted" | A2 A3 | (b) |
| 3 | **Waves-on noise band never measured on nj2** (two copies, v4 mesh); several quoted Δs sit inside it; mark bootstrap cannot see a coherent shift; effective n ~20–30 not 163 | A3 A4 A6 | (b) |
| 4 | **Possible compensating errors**: boundary 0.13–0.30 m low pre-storm at 11 of 13 gauges; the +0.115 m epoch term was rejected in Aug because it "scored worse" (v1 domain, pre-fixes, never repeated); waves (with IG 2–3× literature) then lift the bias from −0.19 to −0.03 | A2 A4 A6 | decide (a) / test (b) |
| 5 | **Headline RMSE and "waves worth 0.15 m" lean on 2–5 Monmouth lake marks.** Without them waves are worth +0.040; RMSE across versions is flat (0.250 → 0.240 → 0.242) — the "improvement" is the mark set growing | A4 A6 | (b) |
| 6 | **No true holdout; scoring rules fixed after residuals were seen** (50 m radius, ground cap, q ≤ 2, noted marks 6 → 8, MOTF boxes, rain-off reference, "40 fair gauges" hiding Atlantic City +0.50) | A4 A6 | freeze (a), present (b) |
| 7 | **Cannot rebuild from the record today**: inputs on purgeable scratch, 15 of 63 bed inputs md5'd, 13 of 16 bed builders not in git, engine branch not pushed, no LICENSE/CITATION/DOI | A1 A3 A6 | (b), start now |
| 8 | **Bed "2026 − 2012" is partly a method difference** (lower-only water rule only in the 2026 recipe, 50 km²) | A1 | (b) |

## New and important from single reviewers

- **MOTF CSI is inflated by intertidal ground** (A4): ground > 0 m counted as land; 38 % of hits lie below MHHW. On
  normally-dry land CSI is ~0.72 (0.74 rain-off), not 0.80. (1.1.0 numbers; recompute on 2.0.x.)
- **Forcing baseline is good news** (A2, A4): nearest NACCS save point RMSE 0.364 (A2) / nearest boundary point 0.587
  (A4) vs SFINCS 0.322; Raritan Bay 1.03 → 0.25. But marks within ~3 km of the forced line mostly test NACCS (skill 0.17).
- **SLR runs are "MHHW under SLR", not sunny-day flooding** (A5): calm tide cannot make one NOAA flood day at Atlantic City
  (12/yr observed). "Today" (per-gauge trend, 0.144 m) and futures (STAP, uniform) use different baselines; STAP-2026 ≈
  0.23 m above NTDE. Bathtub-vs-dynamic compares the model to VDatum, so 78 % of the upper-Delaware gap is a +0 model
  deficit. Every on-disk SLR run is stale.
- **River inflow is daily mean stamped at 00:00** (~12 h early); no rivers-off arm ever run for a "compound" model (A2).
- **Dune / seawall notches** (22–23 stretches) left in the pre-storm dune line; overlay built and verified 11-22, not
  adopted; free to add in the adoption rebuild (A1).
- **Upper Hackensack / Raritan**: 1915–1988 charts in both beds, tide still 0.6–1.0 of NOAA's range after the fixes;
  bed vs friction undiagnosed (A1). The final2 fixes help and do no harm to Sandy.
- **Developed-land Manning 0.04 is calibration** (found + accepted on MOTF) and splits at the NJ state line (A1, A6).
- Two engine patches not filed upstream; "bit-identical" proven on v4 only, never cross-CPU with swomp-2 (A3).
- "First SFINCS model of the whole NJ coast": scope the sentence and cite the local SFINCS models (A6).

## Simplicity: what each area reduces to

| area | today | proposed for the paper |
|---|---|---|
| beds | 47 / 55 list entries, 18 rule families | **3 base rules + 4 corrections** (one paragraph, 7-row table) + 6 named exceptions; same bed — CUDEM sets 86.5 % of the area, all hand fixes ~0.1 % (A1 §3) |
| forcing / domain / structures | 65 choices, 21 site-specific | ~8 sentences + 4 supplement tables (river cuts, walls, structures, refinement); structures will not compress — show they do not move scores (A2 §4) |
| engine | 6 patches, many settings | one paragraph (A3 §3.3); the one real simplification available is IG + wavemaker off (removes 3 of 4 physics patches) — decided by an on/off run |
| validation | 26 rules, 7 exception lists | one paragraph: all Excellent/Good in-domain marks + one rule-based lake flag; all 47 gauges; MOTF on normally-dry land beside a bathtub (A4 §C). HWM/gauge headlines unchanged |
| SLR | 20 steps, 7 special | one configuration, five levels, area-vs-sea-level curve; drop per-gauge "today", de-noise, half-days rule, noisy list (A5) |

## Proposed order of work

0. **Now, no compute:** freeze the scoring protocol as id lists (marks, flags, gauges, MOTF normally-dry mask); md5
   manifest of every bed input; `git add -f` the bed builders + cited READMEs/text outputs; desktop pull of
   `frozen_mesh_nj2`, sealed templates, final bed tables. User decisions D1–D5 below.
1. **One adoption rebuild:** final beds (+ decided additions) → `setup_face_z.py` → new fingerprints → register domains →
   one version label + tag → MODEL.md §1–2, §7–9 rewritten from the staged files; provenance labels fixed.
2. **One Sandy job** on the frozen version: 2012 premier (waves on), rain-off, waves-off; 2026 premier; null set ×4
   (one as a cross-CPU byte repeat); waves-off sensitivity twins: wind (ERA5 / off), rivers off, wavemaker off, epoch
   +0.115 m (+ its waves-on twin); Sandy rivers at instantaneous values. Report SnapWave cap count per run.
3. **One SLR job:** five levels, boundary B, final 2026 bed, one consistent configuration.
4. **Paper tables, light compute:** NACCS baseline, cap counts, fix table + source-index raster, vintage table,
   simple-protocol scores, estimator/radius supplement, basin-block bootstrap.

## Decisions (user 11-30)

- **D1 bed rebuild: BOTH additions.** Add the verified dune / seawall notch overlay (`logs/seawall_fix_2026-11-22/`,
  raise-only) AND apply the 2026 recipe's lower-only-inside-mapped-water rule to the 2012 bed, so the two beds follow
  one method and differ only by survey dates. Both go into the one adoption rebuild (step 1).
- **D2 epoch term: TEST, keep the rule.** Stated rule stays "NACCS used as published, datum conversion only"; +0.115 m
  runs as a sensitivity pair (waves off + on) in the Sandy job, read on gauges first, reported whichever way it lands.
- **D3 SLR today: STAP 2026**, one uniform level ≈ 0.23 m above the 1983–2001 datum (STAP central interpolated to 2026,
  + 0.059 m NTDE→2005); the per-gauge `msl2026` step file is retired for the paper set.
- **D4 scoring: ADOPT AND FREEZE** the simple protocol (all in-domain Excellent/Good marks + one rule-based lake flag;
  noted list dropped as a score; all 47 gauges; MOTF on normally-dry land beside a bathtub), frozen as id lists before
  the final runs.
- (later) IG + wavemaker keep / drop: after the wavemaker on/off run in the Sandy job; supervisor prefers IG on.
