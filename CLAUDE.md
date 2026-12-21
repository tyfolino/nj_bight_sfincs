# nj_bight_sfincs — read this first

SFINCS compound-flood hindcast of **Hurricane Sandy (28–31 Oct 2012)** on the New York
Bight, built with HydroMT-SFINCS. Compound = surge + wave setup + wind + rain + river
discharge together, validated against NOAA/USGS gauges, USGS high-water marks and the FEMA
MOTF surge extent.

This repo is a **fresh start**. Everything before 2026-08-13 is in `~/nj_coast_sfincs`,
frozen and read-only — see [ARCHIVE.md](ARCHIVE.md). What is believed true *now* is in
[docs/FINDINGS.md](docs/FINDINGS.md); what is happening now is in
[docs/STATUS.md](docs/STATUS.md).

---

## 1. What this repo is for, and where it stands

A Sandy compound-flood hindcast of the New Jersey coast that holds up against the gauges,
the marks and the MOTF extent, built domain by domain (§2). **v3** (Cape May → the Narrows)
is DONE and is the reference. **v4** (v3 + Delaware Bay and river, the Raritan to Manville,
Newark Bay; the far banks computed) was PARKED 09-30 on two questions the user decided on
2026-10-05: **rivers are cut at today's head of tide (A+** — the Cohansey and Neshaminy keep
the +3 m reach; upriver of a cut is out of scope by design, the +3 m containment rule applies
within that ring**)** and **waves = SnapWave with 5° bins and HOURLY updates** (`dtwave` 3600,
FINDINGS §61). **Model 1.1.0 (user 2026-11-09) is `p4-premier+weir-elizabeth-rahway` on `v4_refreeze_swz_v11`**
(the v1.1c flow bed, wave bed = its mean ground, Overpeck dam open, Elizabeth / Rahway levees in; `docs/MODEL.md`,
`CHANGELOG.md`). 1.0.0 = `p4-premier` on `v4_refreeze_swz` (tag `v1.0.0`; FINDINGS part 4 (j)). `v4_refreeze` keeps only its rain
pair; the 10-11 `naccs-premier` and its bed are retired (rows kept).

**The lineage's founding argument, still the rule for how to argue a boundary:** the
predecessors ran the water-level boundary *through the middle of Raritan Bay*, forced by a
linear interpolation between two NOAA gauges that both sit outside it. NOAA harmonics say
the interior tidal maximum is real — 0.732–0.761 m, exceeding both exterior anchors — and an
interpolation between two outside points **structurally cannot** produce an interior
maximum. `v1_5_raritan` moved the boundary to the Narrows and the Arthur Kill mouth; v3 and
v4 keep Lower, Raritan and Sandy Hook Bays computed.

🔴 **That case is STRUCTURAL and must be argued that way.** The measured waves-on comparison
that motivated the move does **not** separate the two candidate boundaries: ΔRMSE −0.042 m,
95% CI [−0.238, +0.137], P = 0.706 on 38 marks. Quote the geometry, not that margin.

## 2. The one thing that will bite you: domains

Every geographic fact lives in **`nj_sfincs/domain.py`**, keyed by the `NJ_DOMAIN` env var.
🔴 **`NJ_DOMAIN` has NO default (2026-10-01)** — `domain.active()` and the hpc scripts refuse
to run until it is set; tests that need *a* domain declare the `v1_monmouth` fixture.

