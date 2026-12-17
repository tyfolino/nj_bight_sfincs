# Storm-time bed change in the Sandy hindcast: feasibility memo (2026-11-03)

This is scoping for the plan's Phase 8. Nothing was built, nothing was run and nothing was downloaded.
The sources are the repo (read-only), the SFINCS source trees in `~/nj_sandy_sfincs/`, and the
literature in [references.md](references.md). Tags used throughout:

- **[est]** established: from a cited paper or report.
- **[repo]** measured in this repo: FINDINGS, a log or a run read.
- **[src]** read directly from SFINCS source code.
- **[inf]** my inference. Not measured.

---

## 0. The answer first

1. **Do not couple a morphodynamic model now.** For the Sandy score, the bed-change errors sit at a handful of
   places: Wreck Pond, Deal Lake, Ortley/Seaside (mark 6188) and the near-beach MOTF misses on the Barnegat
   peninsula. Most of the remaining error is somewhere else. **[repo]**
2. **For future storms, the project does need a *predictive* method** (the end product is today's assets in a future
   storm). The post-Sandy lidar answers "what happened in 2012" and cannot answer "what fails next time". **[inf]**
3. **Step 1 (cheap, no new domain):** an empirical **storm-impact post-processor**. It applies Sallenger's regimes
   with Stockdon run-up, read from the premier's own hourly `zsm` / `hm0` / `tp`, on each dune transect, and it is
   checked against the 5,236 pre/post-Sandy crest changes the repo already holds. It tells you *where* the fixed bed is
   wrong and *when* each dune was likely to fail.
4. **Step 2 (one arm per question):** let water through where step 1 says the dunes failed. Use either a
   **lower-only bed overlay** (as the 1.0.0 breach arms did) or **SFINCS's own "controlled gate" drainage
   structure**, which opens at a set time or water level. The gate is already in the v2.3.3 engine **[src]** and does
   not change the fingerprint. It is untested here and is the cheapest way to get the *timing* right.
5. **Step 3 (3.0, only if steps 1–2 show it matters):** **one-way 2D XBeach "hotspot" boxes**
   (Mantoloking–Bay Head, Wreck Pond, Ortley/Seaside, Asbury/Deal), forced by SFINCS, with XBeach's post-storm bed fed
   back as an overlay. This is what Deltares/USGS operate (CoSMoS / FHICS: SFINCS → XBeach, one-way) **[est]**.
   Mid-run two-way coupling with a *subgrid* SFINCS has no published workflow, and the engine cannot rebuild its subgrid
   tables at runtime **[src]**.

Under the versioning rule in CLAUDE.md §6 (1.x keeps the mesh, 2.0 is a new mesh), steps 1–2 are **1.x-class** changes
because they keep the mesh. Only a re-meshed barrier or a coupled model would force a major number. That choice belongs
to the user (§8, decision 1).

---

## 1. The problem in plain words

**What SFINCS does.** SFINCS treats the ground as fixed for the whole run. The dune that stood on 26 Oct 2012 is
still standing at the end of the run, however high the water climbed against it (SFINCS docs list no sediment
transport **[est]**; the v2.3.3 and `main` source trees have no bed-update code beyond a BMI hook, §5 **[src]**).

**What Sandy did.** Same-sensor USGS EAARL-B lidar was flown 3 days before and 3–8 days after landfall. The repo has
already differenced it on 5,236 dune transects (`logs/dune_lever_2026-09-23/`, v3, 2026-09-23) **[repo]**:

- Crest change p10 / p50 / p90 = **−3.13 / −0.23 / +0.29 m**. **27.9 %** of crests dropped ≥ 1 m, 45 % were intact,
  and 3.2 % ended "breach-grade" (post crest < 2 m NAVD88).
- On the Barnegat peninsula the losses were large. Mantoloking (2-km reaches at 40.03–40.05 N) lost **−3.3 to
  −4.1 m** median, and 91–94 % of crests there dropped ≥ 1 m. Ortley/Seaside (39.94–39.96 N) lost −2.6 m.
- An independent survey agrees. EAARL and the USACE CZMIL bare-earth survey (2012-11-16) give the same crest change to
  **+0.03 m** median on the 2,137 transects that both cover.
