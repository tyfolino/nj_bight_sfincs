# SnapWave spikes: what the physics and the literature allow, 2026-12-01

Literature and physics read for the paper. No model code was run, edited or built. The engine source was
read only (`~/nj_sandy_sfincs/SFINCS-src` at 091f531a = v2.3.3, our production base; upstream `main`
via `gh api`; the standalone SnapWave repo via `gh api`). The engine-code read in this folder,
`CODE.md`, was done separately. It reaches the same mechanism and is cited here for its measurements.

**Source tags.** [opened] = I read the page, PDF or code myself. [abstract] = I saw only an abstract, a
search-engine summary or a bibliographic record. [memory] = a standard textbook value I did not open
in this session. Check a [memory] or [abstract] item before it goes into the paper.

---

## 0. What the developers have documented and plan (Deltares/SFINCS, SnapWave, HydroMT-SFINCS)

I searched the GitHub API on 2026-12-01: issues and PRs, open and closed, for `snapwave`, `wave height`,
`converge`, `iteration`, `gammax`, `sigmax`, `wave force`, `unrealistic`, `spike` and `limiter`. I also read
the release notes, the commit log of `source/src/snapwave/`, GitHub Discussions, the standalone repo
`danoroelvink/SnapWave`, HydroMT-SFINCS and the docs site.

### 0.1 Bottom line