| `NJ_DOMAIN` | what | status |
|---|---|---|
| `v1_monmouth` | Sandy Hook → Sea Girt, 547,408 faces | **FROZEN** — port-verification fixture only |
| `v1_5_raritan` | boundary relocated to the Narrows + Arthur Kill | **FROZEN 2026-08-14** — `faces=696230 boundary_edges=1652 sha=2a23667dd16e449c`, three arms run + scored (see STATUS) |
| `v3` | full NJ ocean coast, Cape May → the Narrows, NACCS boundary | **DONE 2026-09-24** — `faces=3412470 boundary_edges=4108 sha=1596ce1ecc71b374` (mask repaired 09-22); reference = `naccs-premier` (FINDINGS §50) |
| `v4` | v3 + Delaware Bay and river to where Sandy +3 m ends (Washington Crossing; forced at the mouth) + the Raritan to Manville + the Arthur Kill shore **and Newark Bay**; **far banks (DE/PA/Staten Island) COMPUTED, not walled**; Track C coarse shelf | **FROZEN 2026-09-28, PARKED 2026-09-30** — `faces=4881654 boundary_edges=4388 sha=23ea65f8b81ee1bd` (after the freeze, on the same mesh: 4 Elizabeth-crossing faces walled, then 193 forced-line-end + Henlopen-Atlantic outflow faces, then 5 Darby Creek faces; FINDINGS part 4); the forced boundary is the DRAWN line `data/v4_design/waterlevel_line_v4.csv` (7 arms, NACCS 241 points), the ring `data/v4_design/region_v4_vertices.csv` (194 named vertices; edit by hand, check with `scripts/audit_region_v4.py --ring <csv>`); first runs = the design gate, waves-off Sandy at +0/+2/+3 m (`naccs-nowaves+rain-off+slr-*`, read with `scripts/overflow_check.py … --compare`) — STATUS |
| `v4_hot` / `v4_hot_plus` | v4's mesh, river arms cut at today's head of tide (A) / A with the Cohansey + Neshaminy +3 m reaches kept (A+, user's pick 10-05; Maurice cut on the Union Lake dam crest) | STAGED 10-02 / RE-STAGED 10-05 — mask-only variants via `scripts/setup_boundary_depth.py`, `sha=446d671cd97037ee` / `e5e9d8668fe29292` |
| `v4_hot_plus_walls` | A+ + 11 leak walls + the Cape Henlopen gap closed + 4 inflows moved into their channels — run B's domain, the pre-re-freeze record | STAGED 10-05, `sha=77b5eda1fcd51cf6`; run B 10-05 |
| `v4_refreeze` | `v4_hot_plus_walls` + the Lewes edge, Keansburg + Overpeck weirs, ERA5-bilinear template meteo; the Phase 4 record | STAGED 10-06, `sha=378014e154b4ff41`; side runs retired 11-01 |
| `v4_refreeze_swz` | `v4_refreeze` with face `z` = the flow bed's mean ground — MODEL 1.0.0 (tag `v1.0.0`), superseded by 1.1.0 | STAGED 10-28, `sha=90cc7468614a5814`; premier `p4-premier` (job 63181564); runs + bed table RETIRED off scratch 11-28 (OneDrive; `experiments/ARCHIVED.md`) |
| `v4_refreeze_swz_v11` | `v4_refreeze_swz` with face `z` = the v1.1c flow bed's mean ground — **MODEL 1.1.0** | STAGED 11-06, `sha=4bc97aae885f0aa4`; premier `p4-premier+weir-elizabeth-rahway` (job 63617802; 819 weir u/v); template, tables + runs RETIRED off scratch 12-01 (records `logs/scratch_survey_2026-12-01/retired_tables/`; the premier's map is NOT on OneDrive) |
| `nj2` | **MODEL 2.0 mesh**: 1.1.0's domain + the Upper Bay, Kill van Kull, Hudson to 40.860 and East River to Hell Gate COMPUTED (two short forced cuts replace the Narrows / KvK arms); bed domains `nj2_bed2012` / `nj2_bed2026` after the freeze | **FROZEN 2026-11-15** — `faces=5181372 boundary_edges=4367 sha=5759f6fa6cca6826` (GATE 1 registered; base support 3; engine weir u/v 850 for 1.1.0's weir, 3582 the dike set); pass 2 (2012 bed) → GATE 2 → J3 next — `logs/nj2_freeze_2026-11-14/README.md` |
| `nj2w` / `nj2w_bed2012` | nj2 + the J3 leak walls (Astoria Park, Millville-east: 11 outflow faces closed); `nj2w_bed2012` = face z from the 2012 bed | STAGED 2026-11-17 — `sha=668a7f853d6801e1` / `0f87265091209585`, same counts as nj2; **the 2.0 premier `p4-premier+struct-cohansey-checkvalve+weir-dikes-levees` + its rain-off twin run here (engine weir u/v 3578 on the 2012 bed)**; `nj2w_bed2026` (2026 bed, `sha=f63e8ff0a984c598`) registered 11-18 — `logs/nj2_freeze_2026-11-14/README.md` |
| `nj3r` | **MODEL 3.0, rule-built** (user 12-19, Goal 1): area / forced line / cell sizes / SnapWave area by rule (`data/nj3r_design/`, `logs/grid_rules_2026-12-20_rulebed/`), beds R1–R9 by ONE script (`scripts/build_bed_rules.py`, `nj_sfincs/bedrules.py`, both dates); supersedes the hand-recipe `nj3` | **FROZEN 2026-12-20** — `faces=7265990 boundary_edges=4416 sha=4f914000cb49a7e3` (re-frozen after the R5 fix) (mesh only, `freeze_mesh.py --mesh-only`; subgrid tables per bed date from `scripts/build_subgrid_compose.py`, S3 next; mesh build ~8 min with `nj_sfincs/quadtree_fast.py`) — `logs/nj3r_freeze_2026-12-20/README.md` |
| `nj3` | **MODEL 3.0 mesh**: nj2w's ring / lines / walls + the A12 river band at LEVEL 4 (12.5 m) + a frame padded one level-0 cell (`frame_pad_cells`); bed domains `nj3_bed2012` / `nj3_bed2026` after the freeze | **BUILDING since 2026-12-17** — no mesh yet (probe 65440725: 5,322,004 faces); freeze waits for the ONE merge script — `logs/nj3_probe_2026-12-17/README.md` |

**The same experiment name exists on every domain and means a different model each time.**
That is why runs live at `experiments/<domain>/<arm>`, why `EXPERIMENTS` is keyed by domain
in `nj_sfincs/experiments.py`, and why `nj_sfincs/premier.py` checks a **fingerprint**
(`faces`, `boundary_edges`, `sha256(z, mask)`) rather than trusting a name.

That guard exists because a full SLURM sweep once completed cleanly, with plausible
numbers, and was **scientifically void** — it had been staged from the wrong template. The
open coast is nearly domain-independent, so the coastal control *passed*, while the estuary
the experiment was about was 30% down in tidal range. Read `premier.py`'s module docstring
before touching staging.

```bash
NJ_DOMAIN=v3 python -m nj_sfincs.premier       # audit every run dir on that domain
NJ_DOMAIN=v1_monmouth python -m nj_sfincs.premier
```

🔴 **`mask_zmin` is HALF OF THE FINGERPRINT, so boundary depth is a DOMAIN axis, not an arm
axis.** An "arm" that changed it would fail `assert_sealed_domain` on its own staged copy.
A −10 m and a −15 m boundary are two registered domains sharing one `mesh_key`, staged with
`scripts/setup_boundary_depth.py`. Their fingerprints differ **only in the sha** — identical
face and boundary-edge counts — so you cannot tell them apart by counting anything.

## 3. Layout

