# A6 — the record: lineage, voids, decisions made after scores, consistency (Fable, 2026-11-30)

Read-only audit. Nothing tracked was edited; nothing was run except readers of `metrics.csv`, `provenance.txt`,
`engine.txt`, `restart_history.txt`, the domain registry and `git log / show`.

**How to read the evidence labels.** *Checked* = I opened the file / row named. *Relayed* = found by a sub-reader I
sent through the two frozen repos (`~/nj_sandy_sfincs`, `~/nj_coast_sfincs`), with file:line citations; I re-opened
three of its citations (estimator log, Manning log, roadmap) and they read as quoted, the rest I did not re-open.
*Not checked* is said where it applies (the OneDrive copies, the poster PDF text, every FINDINGS §).

Fix classes: **(a)** resolve before the final version is adopted · **(b)** before submission · **(c)** state as a
limitation / disclose · **(d)** a reviewer may ask; have the answer ready.

---

## 0. The short version

1. **There is no written description of the model the paper will document.** The model is now 2.0.1 on beds that are
   still changing (final2, job 64562158, finished last night); `docs/MODEL.md`, `CHANGELOG.md` and
   `reports/paper_plan_2026-11-24.md` all describe 2.0.0, whose runs were retired off scratch yesterday. Every
   "key number in hand" in the plan's §4 is a superseded model's number. (a)
2. **The Sandy headline is carried by compensating terms, and the record shows it.** The forced sea level is
   0.15–0.23 m low before the storm at most gauges; a measured +0.115 m sea-level (epoch) term was dropped in August
   because it "scored worse" — on the 38-mark v1 domain with the wave-direction bug; waves then lift the marks by
   +0.15 m and the bias closes to −0.03 m. A reviewer will call this tuning by omission. (a/b)
3. **The headline RMSE's history (0.435 → 0.348 → 0.322) is not a history of improvement.** It is five Monmouth lake
   marks moving plus the mark set growing 110 → 119 → 163. Without the lake marks the three versions read
   0.250 → 0.240 → 0.242. (b)
4. **The scoring rules were all fixed after residuals were seen**, but the record is better than most: the one large
   switch (max → median) went AGAINST the arms then favoured, and since September comparisons are paired with CIs.
   What is weak is the 50 m radius (no a-priori basis), the ground cap that uses the observed value, and three
   "beside the headline" exclusion sets that grew after audits. (b/c)
5. **Hand-made, site-specific interventions number in the hundreds** (§5). Almost none were fitted to a Sandy score —
   the late bed fixes move the Sandy marks by 0.0000 m — but the paper cannot list them as prose. They need one
   rule each and one supplement table; that table does not exist yet. (b)
6. **The evidence trail is not archived.** 244 of 254 dated `logs/` directories are untracked by git and are not in
   the desktop-pull tiers; the runs behind every published number sit on a 90-day-purge scratch or on one person's
   OneDrive; there is no licence, no 2.0 tag, no DOI. A data / code availability statement cannot be written today. (b)

---

## 1. Findings, ranked by consequence for the paper

### F1. The model the paper documents is not written down, and the three documents that say what "2.0.x" is disagree with the code — (a), confidence high

*What a reviewer (or co-author) would say:* "Which model is this? The model card, the changelog and the code name
three different things."

*Evidence (all checked):*
- `docs/MODEL.md` header: "Version 2.0.0, 2012 bed (2026-11-18) … arm `p4-premier+struct-cohansey-checkvalve+weir-dikes-levees` … job 64003605". `CHANGELOG.md` top entry: 2.0.0, and "the 2026-bed option … not yet run".
- `nj_sfincs/premier.py` (uncommitted working tree): `PREMIER_ARMS` now names the **2.0.1** arms
  (`…+weir-seabright`; on the 2026 bed `…+weir-nwbulkhead+weir-seabright`), with the comment "The 2.0.0 runs
  (64003605 / 64003606) were retired 2026-11-29". Three lines above it `MODEL_VERSION = "2.0.0"`.
- `experiments/nj2w_bed2012/_retired/MANIFEST.md`: both 2.0.0 runs retired 2026-11-29 14:16 UTC (OneDrive copy
  "VERIFIED 11-24"; not checked by me).
- `docs/STATUS.md` (last edit 11-28): Sea Bright weir adopted on both beds → 2.0.1 (user 11-27); North Wildwood
  bulkhead on the 2026 bed; NY-cut boundary B adopted; a Cooper River fix added; `logs/bed_fixes_2026-11-29/README.md`:
  six more channel paints on BOTH beds (final2), job 64562158 COMPLETED 22:39 on 11-29, adoption pending this audit.
- No `v2.0.0` / `v2.0.1` git tag (`git tag`: `v1.0.0`, `v1.1.0` only). No CHANGELOG entry for 2.0.1.
- **MODEL.md's body is three models deep.** Under a 2.0.0 header, §2 "Domain and mesh" still says "The Upper Bay
  and the Hudson are not computed", gives the v4 mesh's 3,965,303 active faces and the 198-vertex v4 ring; "Forcing
  and physics" gives NACCS at 241 points (2.0: 244), a wavemaker of 7,940 u/v (2.0: 7,934), and "7 weirs, 412 engine
  points … Overpeck tidal dam + bypass sill" (the dam was removed in 1.1.0; 2.0.0 has 3,578 u/v, 2.0.1 3,994 —
  `sfincs.log` of the 2.0.1 run); the bed paragraph names `riverbeds_hierarchy_v4c` (1.1.0 on: v4e); §6 says scores
  go to `experiments/v4_refreeze_swz_v11/metrics.csv`; §8–9 give 1.x commands. A reader building T1 from this card
  would publish a setup table that is wrong in at least six cells.
- **The fingerprint no longer identifies the model.** `_subgrid_nj2_2026`, `_final_cooper` and `_final2` are three
  different flow beds staged on ONE domain sha (`f63e8ff0a984c598`; `provenance.txt` of each; the final2 README:
  "fingerprint = `premier.expected()` … HARD"). Only the `subgrid` column of `metrics.csv` (`@1c90812a` vs
  `@7fb0fd5f`) tells them apart. CLAUDE.md §6 says a version "names a fingerprint"; MODEL.md §9 says "with waves on,
  a bed change also needs a new face z, and so a new domain". The final-bed waves-on Sandy run
  (`bed-final2026cooper+p4-premier…`, scored, row 6 of `nj2w_bed2026/metrics.csv`) therefore ran SnapWave on the OLD
  bed's face `z`. The bed-fix README lists this as the bed audit's "blocker 2", not done.
