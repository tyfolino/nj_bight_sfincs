# Coupling SFINCS with dune erosion and sediment transport for future storms: a science memo (2026-12-17)

Scoping only. Nothing was built, run, submitted or downloaded. The one computation made for this memo is a quick
centroid-to-dune-line distance count over the power-asset files (§1.4), run on the login node in seconds.
This memo **replaces the framing** of `logs/morpho_feasibility_2026-11-03/README.md`. That memo asked "does morphology
fix the Sandy score?" and answered "not much, so don't couple now". Its repo facts still stand and are not repeated
here. This memo asks a different question. Pairing SFINCS with an erosion model is the goal in itself, and the target
is **storms that have not happened yet**: synthetic ensembles, sea-level rise (SLR) and forecasts.
Sources: [references.md](references.md).

**Revised 12-17 (same day), after two user decisions:**
1. Erosion coupling is **not** part of Model 3.0. Anything below that touches 3.0 is a later option, not a freeze item.
2. The user is asking the supervisor (James) which processes matter most. So §1 is a neutral inventory, not a ranking.

A new option was added at the user's suggestion: **G, rebuilding the subgrid tables inside the engine during the run**
(§3.6). It now leads the recommendation.

Tags: **[est]** established, from a cited source · **[repo]** measured in this repo (file given) · **[src]** read from
SFINCS source in `~/nj_sandy_sfincs/` · **[inf]** my inference, not measured.

---

## 0. The answer first

1. **Which processes to capture is open (James is being asked).** §1.2 lists the candidates neutrally: scarping,
   overwash, crest and barrier lowering, breaching, back-barrier deposition, structure scour and bay-side erosion.
   Each has the evidence for its flood effect beside it. The architecture below is chosen so that it does not depend
   on that choice [inf].
2. **On today's engineered NJ coast this is a tail-risk problem.** Post-Sandy USACE dunes stand at about 6.7 m. A rough
   Stockdon estimate puts a Sandy-class storm *today* in the "collision" regime, where waves erode the dune face but do
   not top it. So the dunes start to matter for floods only in bigger or longer storms, or with SLR, which are exactly
   the cases a future-storm ensemble is built to sample [inf, §1.3].
3. **Nobody has published a SFINCS model whose bed or dunes change during the run.** The operational systems
   (Deltares/USGS CoSMoS and FHICS, the USGS Total Water Level and Coastal Change forecast) either run XBeach beside
   SFINCS or classify dune impact empirically. Neither feeds the erosion back into the flood. NC State's ADCIRC↔XBeach
   work does feed it back, but for single storms and at high cost [est].
4. **Recommended core idea (revised): mod SFINCS so its subgrid tables can be rebuilt locally during the run**
   (option G, §3.6). This was the user's idea.
   - In subgrid mode the engine carries each cell's water *volume* and works out the water level from the table every
     step [src]. Swapping a cell's table therefore conserves water automatically.
   - Only the changed cells and their links need rebuilding, which is cheap. The repo already has a builder that is
     bit-identical to hydromt's, which gives the Fortran port a ready test [repo].
   - G accepts *any* source of new ground: observed lidar, XBeach patches, or an internal dune model. That is why it
     does not depend on which processes James picks.
   - The earlier core idea, the **erodible weir line** (option D), becomes the quick fallback and the tool for
     crest-scale features.
5. **G can be proven before any erosion model exists.** The test is Sandy with the *observed* pre→post lidar change
   switched on during the run at the observed times, against fixed pre-storm and fixed post-storm beds. After that:
   - calibrate and judge whatever decides the new ground against process models (XBeach-1D on many profiles, XBeach-2D
     at hotspots) and the 5,236 Sandy crest changes;
   - test it on held-out storms (Stockton CRC profiles, later lidar).
6. **Do not force any erosion model with SnapWave's waves at the shoreline.** There they are capped by a clip, not set
   by physics (hm0/depth up to 2.83 at Sea Bright, against a measured Hs of about 1.16 m) [repo]. Force from offshore
   waves (SnapWave in 8–15 m of water, or NACCS/CORA spectra) plus Stockdon run-up.
7. **Three angles are publishable** (§5):
   - (a) a two-way morphodynamic SFINCS through runtime subgrid regeneration (no precedent found in a subgrid
     *flood* model);
   - (b) how dune dynamics reshape the probabilistic flood hazard of an engineered coast under SLR;
   - (c) how much morphological detail a flood prediction actually needs, scored on flood outcomes.

---

## 1. The physics that matters for flood outcomes

### 1.1 Terms (defined once)

- **Sallenger regimes** (Sallenger 2000) compare water with the dune. *Swash*: run-up stays below the dune toe.
  *Collision*: run-up hits the dune face and cuts a scarp. *Overwash*: run-up tops the crest. *Inundation*: the
  still-water level itself is above the crest.
- **Run-up R2%** is the height reached by the top 2 % of waves. It is setup (the mean rise) plus swash (the to-and-fro)
  (Stockdon et al. 2006).
- **TWL** (total water level) = still water (tide + surge) + R2%.
- **Breach**: a channel cut through the barrier that carries ocean or bay water both ways. **Inlet formation** is a
  breach that survives the storm.
- **Morphodynamic model**: a model that moves sand and updates the ground as it runs. **One-way** coupling: model A
  forces model B, and nothing comes back. **Two-way**: they exchange information during the run.
- **Subgrid table**: SFINCS's per-cell lookup of volume and conveyance against water level. It is precomputed from
  3 m pixels and the engine never sees the pixels [src].

### 1.2 Process by process: does it change the flood?

This is a neutral inventory. Which processes to capture, and in what order, is for the supervisor and the user to
decide (pending, 12-17). The "size of effect" column only collects the evidence.