```
nj_sfincs/          the package
  domain.py         ⭐ ALL geography. Add a domain here, not as literals elsewhere.
  premier.py        ⭐ the fingerprints. The staging guard.
  restart.py        resume a preempted solve from its restart file + stitch the segments
  experiments.py    the arm registry, KEYED BY DOMAIN
  config.py         BaseConfig + WaveConfig + Experiment; exp_root()
  model.py          build_static / add_forcing / add_waves / finalize
  validate/         core.py (floodmap + caches + series) · metrics.py (the scores)
  plots.py animate.py provenance.py run.py report.py gdaltools.py
run_experiments.py  the sweep driver (stage → run → validate → aggregate)
scripts/            flat, indexed in scripts/README.md (a hygiene test keeps them in step)
experiments/<domain>/<arm>/     run dirs (gitignored; SYMLINK → /scratch/tpj8 — NOT backed up,
                                 files unread for 90 days are purged; STATUS "Disk")
data/               bulk: the archive's share as real dirs of HARD LINKS (2026-11-07; same
                    inodes as ~/nj_coast_sfincs/data, read-only modes kept), and per-subdir
                    symlinks into /scratch/tpj8/nj_bight_sfincs_data/ (elevation_v3/, frozen_mesh_v3/, NACCS/, …)
docs/FINDINGS.md    ⭐ what is believed true NOW. No history, no retractions.
docs/STATUS.md      ⭐ the live campaign state (≤ ~300 lines; the old log is git history).
logs/               gitignored; dated campaign dirs + logs/slurm/<yyyy-mm>/ for job stdout
ARCHIVE.md          the frozen predecessor + an index of its 26 campaign logs
```

## 4. Running things

```bash
export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH   # git lives here too
# (scripts read the toolchain dir from NJ_TOOLCHAIN, default ~/nj_sandy_sfincs; 2026-11-07)
export PYTHONPATH=$PWD

python -m unittest discover -s tests            # ~240 tests, ~30 s on a compute node
python scripts/verify_port.py                   # ⭐ the port gate (see STATUS)

python run_experiments.py --experiments <arm> --check       # READ-ONLY
python run_experiments.py --experiments <arm> --slurm --slurm-args "--time=12:00:00"
python run_experiments.py --experiments <arm> --validate-only

python scripts/campaign_check.py                # ⭐ the check-in: queue, md5 guards, halk, maintenance, quota
```

✅ **`.claude/hooks/guard.py` (2026-10-25) enforces three traps below** on every Bash / Edit / Write:
ASK before an edit to a file a PENDING job's EXPECT_MD5 will check (or a RUNNING job's whose
spooled script still refuses on a requeue), DENY `run_experiments.py` `--inputs-only` /
`--no-run` / `--dry-run`, DENY `git commit`. A Python error in the guard lets the call through (shown as a message); a hook that times out (20 s) or cannot start BLOCKS it (`onFailure: "block"`, 2026-11-12).

⚠️ **This session may be on a LOGIN node** (`hostname` = `amarel*`). Anything heavier than
a grep — scoring, floodmaps, figures, the test suite — goes through `srun` on an
allocation. 🔴 **Since the Slurm 25.11.8 update (2026-11-12):** a backgrounded `salloc --no-shell` dies
10 s after it starts, so hold the allocation with a sleeping batch job
(`sbatch -p main --exclude=halk[0001-0159] -c … --mem=… -t … -J <name> --wrap "sleep <s>"`), then
`srun --jobid=<id> --overlap -n 1 -c <k> …`. **Always `-n 1`:** without a task count, 25.11's srun runs the
command allocation-cores / k times in parallel. A v3 paired score peaks at ~121 GB.

⚠️ **`--tstop` cannot run on a sealed template** (a window change makes the driver try to
rebuild it, and the seal refuses). For a short window on a finished run use
`scripts/engine_gate.py make <run> <dst> --hours H` (outside `experiments/`).

🔴 **`--check` is the ONLY read-only mode.** `--inputs-only`, `--no-run` and the deprecated
`--dry-run` all `rmtree` each experiment directory before skipping the solver. Reading "dry
run" as "touches nothing" destroyed 1.8 GB of solver output once;
`tests/test_domain_and_staging.py` now pins the ordering that prevents it.

⚠️ **`--experiments` has no default and `all` needs `--yes`.** A bare invocation used to be
a full destructive sweep.

✅ **Preemption is survivable since 2026-09-10.** `main` preempts (two 40 h solves lost 21 h
and 19 h in one second). Every arm staged since **2026-09-12** writes `sfincs.YYYYMMDD.HHMMSS.rst`
every 6 h (`dtrstout = dtmaxout = 21600`, set per arm by `model.restore_diagnostics` —
🔴 between 09-10 and 09-12 only HAND-ENABLED arms had it: the sealed template predates the
hook and staging copies its inp; check `grep dtrstout <dir>/sfincs.inp` before a long submit), and `hpc/sfincs_run.slurm` asks
`nj_sfincs/restart.py` on every start: a requeue **resumes** from the newest restart file,
parks the earlier output in `restart_segments/`, and **stitches** one `sfincs_map.nc` /
`sfincs_his.nc` afterwards (`restart_history.txt` records it). `python
scripts/sfincs_restart.py plan <dir>` is read-only; `enable <dir>` retrofits a staged dir.
🔴 `dtmaxout` must divide `dtrstout` — the stitch keeps whole `zsmax` blocks only. 🔴 A kill can lose `zsmax` chunks from before the newest
restart file (2026-11-01, the tide runs); `plan` now checks the outputs and resumes no later than they read back. A job
submitted BEFORE 09-10 runs the old spooled batch script: it still restarts from scratch,
resume it by hand (`prepare`, then `run.submit_slurm`). Measured on the toy model: the
resumed trajectory differs from the uninterrupted one by ≤ 0.2 mm (p90), 8 mm max on a
2 cm wetting front, mean −0.08 mm — the same size as changing `tstop` alone. 🔴 **That figure is
for a toy WITHOUT waves.** The restart file holds only `zs`, `q` and the boundary `uvmean` — not
the advection velocities, the SnapWave field (a resume starts its iterations cold), `zsm` or the
wavemaker's flux filter — so a resumed WAVES-ON run is a different run: on the toy wavemaker case
0.10–0.17 m at single gauges (correlation 0.91 with the uninterrupted run, on the engine whose
wavemaker phase follows model time; FINDINGS §44 (j)). Read a resumed waves-on run against an
uninterrupted twin, or re-run it.