- In Mantoloking the barrier was cut through. The main breach was **~450 ft (≈ 137 m) wide**, and its floor at the
  Route 35 slab read **−1.8 ft NAVD88 (≈ −0.55 m)** on 2012-11-05. That survey is the Stockton CRC's, as quoted in an
  unsigned technical note hosted by Berkeley Township **[est, grey literature]**. There were also two minor breaches
  and "cross-island flow at many streets" from Bay Head to Holgate.

**What the fixed-bed model gets wrong because of this.** This is the "size of the prize", read from the 1.0.0
sensitivity runs (`logs/swz_read_2026-11-01/`, median estimator, 50 m radius, paired) **[repo]**:

| place | premier residual (m) | with a bed change | what it says |
|---|---|---|---|
| Wreck Pond 6130 | −2.09 | breach to 0 m: **+0.48**; to 1.65 m: +0.74 | a breach reaches it, then overshoots. The breach is open from hour 0, so this is an upper bound in time **[inf]** |
| Wreck Pond yard 6129 | −0.05 | +0.41 / +0.67 | overshoot |
| Deal Lake 6122 | −2.27 | EurOtop overtopping inflow: −1.80 | the overtopping *reach* is there but the *volume* is not: 0.29 of 1.78 Mm³. Overwash into Deal Lake was observed in 2012 |
| Ortley/Seaside 6188 (a "noted" mark) | −0.70 | not tested | sits on the reach whose crests fell −2.6 m: a morphology candidate **[inf]** |
| northern Barnegat Bay 6185 / 6186 / 6187, Mantoloking barrier 6189 | −0.07 / −0.03 / −0.14 / −0.13 | Mantoloking cuts open: **+0.04 to +0.05 m** each (noise at these marks ≈ 0.3 mm) | the bay is already close without breaches |
| Toms River mainland 6183 | −0.09 | +0.24 | overshoots to +0.14 |
| all marks except the 5 lake marks | — | breach ΔRMSE +0.001 | morphology is invisible in the headline score away from the lakes |
| MOTF near-beach misses (v3) | ≈ 33 km² missed within 0–1500 m of the beach | — | **about a fifth** (≈ 4–5 km²) lies behind a crest that dropped; most of the miss is behind INTACT dunes (Ocean City / Sea Isle, Long Branch) |

**Three readings** (all [inf]):

- **Barnegat Bay.** The unsigned note estimates that breaches plus overwash added **~1 ft (0.3 m)** to Barnegat Bay.
  The fixed-bed model already reaches the northern bay marks to within 0.03–0.14 m. Either something else in the model
  supplies that water (the NACCS boundary runs +0.5 m high at Atlantic City, FINDINGS part 4 (h)), or the note
  overestimates. This tension is worth a test, because it decides whether morphology *improves* the bay or only
  *redistributes* error.
- **Monmouth lakes.** These are the clearest morphology signal (breach at Wreck Pond, overwash at Deal), but they are
  five marks, and their peaks are also confounded by rain ponding, run-up and the wavemaker (MODEL.md §4).
- **Timing.** An opened-from-the-start breach overshoots. The note dates the breaching/overwash window to
  **18:00 on 29 Oct to 03:00 on 30 Oct** (the Mantoloking gauge rose 8.2 ft in 7.5 h). A breach that opens on time
  should overshoot less. That has not been run.

**Why it still matters even where the score is quiet.** The project's end product is which of *today's* assets a
*future* storm floods, on the modern bed (memory: "Sandy is the test case"). Today's NJ dunes are mostly engineered
post-Sandy USACE fills, which are higher and wider. A future-storm answer needs a rule for which of *those* dunes fail.
Observed post-storm lidar cannot supply that rule. An empirical predictor or a morphodynamic model can. **[inf]**

---

## 2. Words used below (defined once)

- **Morphodynamic model**: a model that moves sand and updates the ground as it runs (XBeach, Delft3D-FM with
  morphology, CSHORE, SBEACH).
- **XBeach**: Deltares' storm-impact model. It resolves wave groups ("surfbeat" mode, the usual choice for dunes) or
  individual waves ("non-hydrostatic" mode, about 10× costlier). It runs in 1D (one cross-shore profile) or 2D (a box).
