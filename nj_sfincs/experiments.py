"""The experiment library, KEYED BY DOMAIN.

WHY THIS IS NOT ONE FLAT DICT
-----------------------------
It used to be. By the end of the previous repo ``EXPERIMENTS`` held ~31 arms in a single
namespace spanning two domains, and ``--experiments all`` meant "every arm ever defined,
whichever domain you happen to be on". On a fresh domain that is not a sweep, it is an
attempt to stage thirty configurations whose forcing files, support-point counts and
templates belong to somewhere else — and the ones that happen to be staged-compatible
would run and write plausible rows.

An arm is a configuration ON A DOMAIN. So the registry says so:
``EXPERIMENTS_BY_DOMAIN[domain][arm]``, and ``experiments()`` returns only the arms
defined for the active one. An arm that has not been thought about for this domain simply
does not exist here, which is the correct answer.

The second thing that changes: **retired arms are not kept.** The old registry carried
every closed question as a live entry with a ⛔ prefix and several hundred words of
retraction, because deleting them would have lost the reasoning. That reasoning belongs in
``docs/FINDINGS.md`` and in git history, not in a dict the sweep driver iterates.

NAMING (see CLAUDE.md §Conventions)
-----------------------------------
The premier plus ``wave-`` / ``tide-`` / ``solver-`` / ``mask-`` / ``bed-`` deltas; a union
is its parents joined by ``+`` in ALPHABETICAL order, so ``tide-*`` precedes ``wave-*``.
A ``BRACKET+`` prefix marks a deliberately inadmissible bound.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from .config import (
    DATA,
    BoundaryPointOffsets,
    CalmForcing,
    ColdStart,
    Experiment,
    WaveConfig,
)
from .domain import active

# ── What the current models inherit ──────────────────────────────────────────
# The registries of v1.5 to v4 (Models 1.x and earlier) were removed 2026-12-28 (user). Every arm of theirs, with its
# description: ``git show 5c86c59:nj_sfincs/experiments.py``. Two of Model 1.1.0's arms live on as the base that every
# 2.x and 3.0 arm is a ``replace`` of, written out in full here.
_WL_1X = dict(waterlevel_geodataset="naccs_sandy_v4", n_waterlevel_support=241)
_WIND = DATA / "wind_v4" / "naccs_blend_p_era5"

#: Model 1.1.0, waves off: NACCS-blend wind with ERA5 pressure, curve number with recovery (cnb, AMC factor 1.5).
_P4_NOWAVES = Experiment(
    name="p4-nowaves",
    waves=WaveConfig(use_waves=False),
    description="Waves-off reference on the v1.1 domain: p4-nowaves on the v1.1c flow bed with the Overpeck dam open (= "
    "this domain's p4-premier without SnapWave).",
    cnb_effective=1.5,
    subgrid_from="_subgrid_v1_1c",
    meteo_from=_WIND,
    weir_from=DATA / "structures_v4" / "sfincs_overpeck_open.weir",
    **_WL_1X,
)
#: Model 1.1.0, waves on: CORA spectra at 69 points, IG in the water through the wavemaker line.
_V11_PREMIER = replace(
    _P4_NOWAVES,
    name="p4-premier+weir-elizabeth-rahway",
    waves=WaveConfig(
        use_waves=True,
        wave_wind=True,
        wave_igwaves=True,
        wavemaker=True,
        wave_n_support=69,
        wave_point_dataset=DATA / "waves_v4" / "cora_waves_v4.nc",
        snapwave_domain="v4_shelf_steps",
        open_coast_max_y=float("inf"),
        wavemaker_line=DATA / "wavemakers_v4" / "v4_wavemaker_5m_mhw_snapbeach.geojson",
        dtwave=3600.0,
        tune_physics=True,
        snapwave_fw=0.01,
        snapwave_niter=200,
    ),
    description="Model 1.1.0's premier: waves + wavemaker, rain, the Overpeck dam open, the Elizabeth and Rahway levees "
    "(logs/walls_elizabeth_rahway_2026-11-05/).",
    weir_from=DATA / "structures_v4" / "sfincs_overpeck_open_elizabeth_rahway_ground.weir",
)

#: Calm (tide-only) arms: start, end of the still-water ones, and the EC2015 boundary files
#: (logs/modern_bed_2026-10-30/tide/README.md).
_CALM_T0 = "20121012 000000"
_STILL_TSTOP = "20121013 000000"
_TIDE_DIR = Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026/derived/tide")


def reference_arm(arm: str, domain_name: str | None = None) -> str | None:
    """The arm a given arm is paired against: its family's premier.

    A ``p4-`` candidate pairs against ``p4-premier`` (``p4-ref`` on a domain without one);
    every other arm against the domain's ``naccs-premier``. ``None`` where that arm is
    not registered.
    """
    arms = EXPERIMENTS_BY_DOMAIN.get(domain_name or active().name, {})
    if "p4-" in arm:
        ref = "p4-premier" if "p4-premier" in arms else "p4-ref"
    else:
        ref = "naccs-premier"
    return ref if ref in arms else None


EXPERIMENTS_BY_DOMAIN: dict[str, dict[str, Experiment]] = {
    "v1_monmouth": {},
    # The MESH domains hold no arms; those live on their bed domains, filled in below.
    "nj2": {},
    "nj3": {},
    "nj3r": {},
    "nj30": {},
    "nj30_bed2026": {},
}


# ── nj2 (Model 2.0) — 2026-11-14 (logs/nj2_freeze_2026-11-14/README.md) ─────────────────────────────
# `nj2` is the MESH domain (building, then frozen): no arms. `nj2_bed2012` = the 2012-bed face-z domain
# (registered at GATE 2, after setup_face_z), where everything runs. Its FIRST runs are the 2.0 DESIGN
# GATE, as v4's were (user / coordinator 11-14): waves-off Sandy at +0 / +2 / +3 m sea level, rain off,
# read with scripts/overflow_check.py … --compare <the +0 run>. 2.0.0 is called final only after the
# gate reads clean; a leak is a mask change (setup_boundary_depth.py, a new sha), not a new mesh.
#: The NACCS support count of data/gtsm/naccs_sandy_nj2.nc: J2 step 4 (63919024, 2026-11-15;
#: logs/nj2_freeze_2026-11-14/naccs_nj2.log "[out] 244 support points"). Set at GATE 2 (11-16).
#: Staging asserts it against hydromt's own selection ([bnd] line) on every arm.
_NJ2_NACCS_SUPPORT: int | None = 244
_NJ2_WL = dict(waterlevel_geodataset="naccs_sandy_nj2", n_waterlevel_support=_NJ2_NACCS_SUPPORT)
_NJ2_BED = "_subgrid_nj2_2012"
#: Model 1.1.0's premier weirs (Overpeck open, Elizabeth / Rahway levees, Keansburg) — the 2.0 default.
_NJ2_WEIR = DATA / "structures_v4" / "sfincs_overpeck_open_elizabeth_rahway_ground.weir"
#: The edges agent's fixed dikes / levees set (Chester redraw) on top of 1.1.0's weirs, + the Cohansey
#: (Bacons Neck) tide gate as a check valve (logs/nj2_edges_2026-11-14/).
_NJ2_WEIR_DIKES = DATA / "nj2_design" / "structures" / "sfincs_overpeck_open_elizabeth_rahway_dikes_levees_cohansey_nj2.weir"
_NJ2_DRN_COHANSEY = DATA / "nj2_design" / "structures" / "cohansey_bacons_neck_gate_checkvalve.drn"
_NJ2_GATE_WHY = (
    "Model 2.0 DESIGN GATE on nj2_bed2012 (2012 bed _subgrid_nj2_2012, the new nj2 mesh: Upper Bay, KvK, "
    "Hudson to 40.860 and East River to Hell Gate computed; forced cuts `hudson` / `hell_gate`): 1.1.0's "
    "p4-nowaves physics (NACCS-blend wind, cnb, the moved inflows) with RAIN OFF (rivers on) and {m:+.0f} m "
    "on the whole water-level boundary (NACCS on the drawn sea line + the two cuts, data/gtsm/"
    "naccs_sandy_nj2.nc, support count declared here) with a connected start at {m:+.0f} m. Reads where "
    "the model's own water reaches the ring edge, the walls and the river cuts (scripts/overflow_check.py "
    "--compare the +0 m run): v4's gate found Darby Creek and Cape Henlopen this way. Extent flagged "
    "extent_admissible=False like every waves-off arm."
)
EXPERIMENTS_BY_DOMAIN["nj2"] = {}
EXPERIMENTS_BY_DOMAIN["nj2_bed2012"] = {
    "p4-nowaves+rain-off+slr-0m+struct-cohansey-checkvalve+weir-dikes-levees": replace(
        _P4_NOWAVES,
        name="p4-nowaves+rain-off+slr-0m+struct-cohansey-checkvalve+weir-dikes-levees",
        description=_NJ2_GATE_WHY.format(m=0)
        + " Carries the edges agent's fixed dikes / levees weir set (Chester redraw) on 1.1.0's weirs + the "
        "Cohansey Bacons Neck gate as a check valve, so both are tested in one run. Read as a PAIRED comparison "
        "against the clean +0 run `p4-nowaves+rain-off+slr-0m` (same forcing, 1.1.0's weirs): every difference "
        "is the dike set + the check valve.",
        rain=False,
        sea_level_offset_m=0.0,
        subgrid_from=_NJ2_BED,
        weir_from=_NJ2_WEIR_DIKES,
        drn_from=_NJ2_DRN_COHANSEY,
        **_NJ2_WL,
    ),
    **{
        f"p4-nowaves+rain-off+slr-{m}m": replace(
            _P4_NOWAVES,
            name=f"p4-nowaves+rain-off+slr-{m}m",
            description=_NJ2_GATE_WHY.format(m=m)
            + (
                " The CLEAN +0 baseline (user 11-14): 1.1.0's premier weirs, the same as +2 / +3, so their "
                "--compare reads the sea level alone; also the 2.0 SMOKE run (first in J3)."
                if m == 0
                else " Looks for leaks through the new Hudson / Hell Gate edges and the ring (--compare the "
                "clean +0). Weirs = 1.1.0's premier file."
            ),
            rain=False,
            sea_level_offset_m=float(m),
            subgrid_from=_NJ2_BED,
            weir_from=_NJ2_WEIR,
            **_NJ2_WL,
        )
        for m in (0, 2, 3)
    },
}

# ── nj2w_bed2012: Model 2.0's first WAVES-ON Sandy runs (drafted 2026-11-16, applied 11-17) ─────────────────
# J3 read 11-17 (logs/nj2_freeze_2026-11-14/README.md §6): one leak, Astoria Park at +2 / +3 m (+ 0.13 m E of
# Millville at +3 m) -> walled (domain.NJ2W, user "wall both"); the 2.0 runs go on the WALLED 2012-bed domain.
# Model 1.1.0 (v4_refreeze_swz_v11 / p4-premier+weir-elizabeth-rahway) moved onto the 2.0 mesh, 2012 bed. FOUR
# fields change, all of them the 2.0 domain itself (logs/nj2_waveson_prep_2026-11-16/README.md):
#   subgrid_from           _subgrid_v1_1c   -> _subgrid_nj2_2012
#   waterlevel_geodataset  naccs_sandy_v4   -> naccs_sandy_nj2;  n_waterlevel_support 241 -> 244
#   waves.wavemaker_line   1.1.0's 10-17 line -> the line REDRAWN on the nj2 2012 bed (user 11-16; ~200 of ~7,930
#                          wavemaker links move: inlet-setback ends at Absecon, Barnegat, Manasquan + Long Branch)
# Weirs: the 2.0 PREMIER carries the dike set + the Cohansey check valve (user 11-17: J3 showed Chester flowing,
# +0.03 m at its source vs +3.41 m dammed by the 11-12 line; logs/nj2_freeze_2026-11-14/j3_dikes_diff.txt).
# `p4-premier` = its 1.1.0-weir twin (registered; pairs out the dike set waves-on).
#: The 2.0.0 wavemaker line (user 11-16): 1.1.0's builder + parameters redrawn on the nj2 2012 bed.
_NJ2_WAVEMAKER_2012 = DATA / "nj2_design" / "structures" / "nj2_wavemaker_2012bed_5m_mhw_snapbeach.geojson"
_NJ2_P4_PREMIER = replace(
    _V11_PREMIER,
    name="p4-premier",
    description="Model 2.0 (nj2w_bed2012: the nj2 mesh + the J3 leak walls, the 2012 bed _subgrid_nj2_2012) "
    "with 1.1.0's weirs: Model 1.1.0 (v4_refreeze_swz_v11 / p4-premier+weir-elizabeth-rahway: waves + wavemaker, "
    "wind, rain + cnb 1.5, 61 rivers) with only the 2.0 domain changed: the nj2 mesh (Upper Bay, KvK, Hudson to "
    "40.860 and East River to Hell Gate computed), its 2012 bed, NACCS at 244 support points (naccs_sandy_nj2), "
    "the wavemaker redrawn on the 2012 bed (user 11-16); SnapWave off over the Upper Bay / Hudson / East River "
    "(user 11-14). The 1.1.0-weir TWIN of the 2.0 premier (which adds the dike set). "
    "logs/nj2_waveson_prep_2026-11-16/README.md.",
    subgrid_from=_NJ2_BED,
    weir_from=_NJ2_WEIR,
    waves=replace(_V11_PREMIER.waves, wavemaker_line=_NJ2_WAVEMAKER_2012),
    **_NJ2_WL,
)
EXPERIMENTS_BY_DOMAIN["nj2w"] = {}
EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"] = {
    "p4-premier": _NJ2_P4_PREMIER,
    "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees": replace(
        _NJ2_P4_PREMIER,
        name="p4-premier+struct-cohansey-checkvalve+weir-dikes-levees",
        description="MODEL 2.0 PREMIER (user 11-17): nj2w_bed2012 p4-premier + the edges agent's fixed dikes / "
        "levees weir set (Chester redraw, Port Penn r1054 gate open) on 1.1.0's weirs + the Cohansey Bacons Neck "
        "tide gate as a check valve (data/nj2_design/structures/; logs/nj2_edges_2026-11-14/). Pairs: "
        "p4-premier (this domain; the dike set alone, waves on); v4_refreeze_swz_v11/p4-premier+weir-elizabeth-"
        "rahway (1.1.0) on the 1.x mark file. Waves-off twin: nj2_bed2012/p4-nowaves+rain-off+slr-0m+struct-"
        "cohansey-checkvalve+weir-dikes-levees (J3; unwalled, dry at the walls at +0).",
        weir_from=_NJ2_WEIR_DIKES,
        drn_from=_NJ2_DRN_COHANSEY,
    ),
}
#: The 2.0 premier's RAIN-OFF twin (user 11-17: run beside it; MOTF maps surge, so rain-off is the cleaner extent
#: comparison). 1.1.0's own rain-off twin is p4-premier+rain-off+weir-elizabeth-rahway (rain=False, nothing else).
EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees"] = replace(
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-premier+struct-cohansey-checkvalve+weir-dikes-levees"],
    name="p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees",
    description="The Model 2.0 premier (nj2w_bed2012, dike set + Cohansey check valve) with RAIN OFF (rivers on), "
    "nothing else changed (user 11-17). Pairs: the premier (the rain effect, waves on); "
    "v4_refreeze_swz_v11/p4-premier+rain-off+weir-elizabeth-rahway (1.1.0's rain-off twin) on the 1.x mark file.",
    rain=False,
)
#: The Hell Gate forcing test (2026-11-18; logs/runs_2_0_followup_2026-11-18/README.md): the 2.0 premier with the
#: NACCS level forced at the `hell_gate` cut lowered by a CONSTANT 0.25 m over the whole series, nothing else.
#: Motivation: East River marks rise toward the cut (+0.26 m at 0.5 km, ~0 in the Upper Bay) and the forced peak
#: there (3.58 m) sits above the nearby observed 3.32 / the Battery's 3.44 (logs/audit_2_0_hwm_2026-11-18/README.md
#: finding 2; the edges memo's "NACCS ~0.2 m high at Hell Gate" 2.1 note). Pair against the premier.
_NJ2_PREMIER_DIKES = EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-premier+struct-cohansey-checkvalve+weir-dikes-levees"]
EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-premier+struct-cohansey-checkvalve+tide-hellgate-m025+weir-dikes-levees"] = (
    replace(
        _NJ2_PREMIER_DIKES,
        name="p4-premier+struct-cohansey-checkvalve+tide-hellgate-m025+weir-dikes-levees",
        description="The Model 2.0 premier (nj2w_bed2012, dike set + Cohansey check valve) with the water level forced "
        "at the `hell_gate` cut lowered by a constant 0.25 m (whole series; the support points the engine reads for "
        "that arm's cells only, Experiment.boundary_arm_offsets), nothing else changed (2026-11-18). Tests the audit's "
        "East River tilt (+0.26 m at the cut; logs/audit_2_0_hwm_2026-11-18/README.md finding 2). Pair: the premier "
        "(paired_hwm_bootstrap --by-basin: east_river / hudson_nj / upper_bay).",
        boundary_arm_offsets=(("hell_gate", -0.25),),
    )
)
#: The 2.0 premier's WAVES-OFF, RAIN-ON twin (2026-11-22, user: "rain-on waves-off 2.0 twin"): the premier with
#: SnapWave (and so the wavemaker) off, nothing else — same template start (sfincs_ini_regional.bin), weirs, drn,
#: rain + cnb. Pair with the premier for the wave effect on the walled 2.0 domain (J3's waves-off run sits on the
#: unwalled nj2_bed2012 with the sea-level start and rain off). logs/runs_2_0_twin_2026-11-22/README.md.
EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees"] = replace(
    _NJ2_PREMIER_DIKES,
    name="p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees",
    description="The Model 2.0 premier (nj2w_bed2012, dike set + Cohansey check valve) with WAVES OFF (rain on), "
    "nothing else changed (2026-11-22). Pair: the premier (the wave effect, rain on).",
    waves=WaveConfig(use_waves=False),
)
#: The seawall / dune NOTCH fix (2026-11-22, a 2.0.x candidate; logs/seawall_fix_2026-11-22/README.md): the 2.0
#: rain-off twin on _subgrid_nj2_2012_seawall = the 2012 bed + `seawall_notch_fix_2012` painted last (raise-only, 22
#: stretches where the 2010 tier dives at its edge on the dune line). Face z stays the domain's (a bed ARM, as the 1.x
#: bed- arms); if adopted, a 2.0.x domain with face z from the new bed. Pair: the rain-off twin.
EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["bed-seawall+p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees"] = (
    replace(
        EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees"],
        name="bed-seawall+p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees",
        description="The Model 2.0 rain-off twin (nj2w_bed2012, dike set + Cohansey check valve, waves on) on the 2012 "
        "bed with the seawall / dune notches refilled raise-only (_subgrid_nj2_2012_seawall; 2026-11-22). Pair: "
        "p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees.",
        subgrid_from="_subgrid_nj2_2012_seawall",
    )
)
#: The Sea Bright - Monmouth Beach SEAWALL as a weir line (2026-11-23, a 2.0.x structures candidate;
#: logs/seabright_fable_2026-11-23/README.md): on 25 m faces the 5-8 m wide wall never sets a subgrid sill (uv_zmin =
#: the higher of the two half-cells' LOWEST pixels), so the flow graph passes the ocean at ~3.3 m where the bed raster
#: says ~4.4 m. The 2.0 rain-off twin with the dike set + two polylines (40.309-40.395 N, the Edgewater club frontage
#: left open; crest = the 2012 bed's transect crest, neighbour cap on the 2010-tier notches; no Sandy observation).
#: Same mesh, bed, subgrid and fingerprint. Pair: the rain-off twin.
_NJ2_WEIR_DIKES_SEABRIGHT = (
    DATA / "nj2_design" / "structures" / "sfincs_overpeck_open_elizabeth_rahway_dikes_levees_cohansey_seabright_nj2.weir"
)
EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"] = (
    replace(
        EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees"],
        name="p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
        description="The Model 2.0 rain-off twin (nj2w_bed2012, dike set + Cohansey check valve, waves on) + the Sea "
        "Bright - Monmouth Beach seawall as a weir line with 2012-bed crests (the wall is narrower than a 25 m face's "
        "half-cell, so the subgrid alone lets the ocean over it; 2026-11-23). Pair: "
        "p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees.",
        weir_from=_NJ2_WEIR_DIKES_SEABRIGHT,
    )
)
#: The two checks before adopting the seawall weir (user 2026-11-24, "two checks, then adopt"; club gap OPEN;
#: logs/seabright_fable_2026-11-23/README.md "Checks (11-24)"): the same weir file on (1) the rain-on WAVES-OFF twin
#: (well-conditioned, so a real wall effect separates from the waves-on noise) and (2) the rain-on 2.0 PREMIER (what
#: would ship). Each differs from its pair in weir_from only.
for _sb_twin in (
    "p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees",
    "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees",
):
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"][_sb_twin + "+weir-seabright"] = replace(
        EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"][_sb_twin],
        name=_sb_twin + "+weir-seabright",
        description=f"{_sb_twin} (nj2w_bed2012) + the Sea Bright - Monmouth Beach seawall as a weir line with 2012-bed "
        f"crests, club gap open (2026-11-24 adoption check). Pair: {_sb_twin}.",
        weir_from=_NJ2_WEIR_DIKES_SEABRIGHT,
    )
del _sb_twin
#: nj2w_bed2026 (registered 2026-11-18): Model 2.0.0's 2026-bed option. ONE arm: the 2.0 premier's recipe, same
#: name (CLAUDE.md §6: from 2.0 a version names a mesh; "2.0.0, 2026 bed" = this domain + this arm). Only the bed
#: changes: subgrid_from = _subgrid_nj2_2026 (the domain's face z is already its mean ground, and its template
#: carries the NLCD 2025 curve numbers as `scs`, which cnb reads). Same weir file + Cohansey drn, and the 2012-bed
#: wavemaker line (user 11-16: the 2026 bed SHARES it). Scores on this bed are informative only: Sandy happened on
#: the 2012 bed.
EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"] = {
    "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees": replace(
        _NJ2_PREMIER_DIKES,
        description="MODEL 2.0.0, 2026 BED (estimated): the 2.0 premier's recipe (nj2w_bed2012 / p4-premier+struct-"
        "cohansey-checkvalve+weir-dikes-levees: waves + the 2012-bed wavemaker line, NACCS-blend wind, rain + cnb 1.5, "
        "61 rivers, dike set + Cohansey check valve) on the 2026 bed _subgrid_nj2_2026, with the template's NLCD 2025 "
        "curve numbers. Sandy's forcing on today's ground: HWM / MOTF scores are informative only. Pair with the "
        "2012-bed premier for 'Sandy today' minus 'Sandy then' (bed + land cover).",
        subgrid_from="_subgrid_nj2_2026",
    ),
}
#: nj2w_oldcut_bed2012 (2026-11-22, user-approved Experiment 1; logs/csi_dip_design_2026-11-22/README.md): Model 1.1.0's
#: FORCED LINES on Model 2.0's mesh. ONE arm: nj2w_bed2012's waves-off rain-on twin, same name (the domain is what
#: changed), forced from 1.1.0's NACCS file at its 241 support points — the 215 sea points 2.0 shares bit for bit + the
#: 26 on the Narrows / KvK lines (checked 11-22, mesh_levels.txt). Pairs: nj2w_bed2012's twin (the computed harbour
#: alone, same mesh) and v4_refreeze_swz_v11/p4-nowaves+weir-elizabeth-rahway (the mesh + 2012 bed, same boundary).
EXPERIMENTS_BY_DOMAIN["nj2w_oldcut"] = {}
EXPERIMENTS_BY_DOMAIN["nj2w_oldcut_bed2012"] = {
    "p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees": replace(
        EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees"],
        description="DIAGNOSTIC (harbour CSI dip, 2026-11-22): nj2w_bed2012's waves-off rain-on twin on nj2w_oldcut_bed2012 "
        "= the 2.0 mesh + 2012 bed with 1.1.0's ring and forced Narrows / KvK-east lines (Upper Bay, Hudson, East River "
        "inactive), NACCS from naccs_sandy_v4 (241). Pairs: nj2w_bed2012/p4-nowaves+struct-cohansey-checkvalve+weir-"
        "dikes-levees (the boundary alone) and v4_refreeze_swz_v11/p4-nowaves+weir-elizabeth-rahway (the mesh alone).",
        waterlevel_geodataset="naccs_sandy_v4",
        n_waterlevel_support=241,
    ),
}


# ── 2026-11-22 (user: "update the sea level rise ones on the 2026 grid"): the SLR map set on Model 2.0.0's 2026 bed ────
# The SAME eight arms as 1.1.0's normal-weather set (v4_refreeze_swz_v11 `bed-modernb+{still,tide}-…+weir-normalweather`,
# 11-12 / 11-15), re-issued on nj2w_bed2026 (logs/slr_2_0_2026-11-22/README.md). Names drop `bed-modernb`: this
# domain IS the 2026 bed. Recipe = 1.1.0's calm arms (waves, wind, rain, rivers off; CalmForcing, nj_sfincs/calm.py) on
# the 2.0 2026-bed premier: _subgrid_nj2_2026, naccs_sandy_nj2's 244 points (the calm boundary replaces its series),
# the Cohansey check valve kept. Weir = 1.1.0's normal-weather file (the user's 11-12 decisions: closures OPEN,
# Overpeck tidal dam SHUT at 1.74 m, E/R closures at the lidar ground under each gate; today's structures) + the 2.0
# dike set byte for byte (data/nj2_design/structures/sfincs_modern_normalweather_dikes_levees_cohansey_nj2.weir,
# logs/slr_2_0_2026-11-22/build_weir_nj2.py). Tide files = EC2015 rebuilt at the nj2 points (Hudson + Hell Gate cuts,
# no Narrows / KvK arms; logs/slr_2_0_2026-11-22/make_tide_nj2.py). ADDITIVE: no existing arm changes.
#: 2026-11-27: + the NW beachfront bulkhead and the two Sea Bright seawall polylines (Model 2.0.1's walls), appended
#: byte for byte after the 2.0.0 dike set (logs/normalweather_weir_2026-11-27/README.md).
_NJ2_NW_WEIR = (
    DATA / "nj2_design" / "structures"
    / "sfincs_modern_normalweather_dikes_levees_cohansey_nwbulkhead_seabright_nj2.weir"
)
_NJ2_TIDE_DIR = _TIDE_DIR / "nj2"
#: Mean LMSL -> NAVD88 over the 244 nj2 points (logs/slr_2_0_2026-11-22/points_244.csv; v4's 241: -0.082).
_NJ2_TIDE_MEAN_OFFSET = -0.077
_NJ2_NW_WHY = (
    " Model 2.0.0, 2026 bed (nj2w_bed2026, _subgrid_nj2_2026). Normal weather, closures OPEN (user 11-12): Waackaack "
    "gate open, Pews stop logs out, Port Monmouth tide + road gates open, the 8 Elizabeth / Rahway closures open, the "
    "Overpeck tidal dam SHUT; + the 2.0 dike set (tide-gate notches shut as in the premier, Port Penn r1054 open) and "
    "the Cohansey check valve; weir data/nj2_design/structures/sfincs_modern_normalweather_dikes_levees_cohansey_nwbulkhead_seabright_nj2.weir "
    "(logs/slr_2_0_2026-11-22/README.md)."
)
_NJ2_PREM26 = EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"]["p4-premier+struct-cohansey-checkvalve+weir-dikes-levees"]


def _nj2_nw_calm_arm(name: str, description: str, calm: CalmForcing) -> Experiment:
    return replace(
        _NJ2_PREM26,
        name=name,
        description=description + _NJ2_NW_WHY,
        waves=WaveConfig(use_waves=False),
        weir_from=_NJ2_NW_WEIR,
        meteo_from=None,
        rain=False,
        infiltration=False,
        cnb_effective=None,
        calm=calm,
    )


def _nj2_nw_tide(offset_m: float, tag: str) -> CalmForcing:
    return CalmForcing(
        offset_m,
        str(_NJ2_TIDE_DIR / f"sfincs_netbndbzsbzifile_tide_ec2015_nj2_{tag}.nc"),
        _CALM_T0,
        "20121113 000000",
        level_m=round(offset_m + _NJ2_TIDE_MEAN_OFFSET, 3),
        dtmapout=21600.0,
        dtmaxout=10800.0,
    )


EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"].update(
    {
        **{
            f"still-{ft}ft+weir-normalweather": _nj2_nw_calm_arm(
                f"still-{ft}ft+weir-normalweather",
                f"Calm still water at VDatum MHHW + {s} m ({ft} ft): boundary constant, start on the same sloped "
                "surface connected through the sills and weirs. STAGE ONLY: the map is the start (nj_sfincs/calm.py). "
                f"Re-issue of v4_refreeze_swz_v11/bed-modernb+still-{ft}ft+weir-normalweather on the 2.0 mesh.",
                CalmForcing(s, "mhhw", _CALM_T0, _STILL_TSTOP),
            )
            for ft, s in (("2", 0.61), ("4", 1.22))
        },
        **{
            f"tide-{tag}+weir-normalweather": _nj2_nw_calm_arm(
                f"tide-{tag}+weir-normalweather",
                f"EC2015 astronomical tide at the 244 nj2 boundary points + {why}, 10-12 to 11-13 (first 2.5 d "
                "spin-up); zsmax in 3 h blocks -> mean higher-high + month max. Re-issue of v4_refreeze_swz_v11/"
                f"bed-modernb+tide-{tag}+weir-normalweather on the 2.0 mesh. Offset pair: tide-0ft+weir-normalweather.",
                _nj2_nw_tide(s, ptag),
            )
            for tag, s, ptag, why in (
                ("0ft", 0.0, "p000", "0 (the NTDE 1983-2001 sea level: VDatum LMSL->NAVD88, the datum the + 2 / + 4 ft "
                 "add to; no trend)"),
                ("0ft-msl2026", 0.144, "p000_msl2026", "the 1992 -> 2026 rise per point (34 yr x the NOAA CO-OPS trend "
                 "of the nearest of Lewes, Cape May, Atlantic City, Sandy Hook, the Battery: +0.100 ... +0.174 m, mean "
                 "0.144 m; Bergen Point dropped with the KvK arm)"),
                ("2ft", 0.61, "p061", "0.61 m (2 ft)"),
                ("4ft", 1.22, "p122", "1.22 m (4 ft)"),
                ("stap2050", 0.459, "p046_stap2050", "0.459 m (2025 NJ STAP 2050 central, 0.40 m above 2005, + 0.059 m "
                 "NTDE -> STAP baseline; logs/slr_stap_2026-11-15/)"),
                ("stap2100ssp245", 0.939, "p094_stap2100", "0.939 m (2025 NJ STAP 2100 central, SSP2-4.5, 0.88 m above "
                 "2005, + 0.059 m)"),
            )
        },
    }
)


# ── 2026-11-24: the 2.0 STAP SLR tide arms with PER-GAUGE SLR (Experiment.boundary_point_offsets) ──────────────────
# The uniform arms add Atlantic City's STAP value (0.459 / 0.939 m) at all 244 points. These add, on top, each point's
# STAP 2025 App. B gauge difference vs Atlantic City (the Battery / Philadelphia −0.06 m 2050, −0.09 m 2100; Lewes /
# Reedy Point derived), linearly interpolated along the gauge chain (logs/slr_spatial_2026-11-24/README.md,
# build_tables.py): 0 to −0.06 m (2050), 0 to −0.09 m (2100). Points matched by coordinate (lon / lat). The start
# stays the uniform arm's (level_m); nothing else changes. Pair: the uniform arm. ADDITIVE: no existing arm changes.
SLR_POINT_TABLE_NJ2 = DATA / "nj2_design" / "boundary_offsets" / "support_point_slr_stap2025_nj2.csv"
for _tag, _col in (("stap2050", "delta_2050_m"), ("stap2100ssp245", "delta_2100_ssp245_m")):
    _u = EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][f"tide-{_tag}+weir-normalweather"]
    _a = replace(
        _u,
        name=f"tide-{_tag}-pergauge+weir-normalweather",
        description=f"tide-{_tag}+weir-normalweather with PER-GAUGE SLR: + the STAP 2025 gauge difference vs "
        f"Atlantic City at each support point ({SLR_POINT_TABLE_NJ2.name}:{_col}, Experiment.boundary_point_offsets; "
        "logs/slr_spatial_2026-11-24/README.md), nothing else. Pair: the uniform arm. " + _u.description,
        boundary_point_offsets=BoundaryPointOffsets(str(SLR_POINT_TABLE_NJ2), _col),
    )
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_a.name] = _a


def experiments(domain_name: str | None = None) -> dict[str, Experiment]:
    """The arms defined for a domain (the ACTIVE one by default).

    Returns an empty dict for a domain with no arms — that is a real state (a frozen
    fixture, a domain registered but not yet planned), not an error.
    """
    return dict(EXPERIMENTS_BY_DOMAIN.get(domain_name or active().name, {}))


def sweepable(domain_name: str | None = None) -> dict[str, Experiment]:
    """The arms ``--experiments all`` may stage: everything except brackets.

    A bracket is a deliberately inadmissible bound; sweeping one would put a known-wrong
    domain into a candidate table, which is exactly the failure the Barnegat Inlet clamp
    taught us to design against. Naming it explicitly (plus ``NJ_ALLOW_BRACKET``) is the
    only way to run one.
    """
    return {n: e for n, e in experiments(domain_name).items() if e.bracket is None}


# ── 2026-11-23 (operational forecasting): the SPIN-UP LEAD TEST on Model 2.0.0's 2026 bed ────────────────────────────
# How many hours before a storm's peak must an operational run start COLD for the peak to forget the start? Sandy,
# waves OFF (a waves-off run is well-conditioned to mm, CLAUDE.md §5, so every Δ is the start), rain + cnb + 61 rivers
# ON as in the premier (the empty curve-number soil is part of the spin-up). Each arm = the 2026-bed premier with
# SnapWave off and Experiment.cold_start (nj_sfincs.config.ColdStart): tstart moved, zsmax hourly, NOTHING else — same
# forcing files (tref 10-28 00:00), same start (zsini 0 + sfincs_ini_regional.bin's Overpeck pool, the boundary ramped
# over tspinup 3600 s after the new tstart). Lead = hours before 2012-10-30 01:00 UTC (the NY bight peak: the Battery
# 01:20, Sandy Hook 01:10, the Narrows 01:10 in the waves-off 2.0 twin). REFERENCE = lead 49 h, the template's own
# start (10-28 00:00): every staged forcing file (NACCS boundary, NACCS-blend wind, ERA5, AORC rain, NWIS rivers) begins
# there, so it is the longest cold start the forcing allows; it stands in for the 48 h arm, and a 36 h arm fills the gap
# to 24 h. logs/spinup_test_2026-11-23/README.md. ADDITIVE: no existing arm changes (cold_start has repr=False).
def _spin_arm(lead_h: int, tstart: str) -> Experiment:
    name = f"p4-nowaves+spin-lead{lead_h:02d}h+struct-cohansey-checkvalve+weir-dikes-levees"
    ref = " THE REFERENCE (the template's own start)." if lead_h == 49 else " Pair: the lead-49 h reference."
    return replace(
        _NJ2_PREM26,
        name=name,
        description=f"SPIN-UP LEAD TEST (2026-11-23): the 2.0.0 2026-bed premier with WAVES OFF (rain + cnb + rivers on) "
        f"started COLD at {tstart} = {lead_h} h before the NY bight peak (2012-10-30 01:00 UTC); tref / tstop / forcing "
        "the template's, start = zsini 0 + sfincs_ini_regional.bin, boundary ramp tspinup 3600 s, zsmax hourly." + ref,
        waves=WaveConfig(use_waves=False),
        cold_start=ColdStart(tstart),
    )


#: lead (h before 2012-10-30 01:00 UTC) -> cold-start tstart. 49 = the reference.
SPINUP_LEADS = {
    49: "20121028 000000",
    36: "20121028 130000",
    24: "20121029 010000",
    12: "20121029 130000",
    6: "20121029 190000",
}
for _h, _t in SPINUP_LEADS.items():
    _a = _spin_arm(_h, _t)
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_a.name] = _a


# ── 2026-11-23 (user): NOAA's own tide at Model 2.0's two New York forced cuts — the short A/B on nj2w_bed2026 ──────
# The calm tide arms force all 244 points with EC2015; at the Hell Gate and Hudson cuts EC2015 is off (11-22,
# logs/slr_2_0_2026-11-22/README.md "The new cuts"). logs/noaa_cuts_2026-11-23/make_tide_noaacuts.py rebuilt the six
# files with the 16 hell_gate points = Horns Hook 8518668 (NOAA's official 6-min predictions - Sa - Ssa) and the 13
# hudson points = Spuyten Duyvil 8518903 (its NOAA constants, no Sa / Ssa), placed exactly as EC2015 (+ VDatum
# LMSL->NAVD88 per point + the offset); the other 215 columns are the EC2015 files' (array-equal). The pair below
# differs ONLY in that file: msl2026 (+0.144 m mean), 10-12 00:00 -> 10-18 12:00 (the SLR arms' start; the
# 10-15 new-moon spring tide; read from 10-14 00:00), zs AND zsmax hourly (the M2-band fit and the high water per
# cycle at every face). Everything else = tide-0ft-msl2026+weir-normalweather. logs/noaa_cuts_2026-11-23/README.md.
# ADDITIVE: no existing arm changes.
_NJ2_NOAACUTS_TIDE_DIR = _TIDE_DIR / "nj2_noaacuts"
#: The A/B window: the SLR arms' start (= the boundary files' time origin) to 6.5 d later.
NOAACUTS_AB_WINDOW = ("20121012 000000", "20121018 120000")


def _nj2_noaacuts_ab(path: Path) -> CalmForcing:
    return replace(
        _nj2_nw_tide(0.144, "p000_msl2026"),
        boundary=str(path),
        tstop=NOAACUTS_AB_WINDOW[1],
        dtmapout=3600.0,
        dtmaxout=3600.0,
    )


for _tag, _path, _what in (
    (
        "",
        _NJ2_TIDE_DIR / "sfincs_netbndbzsbzifile_tide_ec2015_nj2_p000_msl2026.nc",
        "EC2015 at all 244 points (the SLR arms' file). THE A ARM; pair: the noaacuts twin.",
    ),
    (
        "-noaacuts",
        _NJ2_NOAACUTS_TIDE_DIR
        / "sfincs_netbndbzsbzifile_tide_noaacuts_nj2_p000_msl2026.nc",
        "NOAA at the two NY cuts (Horns Hook 8518668 at Hell Gate, Spuyten Duyvil 8518903 at the Hudson), EC2015 at the "
        "other 215 points. THE B ARM; pair: the EC2015 twin.",
    ),
):
    _a = _nj2_nw_calm_arm(
        f"tide-0ft-msl2026{_tag}-spring6d+weir-normalweather",
        "NOAA-CUTS A/B (2026-11-23): tide-0ft-msl2026+weir-normalweather on a 6.5-day spring-tide window "
        "(10-12 00:00 -> 10-18 12:00, read from 10-14 00:00), zs + zsmax hourly; boundary = "
        + _what,
        _nj2_noaacuts_ab(_path),
    )
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_a.name] = _a


# ── 2026-11-23 (user): the Hackensack 1915 channel fix — two bed variants on the 2026 bed, the TIDE chooses ─────────
# Above lat 40.751 the Hackensack bed is chart soundings painted bank to bank (riverbed_hackensack_charted_v4); from
# the Turnpike W spur to Route 3 it stands 1.2-1.5 m below MLLW and the model loses ~28 % of the tidal range there,
# where NOAA's stations show it growing (logs/hackensack_fable_2026-11-23/README.md). The two subgrids below are
# _subgrid_nj2_2026's own recipe + ONE lower-only overlay painted last (NOS H03725, 1915, lat 40.761-40.799):
#   _subgrid_nj2_2026_hack1915     the survey's own sections (0.76 km2, median -2.9 m)
#   _subgrid_nj2_2026_hack1915cap  the same, no deeper than -4.40 m NAVD88 (11 ft MLLW, the 1971 controlling depth)
# (build: logs/hackensack_fable_2026-11-23/build/, job 64274998). Each arm is the NOAA-cuts A arm
# (tide-0ft-msl2026-spring6d+weir-normalweather: EC2015 at all 244 points, 10-12 00:00 -> 10-18 12:00, zs + zsmax
# hourly) with ONLY subgrid_from changed, so it pairs directly against that run. Read against NOAA's range ratios at
# the Amtrak bridge, Carlstadt and Hackensack: logs/hackensack_fable_2026-11-23/tide/PREREG_tide.md.
# ADDITIVE: no existing arm changes.
_NJ2_HACK_A = EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"]["tide-0ft-msl2026-spring6d+weir-normalweather"]
for _tag, _what in (
    ("hack1915", "NOS H03725 (1915) channel sections"),
    ("hack1915cap", "NOS H03725 (1915) channel sections capped at -4.40 m NAVD88 (11 ft MLLW, 1971)"),
):
    _a = replace(
        _NJ2_HACK_A,
        name=f"bed-{_tag}+tide-0ft-msl2026-spring6d+weir-normalweather",
        description=f"HACKENSACK CHANNEL TEST (2026-11-23): the NOAA-cuts A arm with subgrid_from = "
        f"_subgrid_nj2_2026_{_tag} (the 2026 bed + {_what}, lower-only, lat 40.761-40.799). Everything else is "
        "tide-0ft-msl2026-spring6d+weir-normalweather's; pair: that arm.",
        subgrid_from=f"_subgrid_nj2_2026_{_tag}",
    )
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_a.name] = _a


# ── 2026-11-24 (user): Model 2.0.1 structures candidate, 2026 BED ONLY: the North Wildwood beachfront bulkhead ──────
#: One weir polyline, crest 3.66 m NAVD88 (12.0 ft, North Wildwood city code ch. 178 + the city's NJDEP EA request),
#: 2nd Ave (the point, where the Hereford Inlet seawall starts) -> 16th Ave (the beach-patrol building), drawn as 18
#: named vertices (logs/nw_bulkhead_2026-11-24/nw_bulkhead_vertices.csv): OSM's mapped walls / revetment from 2nd to
#: the 12th-13th midpoint (8th -> 12.5th is a ridge the Nov-2022 lidar sees and 2017 / 2019 do not), the 2026 piece
#: (city: "midpoint between 12th and 13th Aves to 15th Ave", ~752 ft) on the same alignment, and the earlier emergency
#: bulkhead around the beach-patrol building returned into the dune. All of it postdates 2012, so the 2012 bed keeps
#: its weir file. Like Sea Bright, the wall is narrower than a 25 m face's half-cell and so is not in the subgrid's
#: flow graph; the weir line puts it there. APPENDED to the premier's file (the dike set byte for byte); the second arm
#: appends it to the Sea Bright file (that adoption is pending its 11-24 checks). Same mesh, bed, subgrid,
#: fingerprint. Pair: the 2026-bed premier. Engine u/v: logs/nw_bulkhead_2026-11-24/README.md.
_NJ2_WEIR_DIKES_NWB26 = (
    DATA / "nj2_design" / "structures" / "sfincs_overpeck_open_elizabeth_rahway_dikes_levees_cohansey_nwbulkhead_nj2_bed2026.weir"
)
_NJ2_WEIR_DIKES_NWB26_SB = (
    DATA
    / "nj2_design"
    / "structures"
    / "sfincs_overpeck_open_elizabeth_rahway_dikes_levees_cohansey_nwbulkhead_seabright_nj2_bed2026.weir"
)
for _suffix, _wf, _what in (
    ("+weir-nwbulkhead", _NJ2_WEIR_DIKES_NWB26, ""),
    ("+weir-nwbulkhead+weir-seabright", _NJ2_WEIR_DIKES_NWB26_SB,
     " + the Sea Bright - Monmouth Beach seawall (the 2012-bed arm's polylines and crests, club gap open)"),
):
    _a = replace(
        _NJ2_PREM26,
        name="p4-premier+struct-cohansey-checkvalve+weir-dikes-levees" + _suffix,
        description="2.0.1 STRUCTURES CANDIDATE (2026 bed only, 2026-11-24): the 2.0.0 2026-bed premier + the North "
        f"Wildwood beachfront bulkhead (2nd -> 16th Ave, crest 3.66 m NAVD88){_what} as weir lines appended to the "
        "dike set (logs/nw_bulkhead_2026-11-24/). Pair: p4-premier+struct-cohansey-checkvalve+weir-dikes-levees.",
        weir_from=_wf,
    )
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_a.name] = _a
del _suffix, _wf, _what, _a


# ── 2026-11-24 (user 11-24): HURRICANE IRENE (Aug 2011) on Model 2.0.0, 2012 bed ─────────────────────────────────────
# Validation storms = Sandy + Irene + Nor'Ida on the 2012 bed. Each arm = the 2.0 premier (nj2w_bed2012 / p4-premier+
# struct-cohansey-checkvalve+weir-dikes-levees: mesh, 2012 bed, dike set + Cohansey check valve, wavemaker, SnapWave 5 deg
# / dtwave 3600 / IG on, rain + cnb 1.5, the engine) with Experiment.storm = storm.IRENE_2011: the window (tref = tstart
# 2011-08-25 21:00 -> 08-30 00:00 = the NACCS record end, 99 h since 11-27 (was 08-29 12:00, 87 h), >= 49 h before the first boundary peak) and EVERY forcing file replaced (NACCS
# Val TH 002 at 240 of the 244 support points, the NACCS-ERA5 blend wind + ERA5 pressure as the premier's, CORA v1.1.1
# waves, AORC rain, USGS 15-min IV rivers 58 of 61). Sandy's own water-level / meteo fields are cleared (storm.conflicts);
# the arm DECLARES the 240. Scored against Irene's gauges (15 CO-OPS incl. Tacony, 28 USGS tidal, 15 STN storm-tide
# sensors) and 4 HWMs; no extent. logs/irene_prep_2026-11-24/README.md (inputs), logs/irene_run_2026-11-24/README.md
# (run). ADDITIVE: no existing arm changes (Experiment.storm has repr=False).
from .storm import IRENE_2011  # noqa: E402

for _base, _what in (
    (_NJ2_PREMIER_DIKES, "the 2.0 premier"),
    (
        EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees"],
        "the 2.0 premier's WAVES-OFF twin (rain on)",
    ),
):
    _a = replace(
        _base,
        name=_base.name.replace("+struct-", f"+storm-{IRENE_2011.name}+struct-", 1),
        description=f"HURRICANE IRENE 2011 (user 11-24) on {_what}: Experiment.storm = storm.IRENE_2011 — window "
        "2011-08-25 21:00 -> 08-30 00:00 (tref = tstart), NACCS TH 002 boundary at 240 support points, NACCS-ERA5 "
        "blend wind + ERA5 pressure, CORA 2011 waves, AORC 2011 rain, USGS 2011 15-min IV rivers (58 of 61); mesh, bed, "
        "weirs, drn, cnb 1.5 and cold start = the premier's. Scored on Irene's gauges + STN sensors + 4 HWMs, no "
        "extent. Pairs: the waves-on / waves-off Irene twin (the wave effect in Irene).",
        storm=IRENE_2011,
        waterlevel_geodataset=None,
        meteo_from=None,
        n_waterlevel_support=240,
    )
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"][_a.name] = _a


# ── 2026-11-27 (user): the FINAL 2026 BED candidates — V1's bed + the charted channel through every painted sill found ──
# The V1 bed (_subgrid_nj2_2026_hack1915, the NOS H03725 1915 Hackensack sections) still holds bank-to-bank paint sills
# where chart soundings on the flats were painted across the channel:
#   Hackensack S2, Little Ferry -> Hackensack (lat 40.849-40.871, crest -1.37 m) and S1, Route 3 (lat 40.799-40.803, crest
#   -3.16 m): logs/hackensack_sills_2026-11-27/README.md;
#   the upper Raritan, Crab Island -> New Brunswick (13-14 km flat at -1.36 m): logs/raritan_tide_2026-11-27/README.md.
# _subgrid_nj2_2026_final_<tag> = _subgrid_nj2_2026_hack1915's recipe + three lower-only path overlays painted LAST:
#   hackensack_drgare1971_v1.tif:min (ENC 1971 dredged area, -4.38 m) + hackensack_route3_enc_v1.tif:min (-6.0 m at Route 3)
#   + raritan_upper_channel_v1.tif:min (c: chart dredged-area floors + a 40 m slot to New Brunswick) or
#     raritan_upper_channel_silted_v1.tif:min (s: every floor +1.0 m).
# Each arm is the NOAA-cuts A arm with ONLY subgrid_from changed; read against A, V1, V2 and NOAA:
# logs/final_bed2026_2026-11-27/ (PREREG.md). ADDITIVE: no existing arm changes.
for _tag, _what in (("c", "the chart's dredged-area floors"), ("s", "the chart's floors + 1.0 m (silted bracket)")):
    _a = replace(
        _NJ2_HACK_A,
        name=f"bed-final2026{_tag}+tide-0ft-msl2026-spring6d+weir-normalweather",
        description=f"FINAL 2026 BED CANDIDATE '{_tag}' (2026-11-27): the NOAA-cuts A arm with subgrid_from = "
        f"_subgrid_nj2_2026_final_{_tag} (the 2026 bed + NOS H03725 1915 Hackensack sections + the ENC 1971 dredged-area "
        "floor -4.38 m above Little Ferry + -6.0 m at Route 3 + the upper Raritan channel, Crab Island -> New Brunswick, "
        f"at {_what}; all lower-only, last). Everything else is tide-0ft-msl2026-spring6d+weir-normalweather's; pairs: "
        "that arm and bed-hack1915+tide-0ft-msl2026-spring6d+weir-normalweather.",
        subgrid_from=f"_subgrid_nj2_2026_final_{_tag}",
    )
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_a.name] = _a


# ── 2026-11-27: RIVER BASE FLOW on the calm tide arms (logs/baseflow_2026-11-27/README.md) ─────────────────────────
# Every calm arm so far has the rivers OFF (calm.apply drops netsrcdisfile). The upper tidal Delaware (Marcus Hook ->
# Trenton) then has no river slope: mean level 6-17 cm low, high water 16-22 cm low (logs/tidal_reach_2026-11-24/).
# These twins differ from their parent in ONE thing: the template's 61 sources carry a CONSTANT normal-weather flow
# (median daily mean on Oct 12 - Nov 13, USGS 1990-2025; Trenton 01463500 = the Delaware) instead of nothing.
# Name = the parent's parts + `river-baseflow`, alphabetical. Pair: the parent. ADDITIVE: no existing arm changes.
BASEFLOW_CSV = DATA / "nj2_design" / "baseflow" / "baseflow_normalweather_nj2.csv"
for _parent in (
    "tide-0ft-msl2026-spring6d+weir-normalweather",
    "bed-final2026c+tide-0ft-msl2026-spring6d+weir-normalweather",
    "bed-final2026s+tide-0ft-msl2026-spring6d+weir-normalweather",
):
    _p = EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"].get(_parent)
    if _p is None:  # the final-bed arms are registered by their own block (logs/final_bed2026_2026-11-27/)
        continue
    _a = replace(
        _p,
        name="+".join(sorted(_parent.split("+") + ["river-baseflow"])),
        description=f"RIVER BASE FLOW (2026-11-27): {_parent} with a constant normal-weather flow at each of the "
        f"template's 61 river sources ({BASEFLOW_CSV.name}: median daily mean Oct 12 - Nov 13, USGS 1990-2025; the "
        "Delaware at Trenton, the Schuylkill, the Raritan ...). Nothing else changes; pair: the parent. " + _p.description,
        calm=replace(_p.calm, baseflow=str(BASEFLOW_CSV)),
    )
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_a.name] = _a


# ── 2026-11-28 (user 11-24 / 11-28): the 23 DEC 2022 NOR'EASTER on MODEL 2.0.1, 2026 bed ──────────────────────────────
# Validation storms (user 11-24): Sandy + Irene + Nor'Ida on the 2012 bed, the Dec 2022 nor'easter on the 2026 bed. Each
# arm = the 2.0.1 2026-bed premier (nj2w_bed2026 / p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead
# +weir-seabright: mesh, 2026 bed _subgrid_nj2_2026, the 2.0 dike set + Cohansey check valve + the North Wildwood
# bulkhead + the Sea Bright seawall (engine weir u/v 4057, job 64523107), the 2012-bed wavemaker line, SnapWave 5 deg /
# dtwave 3600 / IG on, rain + cnb 1.5 on the NLCD 2025 curve numbers, the engine) with Experiment.storm = storm.DEC2022
# (window tref = tstart 2022-12-21 06:00 -> 12-25 12:00, 102 h, 53 h before the first boundary peak; CORA water level at
# all 244 support points, HRRR f00 wind + pressure, CORA waves, AORC rain, USGS 15-min IV rivers) or
# storm.DEC2022_ERA5WIND (the same with ERA5 wind; the pressure file is the HRRR one, byte for byte). 2.0.1, not 2.0.0
# as first drafted (user 11-28: "matches the version we're about to adopt"). Bed = 2.0.1's, NOT the final-bed candidate
# (_subgrid_nj2_2026_final_*). Scored on the CO-OPS + USGS tidal gauges; no HWMs, no extent.
# logs/dec2022_prep_2026-11-24/README.md. ADDITIVE: no existing arm changes (Experiment.storm has repr=False).
from .storm import DEC2022, DEC2022_ERA5WIND  # noqa: E402

_base = EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][
    "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright"
]
for _st, _suffix, _what in (
    (DEC2022, "", "HRRR f00 wind + pressure"),
    (DEC2022_ERA5WIND, "+wind-era5", "ERA5 wind + HRRR f00 pressure (the ERA5-WIND TWIN)"),
):
    _a = replace(
        _base,
        name=_base.name.replace("+struct-", "+storm-dec2022+struct-", 1) + _suffix,
        description=f"23 DEC 2022 NOR'EASTER (user 11-24; on 2.0.1, user 11-28) on the 2.0.1 2026-bed premier, {_what}: "
        f"Experiment.storm = storm.{'DEC2022' if _st is DEC2022 else 'DEC2022_ERA5WIND'} — window 2022-12-21 06:00 -> "
        "12-25 12:00 (tref = tstart), CORA v1.1.1 water level at 244 support points (zeta + VDatum, no anchor), CORA 2022 "
        "waves, AORC 2022 rain, USGS 2022 15-min IV rivers; mesh, bed, weirs (4057 engine u/v), drn, cnb 1.5 and cold "
        "start = the 2.0.1 premier's. Scored on the CO-OPS + USGS tidal gauges, no HWMs, no extent. Pair: the HRRR / "
        "ERA5-wind arms (the wind product).",
        storm=_st,
        waterlevel_geodataset=None,
        meteo_from=None,
        n_waterlevel_support=244,
    )
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_a.name] = _a
del _base, _st, _suffix, _what, _a


# ── 2026-11-28 (user): the FINAL 2026-BED TIDE VALIDATION run ─────────────────────────────────────────────────────────
# ONE 32-day calm tide run that carries every decision made for the modern-tide validation (paper plan 11-23):
#   bed   _subgrid_nj2_2026_final_cooper = _subgrid_nj2_2026_final_c (F_c: charted Raritan channel, user 11-28;
#         logs/final_bed2026_2026-11-27/) + the Cooper River 1980 dredged area at -2.75 m NAVD88, lower-only, LAST
#         (cooper_drgare1980_v1.tif:min, logs/reach_screen_2026-11-27/README.md; user 11-28);
#   tide  NOAA at the two NY cuts (Horns Hook at Hell Gate, Spuyten Duyvil at the Hudson; cut B ADOPTED 11-24, the
#         "32-day B run before any MHHW number"), EC2015 at the other 215 points, msl2026, 10-12 -> 11-13;
#   rivers  the Oct-Nov median base flow at the 61 sources (user 11-28; logs/baseflow_2026-11-27/);
#   weir  the normal-weather file WITH the NW bulkhead + Sea Bright lines (the _NJ2_NW_WEIR swap, 2026-11-28).
# Output: zs hourly (the per-face M2 / range fit), zsmax in 3 h blocks (the MHHW tooling's cadence), his 10 min.
# Reads against: NOAA / USGS tidal gauges + VDatum along the rivers (BED_QUALITY B), and tide-0ft-msl2026+weir-
# normalweather (the 11-24 32-day calibration run: EC2015, no flow, old weir, base bed) as the before.
# logs/final_validation_2026-11-28/. ADDITIVE: no existing arm changes.
_a = _nj2_nw_calm_arm(
    "bed-final2026cooper+river-baseflow+tide-0ft-msl2026-noaacuts+weir-normalweather",
    "FINAL 2026-BED TIDE VALIDATION (2026-11-28): 32-day msl2026 calm tide, 10-12 -> 11-13 (first 2.5 d spin-up), on "
    "_subgrid_nj2_2026_final_cooper (F_c + the Cooper River dredged area), NOAA tide at the Hell Gate + Hudson cuts "
    f"(EC2015 elsewhere), Oct-Nov median river base flow ({BASEFLOW_CSV.name}), the normal-weather weir with the NW "
    "bulkhead + Sea Bright; zs hourly, zsmax 3 h. Before: tide-0ft-msl2026+weir-normalweather.",
    replace(
        _nj2_nw_tide(0.144, "p000_msl2026"),
        boundary=str(_NJ2_NOAACUTS_TIDE_DIR / "sfincs_netbndbzsbzifile_tide_noaacuts_nj2_p000_msl2026.nc"),
        dtmapout=3600.0,
        baseflow=str(BASEFLOW_CSV),
    ),
)
_a = replace(_a, subgrid_from="_subgrid_nj2_2026_final_cooper")
EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_a.name] = _a
del _a


# ── 2026-11-28 (user): SANDY on the FINAL 2026 bed — BED_QUALITY step 4, the paired run ──────────────────────────────
# The 2.0.1 2026-bed premier (North Wildwood bulkhead + Sea Bright weir) on _subgrid_nj2_2026_final_cooper (F_c +
# Cooper: the Hackensack 1915 / 1971 / Route 3, the charted Raritan channel, the Cooper 1980 dredged area; all lower-only
# path overlays painted last), as a WAVES-OFF pair (well-conditioned: the clean bed effect on the marks, gauges and MOTF)
# and the WAVES-ON run (the number quoted for the shipped bed; its pair with the 2.0.1 premier carries the waves-on
# noise, ~0.2 m in Raritan Bay on this bed). Face z stays the domain's (a bed ARM, as the 1.x bed- arms); same mesh,
# fingerprint, weirs, drn, rain + cnb, start. logs/final_bed_sandy_2026-11-28/. ADDITIVE: no existing arm changes.
_P201 = EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][
    "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright"
]
_N201 = replace(
    _P201,
    name="p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright",
    description="The 2.0.1 2026-bed premier with WAVES OFF (rain on), nothing else changed (2026-11-28). Pair: "
    "bed-final2026cooper+ this arm (the final bed's effect, waves off).",
    waves=WaveConfig(use_waves=False),
)
EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_N201.name] = _N201
for _b, _pair in ((_N201, "the waves-off 2.0.1 arm"), (_P201, "the 2.0.1 premier (waves-on noise ~0.2 m in Raritan Bay)")):
    _a = replace(
        _b,
        name="bed-final2026cooper+" + _b.name,
        description=f"{_b.name} on _subgrid_nj2_2026_final_cooper (F_c + the Cooper River dredged area; the final "
        f"2026 bed candidate, 2026-11-28). Only the subgrid table differs. Pair: {_pair}.",
        subgrid_from="_subgrid_nj2_2026_final_cooper",
    )
    EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_a.name] = _a
del _P201, _N201, _b, _pair, _a


# ── 2026-11-29 (user): the FINAL2 beds — the Fable bed audit's fixes (logs/bed_audit_fable_2026-11-29/) ─────────────
# _subgrid_nj2_2026_final2 = _subgrid_nj2_2026_final_cooper's recipe with raritan_upper_channel_v1 -> _v2 (the Sayreville
#   bend + the slot start bridged: the v1 paint was three pieces and the channel above the bend still drained over the
#   -1.35 m flat), hackensack_drgare1971_v1 -> _v2 (the S2 paint extended ~120 m south past its -1.97 m link lip), the
#   path overlays as catalog keys (same files), + bigtimber_clements_slot_v1:min LAST (Big Timber Creek at Clements
#   Bridge Rd: deck + flat water surface across the creek, crest +0.88 m);
# _subgrid_nj2_2012_final2 = _subgrid_nj2_2012's recipe + the same six channel paints :min LAST (each channel charted /
#   surveyed before 2012: H03725 1915, DRGARE 1971 / 1988 / 1962 / 1956 / 1980; the Big Timber slot replaces a CUDEM
#   ~0 m water surface under the bridge there too).
# logs/bed_fixes_2026-11-29/ (README, build_overlays_v2.py, checks_prebuild_*.txt, run_final2.slurm). ADDITIVE.
#: The normal-weather weir BEFORE the 11-28 swap (the 2.0.0 file: dike set, no NW bulkhead / Sea Bright; engine u/v 3630
#: on the base 2026 bed). What the spring6d A / V1 / F_c runs on disk used, so the final2 spring6d arm keeps it and
#: pairs against them with ONLY the bed changed.
_NJ2_NW_WEIR_200 = DATA / "nj2_design" / "structures" / "sfincs_modern_normalweather_dikes_levees_cohansey_nj2.weir"
_fc = EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"]["bed-final2026c+tide-0ft-msl2026-spring6d+weir-normalweather"]
_a = replace(
    _fc,
    name="bed-final2026f2+tide-0ft-msl2026-spring6d+weir-normalweather200",
    description="FINAL2 2026 BED, spring tide (2026-11-29): the F_c spring6d arm as RUN on 11-27 (job 64530138 task 0: "
    "EC2015 at all 244 points, 10-12 00:00 -> 10-18 12:00, the 2.0.0 normal-weather weir) with subgrid_from = "
    "_subgrid_nj2_2026_final2 (F_c + Cooper + the audit's three fixes). Pair: bed-final2026c+tide-0ft-msl2026-"
    "spring6d+weir-normalweather's run dir (the bed's effect) and tide-0ft-msl2026-spring6d+weir-normalweather (A).",
    subgrid_from="_subgrid_nj2_2026_final2",
    weir_from=_NJ2_NW_WEIR_200,
)
EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][_a.name] = _a
_n12 = EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"]
_a = replace(
    _n12,
    name="bed-final2012f2+" + _n12.name,
    description=f"{_n12.name} (2.0.1, 2012 bed, waves off) on _subgrid_nj2_2012_final2 (the 2012 bed + the six FINAL2 "
    "channel paints, 2026-11-29). Only the subgrid table differs. Pair: the waves-off 2.0.1 arm (re-run in the same "
    "job; its 11-24 run was retired 11-28).",
    subgrid_from="_subgrid_nj2_2012_final2",
)
EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"][_a.name] = _a
del _fc, _n12, _a


# ── 2026-11-30 (pre-paper Fable audit; user decisions D1-D4): THE PAPER'S RUN SET on the FINAL beds ──────────────────
# logs/paper_runs_2026-11-30/README.md (agent FR). Domains `nj2w_bed2012_final` / `nj2w_bed2026_final` are registered by
# the beds agent (FB, domain.py / premier.py); every arm here takes its subgrid from the domain's OWN `face_z_from`
# (the final bed its face z was made from), so the two files cannot disagree, and NOTHING registers until the domain
# exists. ADDITIVE: no existing arm changes.
#
# SANDY. The premier = Model 2.0.1's recipe (dike set + Cohansey check valve + Sea Bright weir; 2026 bed + the North
# Wildwood bulkhead) on the final bed, with ONE forcing change (A2 F5): the rivers from the USGS 15-min INSTANTANEOUS
# record (`river-iv`, Experiment.discharge_from) instead of daily means stamped at 00:00 UTC (~16 h early). That makes
# the premier a NEW configuration (2.0.2 candidate), named so. Every Sandy arm carries `river-iv` except `river-off`.
# Sensitivities that do not need waves are waves-OFF pairs (well-conditioned, CLAUDE.md §5; A3 F2):
#   wind-era5 (the template's ERA5-bilinear wind + pressure instead of the NACCS blend), river-off (zero flow at all 61
#   sources), tide-epoch0115 (+0.115 m at all 244 support points; D2: stated rule stays "NACCS as published").
# Waves-on: rain-off, wave-nowavemaker, wave-niter400 (A3 F1), tide-epoch0115 (its waves-on half), the NULL SET (A3 F2,
# A4 F4): four `null-rhoa*` copies (rhoa 1.25 -> 1.2501 / 1.2499 / 1.2502 / 1.2498, <= 0.016 % of the wind stress)
# which with the premier make a 5-member band, and `null-repeat`, the premier byte for byte under another name, run
# at 16 threads on the OTHER CPU type for the cross-CPU bit-identity test (A3 F5).
#
# SLR (D3, A5 "recommended design"): one configuration, six rungs differing ONLY in the offset s: the final 2026 bed made
# calm, today's normal-weather weir (_NJ2_NW_WEIR), boundary B (NOAA tide at the two NY cuts, EC2015 elsewhere), base
# flow on the sources with median flow >= 5 m3/s (BIGRIVERS_CSV: exactly five), 32 days 10-12 -> 11-13 (2.5 d spin-up),
# zs hourly + zsmax in 3 h blocks. s = 0 (validation against NOAA / VDatum datums, both on the 1983-2001 epoch), 0.233
# (STAP-2026, the "today" rung), 0.459, 0.61, 0.939, 1.22 m. Tide files: data/nj2_design/tide_slr_2026-11-30/
# (logs/paper_runs_2026-11-30/slr/make_tide_slr_paper.py: p000 + s, arithmetic in its docstring).
from .domain import DOMAINS as _DOMAINS  # noqa: E402

PAPER_DOMAINS = ("nj2w_bed2012_final", "nj2w_bed2026_final")
#: Experiment.discharge_from lands with logs/paper_runs_2026-11-30/patch/discharge_from.patch (config / model /
#: run_experiments / storm); until it is applied NO Sandy paper arm registers, so a name can never mean "IV rivers"
#: on one checkout and "daily rivers" on another.
HAS_DISCHARGE_FROM = "discharge_from" in Experiment.__dataclass_fields__
SANDY_DISCHARGE_IV = DATA / "nj2_design" / "discharge" / "sfincs_netsrcdisfile_sandy_iv_nj2.nc"
SANDY_DISCHARGE_ZERO = DATA / "nj2_design" / "discharge" / "sfincs_netsrcdisfile_sandy_zero_nj2.nc"
EPOCH_POINT_TABLE_NJ2 = DATA / "nj2_design" / "boundary_offsets" / "support_point_epoch_nj2.csv"
#: The base-flow rule (A5 F11): a source runs its Oct-Nov median flow when that median is >= 5 m3/s, else 0.
BIGRIVERS_CSV = DATA / "nj2_design" / "baseflow" / "baseflow_normalweather_bigrivers_nj2.csv"
BASEFLOW_MIN_M3S = 5.0
SLR_PAPER_TIDE_DIR = DATA / "nj2_design" / "tide_slr_2026-11-30"
#: rung tag -> (offset above the 1983-2001 epoch [m], file tag)
SLR_PAPER_RUNGS = {
    "0ft": (0.0, "p000"),
    "stap2026": (0.233, "p023_stap2026"),
    "stap2050": (0.459, "p046_stap2050"),
    "2ft": (0.61, "p061"),
    "stap2100ssp245": (0.939, "p094_stap2100"),
    "4ft": (1.22, "p122"),
}
#: rhoa of the four null copies (template 1.25)
NULL_RHOA = ("1.2501", "1.2499", "1.2502", "1.2498")


def _paper_name(*tokens: str) -> str:
    return "+".join(sorted(tokens))


def _paper_sandy(dom: str, base: Experiment, struct: tuple[str, ...], bed: str) -> dict[str, Experiment]:
    """The Sandy set on one final domain. ``base`` = the 2.0.1 premier of that bed; ``struct`` its name's tokens after
    ``p4-premier``."""
    p = replace(
        base,
        name=_paper_name("p4-premier", "river-iv", *struct),
        description=f"PAPER PREMIER ({dom}, 2026-11-30): {base.name} (Model 2.0.1) on the final bed {bed} with the "
        "rivers from the USGS 15-min instantaneous record (61 sources, same points; data/nj2_design/discharge/"
        "sfincs_netsrcdisfile_sandy_iv_nj2.nc) instead of daily means at 00:00 UTC. A NEW configuration (2.0.2 "
        "candidate). logs/paper_runs_2026-11-30/README.md.",
        subgrid_from=bed,
        discharge_from=SANDY_DISCHARGE_IV,
    )
    nw = replace(
        p,
        name=_paper_name("p4-nowaves", "river-iv", *struct),
        description=f"The paper premier ({dom}) with WAVES OFF (rain on), nothing else. Pair: the premier (the wave "
        "effect); the reference of every waves-off sensitivity below.",
        waves=WaveConfig(use_waves=False),
    )
    out = {p.name: p, nw.name: nw}
    if dom != "nj2w_bed2012_final":
        return out

    def arm(of: Experiment, tokens: tuple[str, ...], what: str, **changes) -> None:
        a = replace(of, name=_paper_name(*tokens), description=f"{what} Pair: {of.name}.", **changes)
        out[a.name] = a

    on, off = ("p4-premier", "river-iv", *struct), ("p4-nowaves", "river-iv", *struct)
    arm(p, ("p4-premier", "rain-off", "river-iv", *struct), "The paper premier with RAIN OFF (rivers on).", rain=False)
    for r in NULL_RHOA:
        arm(p, (f"null-rhoa{r}", *on), f"NULL copy: the paper premier with rhoa {r} (template 1.25), nothing else; with "
            "the premier and the other three copies, the waves-on run-to-run band (A3 F2).", rhoa=float(r))
    arm(p, ("null-repeat", *on), "EXACT REPEAT: the paper premier, byte for byte, under another name; run at 16 "
        "threads on the other CPU type and byte-compared (A3 F5).")
    arm(p, (*on, "wave-nowavemaker"), "The paper premier with the wavemaker OFF (IG computed, not injected; A2 F6).",
        waves=replace(p.waves, wavemaker=False))
    arm(p, (*on, "wave-niter400"), "The paper premier with snapwave_niter 400 (200: the cap is hit at the peak, "
        "A3 F1).", waves=replace(p.waves, snapwave_niter=400))
    for of, toks, w in ((p, on, "waves on"), (nw, off, "waves off")):
        arm(of, (*toks, "tide-epoch0115"), f"EPOCH SENSITIVITY ({w}; D2): + 0.115 m at all 244 support points "
            "(NOAA MSL 1992 -> 2012, Sandy Hook 0.130 / the Battery 0.100; support_point_epoch_nj2.csv), the start "
            "unchanged. The stated rule stays 'NACCS as published'.",
            boundary_point_offsets=BoundaryPointOffsets(str(EPOCH_POINT_TABLE_NJ2), "epoch_1992_to_2012_m"))
    arm(nw, ("p4-nowaves", "river-iv", *struct, "wind-era5"), "WIND SENSITIVITY (waves off): the template's "
        "ERA5-bilinear wind + pressure instead of the NACCS blend (meteo_from None).", meteo_from=None)
    arm(nw, ("p4-nowaves", "river-off", *struct), "RIVERS OFF (waves off): zero flow at all 61 sources (same points; "
        "sfincs_netsrcdisfile_sandy_zero_nj2.nc).", discharge_from=SANDY_DISCHARGE_ZERO)
    return out


def _paper_slr(dom: str, base: Experiment, bed: str) -> dict[str, Experiment]:
    calm_base = replace(
        base,
        subgrid_from=bed,
        waves=WaveConfig(use_waves=False),
        weir_from=_NJ2_NW_WEIR,
        meteo_from=None,
        rain=False,
        infiltration=False,
        cnb_effective=None,
    )
    out = {}
    for tag, (s, ftag) in SLR_PAPER_RUNGS.items():
        name = _paper_name("river-baseflow5", f"tide-{tag}-noaacuts", "weir-normalweather")
        out[name] = replace(
            calm_base,
            name=name,
            description=f"PAPER SLR RUNG ({dom}, 2026-11-30): calm tide + {s:.3f} m above the 1983-2001 epoch at all "
            "244 points (NOAA tide at the Hell Gate / Hudson cuts, EC2015 elsewhere; "
            f"{SLR_PAPER_TIDE_DIR.name}/…_{ftag}.nc), 10-12 -> 11-13 (2.5 d spin-up), zs hourly, zsmax 3 h; the final "
            f"2026 bed {bed}; today's normal-weather weir; base flow on the sources with median >= 5 m3/s "
            f"({BIGRIVERS_CSV.name}). The six rungs differ ONLY in s. logs/paper_runs_2026-11-30/README.md.",
            calm=CalmForcing(
                s,
                str(SLR_PAPER_TIDE_DIR / f"sfincs_netbndbzsbzifile_tide_noaacuts_nj2_{ftag}.nc"),
                _CALM_T0,
                "20121113 000000",
                level_m=round(s + _NJ2_TIDE_MEAN_OFFSET, 3),
                dtmapout=3600.0,
                dtmaxout=10800.0,
                baseflow=str(BIGRIVERS_CSV),
            ),
        )
    return out


_P201_12 = EXPERIMENTS_BY_DOMAIN["nj2w_bed2012"]["p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"]
_P201_26 = EXPERIMENTS_BY_DOMAIN["nj2w_bed2026"][
    "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright"
]
for _dom, _base, _struct in (
    ("nj2w_bed2012_final", _P201_12, ("struct-cohansey-checkvalve", "weir-dikes-levees", "weir-seabright")),
    ("nj2w_bed2026_final", _P201_26,
     ("struct-cohansey-checkvalve", "weir-dikes-levees", "weir-nwbulkhead", "weir-seabright")),
):
    if _dom not in _DOMAINS:  # FB's registration pending: nothing to stage on
        continue
    _bed = _DOMAINS[_dom].face_z_from
    EXPERIMENTS_BY_DOMAIN[_dom] = {}
    if HAS_DISCHARGE_FROM:
        EXPERIMENTS_BY_DOMAIN[_dom].update(_paper_sandy(_dom, _base, _struct, _bed))
    if _dom == "nj2w_bed2026_final":
        EXPERIMENTS_BY_DOMAIN[_dom].update(_paper_slr(_dom, _base, _bed))
del _P201_12, _P201_26, _dom, _base, _struct


# ── 2026-12-20: THE FIRST MODEL 3.0 RUNS (nj3r_bed2012; logs/nj3r_first_runs_2026-12-20/README.md) ──────────────────
# The waves-off twin of nj2w_bed2012_final's `p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+
# weir-seabright` on the RULE-BUILT mesh + 2012 rule bed (the acceptance pair, STATUS GOAL 1). Same recipe, with every
# domain-bound input swapped for nj3r's own: NACCS on nj3r's forced line (246 points = nj2's 244 + 11325 + 5475), the
# 65 rule inflows from the USGS 15-min record (same builder as nj2's, gauges per the rule), and the structures COMPOSED
# from the registry for 2012-10-29, gates shut (= nj2's 52 weir lines with the Keansburg 2010 crests and the Pews stop
# logs open, + the Cohansey gate / check valve and the 7 adopted Gloucester culverts in the drn). Meteo = the NACCS
# blend (covers the whole nj3r area); rain AORC v4 (64 far-west faces fall outside it and get none); CN v4.
_NJ3R_BED12 = "nj3r_bed2012"
_NJ3R_DIS_IV = DATA / "nj3r_design" / "discharge" / "sfincs_netsrcdisfile_sandy_iv_nj3r.nc"
_NJ3R_WEIR_2012 = DATA / "nj3r_design" / "structures" / "sfincs_registry_2012-10-29_shut_nj3r.weir"
_NJ3R_DRN_2012 = DATA / "nj3r_design" / "structures" / "sfincs_registry_2012-10-29_shut_nj3r.drn"
_NJ2_TWIN = "p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
if _NJ3R_BED12 in _DOMAINS and HAS_DISCHARGE_FROM and _NJ2_TWIN in EXPERIMENTS_BY_DOMAIN.get("nj2w_bed2012_final", {}):
    _tw = EXPERIMENTS_BY_DOMAIN["nj2w_bed2012_final"][_NJ2_TWIN]
    _nw = replace(
        _tw,
        name=_paper_name("p4-nowaves", "river-iv", "struct-registry2012"),
        description="FIRST MODEL 3.0 RUN (2026-12-20): waves off, rain on, on nj3r_bed2012 (rule mesh + 2012 rule bed). "
        f"The twin of nj2w_bed2012_final/{_NJ2_TWIN} with nj3r's own NACCS line (naccs_sandy_nj3r, 246 points), 65 "
        "rule inflows at 15 min, and the registry's 2012 storm structures. logs/nj3r_first_runs_2026-12-20/README.md.",
        waterlevel_geodataset="naccs_sandy_nj3r",
        n_waterlevel_support=246,
        subgrid_from=_DOMAINS[_NJ3R_BED12].face_z_from,
        discharge_from=_NJ3R_DIS_IV,
        weir_from=_NJ3R_WEIR_2012,
        drn_from=_NJ3R_DRN_2012,
    )
    EXPERIMENTS_BY_DOMAIN[_NJ3R_BED12] = {_nw.name: _nw}
    # 12-21: the same arm on the 2012 bed rebuilt with rule C-T (the Shark River throat unpaved)
    if "nj3r_bed2012b" in _DOMAINS:
        _nb = replace(
            _nw,
            description="MODEL 3.0 SANDY RUN 2 (2026-12-21): the first run's arm on nj3r_bed2012b = the 2012 rule bed "
            "rebuilt with rule C-T (an eHydro survey > 2 m below R2's lidar wins: Shark River throat). "
            "logs/nj3r_bed2012b_2026-12-21/README.md.",
            subgrid_from=_DOMAINS["nj3r_bed2012b"].face_z_from,
        )
        EXPERIMENTS_BY_DOMAIN["nj3r_bed2012b"] = {_nb.name: _nb}
        # 12-21: run 2 repeated on the 2012 bed rebuilt with the fixed chart-depth rule (user: "rebuild and rerun")
        _nc = replace(
            _nb,
            description="MODEL 3.0 SANDY RUN 3 (2026-12-21): run 2's arm on nj3r_bed2012c = the 2012 rule bed rebuilt "
            "with the fixed chart-depth rule (charted soundings, 0.25 m tolerance). Pair: nj3r_bed2012b's same arm. "
            "logs/nj3r_bed2012c_2026-12-21/README.md.",
            subgrid_from=_DOMAINS["nj3r_bed2012c"].face_z_from,
        )
        EXPERIMENTS_BY_DOMAIN["nj3r_bed2012c"] = {_nc.name: _nc}
        # 12-28 (user: freeze): MODEL 3.0 on its frozen mesh. Run 3's arm with nj30's own inputs: levels interpolated along
        # the ocean line (561 points, logs/boundary_levels_2026-12-27/) and Fairmount Dam in the registry's structures.
        if "nj30_bed2012" in _DOMAINS:
            _n30 = replace(
                _nc,
                description="MODEL 3.0 SANDY, waves off, rain on, on the frozen mesh nj30 with the 2012 bed. Solved as nj30c "
                "(65983878) before the registration. logs/nj30_freeze_2026-12-28/README.md, logs/sandy_nj30c_2026-12-27/README.md.",
                waterlevel_geodataset="naccs_sandy_nj30",
                n_waterlevel_support=561,
                subgrid_from=_DOMAINS["nj30_bed2012"].face_z_from,
                weir_from=DATA / "nj30_design" / "structures" / "sfincs_registry_2012-10-29_shut_nj30.weir",
                drn_from=DATA / "nj30_design" / "structures" / "sfincs_registry_2012-10-29_shut_nj30.drn",
            )
            EXPERIMENTS_BY_DOMAIN["nj30_bed2012"] = {_n30.name: _n30}
            # 12-28 (user: "start the 2026 Sandy run once the scores look okay"): the same storm on the December 2026 bed.
            _n26 = replace(
                _n30,
                name=_paper_name("p4-nowaves", "river-iv", "struct-registry2026"),
                description="MODEL 3.0 SANDY on the December 2026 bed, waves off, rain on: nj30_bed2012's arm with the 2026 "
                "ground, the 2026-12-31 structures (gates shut) and the 2025 land-cover soil (template). Pair: "
                "nj30_bed2012/p4-nowaves+river-iv+struct-registry2012. logs/sandy_2026bed_2026-12-28/README.md.",
                subgrid_from=_DOMAINS["nj30_bed2026"].face_z_from,
                weir_from=DATA / "nj30_design" / "structures" / "sfincs_registry_2026-12-31_shut_nj30.weir",
                drn_from=DATA / "nj30_design" / "structures" / "sfincs_registry_2026-12-31_shut_nj30.drn",
            )
            EXPERIMENTS_BY_DOMAIN["nj30_bed2026"] = {_n26.name: _n26}
            del _n30, _n26
        del _nc
        # 12-21 (user: "Now, on miche-2"): THE MODEL 3.0 WAVES-ON PREMIER + its RAIN-OFF twin (MOTF maps surge, so the
        # rain-off twin is the extent verdict; user 12-21). = run 2 with the 2.1.0 premier's SnapWave (CORA at 69 points,
        # wind + IG + wavemaker, 5 deg bins, hourly, niter 200, fw 0.01) and the 12-18 3.0 setup (FINDINGS §64): the
        # SnapWave area BY RULE (snapwave_domain "rule": Domain.snapwave_band + the ocean-connected footprint; no hand
        # mask patch — the 2.x apex-hole closure is whatever the rule gives), flux form (snapwave_nj_fluxform 1), COLD
        # start (no warm-start key), snapwave_gammax 2 written explicitly (= the engine default). The wavemaker = the
        # same rule as 2.x (scripts/build_wavemaker_line.py, nj2's arguments) rebuilt on the 2012b bed. Solve on the
        # MICHE-2 engine (…-swomp-2-miche-2-gf11), named by the job. logs/nj3r_waves_2026-12-21/README.md.
        _p21 = EXPERIMENTS_BY_DOMAIN.get("nj2w_bed2012_final", {}).get(
            "p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
        )
        if _p21 is not None:
            _w3 = replace(
                _p21.waves,
                snapwave_domain="rule",
                wavemaker_line=DATA / "nj3r_design" / "wavemaker" / "nj3r_wavemaker_2012b_5m_mhw_snapbeach.geojson",
                snapwave_nj_fluxform=1,
                snapwave_gammax=2.0,
            )
            _pw = replace(
                _nb,
                name=_paper_name("p4-premier", "river-iv", "struct-registry2012"),
                description="MODEL 3.0 WAVES-ON PREMIER (2026-12-21): run 2's arm on nj3r_bed2012b with SnapWave on — the "
                "2.1.0 premier's wave forcing + the 12-18 3.0 setup (rule SnapWave area, flux form, cold start, gammax 2) "
                "+ the rule wavemaker on the 2012b bed; miche-2 engine. Pair: nj2w_bed2012_final 2.1.0 premier; waves "
                "effect: p4-nowaves+river-iv+struct-registry2012. logs/nj3r_waves_2026-12-21/README.md.",
                waves=_w3,
            )
            _pr = replace(
                _pw,
                name=_paper_name("p4-premier", "rain-off", "river-iv", "struct-registry2012"),
                description="The Model 3.0 waves-on premier with RAIN OFF (rivers on): the MOTF extent comparison (user "
                "12-21). Pair: p4-premier+river-iv+struct-registry2012; 2.0: nj2w_bed2012_final's 2.1.0 rain-off twin.",
                rain=False,
            )
            EXPERIMENTS_BY_DOMAIN["nj3r_bed2012b"].update({_pw.name: _pw, _pr.name: _pr})
            # 12-29: the same pair on the frozen mesh. Engine by the 12-28 comparison's rules: up-2c4301b6-seeds-swomp-flux-1
            # (upstream's newest + our seeds, sweep and flux fix), named by the job; the wavemaker line rebuilt on nj30.
            if "nj30_bed2012" in EXPERIMENTS_BY_DOMAIN and EXPERIMENTS_BY_DOMAIN["nj30_bed2012"]:
                _n30 = EXPERIMENTS_BY_DOMAIN["nj30_bed2012"]["p4-nowaves+river-iv+struct-registry2012"]
                _w30 = replace(
                    _w3,
                    wavemaker_line=DATA / "nj30_design" / "wavemaker" / "nj30_wavemaker_2012_5m_mhw_snapbeach.geojson",
                )
                for _q in (_pw, _pr):
                    EXPERIMENTS_BY_DOMAIN["nj30_bed2012"][_q.name] = replace(
                        _n30,
                        name=_q.name,
                        description="MODEL 3.0 SANDY, waves ON, rain " + ("on" if _q.rain else "OFF (the MOTF extent run)")
                        + ", on nj30 with the 2012 bed. Pair: p4-nowaves+river-iv+struct-registry2012. "
                        "logs/sandy_waves_nj30_2026-12-29/README.md.",
                        waves=_w30,
                        rain=_q.rain,
                    )
                del _n30, _w30, _q
            del _w3, _pw, _pr
        # 12-21 (user: tide-only arm, the other half of the GOAL 1 acceptance pair): MODEL 3.0 CALM TIDE on
        # nj3r_bed2012b = nj2's paper 0 ft rung recipe (_paper_slr) on run 2's arm: waves / wind / rain / infiltration
        # off; the 246-point p000 tide (nj2's boundary B at the 244 shared points: NOAA at the Hell Gate / Hudson cuts,
        # EC2015 elsewhere; EC2015 at sp 11325 / 5475; VDatum LMSL->NAVD88, NTDE 1983-2001, level -0.077);
        # 10-12 -> 11-13 (2.5 d spin-up), zs hourly, zsmax 3 h; the registry's 2012-10-29 structures, gates OPEN
        # (= composition C4, Overpeck tidal dam shut); base flow on the sources with a window median >= 5 m3/s
        # (logs/nj3r_tide_2026-12-21/make_baseflow_nj3r.py). logs/nj3r_tide_2026-12-21/README.md.
        _tide = replace(
            _nb,
            name=_paper_name("river-baseflow5", "struct-registry2012", "tide-0ft-noaacuts", "weir-normalweather"),
            description="MODEL 3.0 TIDE-ONLY (calm, 2026-12-21) on nj3r_bed2012b: nj2's paper 0 ft rung recipe on run 2's "
            "arm; 246-point p000 tide (NOAA at the cuts, EC2015 elsewhere), 10-12 -> 11-13, the registry's 2012-10-29 "
            "structures with gates OPEN, base flow >= 5 m3/s. logs/nj3r_tide_2026-12-21/README.md.",
            waves=WaveConfig(use_waves=False),
            weir_from=DATA / "nj3r_design" / "structures" / "sfincs_registry_2012-10-29_open_nj3r.weir",
            drn_from=DATA / "nj3r_design" / "structures" / "sfincs_registry_2012-10-29_open_nj3r.drn",
            meteo_from=None,
            rain=False,
            infiltration=False,
            cnb_effective=None,
            calm=CalmForcing(
                0.0,
                str(_TIDE_DIR / "nj3r" / "sfincs_netbndbzsbzifile_tide_noaacuts_nj3r_p000.nc"),
                _CALM_T0,
                "20121113 000000",
                level_m=-0.077,
                dtmapout=3600.0,
                dtmaxout=10800.0,
                baseflow=str(DATA / "nj3r_design" / "baseflow" / "baseflow_normalweather_bigrivers_nj3r.csv"),
            ),
        )
        EXPERIMENTS_BY_DOMAIN["nj3r_bed2012b"][_tide.name] = _tide
        del _tide
        del _nb, _p21
    del _tw, _nw
