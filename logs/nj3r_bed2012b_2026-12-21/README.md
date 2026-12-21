# nj3r_bed2012b: the 2012 rule bed rebuilt with rule C-T, and Model 3.0 Sandy run 2 (2026-12-21)

## Why
The first Model 3.0 Sandy run (`nj3r_bed2012`, job 65636670; re-scored `logs/nj3r_rescore_2026-12-21/`) had the
Shark River inlet throat paved shut in its 2012 bed: rule R2 paints USACE NCMP 2010 topobathy lidar on the NHD
ocean polygon, which reaches into the throat; there the lidar returned the WATER SURFACE (flat 0.0 to +0.25 m over a
−6 to −10.8 m channel), and audit fix F2 (12-20) stopped every sounding tier acting where R2 painted, so the 2015
eHydro survey was thrown away. Throat area below 0 m 1.6 m² vs 355 (2.0 bed); tidal range inside 0.28 m vs 1.54 obs
(`logs/shark_river_2026-12-21/README.md`). The only choked throat of 17 (`logs/inlet_throats_2026-12-21/README.md`).

## DECISION (user 2026-12-21)
Options A (federal channel polygons), A′ (channel surveys only), B (eHydro everywhere) rejected as not ideal; C
(deeper-of on water) and D (sea polygon opened at inlet mouths) measured; Fable review
(`logs/shark_rule_review_2026-12-21/REPORT.md`) ranked **C-T** first → **adopted: on R2's lidar, an eHydro survey
more than 2 m below it wins (`bedrules.LIDAR_SURFACE_GAP_M = 2.0`); BlueTopo / ENC stay blocked (F2).** Methods
wording (Fable): "On the open-ocean shoreface the bed is the most recent topobathymetric lidar, except where a USACE
hydrographic survey lies more than 2 m below it; such a gap marks a lidar return from the water surface rather than
the bed (the known failure of green lidar in deep or turbid water), and the survey is used." Estimated (from the
pixel table, not a build): Shark 1.6 → ~369 m²; beach face changed 0.003 km² (2012) / 0.024 (2026); channel edges
0.05 / 0.03 km²; a 0.024 km² strip at the Sandy Hook tip (lidar ~+1 m, survey −13 m) to eye once. User also chose
all three checks (warn, never gate): tide-range ratio (`scripts/tide_range_flags.py`, done), inlet-throat area and
the unpave printout with a flatness column (`scripts/bed_inlet_checks.py`, being written).

## What changes
- Code: `nj_sfincs/bedrules.py` (`LIDAR_SURFACE_GAP_M`, `compose_products`), `tests/test_bedrules.py`
  (`test_soundings_never_act_where_r2_painted` rewritten to the C-T cases). One code path: the 25 m / north-up
  products and the subgrid blocks both call `compose_products`.
- Domain `nj3r_bed2012b` (domain.py, experiments.py arm, premier fingerprint after face z): same mesh, mask and
  counts as nj3r; face z from `experiments/nj3r/_subgrid_nj3r_2012b`. `nj3r_bed2012` stays as run 1's record.
- The MESH does not change: the frozen nj3r mesh was built from the 25 m beds, and the throat is below the
  flood-fill level on both the paved and the fixed bed. (A from-scratch rebuild of the whole chain with C-T should
  reproduce the same mesh; not re-run — a check for the S5 records.)
- 2026 tables rebuilt in place of `_subgrid_nj3r_2026` (old moved to `_subgrid_nj3r_2026_preCT`; no run used them).
- Pre-C-T copies of pass1 / R4 / R5 / R7 products: `/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products/preCT_<date>/`.

## Jobs
- `rebuild.slurm` (65678433): products both dates → S3 2012 (`_subgrid_nj3r_2012b`) → face z (prints the
  fingerprint) + engine weir u/v prediction → S3 2026.
- `run2.slurm`: stage + solve + validate + tide-range flags + paired HWM vs the nj2w twin and vs run 1, and a
  run 2 / run 1 / twin key table. Submit after `NJ3R_BED2012B` is registered:
  `EXPECT_MD5=… SFINCS_BIN=$(cat hpc/production_engine.txt) sbatch --export=ALL logs/nj3r_bed2012b_2026-12-21/run2.slurm`.
