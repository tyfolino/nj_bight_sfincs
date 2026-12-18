# Independent review: `snapwave_gammax` for Model 3.0 (2026-12-18)

Read-only review. Nothing in the model, the docs or the queue was changed; no job was submitted.
Everything here lives in `logs/gammax_review_2026-12-18/`. Diagnostics were written down first, in
`PREREG.md`, before the per-mark tables or the map files were opened.

## Plain-language summary

**What gammax is.** SnapWave (the wave model inside SFINCS) has a physical brake on wave height, called
breaking: the Baldock formula removes energy once waves reach about 0.78 × the water depth. Behind it sits a
hard ceiling, `snapwave_gammax`, that simply deletes any wave energy above `Hrms = gammax × depth`
(in terms of the significant height the model writes out, `hm0 ≤ √2 × gammax × depth`: 2.83 × depth at
gammax 2, 1.41 at 1.0, 0.85 at 0.6).

**Five findings.**

1. **The ceiling binds because the brake in this engine version cannot keep up on a steep shore, not because
   the solver fails to converge.** The engine caps the wave height it feeds to the breaking formula at 0.78 ×
   depth, so the dissipation stops growing exactly when it is needed. With 13 s swell the brake needs about
   25–35 m to act, and the beach loses its depth faster than that. The ceiling binds in the last one to three
   wet faces at the shore (median depth 0.35 m, 96 % under 1 m, 92 % on ground that is normally dry beach), in
   converged hours as much as unconverged ones. It binds at **every** gammax tried: 9,500 faces at 2.0,
   15,700 at 1.0, 18,400 at 0.6. Seaward of those faces the three runs have identical waves, and breaking
   holds hm0/depth at a normal 0.55–0.9.
2. **Gammax 2 and 1.0 push the water almost equally hard.** SFINCS has a second, hard-coded cap on the wave
   force itself, equal to the force of waves at about Hrms = depth. At gammax 2 the shore faces ask for ~4.8×
   that cap and get the cap; at 1.0 they ask for ~1.06× and get the cap. So the "too tall" waves at gammax 2
   are mostly not acting on the water. At gammax 0.6 the force falls to ~0.2× the cap, because energy removed
   by the ceiling produces no push at all, so 0.6 gives plausible wave heights and too little setup (the
   wave-driven rise of the water level at the shore).
3. **The score difference is four marks, and mostly one.** At 159 of 163 high-water marks the three runs
   differ by a centimetre or two; at gammax 1.0 exactly as many marks get better as worse (80 / 80). Mark 6121
   carries 62 % of the gammax-1.0 loss. The project's own table already labels it "runup" (a debris line on a
   lawn across Ocean Ave, Long Branch), and its 1.75 m "drop" is a thin film on one 50 m face switching from
   wet to dry, which changes which pixels the estimator pools. The other three (6122, 6124, 6130) are the
   Monmouth coastal lakes behind the beach, filled by water going over the berm; at two of them the model
   misses by ~1.9 m at every gammax. Only 6124 is a clean case where gammax 2 is right and the others are low.
   Without 6121 the gammax-1.0 penalty is +0.025 m; without the four it is +0.005 m.
4. **Sea Bright cannot pick a gammax.** It shows that 2.7 m waves in 1.1 m of water are not physical, which
   needs no sensor. The "match" at gammax 1.0 is the ceiling times the model's depth on that face; any
   depth error moves it, the sensor sits on a reflecting seawall, loses its troughs, and its bed level is
   not published.
5. **Upstream agrees the brake is the weak part.** Current SFINCS feeds the real wave height to Baldock and
   multiplies the dissipation by (H/Hmax)², with the source comment "only active for steep coastlines, where
   Baldock dissipation can be too low in the surf zone". Our v2.3.3 engine has neither.

**Your concern, answered.** You are right that "tall waves fit Sandy better" is a weak argument, and it is
weaker than it looked: it rests on four marks that a wave-averaged model is not built to match. But gammax 1.0
is not the principled alternative either: its only support is one sensor, and it still leaves 15,700 faces
on the ceiling. No value of gammax makes the ceiling stop mattering.

