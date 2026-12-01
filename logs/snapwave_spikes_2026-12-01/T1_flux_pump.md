# T1: are the short-period spikes seeded next to a fast, low-energy upwind node? (2026-12-01)

Data only, no model run. Test T1 of the independent audit
([../fable_audit_2026-12-01/SNAPWAVE_PATCH.md](../fable_audit_2026-12-01/SNAPWAVE_PATCH.md) §5), which asks
whether the audit's hypothesis B1 holds: the upwind inflow `cgprev*eeprev` is a product of two separately
interpolated values, and it CREATES energy where the faster upwind node holds less energy than the slower one
(error `−w1·w2·(cg1−cg2)(e1−e2)`).

- Run: `nj2w_bed2012_final/p4-premier+rain-off+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright`
  (deterministic rain-off 2.1.0), map hours 0, 4, 15, 17, 21, 26, 47.
- Script: [t1_flux_pump.py](t1_flux_pump.py), output [t1_flux_pump.txt](t1_flux_pump.txt) (20 s, 1.3 GB on hal0401).
- Direction: `wavdir` in `sfincs_map.nc` is nautical coming-from (`sfincs_snapwave.f90:594`,
  `modulo(270 − thetam·180/π, 360)`, thetam = Cartesian propagation direction) — the audit is right.
- Spike face = tp < 2 s and hm0 > 2 m. Spike faces are grouped into connected patches; the seed of a patch is
  its up-wave-most face. "Upwind neighbour" = an active face within 1.6 face sizes in the upwind half-plane
  (a 60° cone gives the same picture).
- Fast and EMPTY (the audit's T1 wording) = an upwind neighbour that is unsolved (hm0 < 0.01 m, tp > 6 s: the
  mask-edge / non-inner signature) or a long-period residue (hm0 < 0.3 m, tp > 6 s).
- Fast and LOWER-ENERGY (the general sign condition of the error) = an upwind neighbour with tp > 3× the face's
  tp (cg ratio ≳ 3) and smaller hm0.

## Result

| set (pooled over the 7 hours) | n | fast & EMPTY upwind | fast & LOWER-E upwind |
|---|---|---|---|
| seeds of patches with a face > 10 m | 10 | **4 (40 %)** | **8 (80 %)** |
| all spike seeds | 249 | 12 (4.8 %) | 99 (40 %) |
| control: random deep (> 15 m) non-spike faces | 21,000 | 0.0–0.9 % per hour | ≤ 0.03 % |
| control: short-period (tp < 2 s) faces that do NOT spike (hm0 < 1 m) | 21,000 | 0.1–3.5 % per hour | 0.6–3.4 % (pooled 1.8 %) |

Converse: of deep faces that HAVE a fast-and-empty upwind neighbour, 2.2 % are spike faces (10 of 456),
against 0.15 % of those without (213 of 139,544), so the odds are about 14× higher.

Per hour, for the largest patch's seed:
- **Fast and empty:** yes at h 15, 17 and 26 (the Sandy Hook column: unsolved neighbour, hm0 0.00, tp 12.57 s); one of two at h 47.
- **No fast-and-empty neighbour:** h 21 and h 0.
- **Fast and lower-energy:** present at every seed except one of the two at h 47 and one of the four at h 0.

## Verdict

**T1 does NOT pass the audit's own bar** (≥ ~90 % of the large seeds next to a fast and EMPTY node: 40 %). It
**does not falsify B1 either**:
- The general sign condition (a faster, lower-energy upwind neighbour) sits beside 80 % of the large seeds.
- It sits beside 40 % of all seeds, against ~2 % of short-period faces that do not spike (≈ 20× enrichment).
- The single-column Sandy Hook spikes (h 15–26) sit exactly where the audit predicted, beside an unsolved
  mask-edge node.

Not explained by B1 as stated:
- The many small patches at h 0 and h 47 (131 and 83 patches, seeds at 6–8 m depth): most have no fast
  neighbour in the end state.
- A fast neighbour is not sufficient: 98 % of deep faces that have one do not spike.

Limits of a map snapshot:
- It shows the END state of each hourly call, not the sweep in which a spike formed.
- "Seed = up-wave-most face" is a geometric proxy; a self-sustaining patch can extend upwind of where it started.

So the flux error is a credible contributor, best supported at the mask-edge column spikes, but not shown to be
the only source. **The decisive test is T3** (the spike cut with only `snapwave_nj_fluxform = 1`): spikes gone
with Miche off → B1 is the cause; spikes remain → the cycle story in CODE.md stands, and Miche is closer to the root.