⚠️ **Submit the STAGED dir via `run.submit_slurm(dir, sif=... | binary=...)`, not
`--slurm`,** when you have already staged. 🔴 **The engine is always explicit (2026-09-11):**
exactly one of `sif` (container) or `binary` (a native build from
`hpc/build_sfincs_native.sh`) — **for new runs, production is the path in
`hpc/production_engine.txt`: `SFINCS_BIN=$(cat hpc/production_engine.txt)` (`…swomp-2-gf11`, user
2026-11-02; bit-identical to 1.0.0's engine on the full storm, FINDINGS §20). Still a choice you
state, not a default** —
`run.py` and `hpc/sfincs_run.slurm` both REFUSE a run with none or both; the old fallback to `sfincs-cpu.sif` (Galibier v2.4.0, NOT the premier's Faber
v2.3.3) is gone. The sweep driver and `stage_and_submit_v3.slurm` REFUSE to solve unless
exactly one of `SFINCS_BIN=<path>` / `SFINCS_SIF=<path>` is set (2026-10-15; their silent
default to the unpatched Faber container is gone). Every finished run gets `engine.txt`
(label `sif:<stem>@<sha8>` / `bin:<variant>@<sha8>`, Build-Revision, host, job) and
`metrics.csv` carries `engine`, `snapwave_direction` (`wind` = the FINDINGS §43 bug),
`engine_seed` (`os-random` = the unseeded IG draw, §44), `meteo`, `infiltration` and
`subgrid` on every row.

⚠️ **`build_template()` calls `rmtree` on its target.** It refuses when the template is
already sealed for the active domain, but a template whose fingerprint has *drifted* does
not trip that guard. Do not run the sweep driver to "just rebuild" a template.

## 5. Traps that have actually cost runs

- 🔴 **A ported refinement recipe silently drops polygons, and nothing catches it.**
  `refinement_v3.geojson` was built without v1.5's `bay_fringe` / `shrewsbury_navesink` /
  `coastal_corridor` bands — the bay margin ran at 50 m where v1.5 had 25 m, the wave
  setup there changed by +0.5 m, and all three 08-27 v3 arms were voided (STATUS 08-31).
  Every guard passed: the fingerprint seals whatever mesh you built, not the one you
  meant. When a new domain claims comparability with a predecessor, **diff the two
  refinement polygon LISTS by name** before freezing — and the predecessor's Domain FIELDS,
  boxes and discharge list: v3 also silently lost v1.5's always-active / dry-land /
  no-water-level boxes, its Raritan sources and `open_coast_max_y` (FINDINGS §58i). Also: staging's transient is ~3
  full template copies BEFORE `dedupe_experiment_inputs` runs — budget ~25 G free.
- 🔴 **Arm staging COPIES the template — its forcing included.** A discharge-file edit (an
  inflow moved) reaches no run until the TEMPLATE is re-staged (`setup_boundary_depth.py` for a
  mask variant); `prepare_experiment` copytrees `_template_sealed` and re-adds nothing but an
  arm's declared overrides. On 2026-10-05 run A kept the old inflow points this way.
- 🔴 **`EXPECT_MD5` is checked when a job STARTS, so editing a guarded file while it is QUEUED
  kills it** ("STALE FILES — refusing"), and every `afterok` job behind it then sits in
  `DependencyNeverSatisfied` forever. Either leave the guarded files alone until the job starts,
  or re-write its md5 file deliberately right after the edit. 🔴 **A preemption REQUEUE re-runs
  the check** (63524748, 2026-11-04: an additive edit made while it ran, 3.5 h lost). Since
  that date scripts WARN and continue when `SLURM_RESTART_COUNT > 0` — copy the block from
  `hpc/job_template.slurm` (keep its `|| true`s: under `set -e` + pipefail the warning itself
  exits). A job spooled with the OLD block still refuses on a requeue: after editing a file a
  RUNNING job guards, re-write its md5 too (`campaign_check.py` flags it 🔴). A watcher must treat
  `DependencyNeverSatisfied` as terminal. Likewise an `afterany` job (a data move, a cleanup)
  knows nothing of jobs submitted after it — re-check its dependency list before submitting
  new readers.
- 🔴 **`data/elevation_v3/cudem_nj_v3.vrt` reads its tiles through `../elevation/…`
  (relativeToVRT).** Since 2026-10-05 `elevation_v3/` is a symlink into
  `/scratch/tpj8/nj_bight_sfincs_data/`, and `..` resolves PHYSICALLY — so that scratch dir
  carries an `elevation` symlink back to this repo's `data/elevation` (to the archive until
  2026-11-07). Moving any data dir: grep its VRTs for
  `relativeToVRT="1">../` first.