**Recommendation.** (1) Keep gammax 2 for now, but as a stated numerical safeguard (it is the engine default
and XBeach's default), not as a choice the marks made; fix the wording in FINDINGS §64. (2) Do not publish
`hm0` from the faces where the ceiling acted. (3) Test the real fix: let breaking bind (Baldock on the real
wave height with the cubic form that is already in the engine source), so the ceiling becomes a rarely-used
backstop whose value no longer matters. Two short peak-window runs, then one full storm. (4) For synthetic
and sea-level-rise storms, report a two-value bracket at places where water goes over a beach or berm into a
closed basin: that is where this uncertainty lives. Details and pre-named diagnostics in §5.

---

## 0. Corrections to the brief

- `hm0 ≤ 2√2 · gammax · h` should read **`hm0 ≤ √2 · gammax · h`** (hm0 = √2·Hrms): 2.83 h at gammax 2.
  Every number in the 12-17 logs uses the right factor.
- **PR #497 was merged into the branch `Enh/stable_snapwave_version`, not into `main`** (`gh api
  repos/Deltares/SFINCS/pulls/497`: `merged_at 2026-12-17T13:46:25Z`, `base.ref Enh/stable_snapwave_version`)
  [opened]. `snapwave_gammaxig` is therefore not on `main` yet. `main` head read: `20eb8222`, 2026-12-16.
- The pair CSVs label marks 6122 / 6124 / 6130 `south_coast` / `barnegat_bay`; the protocol table
  (`data/validation_nj2/protocol_2026-11-30/hwm_marks.csv`) has them as `monmouth_coastal_lakes`, which is
  what they are. The "open coast n 23" row in the pair text and the protocol's open-coast list (25) are not
  the same set.

## 1. Why waves sit at the ceiling

### 1.1 Code (engine source as built, `/scratch/tpj8/sfincs-build/src-miche/source/src/`, stock v2.3.3 in these lines) [opened]

- **The breaking sink saturates.** In the sweep, `Hk = min(sqrt(Ek/rhog8), gamma*depth(k))`
  (`snapwave/snapwave_solver.f90:755`; same at `:582`, `:613`), then `baldock(..., Hk, ..., 1, Dwk, Hmx(k))`
  (`:783`) and `DoverE(k) = (Dwk + Dfk + Dvegk)/max(Ek, 1.0e-6)` (`:823`). Baldock option 1 is
  `Dw = 0.28·α·ρg/T · exp(−(Hmax/H)²) · (Hmax² + H²)` (`:1262`). With H held at Hmax = γh, D is fixed at
  `0.28·ρg/T · 2e⁻¹ (γh)²` while E keeps growing, so
  **D/E = (1.65/T) · (γh/H)²**: at H = γh and T = 13 s, 0.127 s⁻¹; at the gammax-2 ceiling, 0.019 s⁻¹.
- **Propagation term for comparison**: `cg/ds` (`:862`, the diagonal `B(itheta)`) = √(g·1 m)/25 m = 0.125 s⁻¹ on a 25 m face in 1 m
  of water. So a just-saturated wave loses about half its energy per face, and one above saturation loses
  less and less. The decay length is `cg·T/1.65` ≈ 25 m at h 1 m, 35 m at h 2 m, for T 13 s. A beach of
  slope 0.04 halves a 1 m depth in ~12 m.
- **The ceiling then deletes the excess without calling it dissipation.**
  `depthlimfac = max(1.0, (sqrt(Ek/rhog8)/(gammax*depth(k)))**2.0)`; `ee(:,k) = ee(:,k)/depthlimfac`
  (`:922-927`, also `:751-763`). That energy never enters `Dw`.
- **The force is recomputed from the clipped height, not from the energy actually removed**: after the
  iterations, `baldock(..., H(k), 2π/sig(k), 1, Dw(k), Hmx(k))`, `F(k) = Dw(k)*kwav(k)/sig(k)/rho/depth(k)`
  (`:1155-1157`), with the real H (up to gammax·h). At a face on the ceiling this gives, in shallow water,
  `F·h = 0.28·√g·C·h^1.5/T` with `C = exp(−γ²/γx²)(γ² + γx²)`: **C = 3.96 at gammax 2, 0.875 at 1.0,
  0.179 at 0.6** (ratios 22 : 4.9 : 1).
- **A second, hard-coded cap sits in the flow solver**: `fwmax = 0.8 * hwet * sqrt(hwet) / 15`,
  `frc = frc + phi * sign(min(abs(fwuv(ip)), fwmax), fwuv(ip))` (`sfincs_momentum.f90:600-602`; the comment
  at `:597` gives its origin, `0.25*sqrt(g)*rhow*gammax**2` over a period of 15 s, i.e. gammax ≈ 1).
  In the same units `fwmax = 0.0533·h^1.5`, against the uncapped 0.267 / 0.059 / 0.012 ·h^1.5 at T 13 s for
  gammax 2 / 1.0 / 0.6. **Predicted ratio to the cap: 5.0 / 1.1 / 0.23.**
- Defaults: `read_real_input(500, 'snapwave_gammax', gammax, 2.0) ! MvO - Changed default gammax from 0.6 to
  2.0` (`sfincs_snapwave.f90:662`).

### 1.2 Data (`clip_census.py` → `out/clip_census_gx2.txt`, `_gx10.txt`, `_gx06.txt`; `transects.py` → `out/transects_h48.txt`)

Faces "at the clip" = wave faces (hm0 > 0.1 m, SnapWave depth > 0.05 m) with hm0/depth ≥ 0.99·√2·gammax.

| run, hour (map index) | SnapWave call | wave faces | at the clip | with hm0 > 1 m | median depth | < 1 m deep | on ground > 0 m NAVD88 | ≤ 1.5 faces from dry | tp > 8 s | \|fw\| / fwmax (p10, p50) |
|---|---|---|---|---|---|---|---|---|---|---|
| gammax 2, 10-29 17:00 (41) | **converged** (it 48) | 2,437,571 | 5,653 (0.23 %) | 2,107 | 0.27 m | 100 % | 43 % | 92 % | 81 % | 3.5, 4.2 |
| gammax 2, 10-30 00:00 (48) | capped | 2,520,879 | 9,489 (0.38 %) | 4,668 | 0.35 m | 96 % | 92 % | 64 % | 85 % | 4.6, **4.8** |
| gammax 2, 10-30 03:00 (51) | **converged** (it 18) | 2,677,401 | 9,651 (0.36 %) | 3,951 | 0.28 m | 96 % | 84 % | 74 % | 86 % | 3.4, 4.0 |
| gammax 1.0, 10-30 00:00 | capped | 2,503,060 | 15,666 (0.63 %) | 5,700 | 0.51 m | 79 % | 85 % | 60 % | 83 % | 1.01, **1.06** |
| gammax 0.6, 10-30 00:00 | capped | 2,517,551 | 18,363 (0.73 %) | 5,016 | 0.64 m | 67 % | 73 % | 55 % | 81 % | 0.21, **0.22** |

Read against the candidates in the brief:

- **Non-convergence: no.** The clip count is the same in converged calls (41, 51) as in the capped peak call
  (48). The iteration cap is a separate problem (the short-period spikes, `logs/snapwave_spikes_2026-12-01/`).
- **The dissipation formulation saturating: yes.** This is the code in 1.1, and the measured force ratios
  4.8 / 1.06 / 0.22 match the predicted 5.0 / 1.1 / 0.23, which confirms both the saturation and that the
  map's `fwx`, `fwy` are the force before the momentum cap.
- **Grid and depth definition: partly.** 91 % of clip faces are 25 m faces; the median depth change to a
  neighbour is 0.038 per metre, i.e. ~1 m across a face whose own depth is 0.35 m. The inner surf zone
  (depth < 3 m) is two or three faces wide (Sea Bright transect below). SnapWave's depth there is
  `zs − mean ground`, 0.5–1.6 m less than `zs − zb` of the map (`zb` = the face's lowest pixel). A single
  depth per face cannot describe a face that is half beach, so the ratio hm0/depth on those faces is not a
  resolved quantity at any gammax.
- **Where it does NOT bind:** seaward of the last 1–3 faces all three runs are identical and Baldock holds
  hm0/depth at 0.55–0.92 (Hrms/h 0.4–0.65), which is the observed range for saturated surf (§4, option b).

Sea Bright transect at 10-30 00:00, x in metres east of the sensor (from `out/transects_h48.txt`):

| x | bed `zb` | SnapWave depth | hm0 gammax 2 / 1.0 / 0.6 | hm0/depth | zs 2 / 1.0 / 0.6 | \|fw\| 2 / 1.0 / 0.6 (N/m²) |
|---|---|---|---|---|---|---|
| +165 | −5.92 | 8.11 | 4.66 / 4.66 / 4.66 | 0.57 | 2.83 / 2.83 / 2.83 | 32 / 32 / 32 |
| +115 | −3.22 | 5.43 | 3.97 / 3.97 / 3.97 | 0.73 | 3.15 / 3.15 / 3.17 | 80 / 80 / 80 |
| +90 | −1.98 | 3.72 | 3.42 / 3.42 / 3.13 | 0.92 / 0.92 / 0.84 | 3.37 / 3.37 / 3.38 | 122 / 122 / 86 |
| +65 | −0.52 | 2.98 | 2.78 / 2.78 / 2.33 | 0.93 / 0.93 / 0.79 | 3.35 / 3.35 / 3.33 | 93 / 93 / 47 |
| +40 | +0.62 | 1.61 / 1.57 / 1.48 | 2.74 / 2.22 / 1.25 | 1.70 / 1.41 / 0.85 | 3.29 / 3.25 / 3.14 | 193 / 120 / 23 |
| +15 | +1.52 | 1.07 / 1.01 / 0.85 | 2.71 / 1.42 / 0.72 | 2.53 / 1.41 / 0.85 | 3.09 / 3.05 / 2.86 | 245 / 62 / 10 |
| −10 | +2.14 | 0 (no waves) | – | – | 3.46 / 3.35 / 3.17 | – |

The two beach faces carry the whole difference. At +15 m the force cap is `1024·0.0533·1.07^1.5` ≈ 60 N/m²:
gammax 2 (245) and 1.0 (62) both deliver ~60; gammax 0.6 delivers 10. The water level differs by 0.04 m
between 2 and 1.0 on the beach, 0.11 m behind the wall, and 0.15–0.29 m at 0.6. `zs` here is one
instant of a run with a wavemaker, so it is not a clean setup profile.

### 1.3 What this means for "too tall"

- The 2.7 m in 1.1 m of water is real model output and not physical. It is confined to faces where the model
  has no resolved depth.
- It mostly does not act on the flow, because of the hard-coded `fwmax`. The effective setup limiter in
  Model 3.0 is that cap (equivalent to Hrms ≈ h at a fixed 15 s period), and gammax ≥ ~1 only decides whether
  it binds.
- Order-of-magnitude check, mine, shallow-water theory: the force a truly saturated bore exerts
  on a slope β is `≈ 0.31·g·γx²·h·β` per unit mass (from d(E·cg)/dx with H = γx·h). For γx 0.6–0.7, β 0.05,
  h 1 m this is 0.055–0.075 m²/s², against `fwmax` 0.053. So the cap is, by accident of its constants, about
  the physical force of saturated surf on a 1:20 beach. That is why gammax 2 "works", and it is a
  compensation, not a mechanism: on a much flatter or steeper shore, or a very different period, the
  agreement need not hold. Treat this paragraph as an estimate, not a result.
- Rough external check of the setup size: Stockdon et al. (2006) [cited] setup = 0.35·β·√(H0·L0). With the
  model's own 13 s swell (L0 ≈ 264 m) and H0 ≈ 5–7 m, that is 0.6–0.75 m at β 0.05. The Sea Bright transect
  shows ~0.3–0.55 m at gammax 2. So gammax 2 is **not** over-supplying setup against that yardstick; if
  anything the model is low at every gammax.

## 2. Is the Sea Bright comparison a fair test?

Source: `logs/wave_sensors_2026-12-17/README.md`, `sea_bright_published.txt` [opened]; SIR 2016-5085 figs 7–8
and OFR 2013-1043 [cited, known only through that log].

**Supports:** the model's hm0 at the wall at gammax 2 is too large. That follows from hm0/depth = 2.5–2.8
alone; the sensor adds that the real number was nearer 1 m than 3 m.

**Does not support choosing gammax 1.0, or any value:**

- At every gammax the faces next to the sensor sit exactly on the ceiling (`gx10_shore.txt`: ratio 1.41 on
  all nine faces; `gx06_shore.txt`: 0.85 on all nine). The model's hm0 there is `√2·gammax × depth`, nothing
  else. "1.15–1.42 m matches 1.16 m" is the statement that the model's mean-ground depth on three faces is
  0.82–1.01 m. The faces at 41–51 m, with 1.4–1.7 m of depth, give 2.0–2.4 m at the same gammax. It is a
  one-point fit of gammax to an unresolved depth.
- The sensor is on a seawall. A vertical wall reflects, so a pressure sensor at the wall records incident plus
  reflected waves (up to twice the incident height). SnapWave has no reflection.
- The sensor goes dry in troughs (lowest recordable 2.74 m NAVD88, with ~0.7–1 m of water over it at the
  crest), which removes troughs and lowers the computed Hs; the published statistics state no depth-attenuation
  correction. One effect raises the reading, two lower it, and their sizes are unknown.
- Measured Tp 5.5–7.1 s against the model's 13 s: trough clipping and bores both put energy at harmonics of
  the swell period, so the measured Tp is not a clean incident period. It does not show the model's period is
  wrong offshore. It does show the two numbers are not the same quantity.
- The sensor's bed elevation is unpublished, so the local depth is unknown to ±0.5 m, the same size as the
  depth itself.

One sensor, one published number: a pointer that the shore-face hm0 is not a hindcast. The raw 2-s files
(currently unreachable) would allow a spectrum and a wet-fraction check, but would not remove the reflection
or depth problems.

## 3. Which marks carry the loss

Estimator: median of wet pixels, 50 m radius, n 163, from `logs/snapwave_gammax_2026-12-17/out/pair_gx10_vs_maskflux_marks.csv`
and `pair_gx06_…` [opened]. Scripts: `loss_by_mark.py` → `out/loss_by_mark.txt`; `marks_local.py` →
`out/marks_local.txt`. Per-mark loss `L = err_A² − err_B²` (A = lower gammax, B = gammax 2).

| | gammax 1.0 vs 2 | gammax 0.6 vs 2 |
|---|---|---|
| share of the net squared loss on HWM 6121 | **62 %** | 44 % |
| share on 6122 + 6124 + 6130 | 33 % | 46 % |
| share on the four | **95 %** | **90 %** |
| ΔRMSE, all 163 | +0.061 [+0.008, +0.138] | +0.097 [+0.027, +0.185] |
| ΔRMSE without 6121 (n 162) | +0.025 [+0.005, +0.042] | +0.058 [+0.016, +0.100] |
| ΔRMSE without the four (n 159) | +0.005 [+0.001, +0.009] | +0.016 [+0.006, +0.027] |
| median \|error\|, all 163 | 0.094 vs 0.092 | 0.104 vs 0.092 |
| marks whose \|error\| shrank / grew | 80 / 80 | 85 / 77 |
| median change in modelled level | −0.006 m | −0.015 m |
| marks moved by > 0.10 m | 8 | 19 |

(CIs here are my own plain bootstrap, B 20,000; the all-163 row reproduces the project's figure.)

The four marks (`out/marks_local.txt`; residuals are model − observed, median, 50 m):

| HWM | where | observed | to the ocean | residual at 2 / 1.0 / 0.6 | what it is |
|---|---|---|---|---|---|
| **6121** | Long Branch, 40.2570, −73.9920; "sidewalk and lawn of front yard"; q 2 | 4.18 m | 345 m | −0.33 / −2.08 / −2.27 | The project's own `note_kind` = **runup**: "debris line on a lawn across Ocean Ave from the beach" (`sandy_hwms_nj2.geojson`, from `metrics.py HWM_MARK_NOTES`). Nine 50 m faces within 75 m. Two of them (bed 3.81, 3.72 m) hold a film at gammax 2 and are dry otherwise; that moves the estimator's median from the 3.8 m faces to a 2.1 m face. No face's water changes by more than 0.36 m. |
| 6122 | Deal Lake area, 40.2320, −74.0087; "concrete sidewalk"; q 2 | 3.14 m | 1,174 m | −1.97 / −2.21 / −2.33 | Coastal lake. Model lake level 1.17 / 0.93 / 0.80 m against a 3.14 m mark: missed by ~2 m at every gammax. The "loss" is squared error on a miss. |
| 6124 | Asbury Park / Ocean Grove, 40.2147, −74.0131; "concrete parking lot"; q 2 | 3.20 m | 1,082 m | **−0.08 / −0.47 / −1.33** | Coastal lake behind the beach. Model lake level 3.12 / 2.66 / 1.80 m, rising over hours 47–52. The one clean case for gammax 2. |
| 6130 | Wreck Pond area, 40.1409, −74.0421; "mowed grass area"; q 2 | 2.74 m | 1,547 m | −1.90 / −2.14 / −2.31 | Coastal lake. Model 0.85 / 0.61 / 0.44 m: missed at every gammax. |

Controls from the same script: ordinary flooded marks move by 0.01–0.03 m at gammax 1.0 and 0.02–0.05 m at
0.6 (6138 Sea Bright −0.01 / −0.02; 6199 LBI −0.02 / −0.05; 6169 Manasquan −0.02 / −0.13).

**Against the pre-registered reading** (`PREREG.md`: ≥ 2/3 of the loss on wave-exposed marks → skill case
weak; ≤ 1/3 → strong): 6121 is wave-exposed by its own metadata; the three lake marks are not, by the rule I
wrote (they are 1.1–1.5 km from the ocean, with no wave wording). That gives **62 % (gammax 1.0) and 44 %
(0.6): "mixed" by the letter of the rule.** I am not moving that line after the fact.

What the rule did not anticipate, and I report as a post-hoc observation: the other three are not sheltered
still-water marks that "want more setup" either. They are closed lakes whose level is the time integral of
flow over a beach berm. A few centimetres of extra setup at an overtopping threshold, held for hours, becomes
0.5–1.3 m of lake level (6124). A wave-averaged model has no swash and no individual-wave overtopping, so it
is not built to get that volume right, and at two of the three it does not at any setting. So:

- The **RMSE case for gammax 2 is weak and fragile**: one runup-flagged mark and a wet/dry flip carry most of
  it, and RMSE squares two existing 2 m misses.
- It is **not zero**: 6124 is real, the bias moves the right way at gammax 2 (−0.046 vs −0.078 / −0.105), and
  gammax 0.6 does lose a measurable 0.016 m even without the four marks, consistent with its missing force
  (§1.1).
- Between gammax 2 and 1.0, on the 159 other marks, there is no difference worth a decision (+0.005 m, inside
  the null-copy spread of ±0.005 quoted in `logs/snapwave_score_2026-12-17/README.md`).

Second pre-registered read (is gammax 2 already above the wave-exposed marks?): no. 6121 is −0.33 m at
gammax 2, and the open-coast bias is negative in every run. Gammax 2 is not over-supplying water.

## 4. Options

Cost basis: one 72 h waves-on run ≈ 2.5 h on 64 threads (production engine). A peak cut (hours ~40–52,
`scripts/engine_gate.py make <run> <dst> --hours H`) is roughly a quarter of that. A resumed or cut waves-on
run is not bit-comparable to the full run (CLAUDE.md), so cuts are compared with a cut twin.

| option | physically defensible? | how it reads in a methods section | synthetic / SLR storms | cost | cheapest discriminating test |
|---|---|---|---|---|---|
| **(a) keep 2, disclose** | As a numerical safeguard, yes: it is the engine's default and XBeach's `gammax` default (`PHYSICS.md` §5 row 2, [opened] there). As physics, no: Hrms = 2h does not occur. | "Wave energy is bounded at Hrms ≤ 2h (the SFINCS v2.3.3 default); the bound acted on 0.2–0.4 % of wave faces, all within three faces of the shoreline and in less than 1 m of water; wave heights on those faces are not reported. The wave force is separately limited in the flow solver." No reference to marks. | A priori (a default, not a fit). The compensation in §1.3 is untested on other slopes and periods. | none | none needed; the census in §1.2 is the disclosure |
| **(b) depth cap 0.6–0.7 (Hrms)** | For the **heights**, yes: saturated inner-surf Hrms/h ≈ 0.42 (Thornton & Guza 1982), 0.3 + 3.2·tanβ (Sallenger & Holman 1985), Hs/h = 0.19 + 1.05·β/kh (Raubenheimer et al. 1996), rising toward the swash (Power et al. 2010) [all cited from memory, not opened: check before the paper]. Standalone SnapWave's old default is 0.6. For the **water levels**, no in this engine: the ceiling deletes energy without a force (measured \|fw\|/fwmax 0.22), so setup is under-supplied. | Reads well for waves. A reviewer who asks where the momentum of the removed energy went has a point. | Biased low at the shore by construction (every basin's bias more negative, §64 c). | none (run exists) | done: `premier_gx06` |
| **(b′) cap 1.0** | No basis. Above every observed saturated ratio, below the default; its support is the Sea Bright fit (§2). | "Chosen to match one sensor" is exactly the tuning sentence to avoid. | – | none | done: `premier_gx10` |
| **(c) Miche-type cap** `0.88/k·tanh(γx·kh/0.88)` | Yes, for steepness in deep water. In the surf zone kh → 0 and it **reduces to γx·h**: it changes nothing at the shore. | Fine, but it answers the short-period spike question (`PHYSICS.md` §5), not this one. | no effect on this issue | engine switch exists (`snapwave_nj_miche`) | not relevant here |
| **(d) make breaking bind** | **Yes, and it is the published physics.** Baldock et al. (1998) with H capped at Hmax under-dissipates where H > Hmax on steep beaches; Janssen & Battjes (2007) and Alsina & Baldock (2007) [cited from memory] give the cubic form. That form is **already in our engine source** as Baldock option 2, `(Hmax³ + H³)/γ/depth` (`snapwave_solver.f90:1265`), but every call hard-codes option 1. Upstream does the equivalent: uncapped H plus `snapwave_baldock_exponent` 2, "Generally, only active for steep coastlines, where Baldock dissipation can be too low in the surf zone" (`main` `snapwave_input.f90:85`) [opened]. With option 2 on the real H, D/E = (2.24/T)·(H/γh): 0.44 s⁻¹ at H = 2h, T 13 s, against cg/ds 0.125, so it binds. The energy removed is then dissipation, and the force is consistent with it. | "Breaking follows Baldock et al. (1998) in the form of Janssen and Battjes (2007). A depth bound Hrms ≤ 2h is kept as a safeguard and acted on N face-hours." One sentence, no tuning. | Best: the limiter is a formula with a period and a slope in it, not a constant. | A small patch on the miche tree: a switch for the Baldock option at `:588`, `:596`, `:783`, `:1155`, with the existing `snapwave_nj_hk_uncapped = 1`. Build, T0 bit-identity with the switch off, two cuts, one full run. A new engine label and a re-baseline. | D1 and D2 in §5 |
| **(e) upstream `main` / stable branch** | Upstream has uncapped H, exponent 2, relaxation, #444. But `main` defaults gammax to 999 (`snapwave_input.f90:72`) and scales the force cap with gammax² (`sfincs_snapwave.f90:634`: `0.25*sqrt(g)*rho*gammax**2/tpmean_bwv`, with a `FIXME - should we limit…`), and FINDINGS §47 found the uncapped engine exploding offshore on this domain. #465 is a draft; #459 (radiation-stress force) is open; #497 is on the branch only. | "SFINCS vX" is the cleanest sentence there is, when it exists. | Unknown until the branch settles. | An engine-era change: weeks, not hours. | not before the paper; watch #465, #459 |
| **(f) bracket with two values** | Honest about a structural uncertainty. But the two values must be chosen a priori: 2 (default) and 0.6 (observed saturated ratio), not 1.0. | "Results at overwash-fed sites are given for both bounds." | Doubles the wave-on runs, or run the second value only for the storms that matter. §3 says where it matters: closed basins behind a beach. Elsewhere the two agree to ~2 cm. | ×2 runs (2.5 h each) | done for Sandy: the three runs exist |
| **(g) do not report shore-face hm0; score lake/runup marks separately** | This is the part that needs no run. | "hm0 is reported where the depth bound did not act." Marks flagged runup or lake-fed are reported in their own row, as the protocol already does for `lake_flag.csv`. | Removes the product a reader could challenge (2.7 m waves on a flooded beach). | a mask in the plotting / product code | none |

Not examined, flagged: every one of these runs has a wavemaker (`wvmfile = sfincs.wvm`). I did not check
where its line sits relative to the clip faces, or whether `wavemaker_gammax` (1.0 on `main`,
`sfincs_input.f90:197` [opened]; our engine's value not checked) interacts with any of this. One look at
`sfincs.wvm` against the clip faces would settle it.

## 5. Recommendation, in order

**Step 1, now, no runs: fix the claim, keep the value.** Leave Model 3.0 at gammax 2, but change what is said
about it (the user edits the docs; this report does not):

- FINDINGS §64 (c) currently reads as "the marks prefer gammax 2". Evidence here supports instead: "gammax 2
  and 1.0 are indistinguishable at 159 of 163 marks (ΔRMSE +0.005); the difference is HWM 6121 (runup-flagged)
  and three coastal-lake marks; gammax 0.6 under-supplies wave force because clipped energy exerts none.
  Gammax 2 is kept as the engine default and a numerical safeguard."
- Add the fact that the flow solver's hard-coded `fwmax` (`sfincs_momentum.f90:600`) is the effective limit
  on wave force at the shore.
- Adopt (g): do not map or quote hm0 where hm0 / SnapWave depth > √2·0.78 (breaking is not in control there).

**Step 2, cheap: test whether breaking can be made to bind (option d).** Diagnostics named before the runs:

| | run | diagnostic (decided now) | what each outcome means |
|---|---|---|---|
| **D0** | cut twin: gammax 2, current 3.0 settings, peak window (hours 40–52) | baseline for the cuts | – |
| **D1** | same cut + `snapwave_nj_hk_uncapped = 1` (no build; the miche-2 engine has it) | number of faces at the clip at 10-30 00:00 (D0 reference: ~9,500 in the full run). **My prediction: it falls by less than half**, because option 1 is still bounded at D/E ≤ 2.24/T. | If it falls by > 90 %, uncapping alone is enough and no patch is needed. If my prediction holds, go to D2. Note the audit's side effect (S2 in `PATCH.md`): friction also sees the larger H. |
| **D2** | same cut + uncapped H + Baldock option 2 (needs the small patch; first prove bit-identity with the switch off, as T0 in `PATCH.md`) | (i) faces at the clip: want < 10 % of D0; (ii) p99 of hm0/depth over wave faces shallower than 3 m: want ≤ ~1.0; (iii) \|fw\|/fwmax at the shore faces: want ≲ 1 without the cap doing the work; (iv) capped calls: no more than D0; (v) hm0 seaward of the 3 m depth line unchanged to a few cm (the validated surf zone must not move). | (i)–(iii) met: the ceiling's value has stopped mattering; go to D3. Not met: (d) does not work on a 25 m grid; fall back to (a) + (f) + (g). |
| **D3** | full 72 h with the D2 settings | p26 protocol, paired against the gammax-2 premier. Read **first** the 159 marks without 6121 / 6122 / 6124 / 6130 (want ΔRMSE inside ±0.01), gauges (n 47) and CSI. Report the four marks in their own row **and do not use them to accept or reject**. Report the Sea Bright faces as a number only. Then re-run D3 at gammax 0.6: if the ceiling no longer matters, the two must agree (want paired ΔRMSE inside ±0.005 on all 163). | The gammax-insensitivity check is the real acceptance test: it is the statement the paper wants to make. |

Cost: D0–D2 are three cuts (well under an hour each on 64 threads; they can share one job per the
few-jobs rule), plus a build. D3 is two full runs, ~5 h. Nothing here is urgent enough to block 3.0: if D2
fails or time is short, 3.0 ships on Step 1 unchanged.

Proposed job (not submitted): one script from `hpc/job_template.slurm`, 64 CPUs, ~120 G, 4 h, that makes the
three cuts with `scripts/engine_gate.py make /scratch/tpj8/engine_gate/snapwave_full72_2026-12-14/premier
<dst> --hours 13` (window start to be set to hour 40), runs D0, D1, D2 one after another with the miche engine
named explicitly, and runs `logs/gammax_review_2026-12-18/clip_census.py <dst> 2.0 <peak index>` on each.

**Step 3, for synthetic and SLR storms: state the uncertainty where it lives (option f, narrowed).** Whatever
Step 2 gives, wave-driven flow over a beach or berm into a closed basin is outside what a wave-averaged model
resolves. For those sites give two bounds (after D3: the two gammax values if they still differ, otherwise
waves-on and waves-off). Everywhere else the Sandy runs say the choice is worth about 2 cm.

**Step 4, later:** revisit upstream when #465 / #459 land in a release. The radiation-stress force (#459) is
the consistent end state, and PR #444's own text says so ("…or compute the wave force from radiation stress
gradients"; "The underlying non-convergence at nearly dry nodes is not addressed here") [opened].

**What I would not do:** lock gammax 1.0 because of Sea Bright; lock 0.6 for "realism" without fixing the
force; or keep citing the 0.061 m RMSE gain as the reason for 2.

## 6. Sources

Opened in this review:
- Engine source `/scratch/tpj8/sfincs-build/src-miche/source/src/snapwave/snapwave_solver.f90` (lines cited
  in §1.1), `sfincs_snapwave.f90:662`, `sfincs_momentum.f90:597-602`.
- Deltares/SFINCS via `gh`: issue #274 and PR #275 (2026-02-06 → 02-11, empty bodies: no reason given);
  PR #444 (merged 2026-11-25); PR #459 (open); PR #465 (open draft); PR #497 (merged 2026-12-17 into
  `Enh/stable_snapwave_version`); `main` (20eb8222) `snapwave_input.f90:72, :85`, `sfincs_input.f90:197`,
  `sfincs_momentum.f90:678-687`, `sfincs_snapwave.f90:634-636`, `snapwave_solver.f90:166-167, 1047-1048`.
  https://github.com/Deltares/SFINCS/pull/444, /pull/459, /pull/465, /pull/497, /issues/274
- Project logs: `logs/snapwave_gammax_2026-12-17/` (README, `out/*`), `logs/snapwave_score_2026-12-17/README.md`,
  `logs/wave_sensors_2026-12-17/README.md`, `logs/snapwave_spikes_2026-12-01/{CODE,PATCH,PHYSICS}.md`,
  `docs/FINDINGS.md` §64 and the "open-beach marks" item.
- Run output: `/scratch/tpj8/engine_gate/snapwave_full72_2026-12-14/{premier,premier_gx10,premier_gx06}`
  (`sfincs_map.nc` slices, `sfincs.log`, `sfincs.inp`).
- Marks: `data/validation_nj2/sandy_hwms_nj2.geojson`, `data/validation_nj2/protocol_2026-11-30/hwm_marks.csv`.

Cited only (not opened here; the literature items are from memory and need checking before they go in a paper):
Roelvink et al. 2025 (SnapWave); Baldock et al. 1998; Janssen & Battjes 2007; Alsina & Baldock 2007;
Thornton & Guza 1982; Sallenger & Holman 1985; Raubenheimer, Guza & Elgar 1996; Power et al. 2010;
Stockdon et al. 2006; USGS SIR 2016-5085 and OFR 2013-1043 (through the 12-17 log); XBeach `gammax` default
(through `PHYSICS.md`); FINDINGS §47 (read as a heading and through `CODE.md` §6, not re-derived).

Limits of this review: one time slice per census (three for gammax 2); transects at six sites, one instant;
the theory numbers in §1.1 and §1.3 are shallow-water estimates; the wavemaker's role was not examined; the
map `fw` being the pre-cap force is inferred from the 4.8 / 1.06 / 0.22 match, not read from the output code.

## Files

`PREREG.md` (diagnostics, written first) · `clip_census.py` → `out/clip_census_gx{2,10,06}.txt` ·
`transects.py` → `out/transects_h48.txt` · `marks_local.py` → `out/marks_local.txt` · `loss_by_mark.py` →
`out/loss_by_mark.txt`.
