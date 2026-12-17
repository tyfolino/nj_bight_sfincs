# Model 3.0 (`nj3`) mesh probe, 2026-12-17 (level-4 PLAN step 7)

Grid + mask only (`probe_mesh_size.py`, skip_subgrid) on the `nj3` domain: nj2w's geography + the A12 river band at
level 4 (12.5 m, `data/nj3_design/refinement_nj3.geojson` from `scripts/build_refinement_nj3.py`, md5 658bd906…) + the
frame padded by one level-0 cell on its far side (`Domain.frame_pad_cells = 1`). Job 65440725 (hal0407, 37 min, 13.6 GB
RSS), run from a throwaway tree (worktree `nj_sfincs/` + `scripts/` copied, the rest linked to main; deleted after) because
`nj_sfincs/__init__.py` refuses NJ_ROOT ≠ the package's repo. Output: `/scratch/tpj8/nj3_probe/domain_dryrun.npz`.

| | nj3 | nj2 (frozen) |
|---|---|---|
| faces | **5,322,004** (active 4,438,838) | 5,181,372 |
| 200 / 100 / 50 / 25 m | 921,290 / 254,237 / 2,247,035 / 1,769,674 | 919,643 / 256,108 / 2,240,473 / 1,765,148 |
| 12.5 m | **129,768** (active 129,698) | — |
| water-level BC / outflow faces | 4,450 / 4,288 | (freeze record) |
| free-outflow faces on water | 0 | |

- **Frame fix works:** the 28 active faces on nj2's n = nmax row are now one full cell inside the frame (0 touch nj3's
  edge); none touch either m edge.
- **Nothing else moved:** 19,375 of nj2's faces are absent from nj3 and ALL lie within 291 m of the A12 band (p50 1 m,
  p99 216 m): the parents of the new 12.5 m cells and their 2:1 transition rings. +140.6 k faces net (+2.7 %), as the
  12-01 design said (+138 k).
- Mask stage: inflow walls opened 414 outflow faces around 50 of 61 sources; forced-line end walls 50.

Next (PLAN step 8, after the bed merge script): freeze; diff the frozen-mesh file list vs nj2; weir u/v per bed;
`source_proximity.py`; then the crest-window time-step gate (step 9).