- 🔴 **A new freeze silently drops HAND-PLACED frozen-mesh files.** `sfincs.weir` (the Keansburg
  levee, FINDINGS §38) and `sfincs.obs` live as files dropped into `data/frozen_mesh_<domain>/`,
  not as domain fields; `frozen_mesh_v4` got the obs file by hand and NOT the weir, so every v4
  run until 10-06 had no levee (pocket marks +1.7 m). After any freeze: `diff <(ls
  data/frozen_mesh_v3) <(ls data/frozen_mesh_<new>)`, and check the staged `sfincs.log` for
  "N structure u/v points found". The same goes for a RE-STAGE: `setup_boundary_depth.py` does
  not replay a template's hand steps (v4_refreeze: the ERA5-bilinear meteo, the Absecon obs
  nudge, the Overpeck `sfincs_ini_regional.bin`) — diff the new template against the old one
  file by file (`logs/restage_2026-10-17/compare_templates.py`) before swapping it in.
- 🔴 **A mark within ~50 m of a weir / levee line is scored from BOTH sides of it.** The median-50 m estimator pools
  wet pixels in a circle; 14 m from the Elizabeth Left Bank levee that circle reached the protected side and turned a
  −0.04 m residual into −0.73 m, which nearly decided the v1.1 levee arm (2026-11-07). And check a mark's position
  in its SOURCE table: `independent_marks_v11.txt` prints 3 decimals (~100 m) — that rounding put the same sensor
  inside the leveed area. Before reading a mark's Δ between weir arms, check its distance to every weir line.
- 🔴 **Predict a weir file's u/v count with the ENGINE's rule, not our snap.** SFINCS snaps in float32 (face centres
  move in 0.5 m steps at UTM northings ~4.5e6) and counts a centre lying ON a segment as crossing every link of
  that face; `weir_on_mesh.snap` + 1 predicted 817 for a file the engine reads as 819 and the job refused to score
  (2026-11-06). `logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py <rundir> <weirfile>` reproduces every
  logged count (`weircount_819.md`). 🔴 **The count is per BED, not per mesh:** the engine drops a point whose crest
  is ≤ the link's `uv_zmin` (the ground already stands higher), so one weir file on one mesh read 862 on the modern
  bed and 865 on the 2012 bed (2026-11-15, `logs/mhhw_v2_2026-11-12/README.md`). Run the script on each bed's run dir.
- **A roughness or elevation change needs a SUBGRID rebuild on the frozen mesh.**
  `build_static` copies the frozen mesh and returns early, so it will silently produce a
  no-op template. A *mask* change is the opposite: no subgrid rebuild, but the fingerprint
  moves.
- **For any bed edit, diff `z_volmax`, not `z_zmin`.** A carve restores sub-cell relief; it
  is not a uniform lowering, and `z_zmin` shows ~nothing while the run changes. For a
  building BURN read `z_level` instead (FINDINGS §15).
- 🔴 **Do not PREPEND a burn raster (footprints, walls) to the elevation list.** hydromt's
  `merge_multi_dataarrays` forces BILINEAR on every tier but the first, whatever
  `reproj_method` says, so a NoData-edged raster grows by a pixel at full height; and the
  FIRST tier defines the lattice every later tier is regridded onto, so the premier's own
  pixels move (v3, 2026-09-04: 1.25 M faces got a new `z_zmin`, 29 by > 1 m, from a tier
  that touched 12% of cells). Use `scripts/rebuild_subgrid.py --overlay`, which runs the
  premier's merge untouched and paints the raster on top with nearest. STATUS 09-04.
- 🔴 **The v3 subgrid rasters are ROTATED.** `experiments/v3/_template_sealed/subgrid/*.tif`
  are written on the quadtree frame (rotation 359.183°): the GeoTIFF transform has b, d ≠ 0.
  Any code that maps pixels to coordinates with `x0 + col*res` is wrong by up to 3 km at
  the far end of the domain — the first wavemaker line (2026-09-17) ran through land and on
  the wrong side of the barrier islands. Go through the affine (`~transform`,
  `rasterio.sample`); rioxarray's "non-rectilinear or with rotation" warning is that fact.
  ⚠️ The run dir's `floodmap_hmax_lev3.tif` and `subgrid/dep_subgrid_merged.tif` are on that
  frame too; the de-rotated product is `experiments/v3/floodmaps/<arm>_hmax_lev3.tif`. A
  scorer that samples them with `x0 + col*res` reproduces the premier's CSI as 0.572
  instead of 0.706 and finds an EMPTY beach band (2026-09-20) — a self-check against the
  published row is what caught it (a correct affine sampler reproduces it to 3 decimals,
  not 4; arm-to-arm deltas to 4). ⚠️ `rasterio` `read(window, boundless=True)` on a rotated
  raster returns pixels from the WRONG PLACE (v4's first scoring bed: 47 of 54 sampled
  pixels wrong, +8.2 m on the −15.2 m Delaware channel; FINDINGS §37) —
  `build_merged_subgrid_dep.py` now spot-checks its output.
- **eHydro sign convention flips by USACE district.** New York district ships negative
  elevations; Philadelphia ships positive depths. A hardcoded formula produces a silently
  empty raster on the wrong side.
- **`nj_10ft_dem` is NEW-JERSEY-ONLY.** Any domain reaching Staten Island, the Narrows or
  the Rockaway shore falls through it to CUDEM/3DEP. `build_static` now asserts no active
  cell has NoData in the merged bed. 🔴 **That assert cannot see a FILL:** CUDEM holds
  non-tidal water as a flat ~0 m surface (fake pits under lakes and above-tide rivers),
  holds the water SURFACE on the upper Passaic / Hackensack, and backfilled Ward Point as
  bay; GMRT at 50 m sits under every gap and is ~5 m shallow in dredged channels. Only an
  independent product or a POSITIVE check (declared dry-land boxes) finds a bed that is
  present and wrong. FINDINGS §54.