| process | what it does to the flood | when it switches on | size of effect (evidence) |
|---|---|---|---|
| **Dune scarping (collision)** | Little *in that storm*. It uses up the dune's sand reserve, so later tides (or the next storm) can overwash it | R2% above the toe for hours | Sets up the other switches. Sandy NJ median volume loss **−100 m³/m** (shoreline −50…+200 m) [repo: `logs/dune_lever_2026-09-23/step0.txt`] |
| **Overwash** | Adds water behind the dune (wave-pumped volume) and lowers the crest, so the next wave overtops more. This is a positive feedback | R2% above the crest | Local. It matters for small closed basins (Deal Lake: the overtopping arm delivered 0.29 of the 1.78 Mm³ needed [repo, 11-03 memo]) and narrow barriers. Much less for big bays [inf] |
| **Crest lowering, barrier lowering** | Moves the overwash and inundation thresholds down *during* the storm. Over many storms the barrier itself sits lower | collision + overwash, accumulating over tides | Sandy NJ: crest change p10/p50 = **−3.13 / −0.23 m**. 27.9 % of crests dropped ≥ 1 m. Mantoloking −3.3 to −4.1 m [repo] |
| **Breaching / inlet formation** | The largest flood effect. It opens a two-way conveyance to the back bay and raises bay levels kilometres away | Inundation, or sustained overwash; also bay-to-ocean flow on the falling surge [est: Passeri 2018 seaward transport during recession] | Hatteras (Isabel): lagoon up to +1.5 m, 10–13 km in [est, Gharagozlou 2021]. Moriches: breach **width** matters more than depth [est, Jeffries 2025]. Barnegat (Sandy): ~+0.3 m claimed by a grey-literature note [est, grey]. Wreck Pond breach arm: mark 6130 −2.09 → +0.48 m [repo] |
| **Back-barrier deposition (washover fans)** | Fills marsh edges and roads. Negligible for depth in that storm | after overwash | Matters for *assets* (roads blocked, sand in substations), not for water level [inf] |
| **Scour at structures** | Undermines seawalls and bulkheads. A failed wall becomes a gap | high velocity at a toe | Sea Bright seawall, Route 35. It is a damage path more than a flood path. A failed back-bay bulkhead is a flood path at small scale [inf] |
| **Bay-side erosion** | Marsh-edge retreat. Seaward "outwash" cuts when the bay drains back over the island | falling limb, offshore winds | Can start breaches from the back [est: Passeri 2018; Sherwood 2022 review]. NJ evidence thin [inf] |

**What the evidence on static vs. erodible beds says.**
- Static-bed flood estimates differ from erodible-bed ones by up to **54 %, in either direction** (Yang et al. 2026,
  XBeach under SLR) [est, abstract].
- A static "bathtub" barrier over-predicts inundation, erosion and breaching compared with a dynamic one (Passeri et
  al. 2018, Dauphin Island) [est].
- ADCIRC forced with XBeach-updated beds floods "significantly" better (Gharagozlou 2020) [est].

So **the sign is not known in advance**. A fixed bed can over-flood, because a dune that would have kept growing a
scarp never fails. It can also under-flood, because a dune that would have breached holds. That is itself a reason to
model the dunes, not to pad the result with a safety factor [inf].

### 1.3 Storm intensity, SLR and engineered dunes

**The threshold moved after Sandy.**
- The 2012 bed's crests: p10/p50/p90 = **4.2 / 6.0 / 7.6 m NAVD88** [repo, step0].
- The December 2026 bed carries the USACE "+22 ft" design dune, **6.7–6.9 m**, at Mantoloking, Brick, Ortley, Brant
  Beach and Beach Haven. Margate is lower (~4.0 m), and Ocean City S / Sea Isle are 4.4–5.5 m [repo:
  `logs/bed2026_audit_2026-12-01/REPORT.md`].
- Mantoloking and Brick also carry a buried steel wall, crest +15/16 ft (about 4.6–4.9 m; sources conflict) [repo,
  same file].

**A back-of-envelope Stockdon check** [inf, every input assumed: deep-water H₀ 8 m, Tp 14 s, foreshore slope 0.05,
still water 2.7 m]:

- Setup comes out about 0.9 m and swash about 1.8 m, so R2% ≈ 3.0 m.
- TWL ≈ 5.7 m. That is below a 6.7 m crest: **collision, not overwash**, on today's design dune in a Sandy-class
  storm.
- About +1 m of SLR, or a storm ~1 m worse, would bring TWL to the design crest.
- On the 2012 bed's p10 crests (4.2 m) the same storm overwashes, which is what happened.

**What follows** [inf]:

- *Engineered coasts turn dune failure into a question of how much sand is left before the peak.* "Does the TWL exceed
  the crest?" is no longer enough. A long storm (a nor'easter over 3–5 high tides), or a Sandy-class surge after an
  earlier storm has thinned the berm, can scarp a 6.7 m dune back until a lower remnant is overwashed near the peak.
  Only a time-resolved model answers this. A peak-only empirical check gets it wrong.
- *Hazard curves become non-linear.* Below a threshold the dune holds and the back bay sees only inlet-driven surge.
  Above it, breaches add a step. Static-bed SLR runs (MODEL.md §10 lists "fixed bed / marsh / structures" as a limit)
  will smooth that step away.
- *The state of the dune when a storm arrives is a random variable.* It depends on years since the last nourishment
  (USACE renourishes on a cycle of several years) and on the storms before. A future-storm ensemble should sample it,
  for example as "design", "depleted" and "post-storm remnant" profiles.
- *Buried walls set a floor.* Smallegan et al. (2016) showed Bay Head's buried seawall limited Sandy's erosion
  landward. An erodible-dune model must stop lowering at a known buried crest [est/inf].
- *Alongshore gaps decide where water gets through.* The places are beach-access paths, street ends and the
  junctions between fill projects. Sandy had "cross-island flow at many streets" [est, grey]. The dune line needs its
  crest at 10–20 m spacing, not a reach average [inf].

### 1.4 How much of this reaches the end product (today's power assets)?

Today's power asset files (`data/power_infra/`, OSM-derived: 1,095 plant and 3,613 substation polygons over the wider
region) were checked against the 7,791 dune transects (Cape May → Sandy Hook, 20 m spacing). Polygon centroid to the
nearest transect point gives [repo, computed for this memo, transmission-level list only]:

| distance from the ocean dune line | plants | substations |
|---|---|---|
| ≤ 2 km | 1 | 1 |
| ≤ 5 km | 1 | 2 |
| ≤ 10 km | 6 | 9 |
| ≤ 15 km | 18 | 17 |

**What this means.** Few listed assets stand directly behind a dune. Morphology reaches the end product mainly
**through back-bay water levels**: breaches and overwash raise Barnegat Bay, Great Bay and the Atlantic County back
bays, which wet the mainland shore, and through the tail of the hazard curve. Distribution substations on the barrier
islands are probably under-represented in an OSM list [inf]. Say this plainly to the supervisor. The science payoff is
large; the payoff in asset counts is concentrated and indirect.

---

## 2. Modelling options for ensembles and forecasts

The cost unit is one waves-on 72 h Sandy solve of the full model: **2.6–3.1 h on 64 threads ≈ 170–200 core-h**. The
waves-off twin takes 1.4 h [repo: MODEL.md §11]. The mask + flux SnapWave candidate adds about 42 % to wave wall time,
roughly +13 % overall [repo: STATUS 12-17; inf for the total].