- **Nobody has reported our symptom.** No issue, PR or discussion mentions a period-2/3 limit cycle,
  short-period (period-floor) nodes, wave heights far above the depth, or flow spikes driven by SnapWave
  at depth. (Spikes at *nearly dry* nodes are covered, #444 below.)
- **The developers are working on exactly this part of the solver right now.** They are fixing its
  convergence and its wave force piece by piece, without announcing a fix for our case:
  - **#463** (merged 2026-11-27 into the draft branch `Enh/stable_snapwave_version`) holds back
    "cold" nodes from the convergence flag.
  - **#444** (merged into `main` 2026-11-25) caps the force at unconverged nodes.
  - **#465 "Stable SnapWave version"** is an open draft PR (2026-11-27). Its description is empty
    ("to be filled in once changes are added").
  - A radiation-stress force option is in progress: **#400**, closed unmerged and split out, and
    **#459**, open, with an empty body.
- **Planned versions.** The maintainer (Leijnse) says the deferred part of the code "error sweep" goes
  into **2027.01** (#375 comment, 2026-10-28). No issue promises a steepness limit, a period-floor change
  or a fix for limit cycles.
- **The docs say nothing about SnapWave.**
  - sfincs.readthedocs.io has no `snapwave_*` parameters ([parameters page], [waves page], both [opened]).
  - The release notes list SnapWave under "Advanced user options – currently as alpha/beta
    functionality … please contact Deltares-SFINCS group in case you want to use any of this
    functionality" (`docs/developments.rst`, v2.3.0 and v2.4.0 [opened]).
  - **The SnapWave model paper excludes wind growth.** Roelvink et al. (2025), Sect. 2.1, says wind
    growth "does not include wave growth by wind … deferred to a forthcoming paper" [opened]. Our
    premier runs `snapwave_wind = 1`, so the wind-growth branch of our runs has no peer-reviewed
    description yet. Disclose this.

### 0.2 Items that bear on this problem (newest first)

| # | title | dates / status | what the developers said or did |
|---|---|---|---|
| [SFINCS #469](https://github.com/Deltares/SFINCS/issues/469) | Look at parallelization of snapwave | opened 2026-11-28 (internal 11-11), **open** | Leijnse: the Gauss–Seidel sweep is serial everywhere; level scheduling made 10 of 11 models slower; strip-parallel block-GS on branch `enh/snapwave_strip_parallel` (#471). Next steps listed: "Reduce the serial cost … fewer iterations (**warm start, convergence criteria**; the first call on Outerbanks needs 8 iterations)". |
| [SFINCS #465](https://github.com/Deltares/SFINCS/pull/465) | Stable SnapWave version | opened 2026-11-27, **open draft** | Body: "Draft PR for work towards a stable SnapWave version. Description … to be filled in." Commits so far: #463, #462, a version bump. (#472 closed as its duplicate.) |
| [SFINCS #463](https://github.com/Deltares/SFINCS/pull/463) | Hold back cold and relaxing SnapWave nodes from the convergence flag | 2026-11-26, **merged 11-27 into `Enh/stable_snapwave_version`** (not `main`) | Diagnosis: DoverE is under-relaxed (0.25), a cold node overshoots and collapses, and "the convergence test compares a node's energy change with the largest energy in the whole domain, so a collapsed node with little energy looks converged. It is flagged `ok`, skipped in later sweeps". Fix: a node is not flagged converged while cold (< 1 % of upwind estimate) or while DoverE is > 10 % off target. Cost: +20 % iterations, +33 % SnapWave time. "The stop criterion itself is unchanged (`error < crit` or 99 % of nodes converged)." |
| [SFINCS #462](https://github.com/Deltares/SFINCS/pull/462) | SnapWave: update Neumann nodes within each sweep | merged 2026-11-27 into the same branch | Neumann edge energy moved one node per iteration; now updated in-sweep. Effect "not yet quantified". |
| [SFINCS #459](https://github.com/Deltares/SFINCS/pull/459) / [#400](https://github.com/Deltares/SFINCS/pull/400) | Feature/snapwave radstress / Add 1-D and radstress SnapWave options | #400 2026-11-03 closed unmerged (split); #459 2026-11-25 **open**, empty body | #400: "optional `snapwave_wave_force=radstress` path that computes wave forcing from radiation-stress gradients instead of the default dissipation-based formulation." |
| [SFINCS #444](https://github.com/Deltares/SFINCS/pull/444) | Fix excessive SnapWave wave forces at nearly dry nodes | 2026-11-14, **merged to `main` 2026-11-25** (van Ormondt) | "SnapWave can pass wave forces to SFINCS that are thousands of times too large … The flow model responds with local spikes of several metres." Cause: `Dw` stored from the PRE-solve H while the solve removes `DoverE·E`; at unconverged nodes they differ. Fix: scale `Dw` to ≤ its share of what the solve removed. Test: largest force 302,371 → 315; highest max water level 5.65 → 0.99 m. The PR also says: "The underlying non-convergence at nearly dry nodes is not addressed here." Code comment: "Compute the wave force from the gradients of the radiation stresses … That is where this should go in the end." |
| [SnapWave PR #13](https://github.com/danoroelvink/SnapWave/pull/13) | Fix wind-growth instabilities and initialisation issues | 2026-10-13 → **merged 2026-11-17** (tausiaj); ported to SFINCS via [#399](https://github.com/Deltares/SFINCS/issues/399) → #384 | "Running SnapWave with wind on a large unstructured grid (338k nodes) gave **unphysical wave heights** for most wind directions." Cause: sector < 360 edge bins have no outflow, so energy is trapped and keeps receiving wind (Hm0 13–26 m, NaNs). "**More iterations converged to the same wrong answer.**" Also fixed: `DwAk` used stale `E(k)` (Tp off by 8.7 s depending on an output flag); no wind input below 0.1 m/s. Listed as not addressed: "With a full 360° sector, the first and last direction bins are still not coupled"; "With a single representative period, wind energy added on top of swell takes the swell's period." |
| [SFINCS #384](https://github.com/Deltares/SFINCS/pull/384) / [#375](https://github.com/Deltares/SFINCS/issues/375) | 375 error sweep / Potential error sweep | #375 opened 2026-10-08, **open**; #384 **open** | Leijnse (10-28): mergeable fixes cherry-picked into #383 for release 2026.02; "the rest requires some more checking … will be included in **2027.01**". SnapWave items: geographic slopes, OpenMP race in the IG source, `u10 < 0.1` guard. |
| [SFINCS #362](https://github.com/Deltares/SFINCS/issues/362) | SnapWave boundary wave direction replaced with domain-mean wind direction | 2026-09-14 → closed 10-08 | This project's own report. Fixed by #363/#371 and credited in the v2.5.0 notes ("Fixed bug in SnapWave when supplying both wind and wave boundary conditions"). |
| [SFINCS #351](https://github.com/Deltares/SFINCS/pull/351) | Fix directional edge boundary conditions in snapwave wind solver | merged 2026-07-13 | "The previous code applied a periodic wrap … `solve_tridiag` is a plain Thomas solver that ignores `A(1)` and `C(ntheta)`, so the periodic coupling was silently dropped"; replaced with first-order upwind open edges. Our v2.3.3 base predates it. |
| [SFINCS #331](https://github.com/Deltares/SFINCS/issues/331) / [#333](https://github.com/Deltares/SFINCS/pull/333) | Adapt wave force limiter for lab tests | 2026-05 → in Galibier (#341) | Galibier commit message: "issue for Buckley solved if no limiter at all – Later improve limiter". The momentum cap became `fwmaxfac = 0.25·√g·ρ·gammax²/Tp`, with a `! FIXME - should we limit snapwave_fwmaxfac to a certain range?` |
| [SFINCS #274](https://github.com/Deltares/SFINCS/issues/274) / [#275](https://github.com/Deltares/SFINCS/pull/275) | Change default value snapwave_gammax to 2.0 | 2026-02-06 → merged 02-11 | Default 0.6 → 2.0 (our v2.3.3 carries this: "MvO - Changed default gammax from 0.6 to 2.0"). **Galibier (1f1d828, 2026-06-15) then set it to 999.0**, i.e. no clip. Current `main` reads `get_keyword(500,'snapwave_gammax', gammax, 999.0)` with no comment [opened]. No issue explains the 999. FINDINGS §47: unclamped main explodes on our v3 domain. |
| [SFINCS #193](https://github.com/Deltares/SFINCS/issues/193) | Strange Snapwave results for opposing wind to grid direction | 2025-06-10 → closed 06-11 | Streaky patterns; fix: always orient the θ grid on the wind (#194). That fix caused our #362. |
| [SFINCS #152](https://github.com/Deltares/SFINCS/issues/152) | Only add fixes for better wind growth convergence to SFINCS version Snapwave | 2025-04-14 → closed 04-15 | Title only. It confirms the wind-growth branch had known convergence problems in 2025. |

**Release notes.**
- **v2.5.0 "Hautacam" (2026-11-02).** SnapWave items are bug fixes only: wind+wave boundary, dry-node
  output, an OpenMP race in the IG source, GPU coupling.
- **v2.4.0 "Galibier" (2026-06-15).** "Improvements of the integrated SnapWave solver for wave breaking,
  and resulting wave-induced setup, on steeper coasts" (alpha/beta list).
- **v2.3.0 (2025-11).** Brings the solver in line with Roelvink et al. (2025) and adds the option to
  include wind growth.

[releases, opened via API]

**Other sources.**
- **GitHub Discussions.** Nothing relevant (7 threads).
- **HydroMT-SFINCS.** Only setup and mask issues. #444 there (11-11, open) is a documentation TODO
  about SFINCS vs SnapWave masks. Nothing on wave heights or convergence.
- **Standalone SnapWave** (`danoroelvink/SnapWave` main, [opened]).
  - Defaults: **`gammax` 0.6** and **`crit` 1e-5**. The SFINCS-coupled defaults are 2.0 (v2.3.3) or
    999 (main) and 0.001.
  - It forces `sector = 360` with wind.
  - `Hmx = gamma*depth` for short waves; the Miche form is used only for IG. The same holds in all
    three code bases.

### 0.3 What this means for us

- **Upstream has addressed several pieces separately:**
  - under-relaxation and no Hk clamp (Galibier);
  - the edge bins (#351);
  - the stale `E` (SnapWave #13);
  - the force at unconverged nodes (#444);
  - cold-node freezing (#463).
- **The core cause in our runs is not addressed anywhere:** the breaking height has no steepness limit
  for short waves (§2, §3). Upstream `main` still has the Miche line commented out:
  `!Hmx(k) = 0.88 / kwav(k) * tanh(gamma * kwav(k) * depth(k) / 0.88)` followed by
  `Hmx(k) = gamma * depth(k)` (`snapwave_solver.f90:166-167` on main [opened]). The Galibier commit
  note reads "For now do simple Hmx(k) = gamma * depth(k) and IG as in trunk, TBD."
- **Moving to `main` or the stable branch would be a new engine era.** It brings new breaking (exponent
  2), the gammax-999 clip-off, new niter semantics, and a branch that is still a draft. That is not a fix
  for a paper due now. **Worth an issue upstream** once our patch is tested (§6): it is the one piece the
  developers have not looked at.

---

## 1. Plain-English summary

**What a sheltered channel can physically carry.**
- A wave of period 1.1–1.6 s is very short: 1.9–4.0 m long.
- No real wave can be taller than about 1/7 of its length before it breaks. That is the Miche/Michell
  limit, 0.14 L, which Battjes & Janssen (1978) build into their breaker height.
- So **at those periods the hard ceiling is 0.27–0.57 m for an individual wave**, whatever the depth.
- A real wind sea is gentler still. With Sandy's 20–30 m/s winds over the few hundred metres of open
  water a sheltered channel offers, standard fetch-limited growth gives **Hm0 ≈ 0.2–0.35 m at
  Tp 1.1–1.6 s** (§2.3).
- **So a short-period sea in those channels is physically plausible. A 10–38 m one is impossible by a
  factor of 30–100.** The fault is the HEIGHT, not the period.
- Depth is not the binding limit at those periods. A depth-only cap (Hm0 ≲ 0.6–0.8 h, 6–8 m in a 10 m
  channel) would still allow waves 15–30 times steeper than can exist.

**Why the model gets it wrong (from the code, consistent with `CODE.md`).**
- In our engine, wave breaking knows only about depth: `Hmx = γ·h`. Above that height the breaking sink
  stops growing (`Hk = min(H, γh)`), and the wind source never switches off in finite depth.
- So nothing physical stops a short wave from growing. The only stop is a numerical clip at
  Hrms = 2h (`gammax` 2), and `CODE.md` finds that clip reached in every map hour.
- Two numerical effects make it worse:
  - Every hourly call restarts every node at the 1 s period floor with no energy (a cold start).
  - Breaking is not under-relaxed, and at short periods the un-relaxed iteration flips back and forth
    (the period-2 cycle; `CODE.md` §2).
- The force passed to the flow is computed from that height. A short period inflates it further
  (F ∝ σ² at fixed H in deep water). So the forces reach 10⁴–10⁵ N/m², which the flow model's own cap
  cuts to ~2–10 kN/m². A hurricane wind stress is ~2–3 N/m².

**What established models do.**
- Every mature spectral model has a **Miche-type height limit that includes steepness, not only depth**:
  - Battjes & Janssen (1978) Eq. 12.
  - The SnapWave paper's own Eq. 9 (Roelvink et al. 2025).
  - WAVEWATCH III's `MLIM` "Miche style limiter for shallow water and steepness".
  - SWAN handles steepness with whitecapping and a per-iteration action-density limiter.
- They pair it with numerical safeguards: under-relaxation, an action-density limiter, and a stop at
  "≥ 99 % of wet points converged". These models also **report** non-convergence rather than hide it.
- XBeach uses the same backstop idea as SnapWave (`gammax` 2.0, Hrms/h). It is explicitly a ceiling,
  not the breaking physics.

**Recommended handling.**
1. **Physics fix.** Use the Battjes–Janssen/Miche maximum wave height `Hmax = 0.88/k·tanh(γkh/0.88)` for
   the short waves, as SnapWave's published Eq. 9 already states. Bound the energy by it. This is
   standard physics. It is identical to `γh` in the surf zone (kh → 0) and binds only steep, short waves.
2. **Numerical fix.** Under-relax the breaking sink (upstream default 0.25), or use false time stepping
   through `snapwave_dt` (an input knob, but untested). Warm-start the period.
3. **Report.** Give the fraction of hourly calls that hit the iteration cap and the node-hours where the
   limiter acts.

A sentence a paper could use (fill the brackets from the re-run):

> "Depth- and steepness-induced breaking follows Baldock et al. (1998) with the Miche-type maximum
> wave height of Battjes and Janssen (1978), H_max = 0.88 k⁻¹ tanh(γkh/0.88) with γ = 0.78, as in
> SnapWave (Roelvink et al., 2025, their Eq. 9); the spectral energy at a node is not allowed to exceed
> ρgH_max²/8. The stationary SnapWave solution is recomputed hourly by Gauss–Seidel sweeps with an
> under-relaxed dissipation term, stopped when the relative change falls below 10⁻³ or after 50
> iterations; [X] of 73 hourly calls reached the iteration limit, with unconverged nodes confined to
> [sheltered channels, ≤ N nodes], and the energy bound was active at [M] node-hours, all at Tp < 2 s."

---

## 2. The physics: where real waves can and cannot be

### 2.1 Depth limit (shallow water)

- **Individual waves.** Miche's criterion H_max = 0.142 L tanh(2πh/L) reduces to **H_max ≈ 0.88 h** in
  shallow water. Battjes & Janssen (1978) quote it as their Eq. 10: "H_m = 0.14 L tanh(2πh/L) = 0.88
  k⁻¹ tanh kh … would predict H_m = 0.88 h in shallow water" [opened, BJ78 PDF p. 574]. A solitary-wave
  breaker index of ~0.78 is the classical value [memory].
- **Random waves.** BJ78 adopt **Eq. 12, H_m = 0.88 k⁻¹ tanh(γkh/0.88)**, chosen "in order that the
  deep-water limit shall not be influenced by the bottom slope". In shallow water it reduces to H_m = γh
  [opened].
- **What γ means.** γ is a model-calibration parameter, not a measured ratio:
  - It is ≈ 0.73 on average (WW3 default `SDBC2 = 0.73, "mean Battjes/Janssen value"`, [opened source]).
  - It depends on deep-water steepness (Battjes & Stive 1985 [abstract]).
  - It depends on local kh (Ruessink et al. 2003 [abstract]: γ "depends systematically on the product
    of the local wavenumber k and water depth h"; they add they "do not know of a physical mechanism").
  - It depends jointly on bottom slope and kh (Salmon et al. 2015 [abstract]: errors 15–38 % with a
    constant γ, up to ~50 % lower with joint scaling).
- **The bulk statistic.** In saturated surf zones, Hrms/h ≈ 0.4–0.5 and Hm0/h ≈ 0.6–0.8 (Thornton &
  Guza 1983; Nelson 1994 for flat beds, Hs/h ≲ 0.55 [memory]). A textbook summary: "the largest-wave
  Hs/h limit is roughly half [0.88], about 0.4–0.5" (Bosboom & Stive, Coastal Dynamics, via search
  [abstract]).
- **For the paper:** a 10–13 m deep channel cannot hold more than Hm0 ≈ 6–10 m by depth alone. That
  ceiling is irrelevant to waves of 1–2 s.

### 2.2 Steepness limit (deep water: kh ≫ 1)

- At 1.1–1.6 s in 10 m of water, **kh = 16–33**: these are deep-water waves. The depth is irrelevant.
- The limit is **H/L ≤ 0.142 (≈ 1/7)**. This is Michell (1893) and Miche (1944) [memory], and BJ78
  Eq. 10 [opened].
- Real wind seas sit well below it. Significant steepness Hm0/Lp is ≤ ~0.05–0.08 for young seas
  [memory; consistent with the fetch-law numbers below].

| Tp (s) | L (m) | H_max Miche (0.142 L) | BJ78 H_m (γ 0.78) | WW3 MLIM Hm0 ceiling (FMICHE 1.6) | γh at h = 10 m | gammax clip Hm0 = 2√2·h |
|---|---|---|---|---|---|---|
| 1.0 | 1.56 | 0.22 | 0.22 | 0.40 | 7.8 | 28.3 |
| 1.1 | 1.89 | 0.27 | 0.26 | 0.48 | 7.8 | 28.3 |
| 1.3 | 2.64 | 0.37 | 0.37 | 0.67 | 7.8 | 28.3 |
| 1.6 | 4.00 | 0.57 | 0.56 | 1.02 | 7.8 | 28.3 |
| 2.0 | 6.25 | 0.89 | 0.87 | 1.59 | 7.8 | 28.3 |
| 3.0 | 14.1 | 2.0 | 2.0 | 3.6 | 7.8 | 28.3 |

These are linear dispersion values, computed in this session. The same columns hold at h = 13 m and
30 m, because the waves are in deep water. The WW3 column uses `HM = FHMAX·tanh(k·d)/k`, Hm0 = HM, with
the default FMICHE 1.6 (§4.4).

**Reading.** The spikes are hm0 10–38 m at the probed channel faces (6–23 m at the Narrows, 30 m deep,
tp 1.05–1.7 s; `CODE.md` §3).
- That is **20–100× the Miche limit** for their period, and **15–30× even WW3's loose ceiling**.
- The probed Narrows spike faces sit at Hrms/h 0.37–0.56, **below γ** (`CODE.md` §5). **A depth cap of
  any common value would not touch them.**

### 2.3 Is a 1.1–1.6 s wind sea plausible in a sheltered channel during Sandy?

**Yes.** For deep-water fetch-limited growth, the JONSWAP fetch laws (Hasselmann et al. 1973, in the
form gHm0/U10² = 1.6×10⁻³ χ^½ and gTp/U10 = 0.286 χ^⅓, with χ = gF/U10² [memory]) give:

| U10 | fetch giving Tp 1.1 s | Hm0 there | fetch giving Tp 1.6 s | Hm0 there | Hm0 at 2 km | Hm0 at 15 km (Lower Bay scale) |
|---|---|---|---|---|---|---|
| 20 m/s | 270 m | 0.17 m | 840 m | 0.30 m | 0.46 m (Tp 2.1 s) | 1.25 m (Tp 4.2 s) |
| 25 m/s | 220 m | 0.19 m | 670 m | 0.33 m | 0.57 m (2.3 s) | 1.56 m (4.5 s) |
| 30 m/s | 180 m | 0.21 m | 560 m | 0.36 m | 0.69 m (2.4 s) | 1.88 m (4.8 s) |

- Steepness Hm0/Lp is 0.07–0.10 at these short fetches: young, steep, but under 1/7.
- Depth-limited growth curves (Young & Verhagen 1996; Breugem & Holthuijsen 2007 [abstract]) change
  nothing here. At kh > 10 the shallow-water correction is nil. They matter only for the Lower Bay /
  Raritan scale (10–20 km fetch, Tp 4–5 s, kh ≈ 1–2).
- SnapWave's own wind source caps its rate with a Breugem–Holthuijsen depth-limited asymptote (constants
  0.13, 0.65, 5.0, 0.375 in `snapwave_windsource.f90:125-133`) and Kahma & Calkoen (1992) growth curves.
  It does not cap the energy itself (§3).
- **Conclusion for the paper:** periods of 1.1–1.6 s are physically reasonable for a sheltered channel
  with sub-kilometre fetch. Raising the period floor would make the model less physical, not more. The
  heights are the error. A physically consistent field there is Hm0 ≲ 0.2–0.4 m. The swell that leaks
  around Sandy Hook brings long periods and small heights, not short periods.

### 2.4 How large a wave force is physical there

The SFINCS wave force is Dingemans-type, F = D_w·k/σ: breaking dissipation divided by phase speed
(Dingemans et al. 1987 [abstract]; `snapwave_solver.f90:908` [opened]).
- A 0.3 m, 1.6 s wave in 10 m of water does not break by depth (H/H_m ≈ 0.4, Baldock exp(−x) ≈ 0).
  So **the physical depth-breaking force in these channels is ≈ 0.**
- Wind-sea whitecapping momentum is already part of the wind stress SFINCS applies, ~2–3 N/m² at
  25–30 m/s [memory, bulk drag 2.5×10⁻³].
- **Note that the dissipation-based force represents depth-induced breaking only.** A non-zero breaking
  force in deep water would double-count momentum the wind stress already carries. This is my
  reasoning, not a cited result. It argues against any fix that lets Baldock "break" steep short waves
  hard in deep water.
- Order-of-magnitude check, this session:
  - At saturation in v2.3.3 (Hk = γh, T = 1.1 s, h = 10 m), Baldock gives D_w ≈ 1×10⁵ W/m² and
    F ≈ 7×10⁴ N/m².
  - `CODE.md` measured 9.5×10⁴ N/m² at a 23.5 m face.
  - The v2.3.3 momentum cap `fwmax = 0.8·h^1.5/15 (·ρ)` is 1.7 kN/m² at 10 m and 9.9 kN/m² at 32 m.
    That equals a 1.7–3 % surface slope across the face, against ~0.1 % for a strong surf-zone setup.
  - **The cap binds at every spike face, so it, not the waves, sets the sloshing.**

---

## 3. What our engine does (v2.3.3, 091f531a; see `CODE.md` for line-level detail)

All verified in source [opened], and independently in `CODE.md` §1–4.

1. **Breaking height is depth-only.** `Hmx = gamma*depth` (`snapwave_solver.f90:85`;
   `snapwave_windsource.f90:86` inside `compute_celerities`, so it is reset whenever the period changes).
   The Miche form is used for IG only (`snapwave_solver.f90:89`).
2. **The breaking sink saturates.** In the sweep `Hk = min(sqrt(Ek/rhog8), gamma*depth(k))` (`:601`).
   Baldock (opt 1, `:1009-1013`) is then bounded, and D/E falls as 1/E above γh.
3. **The only energy ceiling is `gammax`**: `depthlimfac = max(1, (Hrms/(gammax·h))²)` (`:600, :719`).
   The default is 2.0 (`sfincs_snapwave.f90:615`), so **Hm0 ≤ 2√2 h**. Our `sfincs.inp` does not set it.
4. **Wind input never switches off in finite depth.** `dEtmp = (dE+dcgdx)·tanh(2(Eful−Edmlss)/Eful)`
   with `Edmlss ≤ Emaxddmlss < Eful` (`snapwave_windsource.f90:157-161, 200`). The source code's own
   comment says: "there is still wind input, but its amount is bounded by the water depth".
5. **The period floor equals the start value.** `Tpini = 1.0 s = 2π/sigmax`. Every call resets σ (and,
   per `CODE.md`, ee) at inner nodes, so every hour starts cold at the floor.
6. **There is no under-relaxation of D/E** (`fac = 1.0`). The convergence test is global
   (`diff(k)/eemax < crit`, with eemax the domain maximum) and freezes nodes permanently.
7. **At the cap the last iterate is returned as is.** Spikes also occur in calls that CONVERGE
   (`CODE.md` §3: hours 17, 21, 26, max hm0 17–20 m). **A fix keyed to "the call capped" cannot be the
   whole answer.**
8. **The force is recomputed after the solve from the uncapped H at T = 2π/σ** (`:907-911`), then capped
   in momentum by `fwmax` (`sfincs_momentum.f90:600-602`).

Mechanism, in one line: short waves have no steepness sink, so energy grows until a numerical clip
stops it. The short period makes the un-relaxed iteration flip-flop and inflates the force. The flow's
momentum cap then becomes the effective forcing.

---

## 4. How established models handle (a) non-convergence and (b) height and forcing limits

### 4.1 SWAN

**(a) Convergence.**
- Stationary SWAN iterates. It stops when "the relative change in Hs from one iteration to the next is
  less than [drel] and the curvature of the iteration curve of normalized Hs is less than [curvat], or
  the absolute change is less than [dabs]", **"in more than fraction [npnts]% of all wet grid points"**.
  Defaults: dabs 0.005 m, drel 0.01, curvat 0.005, npnts 99.5.
- `mxitst` (default 50) is the stationary maximum: "The computation stops when this number is exceeded."
- Source: user manual, NUMeric/STOPC [opened, node29].
- The technical manual gives the curvature criterion (Eq. 3.40–3.41): Δ(ΔH̃)ˢ normalised by Hm0ˢ,
  required at ≥ 99 % of wet points. It states the iteration "is terminated if the maximum number of
  iterations S (usually 50) is reached", **with no fallback** [opened, swantech node43].
- The criterion is from Zijlema & van der Westhuysen (2005, Coastal Eng. 52:237–256,
  doi:10.1016/j.coastaleng.2004.12.006). Its abstract (via search [abstract]) reports "irregular
  convergence behaviour is frequently encountered". It proposes under-relaxation and the curvature
  stop, and concludes the action-density limiter "has minimal negative influence on stationary model
  results".
- **So SWAN deliberately accepts up to 0.5–1 % of wet points unconverged.** That is the accepted norm.
- Practitioners loosen it for large meshes. In SWAN+ADCIRC hurricane work, Dietrich used `NPNTS=95
  NONSTAT MXITNS=20` ("convergence at 95 % of mesh vertices or within 20 iterations per time step,
  whichever comes first") [opened, CCHT blog 2010].

**Convergence-enhancing measures** [opened, swantech nodes 47–48].
- The **action-density limiter** caps the change per iteration per bin at ΔN = γ·α_PM/(2σk³c_g), with
  γ = 0.1 (a 10 % Phillips level; Tolman 1992; Hersbach & Janssen 1999; Booij et al. 1999; Ris 1997
  [memory for Ris]).
- The technical manual says the limiter "lacks rigorous theoretical support" (paraphrase). Its activity
  "has been associated with poor convergence behaviour, such as small-amplitude oscillation in
  frequency space".
- **False time stepping / under-relaxation** (Ferziger & Perić 1999): (A + ασI)Nˢ = b + ασNˢ⁻¹, with α
  chosen empirically. "At steady state, the scheme solves AN = b": the converged answer is unchanged.
  The manual gives `alfa` 0.01 as a suggested value, recommended for diffraction runs; the default is
  0.00.
- Short time scales at high frequency are named as "the main stiffness problem". **That is our
  situation exactly** (short-period nodes).

**(b) Limits.**
- SWAN's depth breaking is BJ78 with H_max = γd (γ default 0.73) [memory]. Steepness is handled by the
  whitecapping source term, not by the breaker height.
- SWAN applies the CFL-type limiters on c_θ and c_σ of Dietrich et al. (2013, Ocean Modelling
  70:85–102, doi:10.1016/j.ocemod.2012.11.005 [abstract]). They were introduced because coarse-mesh
  refraction focused energy into non-physical Hs ≥ 150 m [opened, CCHT 2012 post]. They are "not
  required for model stability, but … improve accuracy", and are now superseded by better propagation
  velocities in SWAN.
- **Precedent for us:** a spectral model making 150 m waves was treated as a numerics error. The fix was
  a limiter on the offending term, disclosed as such.

### 4.2 XBeach

- `gammax` = "Maximum ratio wave height to water depth", **default 2.0**, range 0.4–5.0 (the same
  backstop and default as SFINCS-SnapWave v2.3.3).
- `gamma` 0.46, the breaker parameter for Baldock/Roelvink.
- Stationary solver: `maxiter` 500 and `maxerror` 0.0005 m ("Maximum wave height error in wave
  stationary iteration").
- Source: XBeach input parameters [opened]. The manual says stationary-mode radiation-stress gradients
  force the flow [opened]. I found no published force smoothing.
- **Reading.** XBeach separates the *physics* (gamma in the breaking dissipation) from a *safety ceiling*
  (gammax on Hrms/h). Ours fails because the ceiling is the only thing acting on short waves, and it
  is depth-only.

### 4.3 SnapWave (paper and code)

- Roelvink et al. (2025) [opened], Sect. 2.4:
  - Four sweeps per iteration.
  - Converged points "are fixed and removed from the loop".
  - Global convergence when the maximum normalised change < crit.
  - "we can set the default crit at a comfortably low value of 10⁻⁵".
  - It "generally converges within 4–6 iterations".
  - **No maximum iteration count is given, and the paper does not say what happens if the solution
    fails to converge.**
- Breaking: Baldock et al. (1998), Eq. 8, with **H_max = 0.88/k·tanh(γkh/0.88)** (Eq. 9, BJ78's Eq. 12),
  γ default 0.75 (0.70 and 0.80 in tests).
- Wind growth is excluded (§0.1).
- **So the published SnapWave physics HAS a steepness-aware breaker height. The SFINCS implementation
  replaced it with γh ("for now … TBD").**

### 4.4 WAVEWATCH III

- **Breaking.** `w3sdb1md.F90` [opened] implements BJ78 with two branches: "1.a.1 Simple limit"
  `HM = SDBC2·DEPTH` (`FDONLY`) and "1.a.2 **Miche style criterion**"
  `HM = SDBC2/WNMEAN·TANH(WNMEAN·DEPTH)`. γ (`SDBC2`, namelist `BJGAM`) defaults to 0.73.
- **Limiter.** `w3srcemd.F90` §6.b [opened] has "Limiter for shallow water or Miche style criterion",
  compiled with switch `!/MLIM` ("Miche style limiter for shallow water and steepness"):
  `HM = FHMAX·tanh(k·d)/k; EM = HM²/16; if EMEAN > EM: SPEC = SPEC/EMEAN·EM`.
  - It rescales the whole spectrum so that Hm0 ≤ HM.
  - It is applied at the end of each global step.
  - `FHMAX = max(0.01, FMICHE)`, default 1.6 (`w3gridmd.F90` [opened]).
- **This is the closest established analogue of what we need.** It is a hard energy ceiling that is
  depth-limited in shallow water and steepness-limited in deep water. A third-generation operational
  model ships it as a documented switch.

### 4.5 STWAVE, TOMAWAC

**Not verified in this session.** STWAVE's depth-limited breaking is commonly described as a Miche-type
cap on Hm0 (Smith et al. 2001, ERDC/CHL SR-01-1 [memory]). TOMAWAC offers BJ78 among its breaking
options [memory]. Do not cite either without opening the manuals.

### 4.6 Coupled wave → circulation forcing

- **SWAN+ADCIRC** (Dietrich et al. 2011, Coastal Eng. 58:45–65, doi:10.1016/j.coastaleng.2010.08.001
  [memory]) passes radiation-stress gradients. Its documented safeguards are SWAN's (convergence
  fraction, MXITNS, c_θ/c_σ limiters) [opened, CCHT posts]. I found no documented cap on the force
  itself.
- **SFINCS.** Dissipation-based force (Dingemans et al. 1987) with a hardcoded momentum cap (v2.3.3:
  `fwmax = 0.8·h^1.5/15`; Galibier: `0.25√g ρ γx²/Tp · h^1.5`, i.e. the force of a saturated breaker at
  `gammax`). The developers (#444) now scale the force to the dissipation the solve actually applied.
  They name the radiation-stress gradient as the end state.
- **Delft3D-FLOW/WAVE.** Dissipation-based forcing (Dingemans) is the documented default [memory]. Not
  checked.

### 4.7 Summary table

| model | stop rule | at the cap | depth limit | steepness limit | numerical limiter |
|---|---|---|---|---|---|
| SWAN | Hs change + curvature at ≥ 99–99.5 % wet points | stops, keeps last iterate | BJ78, γd | whitecapping source | action-density limiter 10 % Phillips; under-relaxation α; c_θ/c_σ CFL limiters |
| XBeach (stat) | maxerror 5×10⁻⁴ m | maxiter 500 | Baldock/Janssen γ | none stated | gammax 2.0 ceiling on Hrms/h |
| SnapWave paper | max change < 10⁻⁵ | not stated | Baldock | **Miche-type H_max (Eq. 9)** | none stated |
| SFINCS-SnapWave v2.3.3 (ours) | max change < 10⁻³ (global eemax) | returns last iterate | Baldock with γh, sink saturates at γh | **none** | gammax 2.0 on Hrms/h; momentum cap |
| SFINCS main | error < crit or %ok > 99 | returns last iterate | Baldock γh, exponent 2 | **none** (Miche line commented out) | relax 0.25; gammax 999 (off); #444 force consistency |
| WW3 | (time-stepping model) | – | BJ78, γd or Miche | **MLIM Miche-style ceiling** | dynamic step / limiter |

---

## 5. Which fixes a reviewer would accept, and how to disclose each

Each fix is classed as **PHYSICS** (part of the model's stated equations, described in the methods as
physics) or **SAFEGUARD** (a stability or numerics device, disclosed in the numerics paragraph with how
often it acted).

| rank | fix | class | does it remove the spikes? | precedent | how to state it |
|---|---|---|---|---|---|
| **1** | **Miche-type breaker height for short waves**: `Hmx = 0.88/k·tanh(γkh/0.88)` in `compute_celerities` and at initialisation, and Baldock on the *uncapped* H (no `min(H, γh)`) | **PHYSICS** | **Yes, at the root.** At T 1.3 s Hmx = 0.37 m and D/E becomes large, so short waves cannot grow (`CODE.md` §5). Identical to γh where kh < ~0.3 (surf zone). Up to ~20 % lower Hmx at kh ≈ 1 (swell in 20–30 m), where H/Hmx is small and Baldock negligible. | BJ78 Eq. 12 [opened]; **SnapWave's own Eq. 9** (Roelvink et al. 2025) [opened]; WW3 Miche branch [opened]; already used for IG in this engine | "Breaking follows Baldock et al. (1998) with the H_max of Battjes and Janssen (1978), as in Roelvink et al. (2025)." Add one clause that this restores the published formulation in place of the engine's depth-only default. |
| **2** | **Miche-type energy ceiling** replacing the depth-only clip: Hrms ≤ 0.88/k·tanh(γx·kh/0.88). With γx = 2 the shallow-water clip is unchanged (2h) and deep water gets 0.14 L. Alternatively E ≤ ρg·Hmx²/8. | **SAFEGUARD** with a physical basis | Bounds any residual or unconverged state to physical heights; the force at a capped short wave is ≈ 0 (no depth breaking at H ≪ γh). With γx = 2 it changes **nothing** in shallow water. | WW3 `MLIM` [opened]; XBeach `gammax` [opened]; SnapWave `gammax` | "Spectral energy is bounded at each sweep by a Miche-type limit (cf. WAVEWATCH III's MLIM), active at [M] node-hours, all with Tp < 2 s." |
| **3** | **Under-relaxation** of D/E (and D/A), factor 0.25 | **SAFEGUARD** (numerics, does not change the converged solution) | Removes the period-2 cycle (`CODE.md`: 62.7/16.3 m → 24.9 m in the scalar model) **but converges to the unphysical branch on its own**. Needs fix 1. | SWAN false time stepping (Ferziger & Perić; Zijlema & vdW 2005) [opened]; **upstream SFINCS default since v2.4.0** | "The dissipation term is under-relaxed (factor 0.25) between sweeps, as in SFINCS v2.4+; this affects convergence, not the converged solution." |
| 3b | `snapwave_dt` (pseudo time step, default 36,000 s) lowered to O(10–100 s): false time stepping on the whole update, **input-only, no rebuild** | **SAFEGUARD** | Untested. It adds 1/dt to the diagonal and ee_old/dt to the RHS, so a fixed point is unchanged. It damps the oscillation when 1/dt is comparable to cg/ds (short-wave cg/ds ≈ 0.02–0.05 s⁻¹ on 25–50 m faces). Slows convergence elsewhere. Same caveat as 3. | SWAN `alfa` [opened] | As 3. Test on the 6 h cut first. |
| **4** | **Force from the dissipation actually applied** (port upstream #444) | **SAFEGUARD / consistency** | Removes force spikes at unconverged nodes, not the heights. Converged spike calls keep their force. | SFINCS #444 [opened] | "The wave force uses the breaking dissipation applied in the solved energy balance (cf. SFINCS PR #444)." |
| 5 | **Warm start**: keep the previous hour's σ (and ee) as the initial guess; Tpini only on call 1 | **SAFEGUARD** (numerics) | Removes the cold start at the floor and saves iterations. It carries a spike forward if one forms, so use it only with 1–3. | Upstream keeps ee across calls (σ still reset); #469 lists "warm start" as a next step; FINDINGS §44 (g) "initial-guess remap" | One clause in numerics. |
| 6 | Depth-only Hm0 cap (Hm0 ≤ γh, or `snapwave_gammax` 0.6 as in standalone SnapWave) | PHYSICS-looking, but **insufficient** | **No.** The Narrows spikes are at Hrms/h 0.37–0.56, below any common γ. At T 1.1 s even a 0.6 h cap leaves 6 m waves and a force ≈ 2.7×10⁴ N/m², still above the momentum cap. | – | Do not present as the fix. It is a reasonable extra backstop (0.6 is the standalone default). |
| 7 | **Keep the previous converged field** at nodes or calls that end at the cap | **SAFEGUARD** | **Partly.** It misses spikes in converged calls (h 17, 21, 26). At the storm peak (h 42–49 capped consecutively, FINDINGS §44) it would freeze the field for 8 h through the peak. | None found in SWAN, XBeach, SnapWave or WW3. All return the last iterate and report. | Only as a last resort, with the count of frozen node-hours. |
| 8 | **Raise the period floor** (`snapwave_sigmax`) / limit wind input at short periods | **Not defensible as physics** | No: it relocates the blow-ups (FINDINGS §44 (g)), and a 3 s floor is still inside the unstable window (`CODE.md` §2). Periods of 1.1–1.6 s are physically plausible (§2.3). | – | Avoid. A reviewer can show the floor is unphysical. |
| 9 | Move to upstream `main` / the "stable SnapWave" branch | engine era change | Unknown. Upstream has relaxation, no Hk clamp, exponent-2 breaking and #444, but **still no steepness limit** and gammax 999. Draft. | – | Not before the paper. Watch #465. |

**Disclosure rules a reviewer will expect** (from SWAN and SnapWave practice):
1. State the stop rule and the cap (crit, niter, % of points).
2. Report how many calls ended at the cap and where the unconverged nodes were.
3. State any limiter and how often it acted.
4. Do not present a safeguard as physics.

Fixes 1 and 2 together let us say the remaining non-convergence is cosmetic: bounded at physical
heights and with ≈ 0 force. That is the claim we cannot make today.

---

## 6. Recommendation

1. **Patch the engine (one variant, new label):**
   - (a) the Miche-type Hmx in `compute_celerities` and at initialisation;
   - (b) Baldock on the uncapped H;
   - (c) a Miche-type form of the `gammax` clip;
   - (d) D/E under-relaxation 0.25;
   - (e) the #444 force consistency;
   - optionally (f) warm-start σ.

   (a)+(b) are the physics. (c)–(f) are safeguards. `CODE.md` §5 has the pseudo-diff for (a), (b), (d)
   and (e). For (c) replace `gammax*depth(k)` in the two `depthlimfac` lines with
   `0.88/kwav(k)*tanh(gammax*kwav(k)*depth(k)/0.88)`.
2. **Gate it** before any full run:
   - the toy reproducer;
   - a 6 h cut through hours 44–49;
   - the paired open-coast check: HWMs and gauges should not move beyond the waves-on noise band
     (FINDINGS §44), because (a) ≈ γh there;
   - a Lower Bay / Raritan check, where kh ≈ 1–2 and the effect is largest.
3. **In the paper**, use the §1 sentence. Add a numerics sentence for the cap count and limiter activity.
   Add a line that SnapWave wind growth follows the SFINCS v2.3.3 implementation, not yet described
   in the peer-reviewed SnapWave paper.
4. **Upstream.** After the gate, file one Deltares/SFINCS issue: "short-wave Hmx is depth-only (Miche
   line commented out); steep short-period wind sea in sheltered water grows to the gammax clip". Give
   the toy case. It is the piece #463 and #465 do not cover.

---

## 7. References

**Opened in this session**
- Battjes, J.A., Janssen, J.P.F.M. (1978). Energy loss and set-up due to breaking of random waves.
  *Proc. 16th ICCE*, 569–587. doi:10.9753/icce.v16.32. PDF:
  https://icce-ojs-tamu.tdl.org/icce/article/download/3294/2962/14047 (Eqs. 10–12, p. 574).
- Roelvink, D., van Ormondt, M., Reyns, J., van der Lugt, M. (2025). SnapWave: fast, implicit wave
  transformation from offshore to nearshore. *Geosci. Model Dev.* 18, 9469–9495.
  doi:10.5194/gmd-18-9469-2025. https://gmd.copernicus.org/articles/18/9469/2025/ (read to ~98 %).
- SWAN user manual, NUMeric command: https://swanmodel.sourceforge.io/online_doc/swanuse/node29.html
- SWAN scientific/technical documentation: stopping criteria
  https://swanmodel.sourceforge.io/online_doc/swantech/node43.html; limiter and under-relaxation
  …/node47.html, …/node48.html
- Dietrich, J.C. (CCHT, NC State). Swell propagation on fine meshes (2010):
  https://ccht.ccee.ncsu.edu/swell-propagation-on-fine-meshes/ ; Controlling errors with limiters on
  spectral propagation velocities (2012, updated 2016): https://ccht.ccee.ncsu.edu/?p=1026
- XBeach input parameters: https://xbeach.readthedocs.io/en/latest/input_parameters.html ; manual
  https://xbeach.readthedocs.io/en/latest/xbeach_manual.html
- WAVEWATCH III source (NOAA-EMC/WW3 develop): `model/src/w3sdb1md.F90`, `w3srcemd.F90` (§6.b MLIM),
  `w3gridmd.F90` (FMICHE 1.6). https://github.com/NOAA-EMC/WW3
- SFINCS docs: https://sfincs.readthedocs.io/en/latest/parameters.html ,
  https://sfincs.readthedocs.io/en/latest/waves.html ; `docs/developments.rst` (repo).
- GitHub (via API): Deltares/SFINCS issues #152, #193, #274, #331, #362, #375, #399, #469; PRs #275,
  #351, #384, #400, #444, #455, #459, #462, #463, #465, #472; releases v2.3.0, v2.4.0, v2.5.0; commits
  on `source/src/snapwave`; Discussions list. danoroelvink/SnapWave PR #13 and its source.
  Deltares/hydromt_sfincs issue search.
- Source code: SFINCS v2.3.3 (091f531a) `snapwave_solver.f90`, `snapwave_windsource.f90`,
  `sfincs_snapwave.f90`, `sfincs_momentum.f90`; upstream `main` (2026-11-28) same files;
  `danoroelvink/SnapWave` `src/snapwave_solver.f90`, `src/snapwave_input.f90`.

**Abstract, search summary or bibliographic record only**
- Zijlema, M., van der Westhuysen, A.J. (2005). On convergence behaviour and numerical accuracy in
  stationary SWAN simulations of nearshore wind wave spectra. *Coastal Eng.* 52, 237–256.
  doi:10.1016/j.coastaleng.2004.12.006.
- Dietrich, J.C., Zijlema, M., Allier, P.-E., et al. (2013). Limiters for spectral propagation velocities
  in SWAN. *Ocean Modelling* 70, 85–102. doi:10.1016/j.ocemod.2012.11.005.
- Salmon, J.E., Holthuijsen, L.H., Zijlema, M., van Vledder, G.Ph., Pietrzak, J.D. (2015). Scaling
  depth-induced wave-breaking in two-dimensional spectral wave models. *Ocean Modelling* 87, 30–47.
  doi:10.1016/j.ocemod.2014.12.011.
- Ruessink, B.G., Walstra, D.J.R., Southgate, H.N. (2003). Calibration and verification of a parametric
  wave model on barred beaches. *Coastal Eng.* 48, 139–149. (DOI not seen; check
  10.1016/S0378-3839(03)00023-1.)
- Battjes, J.A., Stive, M.J.F. (1985). Calibration and verification of a dissipation model for random
  breaking waves. *J. Geophys. Res.* 90(C5), 9159–9167. doi:10.1029/JC090iC05p09159. (γ–steepness
  formula not verified.)
- Baldock, T.E., Holmes, P., Bunker, S., Van Weert, P. (1998). Cross-shore hydrodynamics within an
  unsaturated surf zone. *Coastal Eng.* 34, 173–196. (DOI not seen; check 10.1016/S0378-3839(98)00017-9.)
- Breugem, W.A., Holthuijsen, L.H. (2007). Generalized shallow water wave growth from Lake George.
  *J. Waterway, Port, Coastal, Ocean Eng.* 133(3), 173–182. doi:10.1061/(ASCE)0733-950X(2007)133:3(173).
- Dingemans, M.W., Radder, A.C., de Vriend, H.J. (1987). Computation of the driving forces of
  wave-induced currents. *Coastal Eng.* 11, 539–563.

**Not opened ([memory]); verify before citing**
- Booij, N., Ris, R.C., Holthuijsen, L.H. (1999). *J. Geophys. Res.* 104(C4), 7649–7666.
  doi:10.1029/98JC02622.
- Ris, R.C. (1997), PhD thesis, TU Delft.
- Hasselmann, K., et al. (1973), JONSWAP, *Dtsch. Hydrogr. Z.* Suppl. A8(12) (fetch laws used in §2.3).
- Young, I.R., Verhagen, L.A. (1996), *Coastal Eng.* 29, 47–78.
- Kahma, K.K., Calkoen, C.J. (1992), *J. Phys. Oceanogr.* 22, 1389–1405.
- Miche, R. (1944), *Annales des Ponts et Chaussées*.
- Thornton, E.B., Guza, R.T. (1983), *J. Geophys. Res.* 88(C10), 5925–5938.
- Nelson, R.C. (1994), *Coastal Eng.* 22, 257–278 (approximate pages).
- Dietrich, J.C., et al. (2011), *Coastal Eng.* 58, 45–65. doi:10.1016/j.coastaleng.2010.08.001.
- Leijnse, T., et al. (2021), *Coastal Eng.* 163, 103796. doi:10.1016/j.coastaleng.2020.103796.
- Smith, J.M., Sherlock, A.R., Resio, D.T. (2001), STWAVE, ERDC/CHL SR-01-1.
- Tolman, H.L. (1992), *J. Phys. Oceanogr.* 22, 1095–1111; Hersbach, H., Janssen, P.A.E.M. (1999),
  *J. Atmos. Oceanic Technol.* 16, 884–892; Ferziger, J.H., Perić, M. (1999), *Computational Methods for
  Fluid Dynamics*.