- 🔴 **A ring audit on a coarse bed cannot see a narrow channel.** A 75 m walk missed a
  110 m Cape May Canal crossing; v4's audit on the 25 m coarse bed missed Darby Creek, which
  drained the +2/+3 m water until walled. Walk creek and canal crossings at 10 m on 1/9″
  CUDEM, and let the SLR gate runs be the real sweep. FINDINGS §58f.
- **Bridge decks:** lidar puts a deck on the bed and the model reads a causeway as a dam
  (the Shrewsbury lesson). Sweep the MERGED bed for ridges across wet channels BEFORE a
  freeze — a dam found after it is a new domain. FINDINGS "Closed".
- **Import `pyproj` before `hydromt_sfincs`** — `nj_sfincs/__init__.py` does this; it
  prevents a native double-free in `downscale_floodmap`.
- 🔴 **The `halk*` nodes write to `/cache/home` LATE, and their late writes CLOBBER a good
  run.** ⚠️ 2026-08-20 Amarel merged `main-redhat` INTO `main`; submitting to
  `main-redhat` now fails outright. All 159 `halk*` nodes are in the DEFAULT partition
  now, so this trap is closer to hand, not further. `hpc/sfincs_run.slurm` sets
  `#SBATCH --exclude=halk[0001-0159]`; **an `sbatch` that bypasses that script is unprotected.**
  First thing to check when output looks wrong: `sacct -j <id> --format=NodeList`.
  ⚠️ **Some halk jobs produce nothing** (exit `COMPLETED 0:0`, no output, not even a SLURM
  stdout file) — that is the 2026-08-14 signature and it merely wastes a slot. **Others write
  partial output whose flush lands HOURS OR DAYS later, on top of whatever ran after them in
  the same run dir.** On 2026-08-15 that destroyed all three v1.5 arms: the good `hal*` runs
  had completed correctly on 08-14, and ~25 h later the dead halk jobs' buffered writes
  overwrote them with 12–86% of the window and, on two arms, an all-fill `zsmax`. Re-running
  the same arm on a halk node and then a good node is enough to trigger it.
  🔴 **The tell is timestamps, and it is invisible to `ls`:** the clobbered file carries the
  *halk* job's mtime, so it never looks stale. Compare three clocks —
  `stat -c '%y %z'` (mtime, ctime) against `mmlsattr -L <f> | grep creation`. Creation
  matches the job that legitimately made the file, mtime belongs to the halk job that died
  before it, and ctime marks when the clobber landed.
  🔴 **The same lag runs the OTHER way from the VS Code session, which itself runs on a halk
  node** (`hpc/vscode_node.sh`; `squeue` shows `vscode` on `halk00xx`). A file edited there
  can read STALE — or EMPTY — on a compute node for a minute or more: on 2026-09-27 a job
  started 15 s after a script was created ran it as an empty file and **exited 0 in 0.4 s**,
  and the job before it ran the pre-edit version. Submit with a checksum:
  `md5sum <files> > logs/<job>_expected.md5; EXPECT_MD5=logs/<job>_expected.md5 sbatch …`
  (the `hpc/*.slurm` builders honour it — not `sfincs_run.slurm` / `run_experiments.slurm`;
  new scripts start from `hpc/job_template.slurm`), or wait a few minutes.
- 🔴 **A preempted rain-on run RESUMES WITH DRY SOIL.** Restart files do not carry `cna`'s
  `cumprcp` / `cuminf`, so after a resume the curve-number method starts again from an empty
  soil and soaks up rain that should have run off (FINDINGS §59). The resume warns but does
  not stop the run, and the scores look normal. It hit v4_refreeze `naccs-premier` on 10-09:
  preempted at 5.6 h, resumed from 10-29 12:00, in the middle of Sandy's rain. Before you
  read rain-driven marks (the rain-pond lakes, inland ponding), check `restart_history.txt`
  for "soil state RESET"; for a clean answer, compare against an uninterrupted twin or re-run.
- 🔴 **A write into a HARD-LINKED input writes through to every run sharing it.** Staging
  hard-links `sfincs_subgrid.nc` from the `subgrid_from` source; `finalize()`'s `sf.write()` once
  rewrote it THROUGH the link into the premier's and 15 other runs' tables (2026-10-01; harmless
  that time, bit-identical). `model.break_hardlinks()` runs before every write; `TestBreakHardlinks`
  pins it. Any new writer into a staged dir needs the same. The same holds for MODES: since 2026-11-07
  `data/{elevation,roughness,…}` are hard links to the archive's files, and a `chmod` on them
  is a chmod of the archive (10 archive files went 444 → 644 that day; restored from the
  `/cache/.snapshots/` weekly). To remove a hard-linked tree, `rm -rf` it: unlinking needs
  only the parent dirs writable.
- **Disk quota exhaustion never says "quota".** It SIGSEGVs jobs or silently truncates
  output maps while `sacct` reports COMPLETED. Home is **GPFS, 100 G soft / 110 G hard**, and
  `quota -s` prints nothing — ask `mmlsquota -u $USER --block-size auto cache`
  (in `/usr/lpp/mmfs/bin`, not on PATH). 🔴 **Never probe headroom by `dd`-ing to ENOSPC**:
  it starves any job that is starting, and the wreckage is indistinguishable from the `halk`
  trap above. Reclaim with `scripts/dedupe_experiment_inputs.py` (within a domain) or
  `scripts/dedupe_home.py` (across all four data roots — it hard-links, never deletes, so it
  is safe to point at the frozen archive; 20 GB the first time). `mmlsquota` lags ~10 min
  after a dedupe, and after hard-linking `du` counts shared inodes — measure a trim by
  `st_nlink`. `snapwave.upw` is a rebuildable runtime table (safe to delete); a
  `*_hmax_lev3.tif` is re-downscalable from a surviving `sfincs_map.nc`.
