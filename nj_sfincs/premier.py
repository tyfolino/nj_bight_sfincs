"""THE PREMIER and the domain it stands on — one place, asserted, not remembered.

WHY THIS FILE EXISTS (2026-07-21)
---------------------------------
The tidal phase-lag A/B (``phaselag_battery`` / ``_shblend`` / ``_gtsm``) ran to completion
on SLURM — clean exit, full-length output, no warning anywhere — and was **scientifically
void**, because ``run_experiments.py`` staged it from ``experiments/_template`` while the
adopted premier lives on ``experiments/_template_sealed``. Those are different domains: the
old one still has the Navesink mass leak and a dammed Shark River Inlet.

Nothing caught it. The staging was silent, the solver was happy, and the metrics came back
as plain numbers with no marking to say which planet they were measured on. What finally
exposed it was ``stat``-ing inodes by hand, hours later.

The trap has a sharp edge worth naming: **the open coast is nearly domain-independent.**
``phaselag_battery`` reproduced the premier's Sandy Hook phase lag to within 0.3 min
(16.9 vs 17.2), which looked like proof the harness had staged correctly. It was not. The
estuary — the entire subject of the experiment — was 30% down in tidal range at Shrewsbury
and flat dead at Shark (0.03 m vs 1.35 m). A coastal control cannot validate an interior
experiment, and a control that passes on the wrong domain is worse than no control at all.

So: the premier's identity is defined HERE, checked by fingerprint, and asserted at every
point where an experiment is staged or scored.

WHAT IDENTIFIES THE DOMAIN
--------------------------
Not file size, and not the inode. Both are real signals — every ``sealed_*`` run hard-links
one 253,750,180-byte ``sfincs.nc`` (inode 579215649) while the old template's is
253,681,934 — but a per-experiment forcing override rewrites ``sfincs.nc`` in place, giving
each arm its own inode and breaking the link. Size survives that; identity does not.

What survives everything is the **mesh and the bed**:

    sealed   547,408 faces   1,635 boundary edges   sha256(z, mask)[:16] = 45f4f74ca9a2347d
    OLD      547,267 faces   1,676 boundary edges   sha256(z, mask)[:16] = ffc48087214bb848

The 41 extra boundary edges in the old domain *are* the leak: the free-outflow face hydromt
cut across the Navesink. Verified stable across ``_template_sealed``, ``faber-waves-premier``,
``faber-nowaves`` and ``galibier-waves`` (waves on and off, both engines), and distinct from
``_template`` and all three ``phaselag_*`` arms.

``snapwave_mask`` is deliberately EXCLUDED from the hash — ``add_waves`` rewrites it per wave
config, so folding it in would make no-waves and waves arms of the same domain disagree.

Audit any directory::

    PYTHONPATH=$PWD python -m nj_sfincs.premier experiments/v1_monmouth/faber-waves-premier

⚠️ ``mask_zmin`` IS HALF OF THIS HASH (this repo, 2026-08-13). It therefore lives on
``Domain``, not on ``BaseConfig``: a "boundary-depth arm" that changed it would fail
``assert_sealed_domain`` on its own staged copy. A −10 m and a −15 m boundary are two
registered DOMAINS sharing one ``mesh_key`` — two fingerprints with identical face and
boundary-edge counts differing ONLY in ``sha_z_mask``, which is exactly the trap the
archive's V2/PREMASK pair set. You cannot tell them apart by counting.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import xarray as xr

from nj_sfincs import domain as _domain
from nj_sfincs.config import exp_root

# ---------------------------------------------------------------------------
# The premier
# ---------------------------------------------------------------------------

#: The reference configuration on whatever domain is active. The NAME is the same on
#: every domain because it is the same CONFIGURATION — what changes is the domain it
#: stands on, which is why the fingerprint is checked separately below rather than being
#: inferred from a run's name.
PREMIER_NAME = "naccs-premier"

#: The version a domain's premier carries (CLAUDE.md §6): model 2.0.0 (2012 bed) is
#: ``p4-premier+struct-cohansey-checkvalve+weir-dikes-levees`` on ``nj2w_bed2012``, job 64003605 (2026-11-18); 1.1.0 is
#: ``p4-premier+weir-elizabeth-rahway`` on ``v4_refreeze_swz_v11`` as run, job 63617802 (user 2026-11-09);
#: 1.0.0 is ``p4-premier`` on ``v4_refreeze_swz``, job 63181564 (user 2026-11-01). docs/MODEL.md, CHANGELOG.md.
MODEL_VERSION = "2.0.0"
#: Domains whose premier is not PREMIER_NAME.
PREMIER_ARMS = {
    "v4_refreeze_swz": "p4-premier",
    "v4_refreeze_swz_v11": "p4-premier+weir-elizabeth-rahway",
    # 2.0.1 (Sea Bright seawall weir adopted, user 2026-11-27), 2012 bed: job 64341533's shipping
    # run. The 2.0.0 runs (64003605 / 64003606) were retired 2026-11-29 (OneDrive copies).
    "nj2w_bed2012": "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
    # 2.0.1, 2026 bed (estimated): job 64523107 (+ the North Wildwood bulkhead).
    "nj2w_bed2026": (
        "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright"
    ),
    # 2.1.0 candidates (user 2026-11-30: final beds, water rule A, version 2.1.0, 15-min USGS
    # rivers in the premier); MODEL_VERSION moves to 2.1.0 once these runs are read and adopted.
    "nj2w_bed2012_final": (
        "p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
    ),
    "nj2w_bed2026_final": (
        "p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead"
        "+weir-seabright"
    ),
}


def premier_arm(domain_name: str | None = None) -> str:
    """The reference arm of a domain, default the active one."""
    name = domain_name or _domain.active().name
    return PREMIER_ARMS.get(name, PREMIER_NAME)


TEMPLATE_NAME = "_template_sealed"


def sealed_template() -> Path:
    """The ONLY template new experiments may be staged from, for the ACTIVE domain.

    Domain-scoped (``experiments/<domain>/_template_sealed``) because each domain has its
    own sealed template under the same name — see ``config.exp_root``.
    """
    return exp_root() / TEMPLATE_NAME


@dataclass(frozen=True)
class DomainFingerprint:
    """Identity of the physical domain: the mesh and the bed, nothing else."""

    n_faces: int
    n_boundary_edges: int
    sha_z_mask: str

    def __str__(self) -> str:
        return (
            f"faces={self.n_faces} boundary_edges={self.n_boundary_edges} "
            f"sha(z,mask)={self.sha_z_mask}"
        )


#: v1_monmouth — FROZEN, and here for one job only: proving the validation port against a
#: known answer (docs/STATUS.md). Region fixed at the Navesink leak's root + the Shark
#: eHydro inlet carve.
V1_MONMOUTH = DomainFingerprint(547408, 1635, "45f4f74ca9a2347d")

#: v1_5_raritan at mask_zmin = -10 m. Frozen 2026-08-14 from
#: ``data/frozen_mesh_v1_5_raritan_z10`` (mesh_key ``v1_5_raritan_z10``).
#:
#: ⚠️ ``v1_5_raritan_z15`` will SHARE this mesh_key and differ from this fingerprint ONLY
#: IN THE SHA — identical face and boundary-edge counts, because it is staged from this
#: same mesh by ``scripts/setup_boundary_depth.py``, which re-derives the mask on a copy.
#: You cannot tell the two apart by counting anything.
V1_5_RARITAN_Z10 = DomainFingerprint(696230, 1652, "2a23667dd16e449c")

#: The fingerprint each registered domain MUST have. Keyed by ``domain.Domain.name``, so
#: ``NJ_DOMAIN`` selects both the geography and the identity check in one move and the two
#: cannot drift apart.
#:
#: A domain with no entry here audits "UNRECOGNISED" — an unimplemented feature that reads
#: exactly like a real domain error, and therefore trains you to ignore the one alarm that
#: matters. Register a domain's fingerprint BEFORE running anything on it.
#: v2_barnegat — the archive's v1-plus-Barnegat-lobe domain, ported 2026-08-20 as a
#: FROZEN score-only fixture (its five kept maps had no metrics.csv anywhere; see
#: domain.py). Values verbatim from the archive's premier.py: the post-inlet-repair
#: mask (2026-07-30). ⚠️ The archived ARM directories legitimately carry OTHER
#: fingerprints — the pre-repair mask (below), bed-ehydro arms (a carve moves `z`),
#: and the manahawkin-open bracket — so an audit of those dirs labels rather than
#: matches. Nothing here may be staged or run; `frozen=True` refuses the build.
V2_BARNEGAT = DomainFingerprint(1143357, 2164, "3b1356b9590c59ff")
V2_BARNEGAT_PREMASK = DomainFingerprint(1143357, 2164, "9ccbab0bc7a9fc0d")

#: v3 — the full Jersey shore, Raritan Bay -> Cape May + Delaware Bay wedge. RE-FROZEN
#: 2026-08-31 (job 61095299, hal0121, adopted by `mv`): the 08-26 mesh was missing
#: v1.5's bay-side refinement bands (`bay_fringe`, `shrewsbury_navesink`,
#: `coastal_corridor` — dropped unrecorded from refinement_v3.geojson), so the bay
#: margin ran at 50 m where v1.5 had 25 m and the two domains were NOT comparable
#: there (STATUS 08-31). Bands restored VERBATIM (user). Runs on the 08-26 mesh
#: (fingerprint 3312567/4010/ae28ac5ef3aeb599) are void by that decision.
#: faces 3,412,470 · active 1,764,488 · mask==2 6,836 · outflow 1,961.
#: 🔴 MASK REPAIR 2026-09-22 (same mesh, same counts, the sha is the only tell): 629
#: edge faces outflow → wall — the Staten Island / Brooklyn–Rockaway shore, the Arthur
#: Kill corner and the Raritan River cut (`Domain.mask_overrides`). Open, they drained
#: ~40,000 m³/s at the peak (STATUS 09-21/22). outflow 1,961 → 1,332; active unchanged.
#: Runs on the 08-31 mask are the `mask-drain-edge+…` dirs — the "before" record.
V3_PRE_MASKWALL = DomainFingerprint(3412470, 4108, "5ad01a84978a87f8")
V3 = DomainFingerprint(3412470, 4108, "1596ce1ecc71b374")
#: v4 FROZEN 2026-09-28 (data/frozen_mesh_v4 → scratch; job 61979149, 4 h 39): v3 + Delaware
#: Bay / river to Washington Crossing, the Raritan to Manville, Newark Bay; far banks
#: computed; the drawn water-level line (7 arms); 16 px subgrid. faces 4,881,654 · active
#: 3,974,165 · mask==2 4,482. Mask and z identical to the 09-27 trial build. Then 4 outflow
#: faces at the Elizabeth River crossing walled (3 → 1, the 500 m inflow rule re-applied
#: after that source was re-placed; user-approved, before any run) — the frozen sha
#: 906aaba3ee450bb7 was never staged.
#: 🔴 FLANK WALLS 2026-09-28 (user, after the +0/+2/+3 m gate read; same mesh, same counts,
#: the sha is the only tell): 193 outflow faces → wall — every outflow face within 500 m of
#: a forced line (`Domain.wall_outflow_near_forced_m`: Narrows ×2, Rockaway corner, KvK east,
#: C&D, Henlopen end) and Cape Henlopen's Atlantic side (`wall_henlopen_atlantic`). Open,
#: the flanks drained forced water at every level and the cape drained the +2 / +3 m bay.
#: The gate runs on the earlier mask (experiments/v4/_pre_flankwall/) were deleted 2026-10-11;
#: their rows stay in metrics.csv (reports/cleanup/deletion_manifest_2026-10-11.md).
#: 🔴 DARBY CREEK WALLED 2026-09-29 (user, after the flank-walled gate read; same counts,
#: the sha is the only tell): 5 outflow faces → wall in `wall_darby_creek`, one of them on
#: the creek's CUDEM channel (z_zmin 0.53) — open, it drained the +2 / +3 m water.
V4_PRE_FLANKWALL = DomainFingerprint(4881654, 4388, "231f92a24c972daf")
V4_PRE_DARBY = DomainFingerprint(4881654, 4388, "c5d8c8d7837b8461")
V4 = DomainFingerprint(4881654, 4388, "23ea65f8b81ee1bd")
#: v4_hot / v4_hot_plus STAGED 2026-10-02 (jobs 62158162 / 62158163, setup_boundary_depth.py
#: on data/frozen_mesh_v4 — no rebuild): v4 with its river arms trimmed at today's head of
#: tide (A), or all but the Cohansey and Neshaminy (A+). Same mesh and counts as V4, the sha
#: is the only tell. Active 3,974,165 → 3,963,414 (−10,751) / 3,965,133 (−9,032).
V4_HOT = DomainFingerprint(4881654, 4388, "446d671cd97037ee")
#: 🔴 v4_hot_plus RE-STAGED 2026-10-05 (job 62265873; user chose A+ the same day): the Maurice
#: cut moved from the spliced line at lat 39.403 (~100 m INTO Union Lake, 61 faces of fake-pit
#: bed) onto the dam crest, wall box `_V4_HOT_PLUS_RECUT`, the Maurice inflow 53 m below the
#: spillway. Active 3,965,133 → 3,965,068. Runs on the old mask (`_pre_damcrest/`) deleted 2026-10-11;
#: rows in metrics.csv.
V4_HOT_PLUS_PRE_DAMCREST = DomainFingerprint(4881654, 4388, "207ae7f7f0b805ae")
V4_HOT_PLUS = DomainFingerprint(4881654, 4388, "e5e9d8668fe29292")
#: v4_hot_plus_walls STAGED 2026-10-05 (job 62280421, setup_boundary_depth.py; run B): A+ with
#: the 10-05 edge audit's 11 leak walls (A1–A6, B1–B5; 47 outflow faces → active) and the
#: Cape Henlopen gap B6 closed. Same mesh and counts; active 3,965,068 (as A+).
V4_HOT_PLUS_WALLS = DomainFingerprint(4881654, 4388, "77b5eda1fcd51cf6")
#: v4_refreeze — THE re-frozen v4 (user 2026-10-06): v4_hot_plus_walls + the Lewes ring edit
#: (the edge ~250 m east onto the Lewes–Rehoboth Canal's east bank; wall_henlopen_atlantic
#: x1 → 493,050). Same mesh and counts, the sha is the only tell. Predicted by the Lewes
#: test staging 62283012 (active 3,965,068 → 3,965,303, +235); CONFIRMED by the template
#: staging 62312113 (same sha, active 3,965,303, 61 sources; logs/refreeze_2026-10-06/v4_refreeze/).
V4_REFREEZE = DomainFingerprint(4881654, 4388, "378014e154b4ff41")
#: v4_refreeze_swz STAGED 2026-10-28 (scripts/setup_face_z.py, user; FINDINGS §63): v4_refreeze
#: with the mesh's face z = the Phase 4 bed's subgrid mean ground on 3,936,632 active faces
#: (28,671 on hydromt's −20 m volume floor kept), so SnapWave sees the bed the flow uses.
#: Same mesh, mask and counts — the sha is the only tell.
V4_REFREEZE_SWZ = DomainFingerprint(4881654, 4388, "90cc7468614a5814")
#: v4_refreeze_swz_wk0 / _wk165 STAGED 2026-10-29 (setup_face_z.py, user): face z from each
#: Wreck Pond breach bed, so SnapWave sees the breach. Against v4_refreeze_swz face z differs
#: on 202 / 174 faces, all at Mantoloking (40.04–40.05 N) and Wreck Pond (40.14 N).
V4_REFREEZE_SWZ_WK0 = DomainFingerprint(4881654, 4388, "9c525ca93e9ede73")
V4_REFREEZE_SWZ_WK165 = DomainFingerprint(4881654, 4388, "68286d6ef7c3dd66")
#: v4_refreeze_swz_bare STAGED 2026-10-30 (setup_face_z.py, user): face z from the same bed
#: WITHOUT the building burn, so SnapWave crosses the blocks; the flow keeps them unless an arm
#: drops them. Measures buildings in the waves (FINDINGS §55, §63 (h)).
V4_REFREEZE_SWZ_BARE = DomainFingerprint(4881654, 4388, "aa543d5b17e5ed2c")
#: v4_refreeze_swz_v11 STAGED 2026-11-06 (setup_face_z.py --from v4_refreeze_swz --bed _subgrid_v1_1c;
#: logs/v1_1_premier_2026-11-06/setup_face_z.log): Model v1.1's domain, face z = the v1.1c flow bed's
#: mean ground on 3,936,632 active faces; against v4_refreeze_swz face z differs on 15,746.
V4_REFREEZE_SWZ_V11 = DomainFingerprint(4881654, 4388, "4bc97aae885f0aa4")
#: nj2 FROZEN 2026-11-15 (J2 63919024 pass 1, hal0129, freeze 03:12 → 09:59;
#: logs/nj2_freeze_2026-11-14/fingerprint_nj2.txt): MODEL 2.0's MESH — 1.1.0's domain + the
#: Upper Bay, Kill van Kull, Hudson to 40.860 and the East River to Hell Gate COMPUTED, two
#: short forced cuts (`hudson` 28 cells, `hell_gate` 10) in place of the Narrows / KvK arms.
#: Its own mesh (data/frozen_mesh_nj2, base grid = v4's x0 / y0 / rotation / dx), face z =
#: the 25 m coarse bed. = the J1b probe's `f1_final` (5,181,372 faces). The bed domains
#: `nj2_bed2012` / `nj2_bed2026` (GATE 2) share the mesh and differ only in the sha.
NJ2 = DomainFingerprint(5181372, 4367, "5759f6fa6cca6826")
#: nj2_bed2012 STAGED 2026-11-16 (GATE 2; setup_face_z.py --from nj2 --bed _subgrid_nj2_2012;
#: logs/nj2_freeze_2026-11-14/setup_face_z_nj2_bed2012.log): MODEL 2.0.0, 2012 bed — nj2 with face z =
#: the 2012 bed's subgrid mean ground on 4,273,668 active faces (26,978 on hydromt's −20 m volume
#: floor kept). Same mesh, mask and counts as nj2 — the sha is the only tell.
NJ2_BED2012 = DomainFingerprint(5181372, 4367, "c183d1a5f1d7bef6")
#: nj2w STAGED 2026-11-17: nj2 + the two J3 leak walls (domain._NJ2W_WALLS: Astoria Park 5 faces, E of
#: Millville 6 faces, 3 -> 1). Template = nj2's sealed template with ONLY the mask swapped in from a
#: restage_from_frozen_mesh copy (logs/nj2_freeze_2026-11-14/j3_walls/assemble_nj2w.{py,log}: 11 faces
#: changed, active set unchanged, every other sfincs.nc variable equal bar the template's waves-off
#: snapwave_mask). Same counts as nj2 — the sha is the only tell.
NJ2W = DomainFingerprint(5181372, 4367, "668a7f853d6801e1")
#: nj2w_bed2012 STAGED 2026-11-17 (setup_face_z.py --from nj2w --bed _subgrid_nj2_2012;
#: logs/nj2_freeze_2026-11-14/j3_walls/setup_face_z_nj2w_bed2012.log): MODEL 2.0.0, 2012 bed, walled —
#: = nj2_bed2012 bar the 11 wall faces' mask (same 4,273,668 faces set from the mean ground). The 2.0
#: waves-on runs go here.
NJ2W_BED2012 = DomainFingerprint(5181372, 4367, "0f87265091209585")
#: nj2w_bed2026 STAGED 2026-11-18 (setup_face_z.py --from nj2w --bed _subgrid_nj2_2026;
#: logs/nj2_freeze_2026-11-14/j3_walls/setup_face_z_nj2w_bed2026.log): MODEL 2.0.0, 2026 bed (estimated),
#: walled — the 2026 bed (63997883) cp -al'd into nj2w with sfincs.nc relinked to nj2w's template;
#: 4,274,421 faces set from the mean ground. Same counts as nj2 — the sha is the only tell.
NJ2W_BED2026 = DomainFingerprint(5181372, 4367, "f63e8ff0a984c598")
#: nj2w_oldcut / nj2w_oldcut_bed2012 (2026-11-22, the harbour CSI-dip Experiment 1): nj2w's mesh with Model 1.1.0's
#: ring and forced Narrows / KvK-east lines (Upper Bay, Hudson, East River inactive: 4,211,302 active faces). Both
#: shas PREDICTED in memory, read-only, by logs/csi_dip_design_2026-11-22/probe_fingerprint.py (the staging mask step
#: on data/frozen_mesh_nj2 + setup_face_z.py's arithmetic; the same probe reproduces NJ2W and NJ2W_BED2012 exactly,
#: probe_nj2w_selfcheck.log). The job that STAGES them (exp1_oldcut.slurm) refuses unless they match. Same counts as
#: nj2 — the sha is the only tell. A DIAGNOSTIC domain, never a candidate model.
#: nj2w_bed2012_final / nj2w_bed2026_final (2026-11-30, MODEL 2.0.2 provisional — the paper's final beds, user D1;
#: logs/final_beds_2026-11-30/README.md). Both shas PREDICTED before the job, read-only, with setup_face_z.py's own
#: arithmetic: 2026 on the built _subgrid_nj2_2026_final2 (w3_predict_2026.py; the same code reproduces NJ2W_BED2012 and
#: NJ2W_BED2026 exactly); 2012 on _subgrid_nj2_2012_final3's table predicted block by block with the builder's own code
#: (w2_predict_final3.py: every block holding a face the two new overlays touch re-run, the rest = final2; its
#: self-test re-runs final2 blocks on final2's recipe bit for bit). The job (run_final_beds.slurm) builds, gates and
#: stages them and REFUSES to go on unless setup_face_z.py lands on these. Same counts as nj2 — the sha is the only tell.
NJ2W_BED2012_FINAL = DomainFingerprint(5181372, 4367, "71c9af048f8e2e02")
NJ2W_BED2026_FINAL = DomainFingerprint(5181372, 4367, "9f29b7aa86148b43")
NJ2W_OLDCUT = DomainFingerprint(5181372, 4367, "8a3272c867dfe778")
NJ2W_OLDCUT_BED2012 = DomainFingerprint(5181372, 4367, "40aa415fc26c5140")
#: nj3r FROZEN 2026-12-20 (job 65632349, re-frozen after the R5 per-pixel tidal fix; first freeze 273d8ad32321cb89 from
#: 65626170 superseded the same evening; logs/nj3r_freeze_2026-12-20/README.md): MODEL 3.0's RULE-BUILT MESH — area,
#: forced line, cell sizes and wave area by rule (data/nj3r_design/), face z = the per-cell minimum of the two rule beds
#: (2012-10-29, 2026-12-31) at 25 m, then GMRT. `scripts/freeze_mesh.py --mesh-only` reproduced the audited build
#: (frame_mask_nj3r.py, invariants PASS) bit for bit. No subgrid in the frozen dir: one table set per bed date (S3).
NJ3R = DomainFingerprint(7265990, 4416, "4f914000cb49a7e3")
#: nj3r_bed2012 STAGED 2026-12-20 (scripts/setup_face_z.py --from nj3r --bed _subgrid_nj3r_2012, via
#: logs/nj3r_first_runs_2026-12-20/replay_on_new_mesh.sh): Model 3.0, 2012 bed — nj3r with face z = the 2012 tables' mean
#: ground. Same counts as nj3r; the sha is the only tell.
NJ3R_BED2012 = DomainFingerprint(7265990, 4416, "a4d603333886d454")
#: nj3r_bed2012b STAGED 2026-12-21 (job 65678433, logs/nj3r_bed2012b_2026-12-21/): the 2012 bed rebuilt with rule C-T
#: (bedrules.LIDAR_SURFACE_GAP_M: an eHydro survey > 2 m below R2 lidar wins; opens the Shark River throat the lidar's
#: water surface had paved). Supersedes nj3r_bed2012 for runs. Same counts as nj3r; the sha is the only tell.
NJ3R_BED2012B = DomainFingerprint(7265990, 4416, "21824ed1f864d087")
#: nj3r_bed2012c (logs/nj3r_bed2012c_2026-12-21/): the 2012 bed rebuilt with the fixed chart-depth rule. The sha is
#: written here by that dir's rebuild.slurm from setup_face_z's report; all zeros = not staged yet (every run refuses).
NJ3R_BED2012C = DomainFingerprint(7265990, 4416, "65ebb17060d3cf19")
#: nj30 FROZEN 2026-12-28 (user; logs/nj30_freeze_2026-12-28/README.md): MODEL 3.0's MESH = the 12-24 rebuild
#: (611bceaa94738d01, two identical builds) + the forced line's shore end moved 3 km down the beach from Cape Henlopen
#: (599 mask flags). Face z = the lower of the two rule beds at 25 m; tables come per bed date.
NJ30 = DomainFingerprint(7591091, 4416, "24fc07325316bd57")
#: Sandy run nj30c (65983878) was solved BEFORE this registration on sha 2f497edad49b9b1b: same mask and tables, but 351 of
#: the 498 cells switched on at Cape Henlopen still had the 25 m face z. The engine does not load face z in a subgrid run
#: with waves off (sfincs_domain.f90:1606), so its output stands; a waves-on run needs these values.
NJ30_BED2012 = DomainFingerprint(7591091, 4416, "2459049fb7d07f06")
NJ30_BED2026 = DomainFingerprint(7591091, 4416, "bfaf7e64c26def02")

EXPECTED: dict[str, DomainFingerprint] = {
    "v1_monmouth": V1_MONMOUTH,
    "v1_5_raritan": V1_5_RARITAN_Z10,
    "v2_barnegat": V2_BARNEGAT,
    "v3": V3,
    "v4": V4,
    "v4_hot": V4_HOT,
    "v4_hot_plus": V4_HOT_PLUS,
    "v4_hot_plus_walls": V4_HOT_PLUS_WALLS,
    "v4_refreeze": V4_REFREEZE,
    "v4_refreeze_swz": V4_REFREEZE_SWZ,
    "v4_refreeze_swz_wk0": V4_REFREEZE_SWZ_WK0,
    "v4_refreeze_swz_wk165": V4_REFREEZE_SWZ_WK165,
    "v4_refreeze_swz_bare": V4_REFREEZE_SWZ_BARE,
    "v4_refreeze_swz_v11": V4_REFREEZE_SWZ_V11,
    "nj2": NJ2,
    "nj2_bed2012": NJ2_BED2012,
    "nj2w": NJ2W,
    "nj2w_bed2012": NJ2W_BED2012,
    "nj2w_bed2026": NJ2W_BED2026,
    "nj2w_bed2012_final": NJ2W_BED2012_FINAL,
    "nj2w_bed2026_final": NJ2W_BED2026_FINAL,
    "nj2w_oldcut": NJ2W_OLDCUT,
    "nj2w_oldcut_bed2012": NJ2W_OLDCUT_BED2012,
    "nj3r": NJ3R,
    "nj3r_bed2012": NJ3R_BED2012,
    "nj3r_bed2012b": NJ3R_BED2012B,
    "nj3r_bed2012c": NJ3R_BED2012C,
    "nj30": NJ30,
    "nj30_bed2012": NJ30_BED2012,
    "nj30_bed2026": NJ30_BED2026,
}

KNOWN = {
    V1_MONMOUTH: "v1_monmouth FROZEN (leak fixed, Shark inlet carved) — archive fixture",
    V1_5_RARITAN_Z10: (
        "v1_5_raritan z10 FROZEN 2026-08-14 — boundary out of Raritan Bay "
        "(ocean + Narrows + Arthur Kill mouth), CoNED bed at Ward Point, Raritan discharge"
    ),
    V2_BARNEGAT: (
        "v2_barnegat FROZEN (post inlet-mask repair 2026-07-30) — archive fixture, "
        "score-only"
    ),
    V3: "v3 FROZEN 2026-08-26, NY edge + Raritan cut WALLED 2026-09-22 — full Jersey "
    "shore, NACCS 224-point boundary (sha16 19f53cfd4cb804fb), 4 arms",
    V4: "v4 FROZEN 2026-09-28, RETIRED 2026-10-15 (records in _retired/) — NJ coast + Delaware Bay/river + Raritan + Newark Bay, "
    "drawn water-level line, NACCS 241-point boundary (sha16 4f020321d32076d7)",
    V4_HOT: "v4_hot STAGED 2026-10-02, RETIRED 2026-10-15 (records in _retired/) — v4 with 8 river arms trimmed at today's head of "
    "tide (A, the river-cut memo); same mesh as v4",
    V4_HOT_PLUS_PRE_DAMCREST: (
        "v4_hot_plus as STAGED 2026-10-02, BEFORE the 10-05 dam-crest cut (61 Union Lake "
        "faces inside the ring) — superseded"
    ),
    V4_HOT_PLUS_WALLS: (
        "v4_hot_plus_walls STAGED 2026-10-05 — A+ + the edge audit's leak walls (run B)"
    ),
    V4_REFREEZE: (
        "v4_refreeze STAGED 2026-10-06 — THE re-frozen v4: v4_hot_plus_walls + the Lewes "
        "ring edit; bed _subgrid_refreeze, Keansburg + Overpeck weirs, Overpeck pool start"
    ),
    V4_REFREEZE_SWZ: (
        "v4_refreeze_swz STAGED 2026-10-28 — v4_refreeze with face z = the Phase 4 bed's "
        "subgrid mean ground (SnapWave on the flow's bed, FINDINGS §63)"
    ),
    V4_REFREEZE_SWZ_WK0: (
        "v4_refreeze_swz_wk0 STAGED 2026-10-29 — v4_refreeze_swz with face z from the "
        "Wreck Pond breach bed at 0.0 m (SnapWave sees the breach)"
    ),
    V4_REFREEZE_SWZ_WK165: (
        "v4_refreeze_swz_wk165 STAGED 2026-10-29 — v4_refreeze_swz with face z from the "
        "Wreck Pond breach bed at 1.65 m (SnapWave sees the breach)"
    ),
    V4_REFREEZE_SWZ_BARE: (
        "v4_refreeze_swz_bare STAGED 2026-10-30 — v4_refreeze_swz with face z from the bed "
        "without the building burn (SnapWave on bare ground; flow bed per arm)"
    ),
    V4_REFREEZE_SWZ_V11: (
        "v4_refreeze_swz_v11 STAGED 2026-11-06 — Model v1.1: v4_refreeze_swz with face z from "
        "the v1.1c flow bed (_subgrid_v1_1c)"
    ),
    NJ30: (
        "nj30 FROZEN 2026-12-28 — Model 3.0's mesh: the 12-24 rebuild + the forced line's shore end 3 km down the "
        "beach from Cape Henlopen; face z = the lower of the two rule beds at 25 m; no subgrid"
    ),
    NJ30_BED2012: (
        "nj30_bed2012 — Model 3.0, 2012 bed: nj30 with face z from the 2012 rule tables (_subgrid_nj30_2012)"
    ),
    NJ30_BED2026: (
        "nj30_bed2026 — Model 3.0, December 2026 bed: nj30 with face z from the 2026 rule tables, Long Slip filled"
    ),
    NJ3R_BED2012: (
        "nj3r_bed2012 STAGED 2026-12-20 — Model 3.0, 2012 bed: nj3r with face z from the 2012 rule tables "
        "(_subgrid_nj3r_2012)"
    ),
    NJ3R_BED2012B: (
        "nj3r_bed2012b STAGED 2026-12-21 — Model 3.0, 2012 bed rebuilt with rule C-T (eHydro > 2 m under "
        "lidar wins; Shark River open): face z from _subgrid_nj3r_2012b"
    ),
    NJ3R_BED2012C: (
        "nj3r_bed2012c — Model 3.0, 2012 bed rebuilt with the fixed chart-depth rule (charted soundings, 0.25 m "
        "tolerance): face z from _subgrid_nj3r_2012c"
    ),
    NJ3R: (
        "nj3r FROZEN 2026-12-20 — Model 3.0's rule-built mesh: every input by rule "
        "(data/nj3r_design/), face z = the lower of the two rule beds at 25 m; no subgrid"
    ),
    NJ2: (
        "nj2 FROZEN 2026-11-15 — Model 2.0's mesh: 1.1.0's domain + the Upper Bay, KvK, "
        "Hudson to 40.860 and East River to Hell Gate computed; face z = the coarse 25 m bed"
    ),
    NJ2_BED2012: (
        "nj2_bed2012 STAGED 2026-11-16 — Model 2.0.0, 2012 bed: nj2 with face z from the 2012 "
        "bed (_subgrid_nj2_2012)"
    ),
    NJ2W: (
        "nj2w STAGED 2026-11-17 — Model 2.0 mask: nj2 + the J3 leak walls (Astoria Park, "
        "E of Millville); face z = the coarse 25 m bed"
    ),
    NJ2W_BED2012: (
        "nj2w_bed2012 STAGED 2026-11-17 — Model 2.0.0, 2012 bed, walled: nj2w with face z from "
        "the 2012 bed (_subgrid_nj2_2012)"
    ),
    NJ2W_BED2026: (
        "nj2w_bed2026 STAGED 2026-11-18 — Model 2.0.0, 2026 bed (estimated), walled: nj2w with "
        "face z from the 2026 bed (_subgrid_nj2_2026)"
    ),
    NJ2W_BED2012_FINAL: (
        "nj2w_bed2012_final (2026-11-30, MODEL 2.0.2 provisional) — the paper's 2012 bed: nj2w with face z "
        "from _subgrid_nj2_2012_final3 (final2 + the 2012 water rule + the dune / seawall notch fill)"
    ),
    NJ2W_BED2026_FINAL: (
        "nj2w_bed2026_final (2026-11-30, MODEL 2.0.2 provisional) — the paper's 2026 bed: nj2w with face z "
        "from _subgrid_nj2_2026_final2 (the 11-29 channel paints), NLCD 2025 CN"
    ),
    NJ2W_OLDCUT: (
        "nj2w_oldcut (2026-11-22, DIAGNOSTIC) — nj2w's mesh with Model 1.1.0's ring and forced "
        "Narrows / KvK-east lines; face z = the coarse 25 m bed"
    ),
    NJ2W_OLDCUT_BED2012: (
        "nj2w_oldcut_bed2012 (2026-11-22, DIAGNOSTIC) — nj2w_oldcut with face z from the 2012 "
        "bed (_subgrid_nj2_2012)"
    ),
    V4_HOT_PLUS: "v4_hot_plus RE-STAGED 2026-10-05, RETIRED 2026-10-15 (records in _retired/)"
    " (Maurice cut on the Union Lake dam crest)"
    " — v4_hot but the Cohansey and Neshaminy "
    "keep v4's +3 m reach (A+); same mesh as v4",
    V4_PRE_DARBY: (
        "v4 BEFORE the 2026-09-29 Darby Creek wall (the creek drained the +2 / +3 m "
        "water out at pa_delco_04) — the flank-walled gate runs; superseded"
    ),
    V4_PRE_FLANKWALL: (
        "v4 BEFORE the 2026-09-28 flank walls (forced-line ends + Henlopen Atlantic side "
        "free outflow) — the first +0/+2/+3 m gate runs; superseded, not comparable"
    ),
    V3_PRE_MASKWALL: (
        "v3 BEFORE the 2026-09-22 mask repair (NY edge + Raritan cut drained ~40,000 "
        "m³/s) — the mask-drain-edge+… before-runs; superseded, not comparable"
    ),
    V2_BARNEGAT_PREMASK: (
        "v2_barnegat PRE-repair mask — the 2026-07-26..29 campaign arms; not "
        "comparable to post-repair runs"
    ),
}


# ── BRACKETS: deliberately INADMISSIBLE bounds ───────────────────────────────
# A bracket is a domain built to be WRONG in a known direction, so the true answer can be
# bounded between two runs.
#
# ⚠️ WHY THESE LIVE IN THEIR OWN REGISTRY AND NOT IN ``EXPECTED``.
# Putting a bracket fingerprint in ``EXPECTED`` would make ``assert_sealed_domain`` PASS
# on it under some NJ_DOMAIN. That is precisely the property we must not have. This
# project has already lost a four-day campaign to an inadmissible boundary condition that
# scored WELL (the Barnegat Inlet clamp) — the lesson was that labelling is not enough,
# the guard has to refuse. So a bracket is recognised, named loudly, and REJECTED by the
# sealed-domain check; it is scored only through its own script into its own CSV.
#
# ``BRACKETS`` is EMPTY on a fresh repo, and the tests still assert the empty-set
# property, because the invariant has to be in place before the first bracket exists.


@dataclass(frozen=True)
class Bracket:
    """A deliberately inadmissible domain used to BOUND a quantity, never to model it."""

    name: str
    base_domain: str
    fingerprint: DomainFingerprint
    bound: str  # "upper" | "lower" — which way it is wrong, stated up front
    inadmissible_why: str
    bounds_what: str
    #: A FORCING bracket: the sealed base domain with an inadmissible boundary FORCING
    #: (a wave-setup term on the water level, say). Forcing does not enter
    #: ``sha(z, mask)``, so its fingerprint IS the base domain's — ``fingerprint`` must
    #: equal ``EXPECTED[base_domain]`` (asserted in tests), ``bracket_of`` cannot recognise
    #: it by fingerprint and does not try, and the guards that remain are the ones that
    #: were always load-bearing: the ``BRACKET+`` directory name, ``Experiment.bracket``,
    #: and ``NJ_ALLOW_BRACKET``. A domain bracket keeps ``False`` and a distinct fingerprint.
    forcing_only: bool = False


BRACKETS: dict[str, Bracket] = {
    # 2026-09-09 (STATUS 09-09, plan Track B): waves OFF + Stockdon SETUP added to the
    # 224-point NACCS water level. FINDINGS §22 forbids parametric setup beside SnapWave and
    # §23 says NACCS already carries the setup accumulated seaward of −10 m; raising the
    # −10 m boundary by the surf-zone term lifts the whole shelf, so the Atlantic City pier
    # (matched to 6 mm) reads high by construction. It bounds, from above, how much of the
    # back-bay / HWM low bias a supplied mean level can buy.
    "setup-stockdon": Bracket(
        name="setup-stockdon",
        base_domain="v3",
        fingerprint=V3,
        bound="upper",
        inadmissible_why=(
            "Stockdon surf-zone setup (beta_f 0.03, CORA H0/Tp) is ADDED to the NACCS water "
            "level at the −10 m boundary with SnapWave off: the setup that belongs in the "
            "surf zone is imposed on the whole shelf, on top of the setup NACCS already "
            "carries at that depth (FINDINGS §22/§23)."
        ),
        bounds_what=(
            "the most a supplied mean-level (setup) term can close of the southern back-bay "
            "pre-storm deficit and the open-coast / back-bay HWM low bias"
        ),
        forcing_only=True,
    ),
    # 2026-11-09 (logs/capemay_tests_2026-11-09/): waves OFF + NACCS's own bay-minus-offshore lift (24.84 h mean,
    # >= 0) imposed across the five Cape May County inlet mouths by the engine's wavemaker set-up input (wstfile),
    # Model 1.1.0's domain. NACCS's lift carries the wave setup NACCS makes AND anything else that differs between
    # the two models inside the inlets, and it is imposed whatever this model's own waves would do there.
    "inlet-setup": Bracket(
        name="inlet-setup",
        base_domain="v4_refreeze_swz_v11",
        fingerprint=V4_REFREEZE_SWZ_V11,
        bound="upper",
        inadmissible_why=(
            "the bay-minus-offshore lift of ANOTHER model (NACCS ADCIRC+STWAVE, low-passed 24.84 h, clipped >= 0) "
            "is IMPOSED across each Cape May County inlet mouth (Great Egg, Corson, Townsends, Hereford, Cape May "
            "Inlet) as a wavemaker set-up step, with SnapWave off: a prescribed answer at the inlets, not physics"
        ),
        bounds_what=(
            "how much of the Cape May back-bay low bias (marks, gauges, the county's MOTF miss) a NACCS-sized "
            "mean lift at the inlet mouths can close"
        ),
        forcing_only=True,
    ),
}

#: A run directory whose name starts with this is a bracket. Machine-checkable, and
#: deliberately redundant with ``Experiment.bracket`` — belt and braces, because the whole
#: point is that this cannot be forgotten.
BRACKET_PREFIX = "BRACKET+"


def bracket_of(model_dir: "Path | str") -> "Bracket | None":
    """The Bracket this directory is, or None. Matches on the domain fingerprint."""
    try:
        fp = domain_fingerprint(model_dir)
    except (FileNotFoundError, OSError):
        return None
    for b in BRACKETS.values():
        if b.forcing_only:
            continue  # shares the sealed base fingerprint: recognised by name, not hash
        if b.fingerprint.sha_z_mask != "PENDING" and fp == b.fingerprint:
            return b
    return None


def assert_bracket(model_dir: "Path | str", name: str, context: str = "") -> None:
    """Assert this directory IS the named bracket, and that the caller meant it.

    Requires ``NJ_ALLOW_BRACKET=<name>`` in the environment. That is cheap and it means an
    accidental invocation — a sweep, a copied command line — cannot stage or score a
    bracket by mistake.
    """
    b = BRACKETS.get(name)
    if b is None:
        raise KeyError(f"unknown bracket {name!r}; known: {sorted(BRACKETS)}")
    if os.environ.get("NJ_ALLOW_BRACKET") != name:
        raise RuntimeError(
            f"{context}: refusing to touch bracket {name!r} without "
            f"NJ_ALLOW_BRACKET={name}. A bracket is a deliberately INADMISSIBLE bound, "
            f"not a candidate configuration.\n  {b.inadmissible_why}"
        )
    got = domain_fingerprint(model_dir)
    if b.forcing_only:
        # The mesh/mask must be the SEALED base domain — the bracket is the forcing on it.
        want = EXPECTED[b.base_domain]
        if got != want:
            raise WrongDomainError(
                f"{context}: {model_dir} is not the sealed {b.base_domain!r} domain that "
                f"forcing bracket {name!r} is defined on.\n"
                f"    expected {want}\n    got      {got}"
            )
        return
    if b.fingerprint.sha_z_mask != "PENDING" and got != b.fingerprint:
        raise WrongDomainError(
            f"{context}: {model_dir} is not bracket {name!r}.\n"
            f"    expected {b.fingerprint}\n    got      {got}"
        )


def expected() -> DomainFingerprint:
    """The fingerprint the ACTIVE domain (``NJ_DOMAIN``) must have."""
    name = _domain.active().name
    if name not in EXPECTED:
        raise KeyError(
            f"domain {name!r} has no sealed fingerprint in premier.EXPECTED. Build its "
            "frozen mesh, compute sha256 over (z, mask) with domain_fingerprint(), and "
            "register it here BEFORE running anything on it — an unregistered domain "
            "cannot be told apart from a corrupted one."
        )
    return EXPECTED[name]


class WrongDomainError(RuntimeError):
    """Raised when a model directory is not on the sealed domain."""


#: How far a written observation point may sit from the coordinate the registry declares.
#: Tight, because these coordinates are HAND-PLACED: several gauges are nudged tens of
#: metres off their published position to land in a channel rather than on the bank
#: beside it. 1 m is "the same point"; anything larger is a different point.
OBS_TOL_M = 1.0


def obs_points_ok(model_dir: Path | str) -> "tuple[bool, list[str]]":
    """Do the written ``sfincs.obs`` points match the domain registry?

    ⚠️ THIS IS A GENERALISED SCAR, not a new idea. The archive hard-coded one comparison
    here — the Shrewsbury gauge, nudged 21 m into the channel so it samples water at
    −4.33 m rather than the +1.46 m bank it started on. The old template still had the
    bank point, and a bank cell that only wets during the storm returns NaN from every
    pre-storm tide and phase metric, silently, on every arm staged from it.

    That is not a Shrewsbury fact, it is a fact about hand-placed observation points, and
    every domain will have some. So it is checked against the registry rather than against
    one remembered coordinate pair.

    Returns ``(ok, problems)``. ``ok`` is True when there is no ``sfincs.obs`` to check —
    absence is a different failure and is not this function's to report.
    """
    obs = Path(model_dir) / "sfincs.obs"
    if not obs.exists():
        return True, []

    from pyproj import Transformer

    dom = _domain.active()
    written: list[tuple[str, float, float]] = []
    for line in obs.read_text().splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        try:
            written.append((parts[2], float(parts[0]), float(parts[1])))
        except ValueError:
            continue

    tf = Transformer.from_crs(4326, dom.epsg, always_xy=True)
    problems = []
    for g in dom.obs_gauges:
        want_x, want_y = tf.transform(g.lon, g.lat)
        hit = [w for w in written if g.name in w[0]]
        if not hit:
            problems.append(f"'{g.name}' is not in sfincs.obs at all")
            continue
        _, gx, gy = hit[0]
        d = float(np.hypot(gx - want_x, gy - want_y))
        if d > OBS_TOL_M:
            problems.append(
                f"'{g.name}' sits {d:.1f} m from its registered position "
                f"(written {gx:.1f},{gy:.1f}; registry {want_x:.1f},{want_y:.1f})"
            )
    return (not problems), problems


def domain_fingerprint(model_dir: Path | str) -> DomainFingerprint:
    """Fingerprint the domain in ``model_dir/sfincs.nc``."""
    path = Path(model_dir) / "sfincs.nc"
    if not path.exists():
        raise FileNotFoundError(f"no sfincs.nc in {model_dir}")
    with xr.open_dataset(path) as ds:
        h = hashlib.sha256()
        for var in ("z", "mask"):  # NOT snapwave_mask — rewritten per wave config
            h.update(var.encode())
            h.update(np.ascontiguousarray(ds[var].values).tobytes())
        return DomainFingerprint(
            int(ds.sizes["mesh2d_nFaces"]),
            int(ds.sizes["mesh2d_nBoundary_edges"]),
            h.hexdigest()[:16],
        )


def is_sealed(model_dir: Path | str) -> bool:
    """True iff ``model_dir`` sits on the ACTIVE domain. False if it has no sfincs.nc."""
    try:
        return domain_fingerprint(model_dir) == expected()
    except FileNotFoundError:
        return False


def assert_sealed_domain(model_dir: Path | str, context: str = "") -> None:
    """Raise unless ``model_dir`` is on the sealed domain for the active NJ_DOMAIN.

    Call this wherever an experiment is staged or scored. A wrong domain is not a degraded
    result — it is a different planet, and its numbers must never reach a table.
    """
    where = f"{context}: " if context else ""
    want = expected()
    dom = _domain.active().name
    got = domain_fingerprint(model_dir)

    # A BRACKET MUST BE REFUSED BY NAME, not merely fail as "some wrong domain". The
    # generic message would send the reader looking for a staging mistake; this one says
    # what the directory actually is and why it can never be a candidate.
    brk = next(
        (
            b
            for b in BRACKETS.values()
            if not b.forcing_only  # shares the sealed fingerprint: refused by NAME below
            and b.fingerprint.sha_z_mask != "PENDING"
            and got == b.fingerprint
        ),
        None,
    )
    # A FORCING bracket carries the sealed fingerprint, so the name is the guard: a run
    # dir called BRACKET+... is never a candidate, whatever its mesh says.
    if brk is None and Path(model_dir).name.startswith(BRACKET_PREFIX):
        bname = Path(model_dir).name[len(BRACKET_PREFIX) :]
        brk = BRACKETS.get(bname) or next(
            (b for b in BRACKETS.values() if b.forcing_only), None
        )
    if brk is not None:
        raise WrongDomainError(
            f"{where}{model_dir} is the INADMISSIBLE BRACKET '{brk.name}' "
            f"({brk.bound} bound), not a sealed domain.\n"
            f"    {brk.inadmissible_why}\n"
            f"    it bounds: {brk.bounds_what}\n"
            "  Score it with scripts/score_bracket.py (retired 2026-10-15, in git history) and NJ_ALLOW_BRACKET set.\n"
            "  It must never enter reports/metrics.csv or sit in a table beside a "
            "candidate arm."
        )

    if got != want:
        raise WrongDomainError(
            f"{where}{model_dir} is NOT on domain '{dom}'.\n"
            f"    expected {want}  <- {KNOWN[want]}\n"
            f"    got      {got}"
            + (f"  <- {KNOWN[got]}" if got in KNOWN else "  <- UNRECOGNISED domain")
            + f"\n  Stage from {TEMPLATE_NAME}, and check NJ_DOMAIN (currently {dom!r})\n"
            "  agrees with the mesh the template was built from.\n"
            "  Results from the wrong domain are void.\n"
            "  NB the OPEN COAST barely moves between domains — a healthy open-coast\n"
            "  number is NOT evidence the domain is right."
        )

    ok, problems = obs_points_ok(model_dir)
    if not ok:
        raise WrongDomainError(
            f"{where}{model_dir} has the sealed domain but STALE observation points:\n"
            + "\n".join(f"    - {p}" for p in problems)
            + "\n  Several of these coordinates are hand-nudged into a channel; a point "
            "that\n  drifts back onto the bank beside it only wets during the storm, so "
            "every\n  pre-storm tide and phase metric silently returns NaN."
        )


def _inp(model_dir: Path, key: str) -> str | None:
    """One value out of sfincs.inp, or None. Local so premier imports nothing heavier."""
    p = Path(model_dir) / "sfincs.inp"
    if not p.is_file():
        return None
    for line in p.read_text().splitlines():
        if "=" in line and line.split("=")[0].strip() == key:
            return line.split("=", 1)[1].strip()
    return None


def output_complete(model_dir: Path | str) -> tuple[bool | None, list[str]]:
    """Does this run's output reach its own configured ``tstop``? ``None`` = no output yet.

    🔴 EVERY OTHER GUARD IN THIS FILE CHECKS *IDENTITY* — that a run is on the domain it
    claims. Nothing checked that a run's output is WHOLE, and on 2026-08-15 that gap cost
    all three v1.5 arms. The `hal*` jobs completed correctly on 08-14; ~25 h later the
    buffered writes of the `halk*` jobs that had died on the same run dirs landed on top
    of them, leaving 12-86% of the window and, on two arms, an all-fill `zsmax`.

    ⚠️ **It reads back completely clean.** The file is a valid netCDF — `time` is an
    unlimited dimension, so a short file is well-formed, not corrupt — and it carries the
    *halk* job's mtime, so it never looks stale next to anything. `sacct` says COMPLETED,
    the solver log says `Closing off SFINCS`, and the run dir still fingerprints. The only
    thing that tells you is the last timestamp against `tstop`.

    Checks the map, the his, and `zsmax`: the max-water-level blocks are written LAST, so
    they are the first thing a truncated run loses, and they are what every flood-extent
    and HWM metric is computed from. An all-fill `zsmax` scores the model bone dry.
    """
    model_dir = Path(model_dir)
    t0, t1 = _inp(model_dir, "tstart"), _inp(model_dir, "tstop")
    if not t0 or not t1:
        return None, []
    from datetime import datetime

    fmt = "%Y%m%d %H%M%S"
    span = (datetime.strptime(t1, fmt) - datetime.strptime(t0, fmt)).total_seconds()
    if span <= 0:
        return None, []
    # SFINCS writes output times in seconds since TREF, not since tstart. They agree only
    # when tref == tstart; a spin-up arm (tstart > tref) ends at `tstop - tref`. A missing
    # tref means tref = tstart.
    tref = _inp(model_dir, "tref") or t0
    end = (datetime.strptime(t1, fmt) - datetime.strptime(tref, fmt)).total_seconds()

    problems: list[str] = []
    seen = False
    for fn, key in (("sfincs_map.nc", "dtmapout"), ("sfincs_his.nc", "dthisout")):
        p = model_dir / fn
        if not p.is_file():
            continue
        seen = True
        step = float(_inp(model_dir, key) or 0) or span
        # decode_times=False: an unwritten `timemax` block holds the raw netCDF float fill
        # and blows up CF time decoding, which would make this guard fail on exactly the
        # runs it exists to catch.
        with xr.open_dataset(p, decode_times=False) as ds:
            if "time" not in ds.variables or ds.sizes.get("time", 0) == 0:
                problems.append(f"{fn}: no time axis")
                continue
            last = float(np.asarray(ds["time"].values).ravel()[-1])
            if last < end - step / 2:
                problems.append(
                    f"{fn}: ends at {last / 3600:.1f} h of {end / 3600:.1f} h "
                    f"since tref ({100 * last / end:.0f}%)"
                )
            if fn == "sfincs_map.nc" and "zsmax" in ds.variables:
                z = np.asarray(ds["zsmax"].values, dtype="float64")
                # -99999 is SFINCS' fill; the attribute is present but decode is off here.
                if not np.isfinite(z).any() or not (z > -9.0e3).any():
                    problems.append(
                        "sfincs_map.nc: zsmax is entirely fill (never written)"
                    )
    if not seen:
        return None, []
    return (not problems), problems


def describe(model_dir: Path | str) -> str:
    """One-line audit of a model directory."""
    ret = Path(model_dir) / ".retired"
    if ret.exists():  # scripts/retire_arm.py moved the keeps here; the bulk is gone
        import json

        try:
            rec = json.loads(ret.read_text())
            when, why = rec.get("retired", "?")[:10], rec.get("reason", "")
        except (OSError, ValueError):
            when, why = "?", "(unreadable .retired)"
        return f"  RET {str(model_dir):44s} retired {when}: {why}"
    try:
        fp = domain_fingerprint(model_dir)
    except FileNotFoundError as e:
        return f"  {str(model_dir):44s} -- {e}"
    label = KNOWN.get(fp, "UNRECOGNISED")
    ok, problems = obs_points_ok(model_dir)
    obs_s = "obs OK" if ok else f"OBS STALE ({len(problems)})"
    whole, gaps = output_complete(model_dir)
    out_s = {None: "no output", True: "output WHOLE"}.get(whole, "OUTPUT TRUNCATED")
    flag = "OK  " if (fp == expected() and ok and whole is not False) else "BAD "
    line = f"  {flag}{str(model_dir):44s} {label:60s} {obs_s}  {out_s}"
    for g in gaps:
        line += f"\n      🔴 {g}"
    return line


def _main(argv: list[str] | None = None) -> int:
    import sys

    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        args = sorted(
            str(p) for p in exp_root().glob("*") if (p / "sfincs.nc").exists()
        )
        args += sorted(str(p) for p in exp_root().glob("_retired/*") if p.is_dir())
    dom = _domain.active().name
    print(f"PREMIER = {premier_arm()}   template = {TEMPLATE_NAME}")
    print(f"NJ_DOMAIN = {dom}")
    print(f"expected domain: {expected()}\n")
    bad = 0
    for a in args:
        line = describe(a)
        bad += line.lstrip().startswith("BAD")
        print(line)
    print(f"\n{len(args) - bad}/{len(args)} on domain '{dom}'")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(_main())
