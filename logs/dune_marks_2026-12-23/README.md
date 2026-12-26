# Are the dunes why 3.0 misses the four Monmouth marks? (2026-12-23)
**Mostly no.** The ground is the same in both beds, and 3.0's cells hold the crest closer to it. The bigger change is the water: its peak on the sea side is 0.12-0.26 m lower in 3.0.

| mark (observed) | lowest pass on the bed's 3 m pixels, 2.1.0 / 3.0 | lowest pass the model's links see, 2.1.0 / 3.0 | sea-side peak, waves on, 2.1.0 / 3.0 |
|---|---|---|---|
| 6121 (4.18) | 3.95 / 3.94 | 3.78 / 3.88 | 4.12 / 3.86 |
| 6122, 6123, 6124 | 3.59 / 3.34 | 3.09-3.11 / 3.09 | 3.96 / 3.84 |

- **6121 is a threshold:** 3.0's water stops 0.02 m below the pass, 2.1.0's stands 0.34 m above it. Of that 0.36 m swing, 0.26 is water and 0.10 the crest.
- **6122-6124:** same pass; 3.0's peak still clears it, by 0.75 m against 0.87 m, so less water goes over.
- Rain hides it: waves on and off give the same highest level at 6121 in 3.0 (3.63 m); with rain off its 13 cells are dry.
- **Corrects** `logs/waves_diag_2026-12-22/README.md` ("4.1-4.5 m against 3.5-3.8 m lowest-pixel bed") and ISSUES_3.0 A2 ("the 25 m dune is 0.6 m higher"): that compared cell beds, not the lowest way through.
- Where the lower water comes from: the long-wave drop at hour 48, `logs/steepness_cap_2026-12-23/`. Not proven yet.

Method: `sills.py` (links' `uv_zmin`, joined from the lowest up until mark and sea connect), `pixel_pass.py` (same on pixels, by bisection), `levels.py` (`zsmax`; sea side = median over cells below 2 m
within 400 m seaward of 3.0's pass, the same place for both models). Limits: weirs are not in `sills.py`; the fixed bed cannot show the dune erosion of the real storm; `pixel_pass.py`'s last line (crest per
cross-shore line) runs through buildings and is not used.