- 🔴 **Do not score or plot a run until the audit says `output WHOLE`** (`python -m
  nj_sfincs.premier`). A run read mid-write looks like a plausible catastrophe (v1.5:
  "median −1.87 m, 20 of 46 dry, CSI 0.20" — the output stopped 0.7 h before the crest).
- **`sacct MaxRSS` is a 30 s sample and under-reads a fast OOM** (a render killed at 100 G
  read 32 G). Scorer rasters ACCUMULATE across arms in one process: three v3 arms OOM at
  128 G where one fits; the v3 HWM panel figure peaks at 165 G for six arms.
  `scripts/paired_hwm_bootstrap.py` peaks ~85–90 G per process on v3: run pairs SERIALLY
  (three in parallel on a 188 G node lost two to the OOM killer, 2026-10-03).
- **A truncated floodmap cache reads back clean and scores bone-dry.** Writes are atomic
  now; do not weaken that.
- **SnapWave WAS ~97% of runtime on the old serial engine; on the production (wavefront) engine it is ~33 % and the
  flow ~53 %** (2.1.0 premier, 64 threads, 2.35 h; FINDINGS §20; `scripts/snapwave_cost.py` reads a log); the 3 h
  batch default is still not enough for a large domain. Pass `--slurm-args "--time=12:00:00"`.
- 🔴 **An IG-on SnapWave run on an UNSEEDED engine never repeats itself.** The Herbers IG
  boundary draws `RANDOM_NUMBER` every call and stock SFINCS never seeds it, so two runs from
  byte-identical inputs differ by dm at the NY-bay gauges, and a "paired" Δ between two arms
  is partly a different random draw — coherent across marks, so the bootstrap calls it
  significant (FINDINGS §44). Seeded builds (`…igseed…`) repeat bit-for-bit, across nodes too;
  `metrics.csv` `engine_seed` says which (`fixed` / `os-random` / `n/a:ig-off`). ⚠️ Even
  seeded, a waves-on run amplifies a NULL input change (`rhoa` × 1.00008) to 0.1–0.3 m at the
  Narrows and Delaware Bay gauges in 6 h, and raising `snapwave_niter` does not stop it: a
  waves-on arm Δ of a few cm in the bays is inside the noise.
  Waves-off runs are well-conditioned (mm).
- 🔴 **A wind-on SnapWave solve on v3 needs the FAST nodes** (confirmed 2026-09-13 on the
  full 73 h run): 3.3 sim-h per wall-h on `emeraldrapids` (21 h 55 total) vs 0.98 on
  `icelake` (`hal02xx`) → ~74 h, past the 40 h limit, and a TIMEOUT is NOT auto-requeued
  (`--requeue` covers preemption only). Submit with `SOLVE_CONSTRAINT=emeraldrapids`
  (`hpc/stage_and_submit_v3.slurm`) or `--constraint=emeraldrapids`; check `sacct
  --format=NodeList` before believing a pace. It is per-core speed plus cap-hits, not
  threading: the SnapWave node sweep is SERIAL (FINDINGS §20), so every finished 64-thread
  solve used 5.9–6.8 effective cores. ⚠️ 3.3 was F.4 (IG off, `fw 0.02`,
  no buildings); the PREMIER config paces 2.2–2.6 on the same nodes (09-14) — budget
  33–36 h. ✅ **All of that is the OLD serial engine. On the production engine
  (`hpc/production_engine.txt`, `…swomp-2-gf11`, since 11-02) the full 72 h waves-on premier
  takes ~2.5 h on 64 threads, ~5.4 h on 16, bit-identical (FINDINGS §20)** — the
  emeraldrapids rule and the 33–36 h budget do not apply to it. Read pace from the restart-file mtimes: a SnapWave call over 999.99 s logs
  `took ****** seconds` (Fortran overflow), so summing the `took` field drops the slowest calls. ⚠️ And check
  `scontrol show reservation` first: the monthly maintenance takes every hal node for ~40 h,
  (next: 10-13, 11-10, 12-15, 08:00 → next day 23:59),
  and a job whose time limit overlaps it will not START (`Reserved for maintenance`) —
  ~1.5× the measured pace is enough, and users may shorten a queued job's limit with
  `scontrol update JobId=<id> TimeLimit=<h>:00:00` (only an increase is refused).
- 🔴 **Gridded meteo files are written in the ENGINE's corner convention (2026-10-06).** Our
  SFINCS reads the first x / y of `netamuv` / `netamp` / `netampr` as a cell CORNER; hydromt writes
  CENTRES, so every run before 10-06 sampled wind and pressure ~12.5 km W + 12.5 km N of each point
  (FINDINGS part 4 (e)). `finalize` now rewrites the coordinates (`nj_sfincs/meteo_grid.py`,
  marker attribute, idempotent; `scripts/fix_meteo_grid_origin.py --check <dir>`). Reading a FIXED
  file with `xr.interp` is now half a cell off the other way — use `meteo_grid.true_centres`. Any
  arm staged after 10-06 on an old template differs from its premier in wind: re-baseline, not delta.
- **`zb` is NaN on SFINCS-inactive faces**, so any hm0 comparison must restrict to faces
  active in *both* runs.
