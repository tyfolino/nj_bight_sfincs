# Creek tests: cell-size changes and the ×100 viscosity (2026-12-23)
**Why.** The 12-23 audit (`logs/fable_review_2026-12-23/REPORT.md`): SFINCS multiplies its viscosity by `nuviscfac` = 100 (engine default) where the
cell size changes, and our 25 m creek rule, tested sample by sample at 50 m width, switches on and off along the same creek. User 12-23: run the
tests before committing to anything. **Trial runs only: no rule, domain, bed or rebuild file is changed.**

**Runs** (waves off, 28 Oct 00:00 start, run 3's inputs and 2012c bed unless said; scratch `engine_gate/creek_mesh_2026-12-23/`)
| run | mesh | factor | hours | read with |
|---|---|---|---|---|
| run 3 (exists) | frozen | 100 | 72 | reference |
| `frozen_nvf1` | frozen | 1 | 38 | read_creek.py |
| `slope_nvf1` | frozen, slope river bed | 1 | 38 | against `river_slope` (exists, factor 100) |
| `noise6_nvf1` | frozen | 1 | 6, 5-min maps | mesh_buffer `compare.py` against its `base` |
| `creek` | trial: 25 m where the 1 km median width of a named channel < 100 m | 100 | 38 | read_creek.py |
| `creek_nvf1` | trial | 1 | 38 | read_creek.py |

**How it will be read (written before any run started).** Score = fitted M2 range, model / observed, at OBSERVED times only, hours 13-38; plus the
highest level, and J10 (hours 3-6) for noise. The 13 h result (Newport 0.54 -> 0.77 m, Frederica high water 0.36 -> 0.47 m with factor 1) is already known.
1. **Creek mesh helps** if Newport AND Frederica both gain >= 0.10 in the ratio at factor 100, and no other gauge moves > 0.05 further from 1.
2. **The mesh is enough by itself** if `creek` gets at least 3/4 of the gain of `creek_nvf1`. If `creek_nvf1` is clearly better, both are wanted.
3. **Neither is the main cause** if the best run still has both gauges below 0.7: something else damps them (bed, friction, marsh, start-up).
4. **Buffer:** if `noise6_nvf1` has <= 0.2 % noisy water (rebuild's own limit; frozen 0.90, buffer 0.12), the buffer is not needed WITH factor 1. It says
   nothing about factor 100.
5. **Factor 1 is not adoptable** if any gauge with observations gets > 0.05 worse or J10 > 0.05 m, or while the drop at Hackensack HUD002 is unexplained.
   Sandy's peak and waves stay untested whatever comes out.
Frederica is in `CREEK_NOT_RESOLVED_GAUGES`; Newport is the cleaner gauge.

## Results
**Noise (12-23 14:30, `compare_noise.txt`):** noisy water in hours 3-6 on the frozen mesh 0.92 % (factor 100) -> **0.25 %** (factor 1). Rule 4 wanted <= 0.2 %, and
the 100 m buffer gave 0.12 % at factor 100. So factor 1 does not replace the buffer: **the buffer stays.** User 12-23: wary of changing the factor at all
(it touches the whole model); the factor-1 runs are a diagnosis, the mesh is the preferred fix.

**38 h tides with factor 1, on the frozen mesh (12-23 19:00, `read_visc_only.txt`):** M2 range, model / observed, factor 100 -> 1: Newport 0.51 -> 0.65, Frederica 0.45 -> 0.67 (slope bed: 0.48 -> 0.67,
0.36 -> 0.78). But **the Battery goes 0.91 -> 2.39 on both beds**: from about hour 17 its low waters fall to -2.2 m (run 3: -0.2; the 13 h cut ended before it). By rule 5 **factor 1 is not adoptable.**
Why the Battery breaks is not traced. The South Amboy noise of the slope bed (J10 0.263 m) falls to 0.011 with factor 1, so it comes from cell-size changes, not from the depths; whether the
rebuilt mesh (buffer, creek rule) removes it is untested. Reader: needs `NJ_DOMAIN` set.

**Trial creek mesh (65784073, finished 12-23 19:26, both runs complete, not resumed; `read_creek.txt`):** M2 range, model / observed, viscosity factor left at 100:
| gauge | frozen mesh | creek mesh | creek mesh, factor 1 |
|---|---|---|---|
| Christina Newport | 0.51 | **0.67** | 0.69 |
| Murderkill Frederica | 0.45 | **0.75** | 0.75 |
- Rule 1 MET: both gain >= 0.10 (+0.16, +0.30); no other gauge moves > 0.05 further from 1 (largest: Newbold 0.92 -> 0.90).
- Rule 2 MET: the mesh alone gets 8/9 of factor 1's gain at Newport and all of it at Frederica. No change to the engine's physics is needed.
- Rule 3: Frederica passes 0.7, Newport stays just under it even with factor 1, so something else damps part of the Christina (not traced).
- Noise sum J10 1.28 -> 1.19 m; Burlington stays noisy (0.44): that is the waterfront buffer's job, which this mesh does not have.
- Cost: 7,330,235 faces, +64,245 (+0.9 %; the audit's desk estimate was +0.5 %).
- Not tested: creek rule + slope bed + buffer together; Sandy; waves.

**ADOPTED (user 12-23) for the rebuild `nj30`:** `build_refinement_v4.narrow_from(median_n=41)`, called by `rivers_rule.py` with 100 m / 50 m.
Check (65799965, `prodcheck/`): the production script gives this test's band to 0.06 of 243.7 km2 (sampling points start elsewhere on 5 channels) and the same 12.5 m band.