- **1D transect vs 2D box**: 1D is fast but cannot make a breach channel, carry flow along the island or feel the bay.
  2D can, at far higher cost.
- **Run-up (R2%)**: the height that the top 2 % of waves reach up the beach. It is wave setup (the mean rise) plus swash
  (the to-and-fro). Stockdon et al. (2006) give it from offshore wave height, period and beach slope.
- **Storm impact scale** (Sallenger 2000): compares water levels with the dune.
  - *Swash*: run-up stays below the dune toe.
  - *Collision*: run-up hits the dune face and erodes it.
  - *Overwash*: run-up tops the crest.
  - *Inundation*: the still-water level itself is above the crest, which can lead to breaching.
- **One-way / offline coupling**: model A forces model B, and B's result never returns to A during the run.
  **Two-way**: they exchange information during the run.
- **Scenario bed**: a changed ground (eroded dunes, a cut breach) burned into the bed before the run, as an overlay.
- **Morfac**: XBeach's morphological acceleration factor, which compresses the time sand needs to move. It saves
  compute but blurs storm timing.

---

## 3. The options

### A. Status quo: fixed bed, flag the places
- **Adds:** nothing. MODEL.md §4 already lists morphology as "not represented" and steers readers away from the lake peaks.
- **Cost:** none. **Fit:** perfect.
- **Weakness:** gives no rule for future storms.

### B. Empirical storm-impact post-processor (no feedback)
- **What:** for each of the ~7,800 transects in `logs/dune_lever_2026-09-23/transects.csv` (20 m spacing along the
  −5 m line):
  1. Take the pre-storm dune crest and toe from the 2010 bed. USGS publishes pre-Sandy crest/toe/shoreline at 10 m
     alongshore as a cross-check.
  2. Read the premier's hourly `zsm` (mean water level), `hm0` and `tp` from `sfincs_map.nc`. All three are in the
     1.0.0 map output at 3600 s **[repo]**.
  3. Compute Stockdon R2% and classify each hour on Sallenger's scale. Give the time of first collision, first overwash
     and first inundation.
  4. Optionally add a dune-retreat volume: Larson et al. (2004) wave-impact, Kriebel & Dean (1993) convolution, or
     FEMA's "540 ft² rule" for removed vs retreated dunes.
- **Adds:** a map of *where* and *when* the fixed bed is wrong. It is a direct, testable prediction against the 5,236
  observed crest changes: does "overwash/inundation" line up with the transects that dropped ≥ 1 m? This is exactly how
  USGS scored its own Sandy forecast (98 % of NJ was forecast to see dune erosion **[est]**). It also yields the trigger
  times for option D, and a predictive rule for future storms.
- **Fixes directly:** no marks. It feeds C/D, and it flags marks behind dunes that failed.
- **Cost:**
  - Compute: minutes on a compute node. It reads only coastal faces from a 10.5 GB map file; no SFINCS solve.
  - Setup: about 1–2 weeks of scripting by someone comfortable in Python **[inf]**.