- The 11-28 registry edit re-pointed `_NJ2_NW_WEIR` at a new file, so every `*+weir-normalweather` arm name now
  means a different model than the run on disk under that name (STATUS item 6 flags it). This is the same
  name-means-two-models trap CLAUDE.md §2 was written about.

*Consequence:* T1 (setup), T2 (beds), F1 and every score in the plan are for a model that is no longer the premier.
The plan's §0 already says "freeze 2.0.x first"; since then four more things were adopted and none was frozen.

*Cheapest fix:* one freeze pass before any paper run: (1) decide final2 and register each final bed as its own
domain (new face `z`, new sha); (2) one version label (2.1.0 would be more honest than 2.0.1: both beds, the
boundary on the calm runs and the structures changed); (3) rewrite MODEL.md from the staged run's own files, not
by patching the 1.0.0 text; (4) CHANGELOG entry + tag; (5) run the paper set once, uninterrupted, on that tag.

### F2. The near-zero Sandy bias rests on a low boundary plus a strong wave lift; the term that would have corrected the boundary was rejected on a score from pre-fix code — (a) decide, (b) test, else (c), confidence moderate-high on the facts

*What a reviewer would say:* "Your surge boundary is 0.15–0.2 m low, you declined a physically justified sea-level
correction because it made the score worse, and your wave component (whose infragravity part you say is 2–3× too
large) fills the gap. The −0.03 m bias is a cancellation, not skill."

*Evidence:*
- Boundary low before the storm: `logs/audit_2_0_hwm_2026-11-18/README.md` §A5 (checked): in the quiet window model −
  observed is below −0.10 m at 37 of 43 gauges, incl. NOAA Sandy Hook −0.14, Battery −0.13, Cape May −0.25, Lewes
  −0.18; "the forced level itself is −0.15…−0.23 against the nearest gauge at Sandy Hook, Sea Bright, Shark River,
  Cape May, Lewes". At Lewes the forced PEAK is 1.58 vs 1.85 m observed.
- The same sign in the one holdout storm read so far: STATUS 11-28, Irene, "coastal low bias = the NACCS boundary
  (peak −0.20…−0.48 m)"; 38-gauge mean peak error −0.145 m waves on.