- 🔴 **`da_dep` is valid on ground the model never simulated**, so `dep > 0` is NOT a
  "was this cell in the domain" test — the subgrid DEM covers the whole grid RECTANGLE.
  And **`downscale_floodmap` BLEEDS**: it paints zsmax onto low ground under INACTIVE
  faces, so a floodmap shows water the solver never computed. ⚠️ Its SIZE was overstated: the
  v1_monmouth "3.68 km², up to 1.45 km outside the mask" was nearly all the MOTF edge-clip defect
  (fixed 12-21); on the native map the bleed is 0.003 km² (Fable, `logs/fable_review_2026-12-21/scorer/`).
  Screen spatial metrics with `validate.simulated_mask`,
  which reads the run's own `msk` — **not** a region polygon, which is a build input the
  mask legitimately grows past. FINDINGS §37.
- 🔴 **A NetCDF `inifile` is read as raw BINARY by our SFINCS** (`nchar` never assigned in
  `sfincs_initial_conditions.F90`), and `zsini` alone floods every disconnected low spot
  below it. A start other than the template's goes through `nj_sfincs/sea_level.py`
  (binary `real*4`, active points in face order, sea-connected through the subgrid sills).
  FINDINGS §51.
- **An HWM records that water ARRIVED, not which way it came in.**
- ⚠️ **A station or mark within ~500 m of a discharge source reads the INJECTION, not the
  basin.** `rb_axis_559k` sits 253 m from the Raritan source (Qmax 110 m³/s) and carries a
  single-face, sub-2-minute **1.33 m** `zsmax` spike its own 60 s series never sees;
  neighbouring faces do not share it. `scripts/source_proximity.py` computes the distance
  from every staged source to every mark and gauge, as a flag column, not a filter
  (v1.5 0 of 46, v3 1 of 140 — HWM 6044, v4 0 of 166) — **re-check on any new domain**,
  because it is a per-domain fact. FINDINGS §40.

## 6. Conventions

- Domains are registry entries; arms are `naccs-premier` plus `wave-`, `tide-`, `solver-`,
  `mask-`, `bed-` deltas; unions joined by `+` in alphabetical order; a deliberately
  inadmissible bound is prefixed `BRACKET+`.
- **Model versions (user 2026-10-29):** 1.0.0 = the frozen, tagged swz premier; 1.x = fixes that keep
  the mesh (forcing, bed overlays, building cap); 2.0 = a new mesh. A 1.x version names a fingerprint. **From 2.0 a
  version names a MESH (user 2026-11-03):** 2.0.0 is one version with two bed options, 2012 and 2026 (estimated),
  each listed under it with its own fingerprint ("2.0.0, 2026 bed").
- **The user commits and pushes. Claude may `git add`, never `git commit`.**
- 🔴 **Never quote an HWM bias without its estimator and radius.** The estimator alone flips
  the sign of the bias and inverts the ranking of every arm. Use the `_scored` keys.
- **Which MOTF raster a domain scores, and where that raster is VALID, are DOMAIN facts**
  (`Domain.motf_tif`, `Domain.motf_exclude_boxes_ll`). The source layer is NJ-only and
  renders NY land as confidently dry — quote `motf_km2_excluded_boxes` beside any CSI.
  The FA decomposition keys (`motf_far_connected` etc.) are diagnostic, reported beside
  the headline keys, never instead. FINDINGS §37–38.
- ⚠️ **A waves-off arm's CSI / POD / FAR are KEPT and flagged** `extent_admissible=False`
  — waves-off is a legitimate configuration, not a broken one. The caution is against
  RANKING one against a waves-on arm: on v1.5 SnapWave is worth ΔCSI 0.018, against
  ΔCSI 0.011 between the two waves-on arms (container engine, waves misdirected —
  FINDINGS §43). FINDINGS §4.
- **Compare arms PAIRED** — bootstrap the per-mark differences, not the two pooled
  statistics (`scripts/paired_hwm_bootstrap.py`).
- **Write the pre-registration BEFORE running the scorer** — pick the diagnostic before you
  know which side it lands on. ⚠️ It is a helpful practice, **not a gate**: never block a
  run on writing one.
- **The flanking-gauge check is a forcing-product diagnostic, never a model diagnostic.**
  ⚠️ On this domain it changes meaning: the Battery sits ~10 km north of the Narrows —
  *immediately outside a forced boundary* — so it is a forcing INPUT, not an independent
  holdout. The model holdouts are the interior Raritan gauges.
- 🔴 **"Flood depth" on any map = water above the PIXEL ground, on NORMALLY-DRY land only**
  (user 2026-10-19, NOAA/NHC practice). Normally dry = ground ≥ the usual water surface W
  (MHHW from NOAA VDatum on tidal water, the normal pool on non-tidal lakes; one reference:
  `nj_sfincs/normal_surface.py`). Bays, ocean, rivers, lakes and intertidal ground below MHHW are
  left blank (the basemap shows water). Never use the subgrid face's `zb` / `z_zmin` as ground:
  it is the face's LOWEST pixel and turns every rain film into a "flood". The water-on-water view
  is a SEPARATE peak WATER-LEVEL map (`zsmax`, m NAVD88): label it a level, and mask dry faces
  against the face's MEAN ground (`z_zmax − z_volmax / area`).
- Prefer coordinate boxes and thresholds over auto-derived polygons.
- `ruff.toml` sets line length 88 and pins the lint select explicitly. Ruff IS in the
  sfincs env since 2026-09-17 (`micromamba install -n sfincs -c conda-forge ruff`), so the
  §4 PATH export finds it; the earlier copy in `~/.local/bin` was never on that PATH, which
  is why it "kept disappearing". Format the files you are editing, not the tree.
- A new investigation **edits `docs/STATUS.md` in place**. Git has the history. That
  discipline is what keeps the docs small; the previous repo grew 26 reverse-chronological
  campaign logs, and summarising 5,700 such lines only produces 1,500 such lines.