- **Data needed:** all local already (EAARL pre/post, CZMIL, 2010 bed, transects, the premier's map). USGS crest/toe
  CSVs are small.
- **Fit:** perfect. It is a scorer, like `scripts/score_beach_strip.py`, with no fingerprint change.
- **Traps:**
  - *Setup double-counting.* NACCS already includes offshore setup, and SnapWave adds more inside the model (lit review
    §B). Stockdon's R2% also includes setup. Use the model's mean level offshore of the surf zone (where setup ≈ 0)
    plus the *full* Stockdon R2%, or the shoreline `zsm` plus *swash only*. Never use the model's shoreline level plus
    the full R2%.
  - *Stockdon inputs.* Stockdon wants deep-water H₀/L₀, so reverse-shoal SnapWave `hm0` or use the CORA boundary.
  - *Skill.* Stockdon's own skill is a −17 cm bias and 38 cm RMS **[est]**, and slope choice moves R2% by ~1 m.
  - *Wavemaker.* Use `zsm`, not `zs`. The wavemaker puts ~0.28 m std IG into `zs` at the beach (FINDINGS §45–47).
  - *Bad `hm0` cells.* Avoid the non-physical `hm0` cells (Narrows, Delaware mouth). They are off the NJ ocean coast.

### C. Scenario beds (offline, one-way)
- **What:** paint a changed dune into the bed and run the storm on it. There are three variants:
  - **C1, observed** post-Sandy crests (the deferred `bed-postsandy` lever). Use CZMIL bare earth north of 40.02 N and
    clean EAARL elsewhere. 24.7 % of EAARL crests are first-surface contaminated.
  - **C2, predicted**: lower the crest where B says overwash or inundation, by a rule (FEMA 540 removal, or the
    observed regime-to-crest-loss relation from B).
  - **C3, breach cuts**, as already done (`bed-breach-wreck0/165`, using the lower-only `:min` overlay).
- **Adds:** lets water through where dunes failed. C2 is the only variant usable for future storms.
- **Fixes:** Wreck Pond (shown), possibly 6188 and Ortley/Seaside streets, and the ~1/5 of near-beach MOTF misses
  behind lowered crests.
- **Weakness:** the dune is gone from hour 0. Surge and waves that the real dune held back early on get in, so this
  over-floods. The breach arms' overshoot at 6129/6130 may be partly this **[inf]**.
- **Cost:**
  - Subgrid rebuild about 6.8 h (`rebuild_subgrid.py --overlay …:min`).
  - `setup_face_z.py`, because face z changes. With waves on, a bed change is a **new domain** (MODEL.md §9), with a
    new fingerprint and `premier.py` entry.
  - One solve: 2.51 h on 64 threads, production engine.
  - Validate (~200 G scoring memory), then the paired bootstrap against the premier.
  - Total about 1–2 days per bed, mostly waiting.
- **Fit:** good, and well trodden. This is exactly how the breach arms were built.
- **Repo traps:**
  - Lower-only paint (`:min`), and no prepend (CLAUDE.md §5).
  - The rotated subgrid frame.
  - Diff `z_volmax`, not `z_zmin`.
  - Hand-placed frozen-mesh files (weir, obs) must survive into the new template.

### D. Timed water passage without a bed change: SFINCS "controlled gates" (new to this repo)
- **What:** the v2.3.3 engine already reads a `drnfile` of drainage structures **[src]**,
  `source/src/sfincs_discharges.f90`. Types 4 and 5 are **controlled gates**: a link of given *width*, *sill
  elevation* and *Manning n* between an intake face and an outfall face. Flow follows the head difference in both
  directions (Bates inertial formula).
  - Type 4 opens while the intake water level lies between `zmin` and `zmax`.
  - Type 5 opens at a set time.
  - Both open gradually over a "closing time". That ramp acts as a crude linear breach-growth curve.
  - A Mantoloking cut could therefore be modelled as a 137 m-wide link with its sill at −0.55 m NAVD88, opening when
    the ocean side passes a Sallenger "inundation" level or at the time B gives. The bay can push back through it
    (the Bay Head XBeach study found bay-higher-than-ocean flow important, Smallegan et al. 2016 **[est]**).
- **Adds:** gets the *timing* of breach inflow right without touching the bed.
- **Fit:** good. It changes neither `z` nor `mask`, so it is an **arm, not a domain**, like `src-deal-overtop`.
  It needs a small config/staging field for the `drnfile` (an `extra_discharge`-style override) **[inf]**.
- **Weaknesses:**
  - It is a 1D link between two faces, so it carries no jet momentum, and SnapWave and the IG wavemaker do not see it.
  - The sill does not scour. Growth is a ramp, not Kraus's (2003) exponential.
  - Untested in this repo, and I found no published use for breaching **[inf]**.
- **Cost:** days of setup and one solve per arm.
- **Trap:** a gate is a point source/sink, so check marks within ~500 m (`scripts/source_proximity.py`). 6129 is
  ~0.6 km from the Wreck Pond cut.

### E. Staged restart: stop, swap the bed, resume
- **What:** run to the failure time from B (e.g. 10-29 18:00), swap in a C-type subgrid, then resume from the `.rst`
  file. A restart holds only `zs`, `q` and boundary `uvmean`, so in principle a new bed can be read at the resume
  **[src/inf]**.
- **Adds:** right timing *and* a real 2D cut. Several swaps would approximate a slowly widening breach.
- **Costs and caveats:**
  - **This repo's own restart caveats apply in full** (CLAUDE.md §4, MODEL.md §5). SnapWave restarts cold, so a
    resumed waves-on run differs from an uninterrupted one by up to dm. The control must be a twin resumed at the same
    time on the *unchanged* bed.
  - `premier.py` would refuse a run whose domain sha changes mid-run. That needs a deliberately designed "two-bed run"
    record **[inf]**.
  - Water volume jumps where the bed drops under standing water. Mass is not conserved at the swap **[inf]**.
  - Each bed needs its own 6.8 h subgrid rebuild.
- **Fit:** awkward. The fingerprinting is built around one bed per run. D gives most of the timing benefit for less.

### F. Offline XBeach hotspots, fed back as a bed (one-way SFINCS → XBeach → overlay)
- **What:** 2D XBeach surfbeat boxes, 2–5 km alongshore, running from ~−15 m offshore across the island into the
  bay. They are forced by SFINCS's ocean *and* bay water levels and by SnapWave/CORA spectra at the offshore edge.
  Candidate boxes: Mantoloking–Bay Head, Sea Girt–Spring Lake (Wreck Pond), Ortley/Seaside, Asbury Park–Deal.
  XBeach's final bed becomes a C-type overlay (or its timing drives D/E).
- **Precedents:**
  - **Bay Head, NJ, Sandy:** XBeach 2D on a 2–50 m grid, forced by sECOM surge plus the USGS bay gauge, morfac 10.
    Dune and beach-face Brier Skill Score **0.86**, bias −0.65 m (over-erosion). Smallegan et al. 2016 **[est]**.
    The XBeach manual ships this case as a tutorial, which is a ready-made replication target.
  - **Fire Island, NY, Sandy:** XBeach over-erodes by default and needed tuning (de Vet et al. 2015). Breaches were
    predicted but in the wrong places, and ±10 % in boundary conditions flipped the island's response regime
    (van der Lugt et al. 2019) **[est]**.
  - **Hatteras, NC, Isabel:** one 32 km XBeach box (2100 × 420 cells, 3 m cross-shore near the dune, 15 m alongshore,
    morfac 10), skill 0.59. Feeding its post-storm bed into a fixed-bed ADCIRC "improved flooding predictions
    significantly". A follow-up found the breach raised lagoon levels by up to 1.5 m, 10–13 km into the lagoon.
    Gharagozlou et al. 2020, 2021 **[est]**.
  - **Operational:** Deltares/USGS CoSMoS and FHICS run HurryWave → SFINCS → "hundreds of 2D XBeach" models one-way.
    The published descriptions do not say that XBeach beds are fed back into SFINCS **[est]**.
- **Adds:** a physics-based predicted bed for any storm, including future ones. It is the defensible 3.0 science.
- **Cost:**
  - Compute **[inf]**, scaled from the XBeach manual's speed (≈ 3.7 core-h per 10⁶ cells per simulated hour):
    - one 4 km box of ~10⁵ cells over a 48 h storm ≈ 20 core-h, i.e. a few hours on 8–16 cores, or < 1 h with morfac 10;
    - the whole ~180 km NJ ocean barrier ≈ 900 core-h without morfac;
    - for scale, one SFINCS premier solve ≈ 160 core-h.
  - Setup: the first box about 2–4 weeks for someone new to XBeach. That covers the grid, bed merge, boundary spectra
    from SnapWave/CORA, the bay boundary from SFINCS, and calibrating `facua` / `Smax` / `wetslp` against EAARL
    pre/post. Later boxes take days each once scripted **[inf]**.
  - Skills: XBeach calibration and a sense of its known over-erosion.
- **Fit:** XBeach lives *outside* the fingerprinted SFINCS domain, and only its output bed enters, as an overlay and
  a new domain. That fits the repo's rules, but it is a second model to version (engine, params, forcing provenance).
- **Risk:** XBeach skill on breach *location* is poor. Treat its beds as an ensemble, not one deterministic answer.

### G. Two-way, in-run coupling (SFINCS ⇄ XBeach), or replacing SFINCS with Delft3D-FM + morphology
- **SFINCS side:**
  - The `main` branch has a BMI (Basic Model Interface) that exposes `zb`, `subgrid_z_zmin`, `zs` and
    `update_zbuv()` **[src]**. But `update_zbuv` only recomputes `max(zb(nm), zb(nmu)) + huthresh`, the **regular-bed**
    u/v level.
  - The subgrid volume and u/v tables that *this* model's flow runs on (`z_volmax`, the uv levels) are not rebuilt in
    the engine. A mid-run bed change on a subgrid model would need new Fortran to patch those tables per changed cell
    **[src/inf]**.
  - SnapWave reads face z separately.
  - I found no published SFINCS two-way morphology workflow. The published ADCIRC–XBeach "two-way" work exchanges beds
    at a few stages, not every step **[est]**.
- **Delft3D-FM with morphology** on this 4.9 M-face domain is a different model. It means a full rebuild and is
  orders of magnitude slower **[inf]**.
- **Verdict:** a multi-month engine project, best done with Deltares, and only justified if F shows that *timing
  feedback* (not just the final bed) changes the answer.

### Side options: 1D profile models (CSHORE, SBEACH)
These are fast (seconds per profile) and used in FEMA/USACE practice (SBEACH feeds Beach-fx). They could run on every
transect with SFINCS forcing and yield a predicted post-storm *profile*, which is a C2 bed better founded than a rule.
Being 1D, they cannot breach or feel the bay, so they suit option C2, not Mantoloking. Breach-growth formulas
(Kraus 2003) can set the ramp of a D gate.

---

## 4. Option table

| option | adds to the hindcast | could fix | compute (vs SFINCS 2.51 h / 64 thr) | setup | data (local?) | fits the fingerprinted workflow? | evidence |
|---|---|---|---|---|---|---|---|
| A fixed bed, flag | — | — | 0 | 0 | — | yes | [repo] |
| **B empirical post-processor** (Sallenger + Stockdon, opt. Larson / Kriebel–Dean / FEMA 540) | where/when dunes failed; future-storm rule | no marks directly; explains 6188 and near-beach MOTF misses; triggers for C/D | minutes, no solve | 1–2 wk Python | all local (EAARL pre/post, CZMIL, 2010 bed, transects, map) | yes: a scorer, no new fingerprint | method [est]; fit [inf] |
| **C scenario bed** (C1 observed / C2 predicted / C3 cuts) | water through failed dunes | Wreck Pond (shown), 6188, ~1/5 near-beach misses; over-floods early | 6.8 h subgrid + face z + 2.5 h solve + validate | days | local | new **domain** per bed (done before) | [repo] |
| **D controlled gates** (`drnfile` type 4/5) | breach *timing*, two-way head-driven flow | Wreck Pond / Mantoloking without the overshoot from hour 0 | 2.5 h solve | days + one config field | gate width/sill from surveys | **arm**, no new domain | engine code [src]; use [inf], untested |
| E staged restart with bed swap | timing + real 2D cut | as C, timed | ≥ 2 solves + rebuild per swap | weeks (guards, twin control) | local | awkward: one run, two shas | [src/inf] |
| **F XBeach 2D hotspots → overlay** | physics-predicted bed for any storm | as C, predicted; Barnegat bay-side erosion | ~20 core-h per 4 km box (≈ 1 h with morfac); ~900 core-h whole coast | 2–4 wk first box, days each after | EAARL pre/post, CZMIL, Stockton profiles | XBeach outside; its bed = new domain | precedents [est]; cost [inf] |
| G two-way in-run | feedback of erosion on surge timing | marginal beyond F for peak marks [inf] | large | months, engine Fortran (subgrid tables) | as F | no (new engine) | [src/inf] |
| 1D CSHORE/SBEACH per transect | predicted profiles | C2 beds | seconds per profile | weeks | as B | as C | [est] |

---

## 5. How a changed bed gets back into SFINCS

| route | mechanism | what changes | repo consequence |
|---|---|---|---|
| offline overlay (C, F) | `rebuild_subgrid.py --overlay <key>:min` then `setup_face_z.py` | `sfincs_subgrid.nc` + face z | new domain + fingerprint; new baselines; the flow AND wave bed both see it |
| controlled gate (D) | `drnfile`, type 4 (level-triggered) or 5 (time-triggered) | nothing in z/mask | an arm; needs a staging field; proximity check for marks |
| staged restart (E) | stop at `.rst`, swap subgrid, resume | bed mid-run | breaks "one run = one sha"; waves-on resume ≠ the run (needs a resumed twin); 6.8 h rebuild per swap |
| BMI two-way (G) | `get_value_ptr("zb")` + `update_zbuv()` | regular bed only | subgrid tables not updated: engine work |

---

## 6. Sandy data for validation (NJ)

| dataset | what | public? | size / status | use |
|---|---|---|---|---|
| USGS DS 767, EAARL-B first surface, 2012-10-26 (pre) and 11-01/05 (post) | 2.5 m DEMs, 27 tiles × 2, NAVD88 GEOID12A; untagged fill −32767; tile name = NORTH edge | yes (pubs.usgs.gov/ds/767) | **local**, 2 × 122 MB (`data/elevation/raw/usgs_eaarlb_ds767/`); point clouds larger, not fetched | crest change (done, 5,236 transects); B validation; XBeach calibration |
| USACE CZMIL post-Sandy bare earth (Digital Coast 9012), 2012-11-16 | 1 m DEM, Sandy Hook–Mantoloking only | yes (NOAA S3) | **local**, 611 MB (17 tiles) | bare-earth check where EAARL is contaminated |
| USGS lidar-derived dune crest / toe / shoreline, pre-Sandy 2012 and post-Sandy EAARL-B 2012 (12LTS04), post-Sandy NCMP 2012; umbrella DOI 10.5066/F7GF0S0Z | points every 10 m alongshore | yes, CC0 | small (MB) | independent crest/toe for B; replaces the repo's own crest picker if preferred |
| USGS "Lidar-derived beach volumes and shoreline change, NJ and NY" | per-profile volumes | yes | small | volume change check for Larson / Kriebel–Dean |
| USGS Sandy storm-impact forecast (NHC adv. 29) + Mid-Atlantic hazard probabilities (OFR 2013-1131) | per-km collision / overwash / inundation probability | yes | small | a benchmark: our B vs USGS's real-time B |
| USGS orthoimagery-based overwash classification for Sandy (pubs 70143988) | lidar + aerial thresholds for dune erosion vs overwash | yes | report | method for an observed-regime map |
| NOAA NGS post-Sandy emergency aerial imagery (Oct 31 – Nov 2012) | orthophotos | yes | large (GB); not fetched | overwash fan extents, breach widths |
| Stockton CRC NJ Beach Profile Network: Sandy reports (Monmouth, Ocean, Atlantic, Cape May, Dec 2012) and Barone et al. 2014 (*Shore & Beach*) | 105 survey sites; 20 of 37 non-engineered profiles had dune failure | reports public (archived web); profile data on request (crc@stockton.edu) | PDFs | profile-level truth; engineered vs natural dune behaviour |
| Mantoloking breach records | main breach ≈ 137 m wide at −0.55 m NAVD88 (CRC survey 11-05, via the Berkeley Twp note); 3 breaches total; closed by USACE/NJDOT within ~2 months; Mantoloking bay gauge +8.2 ft in 7.5 h | grey literature | — | gate D width/sill; C3 polygons (the user's `manto_a/b` exist) |
| Wreck Pond | breach beside the outfall, healed in ~2 weeks (NJDEP EA); post-storm crest 1.65–2.49 m vs 4.89 pre | repo (FINDINGS part 4 (h)) | — | as above |
| USGS STN HWMs + storm-tide sensors (already scored) | — | yes | local | the hindcast score itself |

Not found: a peer-reviewed measurement of the Mantoloking breach's depth or timing. A Virginia Tech XBeach study of it
(Beever et al., ICCE) was only "ongoing" in what I could read. 2012 pre-storm topobathy of the back-bay floor does not
exist (FINDINGS §54).

---

## 7. Recommended staged path

**2.x / 1.x-class (no new mesh). Weeks, not months:**

1. **B, the post-processor**, run on `p4-premier` as is. Decide the diagnostic *before* running (a practice, not a
   gate): "transects classed overwash/inundation are the ones whose crest dropped ≥ 1 m". Score it as a hit rate and
   false-alarm rate against the 5,236 observed changes, beside USGS's own 2012 forecast.
2. **D, one gate arm** at Wreck Pond and the Mantoloking cuts, opened at B's trigger. Pair it with the existing
   opened-from-zero breach arms (`bed-breach-wreck0/165`), and pre-register "timed opening lowers the 6129/6130
   overshoot". Add a Deal Lake test (a gate at the flume, or the untested "failed outfall" route from FINDINGS
   part 4 (h)).
3. **C2, one predicted-dune bed** built from B's regimes (FEMA 540 or the B-calibrated crest-loss rule), run against
   **C1 (observed post-Sandy crest)** as the bracket. This answers the Barnegat Bay tension (§1) and the 6188 /
   near-beach-miss question. These are new domains, so give them their own fingerprints.

**3.0 (only if 1–3 show that bed change moves marks or extent beyond the noise band):**

4. **F, XBeach 2D at Bay Head first.** Replicate Smallegan et al. (2016) with SFINCS forcing (it is also the XBeach
   tutorial), then extend to Mantoloking, Ortley/Seaside and Wreck Pond. Feed the final beds back as C-type overlays,
   and drive future-storm scenarios with the same chain.
5. **Two-way (G)** only if 4 shows the *timing* of erosion changes peak water levels materially. Discuss with Deltares
   first, because the subgrid tables are the blocker.

---

## 8. Decisions for the user

1. **Version label.** By CLAUDE.md §6 a bed overlay or a post-processor keeps the mesh, so it is 1.x-class. Do you want
   to keep that rule, or label morphology work 2.x as the plan says?
2. **What the goal is.** Is it improving the *Sandy score* (where the prize is ~5 marks plus ~1/5 of the near-beach
   misses), or a *predictive dune-failure rule for future storms* (the end product)? The recommendation assumes the
   latter is the real goal and the score is the test.
3. **Observed vs predicted bed.** Is an observed post-Sandy bed (C1) admissible as a hindcast *bracket*, given it cannot
   be used for future storms?
4. **The gate route (D).** Accept a 1D "controlled gate" as a breach stand-in? It is cheap and timed but non-physical
   in shape.
5. **Barnegat Bay.** Is it worth a test whether overwash *adds* ~0.3 m the model does not need, or whether something
   else (the NACCS boundary) is high?
6. **XBeach skills.** Learn XBeach in-house (first box 2–4 weeks), or collaborate (Deltares USA / USGS St. Petersburg
   run it operationally; Virginia Tech has the Bay Head and Mantoloking set-ups)?
7. **Stockton CRC profiles.** Request the NJBPN Sandy profile data (by email; not public as files)?

**Answered (user, 2026-11-04):** 6 → in house (the supervisor has run XBeach). 7 → on hold; the user raises it with the supervisor 11-05. 1–5 still open.

---

## 9. Established vs inference (summary)

- **Established:**
  - SFINCS has no morphology.
  - CoSMoS/FHICS couple SFINCS → XBeach one-way as published.
  - XBeach hindcast Sandy at Bay Head (BSS 0.86) and Fire Island (over-erodes by default; breach locations wrong;
    ±10 % boundary sensitivity).
  - ADCIRC + XBeach-updated beds improve flooding (Hatteras).
  - The Stockdon / Sallenger / Larson / Kraus / FEMA 540 methods exist as described.
  - The data listed exist.
- **Measured in this repo:** crest-change statistics, the breach and overtopping arm results, the noise band, the map
  variables available, and the cost figures for SFINCS.
- **Read from source:** the controlled-gate drainage types in v2.3.3, and the BMI `zb` / `update_zbuv` (regular bed
  only).
- **Inference:**
  - XBeach compute numbers for our boxes, setup times, and the gate's suitability for breaching.
  - That opened-from-zero breaches overshoot partly because of timing.
  - That the Barnegat Bay tension is real.
  - That a staged restart can read a new subgrid.
  - That two-way in-run coupling would add little at peak marks.