- The rejected term: `docs/FINDINGS.md` part 3 (l. 1856, checked): "The 1992 epoch term is REJECTED as an arm.
  October 2012 water was not at the 1992 mean — NOAA monthly MSL 1991–2012 gives 130 mm at Sandy Hook and 100 mm at
  the Battery, mean 0.115 m — but adding it scored worse at P = 1.000 against its pair". The test dates from the
  archive (`~/nj_coast_sfincs/nj_sfincs/config.py:681`, relayed: "chosen after seeing the uncorrected product run
  0.140 m low"), i.e. the 38-mark v1 domain, August, before the wave-direction fix (09-11), the meteo corner fix
  (10-06), the seeded engine and the wavemaker. It has not been re-tested since (grep of every `logs/*/README.md`:
  the only later mentions say "no epoch term … as for Sandy"; `logs/naccs_storms_2026-11-22/README.md` l. 184).
- Waves then supply the level: `experiments/nj2w_bed2012/metrics.csv` (checked) waves-off RMSE 0.470 / bias −0.186,
  waves-on 0.322 / −0.032 (2.0.0); the plan's risk table: "`hm0ig` 2–3× Leijnse's".
- **The model treats the same term two ways.** The Sandy and Irene hindcasts leave the 1992 → 2012 rise out; the
  modern-tide and SLR runs add the rise since the 1983–2001 epoch (`tide-0ft-msl2026`,
  `logs/mhhw_v2_2026-11-12/README.md` l. 37–39). A methods section has to state both in adjacent paragraphs.

*Consequence:* "Waves are worth ΔRMSE +0.149" and "bias −0.03 m" cannot both be read at face value. This is the
single finding most likely to change a number in the abstract.

*Cheapest fix:* one waves-on + one waves-off Sandy pair on the frozen model with the epoch term in
(`build_naccs_boundary.py --epoch-offset 0.115` already exists; 2 × ~2.5 h), read on gauges FIRST (pre-storm offset,
peak error at the 40 fair gauges), marks second. If gauges improve and marks over-shoot, that is the honest finding:
say the wave lift is too large by about that much. If the term stays out, the paper must say it was left out, how
large it is, and show the quiet-window gauge offset. Do not describe the rejection as score-based.

### F3. The headline RMSE trend across versions is five lake marks and a growing mark set — (b), confidence high

*Evidence (MODEL.md §6, CHANGELOG, `metrics.csv`, all checked):*

| version | mark file | n | RMSE all | RMSE without lake-blocked marks |
|---|---|---|---|---|
| 1.0.0 | v4 | 110 | 0.435 | 0.250 (n 105) |
| 1.1.0 | 1.x (+13 marks) | 119 | 0.348 | 0.240 (n 114) |
| 2.0.0, 2012 bed | nj2 (+44) | 163 | 0.322 | 0.242 (n 158) |
| 2.0.1, 2012 bed | nj2 | 163 | 0.318 | 0.237 (n 158) |

- 1.1.0 − 1.0.0 paired: −0.072 [−0.166, −0.007], and "the gain is the open coast (−0.221 [−0.575, +0.017])": that
  basin is the lake marks. Every individual 1.1.0 change measured waves-off is ≤ 0.003 m (MODEL.md §2 table). So the
  version gain is a waves-on movement at marks MODEL.md §4 says "lean on the wavemaker … do not use these lakes'
  peaks".
- The 2.0 audit: eight marks hold 73 % of the squared error; the "clean" 151 read 0.164 m.
- 2026 bed: only 3 marks are lake-flagged (`hwm_lake_outlet_blocked_ids` = 6122, 6124, 6121) against 5 on the 2012
  bed. The flag is computed from the MODEL's bed, so the exclusion set changes with the model being scored.

*Consequence:* any sentence of the form "version X improved RMSE from … to …" will not survive review. The paper's
defensible statement is flat: ~0.24 m at ~158 marks through three versions, plus a known failure at the Monmouth
lakes that no version fixes.

*Fix:* report all-marks and without-lake side by side everywhere (the plan already says so for the lakes; extend it
to every cross-version statement, or drop cross-version statements from the paper — it documents ONE model). Fix the
lake-mark list as a named list of mark ids for the paper, with the physical reason (dune breach / overwash not
modelled, documented for Wreck Pond and Deal Lake), rather than a model-derived flag.

### F4. Scoring rules were fixed after residuals were seen; some have no independent basis — (b)/(c), confidence high on the record, moderate on how hard a reviewer pushes

Chronology (archive items relayed, with their citations; this repo's items checked):

| date | choice | made after seeing | direction | basis on record |
|---|---|---|---|---|
| 05-20 | wettest cell within 50 m (`max`) | nearest pixel "reads dry" | flatters | none for 50 m: "50 m is just where the code stops" (`2026-07_hwm_estimator_artifact.md:23`, checked) |
| 05-22 | headline = quality ≤ 2 | "the ugly scatter is dominated by q3-q4" (`roadmap.md:68`, checked) | flatters | USGS quality is vertical accuracy; later audit: no q1-vs-q2 effect |
| 05-22 | ground cap: pool only wet pixels with ground ≤ **observed** + 0.5 m | "kills the +2 m outlier" (`roadmap.md:69`, checked) | flatters | still in the scorer (`metrics.py:798, 836`): the observation selects which model pixels are compared with it |
| 07-28 | `max` → `median` | arm scores already known under `max` | **against** the favoured arms (ranking inverted; the adopted union became worst) | radius-stability sweep 0–150 m, four estimators (`reports/hwm_estimator_sweep.csv` in the archive) |
| 10-11 | MOTF gap box `salem_marshes` (418 km²) | CSI | +0.05 CSI on every arm (0.728 → 0.780; FINDINGS l. 2093) | "ground the MOTF layer leaves blank" |
| 10-23 | Great Kills sensor −0.34 m; later Christina gauges re-datumed | gauge residuals | toward the model | measured sensor offset; NGVD29 vs NAVD88 (independent) |
| 10-17 → 11-01 | `lake_outlet_blocked` keys; 6 "noted" marks | the lake marks set the RMSE | beside the headline | physical reasons given per mark |
| 11-09 | rain-off twin = "the MOTF standard" | rain-off CSI 0.821 vs rain-on 0.802 | flatters CSI | MOTF is a surge product; rain ponding is not in it |
| 11-12 | floodmap on the native 3.125 m pixel, not the 6.25 m overview | — | every score improved slightly (0.355 → 0.348; CSI 0.795 → 0.802) | a genuine bug fix |
| 11-13 | "40 fair gauges": 48 minus 3 dead and 5 that "read the forcing", incl. Atlantic City (+0.50 m) | gauge peak errors | flatters (0.226 m) | stated per gauge in MODEL.md §6 |
| 11-13 → 11-15 | MOTF cut-off boxes at Newark Bay / Arthur Kill | false alarms | CSI +0.001 | straight seams in FEMA's own grid |
| 11-18 | noted marks 6 → 8 (6415, 6081) | the 2.0 audit ranked 6415 as 9 % of squared error | `_excl_noted` 0.291 → 0.273 | the mark FILE already carried the notes |

*What a reviewer would say:* estimator, radius, quality cut, ground cap, wet threshold, three exclusion sets and the
reference run for the extent score were each chosen with the residuals on the table.

*What the record holds in defence (and the paper should use):* (i) the median switch cost the project its preferred
arms and inverted its own ranking — the opposite of p-hacking; (ii) FINDINGS method 1 and `metrics.py` force the
estimator and radius onto every row; (iii) the headline `_scored` keys count dry marks against the ground (method 2)
instead of dropping them; (iv) every exclusion is a key BESIDE the headline, never instead; (v) the Hell Gate
−0.25 m offset was tested, improved the East River marks (+0.106 → +0.022) and was REFUSED as "tuning" (user 11-22).

*Fixes:* (b) publish a small sensitivity table in the supplement: the headline under nearest / median / p75 at
25 / 50 / 100 m, with and without the ground cap (the sweep code exists in the archive; the 2.0 run is on disk —
a4's area to compute). (b) State the mark-selection rule as a rule fixed before the paper run (quality ≤ 2, inside
the ring) and give the id list. (c) Say plainly that the estimator was chosen after seeing scores and cite the
stability argument. (d) Atlantic City: +0.50 m at the only open-coast NOAA gauge with a full record is dropped from
the gauge headline as "the forcing"; a reviewer will ask why a forcing error is not a model error — report the 48
and the 40 together.

### F5. "Observations FIND, independent sources FIX, held-out observations JUDGE" — the third leg is thin — (b)/(c), confidence moderate

- The protocol (`docs/BED_QUALITY.md`, checked) is sound and says "No fix is made because it improves a score."
  The record supports that for the late fixes: final2 on the 2012 bed, waves off, ΔRMSE −0.0000 [−0.0008, +0.0008]
  (`logs/bed_fixes_2026-11-29/out/hwm_pair_bed2012_wavesoff.txt`, checked); the dike set −0.0003; Elizabeth / Rahway
  levees +0.0000; decks −0.0010. These fixes were found from tide range and judged on tide gauges. Good.
- **But no observation is held out.** All 163 marks, all gauges and the MOTF sheet were used to FIND (the Newark
  misses, the Shrewsbury over-prediction → the Sea Bright weir, the East River tilt, the lake marks). The plan's
  answer ("the holdout storms answer circularity") is weak as it stands: Irene has 2 scored HWMs (metrics row
  `hwm_n_scored` = 2) and its gauge error is dominated by the boundary; Dec 2022 has no marks or extent and was read
  on 15 gauges; Nor'Ida is not run.
- **The fixes are one-directional by construction.** 19 of the 31 overlays on the final 2012 bed are lower-only
  (`:min`); the model's waves-off bias is −0.19 m. Lowering beds lets more water in. The independent-source rule
  protects each fix, but nobody searched with equal effort for beds that are too LOW or barriers that are missing
  (BED_QUALITY has the "false alarm: missing barrier" class; the fixes that came out of it are the weirs).
- **The promised fix table does not exist** (plan T2: "not compiled anywhere").
- One fix was nearly decided by a scoring artefact (CLAUDE.md §5, the Elizabeth levee mark read from both sides);
  it was caught. Worth one sentence as a caution, not a defect.

*Fixes:* (b) compile the fix table (§5 below gives its columns). (b) Name a holdout honestly: the tide gauges NOT
used to locate a fix, per reach; Irene gauges; say that Sandy marks are not a holdout. (c) State the asymmetry.

### F6. Results in the documents that still rest on pre-fix or superseded runs — (b), confidence high for those listed; I did not read every FINDINGS §

| statement | where | rests on | status |
|---|---|---|---|
| "… without the 6 noted marks 0.291 / −0.017, n 157" | paper plan §4 | the pre-11-22 scorer | stale: the row reads 0.273, n 155 (8 noted); STATUS 11-22 has the new number |
| every row of plan §4 | paper plan | 2.0.0 (retired) | superseded by 2.0.1 / the final beds (2.0.1: 0.318 / −0.043, CSI 0.794; rain-off twin 0.334 / −0.102, CSI 0.810) |
| waves-on noise band (median 2.1 cm, max 10.4 cm, per-mark p90 8.3 cm) | MODEL.md §5, plan §5 | 1.0.0 on the v4 mesh | not re-measured on nj2; STATUS 11-27/28 reads individual 2.0 pairs as "noise ~0.1–0.2 m in Raritan Bay" — larger than the published band |
| wavemaker on/off −0.077 [−0.145, −0.021] | MODEL.md §6 | 1.0.0, 6.25 m overview map | only on OneDrive; plan lists a 2.0 re-run as "optional" — it is the paper's IG evidence, not optional |
| rain / soil (`cnb` factor) sensitivities | MODEL.md §6 | "the previous wave bed" | labelled; not re-run |
| `fw` 0.01 vs 0.02 | FINDINGS §56 | fixed engine, "old band" (v3) | labelled |
| epoch term rejected | FINDINGS part 3 | v1 domain, 38 marks, misdirected waves | see F2 |
| inflow pile-ups; capped SnapWave calls 26 / 73; Delaware low-water table; Deal / Wreck Pond path trace | MODEL.md §4–5 | "an earlier configuration", "the previous wave bed", "the earlier unseeded configuration" | each labelled in place, none re-read on 2.0 |
| SLR site counts and maps (2.0, 2026 bed) | plan §4, `slr_2_0/` | boundary A, the OLD normal-weather weir file, raw (not de-noised), pre-final bed | four separate reasons to re-run; plan and STATUS both say so |
| modern-tide A/B (4.9 → 3.7 cm) | plan §4 | two RESUMED 4.5-day runs | labelled; the 32-day B run exists now (`final_valid26`) on the final_cooper bed |
| ΔCSI 0.018 "what SnapWave is worth" | FINDINGS method 4, CLAUDE.md §6 | v1.5, container engine, misdirected waves | labelled; re-measured on v3 as 0.009 — CLAUDE.md §6 still quotes 0.018 first |
| CORA wave boundary file dated 09-29 | plan §5 | CORA before the v1.1.1 (Jun 2026) recompute? | open; plan flags it |
| poster (printed 11-16): RMSE 0.35 (n 119), CSI 0.80, 40 gauges 0.23 m, 52 / 182, 22 / 182 | poster | 1.1.0; the 2026-bed Sandy run behind 52 / 182 is retired (OneDrive) | correct for 1.1.0 (poster audit, `AUDIT.md`); must not be mixed with 2.x |
| public site | `~/sandy_flood_site/index.html` (checked: quotes 0.32 m, "As of 2026-11-18") | 2.0.0 | one version behind; STATUS item 7 has a re-score pending |

I found **no** current headline number that derives from a run voided for the wrong template, a halk clobber, the
rotated-raster sampler, the dropped refinement polygons, the pre-repair v3 mask, an unseeded engine or a soil reset:
the 2.0.x rows carry `engine_seed = fixed`, `meteo … grid:engine`, engine `…swomp-2-gf11@dd78d82a`, and
`restart_history.txt` shows `segments: 0` for 2.0.0, 2.0.1 (both beds), its rain-off twin and the waves-off run
(all five checked). The provenance of plan §4's Sandy rows against `metrics.csv` is exact to the digit except the
stale `_excl_noted` row.

### F7. The record is not archived; an availability statement is not possible today — (b), confidence high

- **Evidence trail:** `logs/` is 14 G in 254 dated directories; git tracks files in 10 of them (`git ls-files logs`).
  The paired-bootstrap outputs, the pre-registrations (4 files named PREREG; the rest lived in STATUS text and arm
  descriptions), every README that MODEL.md / FINDINGS / the plan cite as evidence are on home GPFS only.
  `scripts/desktop_pull_backup.sh`'s tiers are `data/` and `experiments/`; `logs/` is in neither (checked by grep).
- **Runs:** `experiments` is a symlink to scratch (not backed up, 90-day purge, already over the soft quota twice
  in a week). 1.0.0's runs and bed table, the 2.0.0 runs, the Hell Gate test, the spin-up set, the 1.1.0 SLR arms
  and the poster's 2026-bed run exist only as a de-duplicated OneDrive copy that needs `restore_duplicates.sh`
  before a unit can even be re-checked (`experiments/ARCHIVED.md`). One retired run has **no copy at all**
  (`p4-nowaves+…+weir-seabright`, "no OneDrive copy", `_retired/MANIFEST.md`) — the run behind the Sea Bright
  adoption's waves-off check (it has since been re-run as N0).
- **Inputs:** 15 `data/` subdirectories are symlinks into scratch, incl. `frozen_mesh_nj2`, `NACCS`,
  `elevation_modern_2026`, `bed_fixes_2026-11-29`, `hackensack_bed_2026-11-23`. The last two hold the overlays that
  define the final beds and were created within the last week.
- **Toolchain:** the engine binary, the hydromt checkout and the conda env live in `~/nj_sandy_sfincs`; the patches
  and an explicit lock file are in git (good). The frozen mesh, sealed template and beds are "data, not rebuilt by
  one command" and carry hand steps (MODEL.md §8).
- **Legal / citable:** no `LICENSE`, no `CITATION`, no DOI; MODEL.md §10: data licences "not recorded in the repo";
  NACCS / CORA versions, NLD and HWM pull dates unpinned; USGS STN marks are browser-only downloads.
- **Predecessors:** the archive's own experiments were deleted from Amarel on 11-12 (OneDrive only). Nothing the
  2.x paper needs is there except the estimator sweep CSVs (`~/nj_coast_sfincs/reports/hwm_*_sweep.csv`), which
  are the paper's defence for the median estimator and should be copied into this repo's record.

*Cheapest fix:* (1) `git add -f` the READMEs + small text outputs of the log directories the paper cites (a few MB),
or tar `logs/` minus rasters into the release; (2) a Zenodo-style deposit per bed: `sfincs.nc`, `sfincs_subgrid.nc`,
forcing files, weir / drn / wvm / obs, `sfincs.inp`, `engine.txt`, the patches, `his` + `zsmax` of the paper runs
(~15–20 G per run; the staged dir is self-contained — verify by running it from a clean copy with the binary only);
(3) licence the code; (4) tag. A statement of the honest form "the staged model and outputs are deposited; the bed
build is documented but not one-command reproducible" is achievable in about a week and is acceptable to most
journals. Do the deposit BEFORE the next scratch cleanup.

### F8. Narrative claims a reviewer will test — (b)/(d)

| claim | what the record holds | advice |
|---|---|---|
| "first SFINCS model of the whole NJ coast" | `logs/poster_audit_2026-11-15/AUDIT.md` row 1: published SFINCS models exist inside NJ (Hoboken, Gloucester City, NYC metro incl. parts of NJ); "only the coast-wide scale is new"; the agreed hedge was removed by the user on the poster | a poster can carry it; in a paper put the scope in the sentence itself ("the first to cover the NJ coast from Cape May to the Hudson, including the tidal Delaware") and cite the three sub-regional models — that is stronger than a hedge and cannot be refuted by one citation |
| the boundary must not cut Raritan Bay (structural) | NOAA harmonics, checked in the archive log: interior range exceeds both exterior gauges; the HWM comparison does not separate the boundaries (ΔRMSE −0.042, CI [−0.238, +0.137], n 38) | argue geometry only, as CLAUDE.md says. But 2.0 moved the boundary AGAIN (Narrows → Hudson / Hell Gate cuts) and the new cut is forced 0.16 m high at Sandy's peak; a reviewer will ask why the same care was not applied at Hell Gate. Answer exists (2.1 plan; sensitivity run) |
| "compound" | the premier has all five drivers on. But: the EXTENT reference is the rain-off twin; rain is worth −0.017 m RMSE at marks; 61 rivers at daily-mean flow; calm / SLR runs had rivers OFF until 11-28; the 2026-bed Sandy "waves" exclude the harbour | say "all drivers on in the hindcast; their separate worth is T3"; do not claim compound skill from Sandy (a surge event). Give rain-on AND rain-off CSI in the same table row |
| "validated against … MOTF" | FINDINGS method 3: MOTF is an HWM-interpolated bathtub, reproduced at IoU 0.906 by a flat 3.4 m fill; 2,534 km² excluded by boxes / validity mask | "consistency check", as the plan says; quote the flat-fill number yourself before a reviewer does |
| "IG in the water" | wavemaker on/off evidence is on 1.0.0 only; `hm0ig` 2–3× the literature; peak `hm0` 27.55 m at the Narrows | needs a 2.x wavemaker on / off pair (F6) and an explicit limitation |
| "2012 bed" | plan: 61 % pre-Sandy where CUDEM sets the bed; the recipe includes `shrewsbury_ehydro_2015` and (final2) channel depths from 1915–1988 charts | "circa-2012" with a vintage table (a1's area) |
| speed (2.4 h / 72 h storm) | `sfincs.log` 8,566 s, 64 threads, patched engine | fine; state the two speed patches are not upstream and bit-identical to the unpatched physics (FINDINGS §20) |
| a model "of today" (2026 bed) | no flood observation on it; tide range was the only check, and it failed on four rivers until the last week's paints | present as an estimate with tide skill only |

### F9. Smaller consistency items — (b)

- FINDINGS opens "No history, no retractions" and method 4 contains three stacked retractions ("RETRACTED WITHIN
  THE HOUR…"). Harmless, but it is the pattern the file was created to end.
- CLAUDE.md §1 still names 1.1.0 as "the model"; its domain table has no row for the final beds; the test count
  ("~240 tests") is 658 now.
- `provenance.txt` in run dirs "still carries older forcing labels" (MODEL.md §10 says so itself). A deposit should
  not ship a provenance file known to be wrong.
- `hpc/environment.yml` disagrees with the lock file (MODEL.md §8).
- The MOTF excluded area differs by bed (2,534 vs 2,505 km²): two CSIs on different footprints are being compared
  in the "2026 − 2012 bed" row.
- Plan §2 F4 cites `logs/runs_2_0_twin_2026-11-22/out/read/per_mark.csv` for a run that is now retired.

---

## 2. Voids and retractions — the list, and whether anything current depends on them

Dates are 2026. "Current dependence" = does a number in MODEL.md / plan §4 / the site still come from it.

| when | what was void / wrong | caught by | current dependence |
|---|---|---|---|
| ≤ 07-14 (archive) | every run on the leaking Navesink mask; bridge deck as a dam (06-12); Shark River inlet dammed | flux audit | none (but the Manning 0.10 / 0.13 tuning of 05-25 was done on that grid — reversed in NJ in 1.1.0, still in force in PA / DE / NY, see §5) |
| 07-21 (archive) | 3-arm sweep staged from the wrong template: "every number is void" | fingerprint idea born here | none |
| 07-28 (archive) | `max` estimator: v1→v2 "regression" and the level-arm ranking | radius sweep | none; the median rule is its product |
| 07-30 (archive) | ocean level imposed 2.6 km inside Barnegat Inlet; a week of arms not comparable | — | none |
| 08-05 (archive) | `--dry-run` deleted 1.8 GB of output | — | guard in place |
| 08-14/15 | halk nodes: silent no-output jobs; late writes clobbered three good v1.5 arms | timestamps | guard (`--exclude`); none |
| 08-20 | "+0.34 m of setup" quoted in six places, measured in none; "dissipation" retracted within the hour | re-measurement | none |
| 08-27 → 08-31 | three v3 arms: refinement polygons silently dropped | name diff | none |
| 09-04 | building burn prepended as a tier: 1.25 M faces moved; its metrics row void | subgrid diff | none; `--overlay` rule |
| ≤ 09-11 | SnapWave boundary rotated to the WIND direction (0 of 73 h correct); `fw` double the default | engine gate | F2 (epoch term); FINDINGS method 4's ΔCSI 0.018 (labelled) |
| 09-17 → 09-20 | rotated subgrid rasters sampled as north-up: wavemaker line through land; premier CSI "0.572" | self-check vs the published row | none |
| 09-22 | v3 NY mask repair; all earlier v3 numbers pre-repair | — | none in 2.x; memory rule "post-repair references only" |
| 09-29 | v4 scoring bed wrong (`boundless=True` on a rotated raster) | spot check | none |
| ≤ 10-05 | run A kept old inflow points (template copies forcing) | — | none |
| ≤ 10-06 | no Keansburg levee on any v4 run (hand-placed weir dropped at the freeze); meteo read ~12.5 km off (corner convention) | pocket marks; file inspection | none in 2.x (rows carry `grid:engine`) |
| 10-09 | preempted rain-on run resumed with dry soil | restart history | none (2.x premiers uninterrupted) |
| ≤ ~10-17 | unseeded IG draw: waves-on runs never repeated | repeat test | none (`engine_seed = fixed`) |
| ≤ 11-05 | Christina gauges on the wrong datum | datum sheet | fixed; "re-baseline, not delta" |
| ≤ 11-12 | every floodmap scored on the 6.25 m overview | — | 1.0.0 sensitivities in MODEL.md §6 are still 6.25 m (labelled); the Overpeck-only tie too |
| 11-18 | two file-noted marks not in the scorer's noted list | 2.0 audit | plan §4 row stale (F6) |
| 11-24 | `output WHOLE` wrong for late-start runs; CORA flood categories on the wrong datum; `run_nj2.sh` stops after one arm | — | fixed / flagged |
| 11-28 | `_NJ2_NW_WEIR` re-pointed: SLR / tide runs on disk are on the old weir file; scorer fixes S2 / S3 (sensor averaging) made while reading Irene | STATUS | the SLR set must be re-run (F6); site re-score pending |

The pattern a reviewer should be shown, not hidden: about one void per fortnight, each caught by a guard or a
self-check and each turned into a test or a rule. That is evidence of process. The risk is the opposite one: a
record this long cannot be summarised in a methods section, so the paper must describe the FINAL model only and
put the guards (fingerprint, seeded engine, uninterrupted runs, paired CIs) in one reproducibility paragraph.

---

## 3. Choices by whether a validation score drove them (this repo, Aug 13 →)

**Chosen on a Sandy score (say so, or re-justify):**
- epoch term left out (F2) — pre-fix evidence.
- Manning developed 0.10 / 0.13 (archive, tuned on MOTF false alarms at Shark River on a defective grid, checked:
  `2026-06_manning_nj.md:23–29`); in 1.1.0 reset to 0.04 in NJ after the Newark misses were traced to it
  (ΔRMSE −0.0033, CSI 0.771 → 0.779). Both the tuning and its reversal followed scores. PA / DE / NY still carry the
  tuned values because no buildings are burned there — one physical parameter, two values, split by a state line.
- `fw` 0.01: the engine default, supported by a paired score (+0.0095 for 0.02) AND a physical argument.
- wave settings `gamma 0.78, alpha 1, dtheta 5°`: equal to the Deltares reference notebook (relayed); the arm was
  selected in July by CSI. Hourly `dtwave` was a user decision of 10-05 (FINDINGS §61; I did not read its basis).
- `cnb` AMC factor 1.5: "a trade-off" between marks and FAR (MODEL.md §6) — a tuned scalar by its own description.
- rain-off twin as the MOTF reference (F4). MOTF boxes (F4).
- Overpeck dam removed: after the valley read 0.93 m against 2.25 m forcing; 23 independent marks −0.009
  [−0.020, +0.002]. Physical argument present (the dam does not hold a 3 m surge).
- Sea Bright seawall weir: located by the 2.0 audit's +0.24…+0.29 m residuals at four marks; independent basis: the
  wall exists and the bed's notches are a lidar-tier edge; effect ΔRMSE −0.0007. Legitimate under BED_QUALITY, but
  it is the clearest "found from the marks it is then judged on" case.

**Chosen against, or without regard to, the score (worth saying in the paper):**
- median estimator (inverted the project's own ranking); the swz wave bed (adopted although the all-marks score got worse,
  0.408 → 0.439, ΔRMSE +0.031 [−0.002, +0.075]); Elizabeth / Rahway levees and the dike set (ties; adopted as mapped structures);
  Hell Gate offset refused; Wreck Pond breach / Deal overtopping arms not adopted although they help the worst marks;
  A+ river cuts, the drawn boundary line, the +3 m containment ring (design rules, pre-run); final2 bed paints
  (tide-led, null on Sandy).

**Reversed after a score moved:** I found no case of a choice reversed BECAUSE it hurt the Sandy score, other than
the epoch term. The Hackensack bed was held back on 11-27 ("NEITHER yet") for a physical reason (under-draining),
then adopted with more evidence on tides.

**Does bed QA only find under-prediction?** Mostly yes in outcome (lower-only paints, opened decks and crossings),
partly no in design (weirs and levees reduce flooding; MOTF false alarms were classified). See F5.

---

## 4. One-page timeline (methods aid)

| period | version / domain | what it was | decisive change into it | headline as recorded (estimator!) |
|---|---|---|---|---|
| 05-11 → 05-25 | repo 1, 50 m regular grid, Sandy Hook → Asbury Park | GTSM then NOAA-gauge-interpolated boundary + Stockdon setup (β_f tuned 0.079 → 0.05), ERA5 waves | first HWM score 05-20; Manning retune 05-25 | CSI 0.46 → 0.49; HWM `max` 50 m |
| 05-26 → 07-15 | quadtree + SnapWave; sealed `v1_monmouth` (547 k faces) | SnapWave wind growth; engine Faber v2.3.3; leaking mask found, sealed mesh + fingerprint | bridge-as-dam, Navesink leak, wrong-template sweep | CSI 0.706; HWM +0.318 / 0.480 (`max`, n 19) |
| 07-26 → 08-12 | repo 2: `v2_barnegat`; CORA waves; `tide-shift`; NACCS arms | boundary-source search; inlet clamp repaired | **median estimator 07-28** | v1 premier −0.213 / 0.385 (median 50 m, n 19) |
| 08-13 → 08-20 | repo 3: `v1_5_raritan` (696 k) | boundary moved to the Narrows + Arthur Kill (structural argument); halk clobber | domain registry + fingerprints + paired bootstrap | arms not separated on 38–46 marks |
| 08-27 → 09-24 | `v3` (3.41 M): Cape May → Narrows, NACCS boundary on the −10 m isobath | wave-direction fix + IG backports (09-11); wavemaker (09-17…); building burn; mask repair 09-22 | patched, later seeded engine | 0.329 / −0.143 (median 50 m, n 94), CSI 0.706 |
| 09-24 → 10-06 | `v4` (4.88 M): + Delaware Bay / river, Raritan to Manville, Newark Bay; far banks computed; DRAWN boundary line (241 NACCS points) | +0 / +2 / +3 m containment gate; A+ river cuts; leak walls; Keansburg weir restored; meteo corner fix; NACCS-wind / ERA5 blend | one bed-source hierarchy (user 10-05) | — |
| 10-06 → 11-01 | **1.0.0** = `v4_refreeze_swz` / `p4-premier` | seeded engine (IG + wavemaker), hourly SnapWave at 5°, wave bed = flow bed's mean ground, `cnb` infiltration, 61 inflows in channel | "final audit" phases 0–6 | 0.435 / −0.125 (n 110), CSI 0.791 (native) |
| 11-01 → 11-09 | **1.1.0** = `…_v11` / `p4-premier+weir-elizabeth-rahway` | river beds v4e, bridge decks removed, NBI crossings, eHydro fill, two lake pools, developed Manning 0.04 (NJ), Overpeck open, Elizabeth / Rahway levees; parallel SnapWave build (bit-identical); 1.x mark file | BED_QUALITY protocol (11-07) | 0.348 / −0.067 (n 119), CSI 0.802 / rain-off 0.821 |
| 11-12 | scoring fix | native 3.125 m floodmaps | — | all rows re-scored |
| 11-14 → 11-18 | **2.0.0** = mesh `nj2` (5.18 M): Upper Bay, KvK, Hudson to 40.86, East River to Hell Gate computed; 244 NACCS points; two beds (2012, 2026) | + Hudson eHydro, Brooklyn creeks, pier carves; 26 dike / levee lines + Cohansey check valve; J3 leak walls; nj2 mark file (276 / 163) | — | 0.322 / −0.032 (n 163), CSI 0.795 / 0.811 |
| 11-22 → 11-29 | **2.0.1** (uncommitted) → final2 (pending) | Sea Bright seawall weir (both beds), North Wildwood bulkhead (2026), NY-cut tide B (calm runs), river base flow (calm runs), Hackensack / Raritan / Cooper / Big Timber channel paints on both beds | tide-range validation on the 2026 bed; Irene, Dec 2022 run | 2012 bed 0.318 / −0.043, CSI 0.794; 2026 bed 0.362 / −0.062 |

---

## 5. Simplicity: how many hand-made, site-specific interventions, and how to present them

Counts are from the registry (`nj_sfincs.domain.DOMAINS`), the beds' `provenance.txt`, the weir files and MODEL.md /
CHANGELOG (all checked); sub-item counts (lakes, crossings) are the documents' own. "Score-led" = located or chosen
because of a Sandy validation number.

| family | v3 (09-24) | 1.0.0 | 1.1.0 | 2.0.0 | 2.0.1 / final2 | score-led? |
|---|---|---|---|---|---|---|
| base elevation tiers (ordered sources) | 11 | 16 | 16 | 16 | 16 | no (coverage / vintage) |
| bed overlays painted on top | not counted | 11 | 16 | 25 (2012) / 33 (2026) | **31 (2012) / 39 (2026)** | 1.0.0: lakes, creeks, Cohansey located from marks / gauges; 1.1.0: partly (Newark misses, tide range); final2: tide-led |
| … of which lower-only | — | 2 (MODEL.md) | not counted | 13 (2012) | 19 / 17 | — |
| items inside overlays | — | 85 lakes + 2 rivers; ~18 river reaches | + 588 deck crossings, 26 NBI openings, 9 eHydro tiles, 2 lake pools | + 29 pier units, 2 Brooklyn creeks (one an ASSUMED section) | + 6 channel paints | — |
| mask overrides (walls, closures) | 4 | 28 | 28 | 31 | 31 | no: the +0 / +2 / +3 m leak gate (a rule), but each wall is hand-placed |
| no-water-level / dry-land / always-active boxes | 1 / 2 / 2 | 13 / 2 / 0 | 13 / 2 / 0 | 13 / 5 / 0 | same | no |
| ring vertices (hand-edited) | — | 198 | 198 | not counted | same | no (containment rule + audit) |
| forced-line arms | 4 | 7 | 7 | 7 (2 new cuts) | same | no |
| refinement polygons | 23 | 1,528 (mostly a narrow-channel rule) | same | + NY channels | same | no |
| inflows moved by hand into their channel | — | 12 (+4) of 61 | same | same | same | no (pile-up at the source) |
| weir polylines | not counted | 7 | ~24 (−1 Overpeck dam, +7 structure, +11 "ground guard"; my arithmetic from MODEL.md, not a file count) | 50 | **52 (2012) / 53 (2026) / 61 (calm runs)** | Overpeck: yes; Sea Bright: located by marks; the rest: no (NLD / lidar) |
| drainage structures | 0 | 0 | 0 | 1 check valve | 1 | no |
| wavemaker line pieces | 1 | 8 | 8 | 8 (redrawn) | 8 | IG evidence is score-based (lake marks) |
| regional initial condition | 0 | 1 (Overpeck pool) | 1 | 1 | 1 | no |
| observation-side edits | — | Great Kills −0.34 m; Absecon / Sluice obs nudges | + Christina re-datum | + 2 gauges | + sensor averaging | residual-led, independently justified |
| validation exclusions (beside the headline) | 2 MOTF boxes | 4 boxes + 1 gap box (418 km²) + NJ-land raster; 5 lake marks; 6 noted | same + 13 marks added | + cut-off boxes; 8 noted; "40 fair" of 48 gauges | same | **yes, all** |
| engine patches | not counted | 4 | 4 + 2 speed | 6 | 6 | winddir / IG fixes are bugs; none tuned |

Two beds × ~35 ordered layers, ~50–60 weir lines, 31 mask overrides, 18 boxes and a few hundred sub-items is the
honest size of the model. The user's worry ("10 different elevation sources, kinda arbitrarily picked") is what a
reviewer will feel on reading the present MODEL.md bed paragraph, which lists them as a chain of arrows.

**What a reviewer would call tuning (in order of exposure):**
1. the validation-side row — exclusions and the extent reference chosen after scores (F4);
2. the epoch term (F2) and the `cnb` factor;
3. the Manning split at the state line (tuned value kept where there are no buildings);
4. Overpeck and Sea Bright (structures changed where marks disagreed) — defensible, each has an independent source;
5. "ASSUMED" beds: upper Gowanus section, creek beds at ≈ MLW, the Sluice pool, the Cohansey slope guess, 1915 /
   1934 soundings and 1956–1988 dredge depths painted into a "2026" bed. Not tuning, but arbitrary-looking.
What they would NOT call tuning if shown the pairs: the dike set, the levees, decks, NBI, final2 (all |ΔRMSE| ≤ 0.003).

**Recommendation for the paper (cross-cutting; a1–a5 propose the rule sets):**
1. **Describe rules, not layers.** Each family above reduces to one sentence that was in fact the working rule:
   - bed: "newest survey that sees the bed wins; lidar never sets a wet bed; where no survey exists the charted
     depth is used and flagged" (the 10-05 one-hierarchy decision) — then the 16 + 31 layers are instances;
   - connectivity: "a lidar deck or fill across mapped tidal water is removed down to its banks" (decks, NBI, slots);
   - barriers: "every levee / wall in the National Levee Database inside the ring is a weir at its NLD crest;
     others only where a survey documents a crest the mesh averages away";
   - leaks: "no outflow cell may wet at +3 m; those that do are walled";
   - rivers: "cut at today's head of tide"; inflows "placed in the nearest channel face".
2. **One supplement table of exceptions** — every item that is NOT an instance of a rule, with columns: place ·
   bed(s) · what was done · how it was found (tide range / MOTF class / mark / audit) · the independent source ·
   paired effect on Sandy marks (ΔRMSE, CI) and on the local tide gauge. This is the table BED_QUALITY §2 already
   requires and the plan's T2 says is "not compiled anywhere". With the pairs already in the logs, most rows show
   an effect indistinguishable from zero on the Sandy marks — which is the best defence against "tuning".
3. **A machine-readable listing in the deposit**, not in the text: the two `provenance.txt` recipes, the weir files
   with a name per line, the mask-override list. The paper cites it.
4. **Drop or neutralise before the freeze, so they need no explaining:** (i) items with |effect| < noise and no
   stated independent source — candidates: the 11 "ground guard" weir lines if the bed already carries the ridge,
   the Route 3 side pocket (noted as storage only), the Absecon / Sluice obs nudges (report the gauge as
   "creek not resolved" instead), the Overpeck regional start if the dam is open; (ii) either extend developed-land
   n = 0.04 to the whole domain or state the split as a limitation; (iii) fix the mark-exclusion sets as id lists.
   Each removal should be a waves-off pair in ONE job; if the pair is null, the simpler model is the paper's model.
5. **State once that Sandy was not used to calibrate any parameter** only if F2 and the `cnb` factor are dealt
   with; otherwise say which two were chosen with Sandy in view.

---

## 6. What is sound and worth a paragraph in the paper

- **Fingerprint guard** (faces, boundary edges, sha of z and mask) checked on every staged copy; born from a void
  sweep. Needs the fix in F1 (the bed is outside it) to be fully true.
- **`output WHOLE` + `restart_history.txt` + `engine.txt` per run**; the five premier-class runs I opened are
  uninterrupted, seeded, same binary sha.
- **Seeded, repeatable engine** and a measured waves-on noise band (needs re-measuring on nj2).
- **Paired bootstrap with CIs** for every arm comparison since August; nulls are reported as nulls (levees, dikes,
  buildings, final2).
- **Refusals on principle:** Hell Gate offset, breach / overtopping arms, "no fix because it improves a score".
- **Dry marks scored against the ground**, not dropped; estimator and radius on every row.
- **Self-checks that reproduce a published row before a new read** (caught the rotated-raster and levee-mark traps).
- **Independent audits before each release** (poster, 2.0 HWM, beds, this one) with fixes applied.
- **Pre-registrations with predictions** in the v3 campaign log (the old STATUS holds dozens, several recorded as
  MISS or VOID by their own rule). Since 09-24 the user dropped void clauses by choice; only 4 PREREG files exist
  for the v4 → 2.0 period, so the paper should claim "paired comparisons", not "pre-registered analysis".
- **Calm-tide validation of the bed against NOAA harmonics**, independent of Sandy — the strongest part of the bed
  story and the right place to defend the late paints.

## 7. Not checked (so nobody assumes it was)

The OneDrive copies and their md5 lists; the poster PDF's text (I read its audit, not the poster); every FINDINGS §
individually (I read part 1 "Method", part 3's epoch passage, parts of part 4 (j)–(p), and grepped the rest); the
final2 tide results (`results/f2/`) and the three 11-28 overnight reads; whether `origin/master` on GitHub is
public; the a1–a5 areas in depth (bed vintages, estimator sensitivity numbers, SLR method) beyond what bears on
the record.