| family | examples | what it predicts | cost per storm (whole NJ ocean coast, ~180 km) | ensemble / forecast fit | main weakness |
|---|---|---|---|---|---|
| **Empirical regimes** | Sallenger + Stockdon (USGS TWL&CC); Plant & Stockdon 2012 Bayesian network | regime per km, timing | seconds | perfect | No volume and no feedback. Skill varies: Isaias overwash MAE 0.14–0.4; Matthew/Irma 3 good cases, 3 poor [est: Birchler 2024 + USGS summary] |
| **Dune-erosion formulas** | Larson et al. 2004 wave impact (one coefficient C_s); Kriebel & Dean 1993 convolution; Dutch DUROS/D++ (Vellinga); FEMA 540 ft² | volume, retreat, crest loss vs time | seconds | perfect; can run *inside* SFINCS | Calibrated on collision. Overwash and breach need extra rules. Needs a TWL forcing |
| **Breach growth** | Kraus 2003 (exponential incipient breach); Verheij–van der Knaap 2002/03 (D-HYDRO / SOBEK dambreak: deepen then widen) | breach width and depth vs time | trivial | trivial | Location and onset must be given. Verheij–vdK is insensitive to timing [est, thesis summaries] |
| **1D process** | XBeach-1D surfbeat, CSHORE (overwash), SBEACH (no overwash; Beach-fx), Windsurf (decadal: aeolian + marine) | post-storm profile | ~minutes per profile per storm [inf]. ~1,500 profiles at 100 m ≈ 100–300 core-h [inf] | fine for ensembles of 10² storms; marginal for forecasts | No breach or alongshore flow; no bay feedback. Gaido-Lasserre 2024: SFINCS + XBeach-1D gave 92 % flood hit rate at 1/100 the cost of 2D (reef coasts) [est] |
| **2D XBeach** | surfbeat (usual for dunes); non-hydrostatic about 10× costlier | erosion, overwash, breach, back-barrier | ~20 core-h per 4 km box per 48 h [inf, 11-03 memo]. Whole coast ~900 core-h | hotspots only (5–15 boxes) | Over-erodes by default. Breach *locations* poor; ±10 % forcing flips regimes (Fire Island) [est] |
| **Delft3D-FM + morphology** | D-Flow FM + D-Morphology | everything, incl. inlets after the storm | orders of magnitude above SFINCS on 4–5 M faces [inf] | no | A different model. Best for post-breach inlet evolution (Wilderness breach) [est] |
| **Reduced-complexity barrier** | Barrier3D (Reeves 2021), Lorenzo-Trueba & Ashton 2014, CASCADE | barrier height and width over decades | trivial | gives **future beds**, not event floods | Storms are idealized. Useful for "what does the barrier look like in 2070" [est/inf] |
| **ML surrogates** | MARS/NN on XBeach (Santos et al. 2019, Dauphin Island, 100 synthetic storms; Mielke 0.81 for crest); NN meta-model (Athanasiou 2022 NHESS: skill 0.82, 10³–10⁴× faster); Gaussian-process run-up ensembles (Beuzen 2019 NHESS) | crest change or volume per transect | milliseconds | ideal for 10³–10⁴ members | Only as good as its training set (XBeach's biases). Poor on location; extrapolation under SLR |

**Reading the table for this group** [inf]:

- For **ensembles of 10²–10³ storms × SLR levels**, only the formula, regime and surrogate families are affordable
  along the whole coast at every storm. XBeach-1D is affordable at ~10² storms if profiles are thinned. XBeach-2D is
  affordable only at hotspots, or for a subset of storms.
- For **forecasts** (an NHC advisory every 6 h, 20–50 members, answers within ~2–3 h), the morphology must cost
  nothing next to the flood solve. The flood solve itself is the bottleneck (§3.5).
- So the process models' job is **calibration and reference truth**. The production path is a reduced dune model.
  This is the same division of labour as FHICS, which runs 700+ 2D XBeach domains for erosion beside SFINCS, but there
  the erosion does not reach the flood [est, NCK 2025 abstract; feedback not stated].

---

## 3. Coupling architecture with *subgrid* SFINCS

### 3.1 Why the obvious route is blocked

- A subgrid SFINCS cell does not hold a bed level that a sediment model could lower. It holds **tables**:
  - `subgrid_z_zmin/zmax/volmax/dep(levels)` per face;
  - `subgrid_uv_zmin/zmax/havg/nrep/pwet/fnfit/navg_w` per link.
- All of them are built offline from 3.125 m pixels [src: `SFINCS-src-main/source/src/sfincs_data.f90` l.575–588].
- The BMI (Basic Model Interface) in upstream `main` exposes `zs`, `zb`, `subgrid_z_zmin`, `qext` and `uorb`.
  - Its `update_zbuv()` recomputes only the *regular-bed* `zbuvmx = max(zb(nm), zb(nmu)) + huthresh` [src: `sfincs_bmi.f90`
    l.95–129, 277–284; `sfincs_domain.f90` l.1746].
  - The BMI exists for coupling with HurryWave, for wave-enhanced roughness (#187), and for RTC sources (#165) [src:
    git log].
- **Changing the bed mid-run on a subgrid model means patching the tables cell by cell, which the engine cannot do
  today.** Option G (§3.6) is the mod that removes this block.

**A further repo fact makes this worse.** The 25 m mesh smears a 30–50 m-wide dune. The flow-bed proxy (the highest
face `z_zmin` along cross-shore lines) reads **2.8–4.6 m where the raster holds 6.7 m**. That proxy is a floor, since
the real `uv_zmin` is higher and was not mapped [repo: bed2026 audit §7]. So before any erosion modelling, the
fixed-bed model's dune height is itself uncertain.

### 3.2 The routes, compared

| route | mechanism | two-way? | engine work | repo fit | verdict |
|---|---|---|---|---|---|
| **A. Offline post-processor** | regimes and erosion from saved hourly `zsm`/`hm0`/`tp` (11-03 option B) | no | none | a scorer | **Stage 1 baseline**. Gives trigger times |
| **B. One-way, post-storm bed** | XBeach or formula bed → `rebuild_subgrid.py --overlay …:min` → re-run | no (bed for the *next* run, or a bracket) | none | new **domain** per bed (z changes); 6.8 h rebuild | Good for brackets and multi-storm sequences. Wrong timing within a storm |
| **C. Staged restart, bed swapped** | stop at a `.rst`, swap tables, resume | piecewise | none, but breaks "one run = one sha" | awkward. The restart holds only `zs, q, uvmean`; SnapWave restarts cold, so a waves-on resume is a different run (dm-level differences) [repo, CLAUDE.md §4] | Not recommended |
| **D. Erodible weir line** (fallback) | foredune crest as a weir polyline; the crest array is lowered during the run by a dune model | **yes** (the crest responds to the model's own water and waves) | small: expose or update `structure_parameters(1,:)` | weirs do **not** move the fingerprint (it covers `z`, `mask` only) → an **arm**, not a domain [repo: MODEL.md §1] | Quick fallback. Crest-scale features |
| **E. Overwash as a source** | per-segment overwash discharge injected landward through `qext` (BMI) or a `src`-type file | yes | none (BMI) or small | like the existing `src-deal-overtop` arm [repo] | Pairs with D |
| **F. Latching breach gate** | a controlled-gate link across the island; opens when triggered, then its sill drops and its width grows (Kraus / Verheij–vdK) | yes | small new drainage type | like the Cohansey check-valve `.drn` already in production [repo] | Pairs with D |
| **G. In-engine local subgrid rebuild** ⭐ (user idea, 12-17) | the engine holds the pixels of an erodible zone; on each bed update it rebuilds the tables of the changed cells and their links, keeping each cell's water volume | **yes**, and any process (it is agnostic about what decides the new ground) | moderate Fortran: a port of the per-cell builder plus refresh hooks | the run's bed changes, so the record gains a "bed-change log" beside the sha | **Core recommendation** (§3.6) |
| **H. Replace with Delft3D-FM / XBeach-2D everywhere** | — | yes | — | a different project | No |

### 3.3 Why the erodible weir works (and its limits)

**What the source shows** [src: `SFINCS-src/source/src/sfincs_structures.f90` l.625–690]:

- A weir point overrides the link's flux with a broad-crested weir formula. The formula covers free and submerged flow,
  with `h1 = zs − crest`.
- The crest is `structure_parameters(1, istruc)` and is **read on every step**. Making it time-varying needs only a
  routine (or a BMI pointer) that updates the array.
- The link's own subgrid table is **not used** while the weir is there, so the dune height lives in the weir and the
  tables never need to change.
- It also fixes the mesh-smearing problem (§3.1): the crest comes from 10–20 m lidar transects, as the Sea Bright
  seawall's does today [repo: MODEL.md §1, weir-seabright].

**Limits** [src/inf]:

- *SnapWave and the IG wavemaker read face `z`, not weirs.* The wave field "sees" the dune's subgrid bed, not the
  eroding crest. That is acceptable seaward of the dune. It means wave penetration through a breach is not modelled.
- *The weir has no momentum or advection.* A breach jet is a head-driven flux, as with the existing gates.
- *A crest is dropped at read time if it is ≤ the link's `uv_zmin`* [repo: CLAUDE.md §5]. So the dynamic crest's floor
  is the link's `uv_zmin`, or a buried-wall crest where one exists. Lowering *below* the beach needs the breach gate (F).
- *A barrier wider than one link* (a dune plus a built-up island, with buildings raised 10 m in the bed) needs a
  cross-island path for a breach. Use a gate (F), or several weir lines.
- *Scoring trap:* marks within ~50 m of a weir are scored from both sides [repo: CLAUDE.md §5].
- *Restart trap:* the `.rst` file cannot carry the eroded crest or the soil state. The coupler must checkpoint its own
  state (crest per segment, eroded volume, gate state) next to the `.rst`. Otherwise a preempted job resumes with
  intact dunes [inf, by analogy with the `cumprcp` trap].
- *A drainage gotcha, and why a new type is needed* [src: `sfincs_discharges.f90` l.410–520]:
  - Type 4 (level-triggered) **closes again** when the intake level leaves `[zmin, zmax]`, so a breach would "heal" on
    the falling tide.
  - Type 5 is time-triggered: it opens once and closes at a set time.
  - A breach needs a **latching** type (open on a level or flux trigger, never close) with a growing width and a
    falling sill. That is about a 50-line patch [inf].

### 3.4 The dune model inside the loop

Per dune segment (10–20 m), every coupling step (60–600 s of model time):

1. **Forcing.**
   - Still water `η` comes from SFINCS `zs`, time-averaged (use the mean, not the IG-carrying instantaneous `zs`:
     FINDINGS §45–47), at a point **outside the surf zone**.
   - Offshore Hs, Tp and direction come from SnapWave where hm0/depth < ~0.4, or from the boundary spectra (§4.4).
   - R2% comes from Stockdon with a foreshore slope from the pre-storm lidar. This takes care of the double counting
     (the 11-03 memo's trap list): full Stockdon (setup included) on an offshore `η`, never on the shoreline `η`.
2. **Collision.** Larson-type volume loss `dV ∝ C_s (R − z_toe)² t/T`. The toe retreats, and the crest drops once the
   volume above the TWL is gone.
3. **Overwash.** When R > crest: discharge `q_ow(R − crest)` (EurOtop-type, or an overwash formula) goes into `qext`
   landward, and the crest lowers at a rate tied to `q_ow`.
4. **Inundation / breach.** When `η` > crest, the weir flows natively. When sustained flow over a low segment passes a
   threshold, open the latching gate with Kraus or Verheij–vdK growth, floored at any buried wall.
5. **Bookkeeping.** Write a dune state file; checkpoint it beside each `.rst`.

**In-model check.** SFINCS's own run-up gauges (`rugfile`: the highest landward wet `zs` along a transect; in v2.3.3
and `main`) [src: `sfincs_runup_gauges.f90`] give a run-up *measured in the model* from the wavemaker IG. Compare it
with Stockdon. Do not use it as forcing until IG at the shoreline is validated [inf].

**Where it runs.** Either as a Python coupler over BMI (needs the Linux shared-library build and two small getters,
for the weir crest and SnapWave hm0/tp) or as an internal Fortran module (faster, and upstreamable). Start with
Python for agility; port to Fortran once the physics is fixed [inf].

### 3.5 Forecast and ensemble run-time budget [inf unless tagged]

- **Per storm, full model:** ~200–230 core-h for a waves-on 72 h solve [repo + inf for mask+flux]. The dune module
  adds under 5 % [inf].
- **Synthetic ensemble:**
  - NACCS has 1,050 synthetic tropical storms + 100 extratropical [est, ERDC TR].
  - A JPM-style subset of ~100–200 storms relevant to NJ, × 4 SLR levels × {static, erodible} ≈ 800–1,600 runs ≈
    0.2–0.35 M core-h.
  - That is heavy but feasible with an allocation. It can be cut 2–4× by:
    - running the erodible arm only for storms whose static run reaches collision-with-depletion;
    - shortening windows to the storm (36–48 h);
    - using one dune-state draw per storm instead of a full factorial.
- **Forecast:** 20–50 members in under 3 h needs ~50 nodes in parallel on a 64-thread engine, which is not realistic
  on a preemptible `main` partition. Options:
  - a forecast-mode domain (ocean coast + back bays, 50 m, no harbour);
  - a GPU engine (SFINCS has OpenACC directives in the flow kernels, e.g. `sfincs_structures.f90`, `sfincs_openacc.f90`
    [src]; whether SnapWave runs on GPU was not checked);
  - an ML emulator of the flood, with the dune module run on it.

  A *hindcast in forecast mode* (archived advisories) is the right first demo, not a live system.

### 3.6 Option G: in-engine local subgrid rebuild (user idea, 12-17)

**The idea.** Give the engine a small builder. It keeps the 3.125 m pixels of an **erodible zone** in memory, for
example a ~200 m band along the ocean shore, a few million pixels [inf]. When the bed changes there, it rebuilds the
tables of the changed cells and of the links on their sides, then carries on.

**Why it is physically clean** [src]:

- In subgrid mode the prognostic variable is each cell's water **volume**, `z_volume`. Sources add to it, and the
  continuity step adds `dvol` (`sfincs_continuity.f90` l.313–319, 535).
- `zs` is *derived* from `z_volume` through the cell's table every step:
  - above `subgrid_z_volmax` it is linear from `subgrid_z_zmax`;
  - below it, `zs` is interpolated in `subgrid_z_dep` at equal volume steps
  (l.549–567).
- So swapping a cell's table while keeping `z_volume` **conserves water exactly**, and it does the right thing:
  erosion under standing water lowers `zs`, and deposition pushes the water up.
- The engine has no builder today. The tables are read once in `read_subgrid_file*` (`sfincs_subgrid.F90` l.20–903),
  and the initial volumes are computed once (l.907–962).

**What must be rebuilt** [src: `sfincs_subgrid.F90` l.139–148]:

- per cell: `subgrid_z_zmin`, `zmax`, `volmax`, `z_dep(nlevels)`;
- per link: `subgrid_uv_zmin`, `zmax`, `havg`, `nrep`, `pwet`, `navg_w`, `fnfit`, `havg_zmax`, `nrep_zmax`.

A link's table draws on pixels from *both* neighbouring cells, so a changed cell dirties up to 4 links (more at
quadtree level changes).

**The other readers of the bed, each needing a refresh hook:**

| reader | issue | fix |
|---|---|---|
| time step | none. `min_dt` is recomputed every step from link depth (`sfincs_momentum.f90` l.99, 725–727) [src] | — |
| weir snapping | a weir point is dropped at *read* time if crest ≤ `subgrid_uv_zmin` (`sfincs_structures.f90` l.285–300) [src]. A link lowered under a dropped weir would not revive it | re-run the snap on changed links, or keep a list of dropped points [inf] |
| face `zb` (SnapWave, IG wavemaker) | SnapWave reads face `z`, not the tables [repo: MODEL.md] | update the changed cells' `zb` (the mean ground, as `setup_face_z.py` does offline). SnapWave then sees the eroded dune at its next call [inf] |
| GPU copies | the tables are in `!$acc` data regions (`sfincs_openacc.f90` l.18–20, 48–50) [src] | `!$acc update device` on the changed slices [inf] |
| restart | `.rst` holds `zs`, `q`, `uvmean` only [repo] | write the changed pixels (or tables) beside each `.rst` and re-apply on resume. Otherwise a resume quietly reverts the bed: the same class of trap as "soil state RESET" (CLAUDE.md §5) [inf] |
| output / scoring | floodmaps downscale on the *initial* pixel bed | save the final (and dated) erodible-zone pixels and downscale on them [inf] |

**Cost** [inf]:

- A cell is at most a few hundred 3.125 m pixels (8 × 8 for a 25 m cell; MODEL.md quotes "16 subgrid pixels per
  cell", so check the per-level count before sizing memory). Its build is a sort plus a 10-level fill: microseconds.
- Even 10⁴ changed cells per update is under a second. The memory is the erodible zone's pixels only (tens of MB),
  not the whole raster.
- The real cost is whatever **decides** the new pixels (below).

**A ready test oracle** [repo]:

- `nj_sfincs/subgrid_parallel.py` is bit-identical to hydromt's serial builder, with tests in
  `tests/test_subgrid_parallel.py`. So the per-cell algorithm is known and checked.
- A Fortran port can be tested twice:
  - (i) unchanged pixels → tables bit-identical to the file;
  - (ii) a prescribed pixel change → tables equal to a cold offline build of the changed DEM.

  Float order may force "to round-off" rather than bit-identical [inf].

**Hard parts** [inf]:

1. **Something must decide the new pixels.** Option G is the *plumbing*, not the physics. Candidates, in rising cost:
   - observed lidar change (hindcast only);
   - a profile-shape rule driven by an internal dune model (Larson / DUROS-type retreat painted onto the transect's
     pixels);
   - CSHORE / XBeach-1D profiles interpolated alongshore;
   - XBeach-2D patches through BMI (pause → read the XBeach bed → rebuild → continue).

   This is why G does not depend on which processes James picks.
2. **Step changes in the bed.** Updating every few minutes can jolt the flow (a link opening by metres at once).
   Spread the change over N steps, or keep updates small and frequent. Test the sensitivity.
3. **Bookkeeping in the repo.** One run no longer has one bed. `premier.py` fingerprints the start bed; the run needs
   a bed-change log (times, cells, pixel hashes), like `restart_history.txt` [inf].
4. **Upstreaming.** It touches the core data of the engine, so agree the design with Deltares early.

**Proving G without any erosion model.** This ladder is the first milestone, and a result in its own right:

1. Toy, no change → identical run (bit-identical to a run without the hook).
2. Toy, prescribed change → its tables equal a cold build; mass balance closes to round-off.
3. **Sandy, observed change switched on during the run**: EAARL pre→post (local), applied in a ramp across the
   overwash window (18:00 29 Oct → 03:00 30 Oct per the grey-literature timing) [repo/est, grey].
   - Compare against fixed-pre (the premier) and fixed-post beds. Pre and post are both *new domains* offline; the
     in-run arm is not.
   - This answers the 11-03 memo's open "Barnegat tension" and the breach-timing overshoot directly, with no erosion
     model in the loop.

**Precedent search** (12-17; abstract level, uncertainty flagged):

- **No subgrid flood model was found regenerating its tables at runtime.** That covers SFINCS (docs, GMD 2025 subgrid
  paper, source) and ADCIRC subgrid (Woodruff et al. 2021, 2023: tables precomputed).
- ADCIRC's time-varying bathymetry module updates the *node* bed and was used with XBeach (Gharagozlou). Whether it
  works together with the subgrid tables was not found.
- **The closest precedent is research code.** Volp et al. (2016, TU Delft, Stelling's group) ran morphodynamics on the
  fine subgrid bed beside coarse subgrid hydrodynamics. A BAW report on SediMorph (2020) lists a "Subgrid-Morphodynamik"
  section (UnTRIM², content not read).
- 3Di (a subgrid model) handles breaches with a 1D breach-growth link (Verheij–vdK), i.e. like option F, not like G.
- So: **probably novel for an operational subgrid flood model; verify with Deltares and BAW before claiming it.**

**Head to head: G vs the erodible weir (D)**

| | **G. local subgrid rebuild** | **D. erodible weir line** |
|---|---|---|
| what can change | any ground in the erodible zone: dune, beach, breach channel across the island, washover deposits | one crest height per segment along a line |
| mass and physics | exact volume carry-over; flow uses the real new conveyance; SnapWave can see the change through face `zb` | weir formula only (no momentum); waves never see it; breaches need gate F, overwash needs source E |
| process-agnostic? | yes: any decider (lidar, rule, CSHORE, XBeach) | crest-lowering rules only |
| fixes the mesh-smeared dune (2.8–4.6 vs 6.7 m)? | no: the dune stays sub-cell in the tables (12.5 m cells in the band would help) | yes: crest from lidar at 10–20 m |
| engine work | moderate: builder port + 5 refresh hooks + restart extension | small: crest update + latching gate |
| testable without an erosion model | **yes** (observed-change ladder) | partly (prescribed crest drops) |
| fingerprint / records | start bed fingerprinted; needs a bed-change log | an arm; weirs are outside the fingerprint |
| novelty | high (no precedent found) | moderate (weir and breach parameterizations exist in 1D/2D flood models) |
| risk | engine surgery and upstream acceptance; jolts from bed steps | too crude for breach geometry; leaves SnapWave blind |

**Verdict** [inf]: G is the better science and the more general tool, and it can be proven first with observed
change. D stays useful for crest-scale features the 25 m tables cannot hold, and as the fallback if G stalls. The two
combine: a weir line for the crest, G for everything behind and around it.

---

## 4. Validation and data for a predictive claim

### 4.1 What a predictive claim needs

A predictive claim needs skill on storms **not used for calibration**, measured on **flood-relevant outcomes**, not
only on morphology:

- **Morphology:** Sallenger regime hit and false-alarm rates; crest-change RMSE and bias; dune volume change.
- **Flood:** back-bay HWMs and gauges; near-beach MOTF extent (the 0–1,500 m band, where ~1/5 of the missed area sits
  behind lowered crests [repo, step0]); breach timing against a gauge (the Mantoloking bay gauge rose 8.2 ft in 7.5 h
  [est, grey]).

### 4.2 Data (NJ)

| storm | bed in repo | dune / morphology truth | flood truth | status |
|---|---|---|---|---|
| **Sandy 2012** | 2012 | EAARL-B pre/post (local), USACE CZMIL post (local), 5,236 crest changes [repo]; USGS crest/toe/shoreline products; CRC NJBPN 105 sites (Barone 2014: 20 of 37 non-engineered profiles failed) [est] | HWMs, gauges, MOTF (scored) | **calibration** (or split by reach) |
| Irene 2011 | 2012 bed (planned holdout) | CRC reports mention engineered beaches holding [est]. Pre/post lidar for NJ **not found** [inf] | gauges | flood holdout; weak morphology truth |
| Nor'Ida 2009 | 2012 bed (planned) | the 2012 bed's beach is **2010** NCMP lidar, i.e. *after* Nor'Ida: the pre-storm beach is wrong for it [repo: MODEL.md §3; inf] | gauges | flood holdout only, unless a pre-2009 beach is built |
| Jan 2016 (Jonas) | between beds | CRC annual reports: dune scarps along all of North Wildwood; Avalon's berm hit twice in 6 months; Brigantine −76,005 yd³ [est, CRC 2016 reports] | gauges | **collision holdout** (engineered dunes) |
| Oct 2015 (Joaquin + nor'easter) | between beds | CRC reports likely [inf] | gauges | collision holdout |
| Mar 2018 nor'easters | between beds | USGS real-time coastal-change forecast exists (PCOI, 2014 NOAA lidar morphology) [est]; observed lidar **not found** [inf] | gauges | a benchmark against USGS's own forecast |
| Dec 2022 | 2026 bed (planned holdout) | CRC profiles if requested [inf] | gauges | the modern-bed holdout |

**Key gaps** [inf]:

- No NJ storm after Sandy breached a barrier. The **breach module can be validated only on Sandy** plus the
  literature (Fire Island Wilderness breach, Hatteras/Isabel, Moriches). State this.
- The NJ holdouts test **collision on engineered dunes**, which is the regime that dominates the modern coast.
- The **CRC NJBPN profiles** are the backbone for every storm after Sandy, and they are available only on request
  (decision deferred to the supervisor on 11-04 [repo, 11-03 memo §8]). Requesting them is a prerequisite for the
  predictive claim.
- **USGS STN** wave and storm-tide files are unreachable right now (403 for everyone, 12-17) [repo:
  `logs/wave_sensors_2026-12-17/README.md`].

### 4.3 How to hold out

1. **Spatial split within Sandy.** Calibrate C_s and the overwash and breach coefficients on alternate 2 km reaches,
   or north vs south of Barnegat Inlet. Test on the rest. Sandy's impact gradient (landfall at Brigantine, severe
   north of it) makes a north/south split a real extrapolation test.
2. **Storm split.** Sandy calibrates; Jonas 2016, 2018 and Dec 2022 test collision; nothing tests a breach, so say so.
3. **Model split.** XBeach-2D at Bay Head (replicate Smallegan 2016, also the XBeach tutorial) and at Mantoloking
   serves as "truth" for what the reduced model cannot be checked on (breach growth), in synthetic storms too.
4. **Benchmark.** Score against USGS's real-time regime forecasts for Sandy (NHC advisory 29) and March 2018 on the
   same transects. "Better than the operational empirical product" is a clean, citable bar.

### 4.4 The SnapWave wave-height problem: how the erosion model avoids it

**The facts** [repo: `logs/wave_sensors_2026-12-17/README.md`]:

- At Sea Bright the model carries hm0 2.4–2.9 m and tp ~13 s, in 0.8–1.8 m of water. USGS published Hs ~1.16 m and
  Tp 5.5–7.1 s there.
- hm0/depth reaches **2.83 = the `snapwave_gammax` 2 clip**. About 1 % of wave faces at the peak have hm0 > depth.
- Tighter caps (0.6 / 1.0) are under test now (job 65427070) [repo: STATUS].

**What it implies for erosion:**

- Any dune-impact formula driven by shoreline hm0 inherits a wave height ~2× too large and a period ~2× too long.
- Run-up scales like √(H₀L₀), so the effect is large.

**How to handle it** [inf]:

1. **Force from outside the surf zone.** Read Hs, Tp and direction where hm0/h < ~0.4 (typically 8–15 m depth), and
   reverse-shoal them to deep water. Or skip SnapWave and use the **boundary spectra** (CORA) or, for synthetic storms,
   **NACCS's own wave output at the save points** (NACCS ran WAM/STWAVE for all 1,050 + 100 storms [est]). Stockdon
   was fitted on deep-water H₀/L₀, so this is also the *correct* input.
2. **Use the mean water level, not the shoreline level, under full Stockdon.** Or use the shoreline mean level plus
   swash only. Pick one and state it (no double setup).
3. **Carry the cap as a sensitivity, not a calibration knob.** Re-run the post-processor on the gammax 2 / 1 / 0.6
   outputs. If the dune results change, the coupling is touching the bad band.
4. **Validate the nearshore when the STN 2-s files return.** Sea Bright and Barnegat Inlet are in the wave domain.
   Until then, trust SnapWave for setup and inlet-scale effects, not for the height at the toe.
5. Whatever 3.0 locks for SnapWave (mask + flux ± warm start ± cap), **the dune model's forcing should not depend on
   it**. That keeps the two efforts separable.

---

## 5. What is novel, and a staged plan

### 5.1 Already done elsewhere (so not novel by itself)

- SFINCS + XBeach **one-way** in forecast mode (FHICS: HurryWave → SFINCS + 700+ XBeach-2D; CoSMoS) [est].
- Empirical regime forecasts (USGS TWL&CC, operational, with skill papers) [est].
- XBeach hindcasts of Sandy at Bay Head and Fire Island [est].
- ADCIRC ↔ XBeach dynamic beds (time-varying bathymetry, hourly) for single storms [est].
- XBeach under SLR at Dauphin Island (Passeri 2018) and generic dunes (Yang 2026) [est].
- ML surrogates of XBeach dune erosion [est].
- A dune-collapse rule inside LISFLOOD-FP (Cesenatico, NHESS 2026) [est].
- Prescribed breach lowering in a flood model with NACCS storms (Moriches, Jeffries 2025) [est].

### 5.2 The three strongest novelty angles

1. **A two-way morphodynamic subgrid flood model: runtime subgrid regeneration in SFINCS (option G).**
   - The bed changes during the run, the water volume is carried over, and any decider can drive it (observed lidar,
     a dune model, CSHORE/XBeach).
   - Paper 1 is a methods paper (*GMD* / *Coastal Engineering*): the algorithm, the identity and cold-build tests, and
     Sandy with the observed change switched on in-run vs fixed pre and fixed post beds. That paper needs **no erosion
     model at all**.
   - No precedent was found in SFINCS or ADCIRC-subgrid. The nearest is research code (Volp et al. 2016) [est/inf,
     §3.6].
   - Upstreamable to Deltares. Option D (erodible weir) is a smaller companion contribution.
2. **How dune dynamics reshape the probabilistic flood hazard of an engineered coast under SLR.**
   - NACCS synthetic TCs + XCs × SLR (the §10 levels) × {static, erodible} × dune state (design, depleted), on the
     December 2026 bed.
   - Questions it answers: at what SLR and storm severity does the +22 ft design stop protecting the back bays? Where
     are static-bed hazard maps non-conservative, and where over-conservative? How fat does the tail of back-bay levels
     and asset exposure get?
   - Yang 2026 did this for idealized profiles. Nobody has done it for a validated regional compound model of an
     engineered coast [inf]. A science paper (*Earth's Future*, *NHESS*, *GRL* if the threshold result is crisp)
     [inf].
3. **How much morphological detail a flood prediction needs.**
   - One hierarchy, scored on **flood outcomes** (back-bay levels, extent, assets), not on morphology:
     static → post-processor → one-way post-storm bed → in-run erodible weir (D) → in-run subgrid rebuild (G) with a
     rule or CSHORE decider → XBeach-2D hotspot.
   - Sandy is the hindcast; synthetic storms are the stress test.
   - It answers the forecasting community's practical question: "is the cheap in-run dune good enough, and where must
     you pay for XBeach?" It also characterises pre-storm dune-state uncertainty, which is rarely treated [inf].

### 5.3 Staged plan

Every stage ends with a decision. Compute and effort are estimates [inf].

| stage | what | proves | effort | compute | decision at the end |
|---|---|---|---|---|---|
| **0. Dune line + crest check** (after 3.0; **not** a 3.0 item, user 12-17) | (a) Extract the foredune crest/toe line at 10–20 m from both beds (USGS crest/toe products + lidar). (b) Read the real `uv_zmin` along the crest on the 3.0 mesh. (c) Choose obs / `rugfile` gauges on ~50 transects and offshore extraction points at 8–15 m depth (arm-level, added later) | whether the mesh holds the dune at all (2.8–4.6 vs 6.7 m on nj2) | 1–2 weeks | minutes | Is a dune weir (D) needed beside G for the crest? |
| **G1. Subgrid rebuild: engine + toy** | Fortran port of the per-cell / per-link builder for an erodible zone + refresh hooks (`zb`, weir snap, `!$acc update`, restart side-file). Toy tests: no change → identical; prescribed change → cold build; mass balance | the plumbing is exact | 6–10 weeks [inf] | negligible | Go / no-go on G. If it stalls, fall back to D + E + F |
| **G2. Sandy with the OBSERVED change in-run** | EAARL pre→post (CZMIL where cleaner) switched on over the overwash window; vs fixed-pre premier and a fixed-post bed (two offline domains). Paired bootstrap on back-bay and lake marks, near-beach MOTF, Mantoloking timing | that **when** the bed changes matters to the flood (methods paper) | 4–6 weeks | ~4–6 Sandy solves ≈ 1 k core-h | Is in-run timing beyond the noise band vs fixed-post? If not, one-way beds suffice for ensembles |
| **1. Offline dune model + XBeach calibration set** | Post-processor (11-03 option B) on the 3.0 Sandy run with offshore forcing (§4.4). XBeach-1D on ~100 representative profiles. Replicate Bay Head XBeach-2D (Smallegan). Calibrate C_s and the overwash constants; score against the 5,236 transects and the USGS 2012 forecast | that a reduced model predicts **where and when** Sandy's dunes failed, better than the operational empirical product | 6–8 weeks (supervisor has XBeach experience) | XBeach-1D ~100–300 core-h; Bay Head 2D ~50 core-h | Is the reduced model's skill near XBeach-1D's? If not, the in-run model needs a surrogate trained on XBeach instead of formulas |
| **2. Predicted bed change in SFINCS** | Attach the stage-1 decider (for the processes James ranks first) to G. Option D only for the crest if stage 0 says the tables cannot hold it. Sandy arms on the 2012 bed: static / predicted in-run / observed in-run (G2) / opened-from-zero breach (existing). Paired bootstrap on back-bay and lake marks, near-beach MOTF, breach timing | that **in-run feedback changes flood outcomes beyond the noise band** vs the one-way bed | 2–3 months | ~10 Sandy solves ≈ 2–3 k core-h | If in-run ≈ one-way, use one-way beds in ensembles (cheaper, and a result in itself). If it differs, in-run is the production path |
| **3. Future-storm ensemble** | NACCS TC + XC subset (JPM weights) on the Dec 2026 bed × SLR × static/erodible × dune state. Synthetic winds from track parameters (`sfincs_spiderweb` / Holland). Rain from a synthetic TC-rain set (e.g. PNNL 2024 [est, abstract]) or rain-off. XBeach-2D on 5–10 hotspots for a storm subset as a check | the hazard-reshaping result (angle 2) | 3–4 months | 0.1–0.35 M core-h: **needs an allocation** | Which outputs feed the asset product (back-bay level curves, asset hit probabilities) |
| **4. Forecast demo** (optional) | Hindcast-in-forecast-mode from archived NHC advisories / GEFS for Sandy, 2018 and Dec 2022, on a forecast-mode domain or GPU; compare with USGS TWL&CC | operational feasibility and lead-time skill | 3+ months | depends on the domain | Partner (Deltares FHICS, USGS SPCMSC, Stevens / RUCOOL locally [inf: not contacted]) or stop |

**How it fits Model 3.0.0** [repo/inf]:

- **Erosion coupling is not in 3.0 (user 12-17).** Nothing here asks anything of the 3.0 freeze.
- All of it builds on the frozen 3.0 mesh later:
  - G is an engine feature plus a bed-change log;
  - D, E and F are arm-level (weirs, gates, `qext` and obs points do not move the `z`/`mask` fingerprint [repo:
    MODEL.md §1]).
- **One caveat for later.** If finer beach cells (12.5 m along the dune line) prove necessary, for G's tables or for
  the crest, that is a **new mesh**, i.e. a future major version, not a 3.x arm [repo: versioning rule, CLAUDE.md §6].
- The SnapWave lock (mask + flux ± warm ± cap) proceeds independently, because the dune forcing does not depend on
  shoreline hm0 (§4.4).

---

## 6. Main risks

1. **Thin validation for breaching.** NJ has one breaching storm (Sandy), so the breach module is literature- and
   XBeach-validated, not observation-validated, for any future storm. Mitigation: present breach results as a
   probabilistic or bracketing component; never as a single deterministic location [est: XBeach location skill poor].
2. **Fidelity of the wave forcing.** SnapWave near the shore is clip-controlled (§4.4). Mitigation: force from offshore
   or from the boundary; carry the cap as a sensitivity.
3. **The mesh smears the dune** (2.8–4.6 m vs 6.7 m). If the weir line is not adopted, any erosion result sits on a
   dune that is already "leaky" in the flow bed. G inherits this, because its tables smear the dune the same way.
   Mitigation: stage 0 (b); D for the crest, or finer beach cells in a later mesh.
3b. **Option G's own risks.**
   - Engine surgery on core arrays: tables, GPU copies, restart.
   - A quiet bed revert on a preempted resume if the side-file is missed.
   - Flow jolts from bed steps.
   - Upstream acceptance.

   Mitigation: the toy oracle (bit-identical / cold-build tests), a restart test in the ladder, ramped updates, and
   early design talks with Deltares.
4. **Over-calibration to Sandy.** Mitigation: the spatial and storm holdouts in §4.3; publish the north/south test.
5. **Compute for ensembles.** 0.1–0.35 M core-h. Mitigation: the run-only-where-needed design; an allocation
   (e.g. ACCESS) [inf].
6. **Maintenance and upstreaming the engine patch.** A fork drifts. Mitigation: talk to Deltares early (they built the
   BMI for HurryWave coupling and run FHICS) [src/est].
7. **Relevance to the asset end product is indirect** (§1.4). The few listed assets near the dune line mean the asset
   payoff runs through back-bay levels. Mitigation: frame the paper on hazard and back-bay levels; assets as an
   application.
8. **Data access.** STN is 403 now; the CRC profiles are on request; post-2012 NJ storm lidar was not found in this
   search [repo/inf].

---

## 7. Decisions for the user

1. **The core architecture.** (Recommended) **G, the in-engine local subgrid rebuild**, proven first with the observed
   Sandy change (G1 → G2). Then attach a decider, keeping the erodible weir (D + E + F) as fallback and for the crest.
   XBeach (1D many, 2D few) is the calibration and reference. Alternatives:
   - D alone: smaller engine work, cruder physics;
   - a CoSMoS-style one-way XBeach chain: closest to operational practice, no feedback, least novel.
2. **Which processes the decider must capture** (pending James's answer). G does not need this answer. Stage 1 and
   stage 2 do, through the choice of decider (formula, CSHORE, XBeach) and through what is validated first.
3. **Which future comes first.** (Recommended) **Synthetic ensembles + SLR** (stage 3, the science paper) before a
   **forecast** demo (stage 4, needs partners and latency work). Related: request the Stockton CRC profiles now,
   because the predictive claim depends on them.

---

## 8. Established vs inference (summary)

- **Established:**
  - FHICS / CoSMoS run XBeach beside SFINCS. Feedback is not described in what was read.
  - USGS TWL&CC is empirical, and its skill is mixed.
  - ADCIRC↔XBeach uses hourly time-varying bathymetry.
  - Static vs dynamic barrier flood estimates differ (Passeri 2018; Yang 2026 up to 54 %).
  - XBeach breach locations are unreliable.
  - ML surrogates reach skill ~0.8 at 10³–10⁴× speed.
  - NACCS has 1,050 TCs + 100 XCs with waves.
- **Repo:**
  - crest and volume statistics;
  - the Sandy breach and overtopping arm results;
  - dune crests on both beds and the mesh-smearing proxy;
  - SnapWave's clip at Sea Bright;
  - costs;
  - weirs outside the fingerprint;
  - the asset distance counts (computed here).
- **Source:**
  - subgrid tables are built offline;
  - the BMI variables and `update_zbuv` scope;
  - the weir crest is read every step;
  - gate types 4 and 5 behave as described (type 4 re-closes);
  - run-up gauges exist;
  - OpenACC directives exist;
  - `z_volume` is prognostic and `zs` is derived from the table every step;
  - the per-cell and per-link table arrays;
  - the time step is recomputed every step;
  - weirs are snapped once at read time;
  - the tables are in `!$acc` data regions.
- **G-specific inference:**
  - G's cost and memory;
  - that no subgrid flood model regenerates its tables at runtime (searches at abstract level only; Volp 2016 and the
    BAW SediMorph report are the nearest, not checked in full).
- **Inference:**
  - the Stockdon threshold estimate for the design dunes;
  - the erodible-weir architecture and its patch size;
  - all compute and effort numbers;
  - the novelty claims (no counter-example found in searches, which is not proof);
  - the dataset gaps for 2011, 2015 and 2018.

---

## ⚠️ Correction 2026-12-17 (main session): upstream PR #475 is the nearest precedent for option G

Deltares merged **PR #475 on 2026-12-14** (van Ormondt): "bed level change during a run through BMI
(`update_bed_level`)", on regular, subgrid and quadtree grids, CPU and GPU [est: PR text]. The caller writes a per-cell
increment `dzbext`; on subgrid grids "the level tables of the cells and of the uv points **shift** with the increment";
the water surface is lifted volume-conserving (Gaussian-filtered, `movingbed_filter`); restart after a bed change is
NOT supported. Use cases named: landslides, earthquake deformation.

What it means for G: the BMI plumbing, volume handling and GPU copies now exist upstream. What #475 does NOT do is
**re-shape** a cell: a uniform shift moves the whole cell (beach + dune) by one number, whereas dune erosion changes the
pixel distribution inside a cell. G = #475 + an in-engine table REBUILD from changed pixels. The novelty claim narrows
from "first in-run bed change in subgrid SFINCS" to "first in-run sub-cell (pixel) bed change"; build G as an extension
of #475's `sfincs_bed_update.f90`, not beside it. Ask Deltares before claiming more.
