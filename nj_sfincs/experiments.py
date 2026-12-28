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

# ── v1_5_raritan ─────────────────────────────────────────────────────────────
# The four arms this repo is being built to run. Seeded now so the shape of the campaign
# is on the record before the domain exists; the domain itself is registered in domain.py
# once its two viability gates pass (docs/STATUS.md).
#
# ⚠️ THE PREMIER'S CASE IS STRUCTURAL, NOT MARGINAL. State it that way everywhere. The
# measured waves-on comparison that motivated relocating the boundary does NOT separate
# the two candidates: ΔRMSE −0.042 m, 95% CI [−0.238, +0.137], P = 0.706 on 38 marks.
# NACCS wins every point estimate and is not a demonstrated win. What justifies v1.5 is
# that a boundary running through the middle of Raritan Bay, forced by a linear
# interpolation between two points OUTSIDE it, structurally cannot reproduce an interior
# tidal maximum that NOAA harmonics say is real (0.732–0.761 m, exceeding BOTH anchors).
# Forcing that basin harder closes the deficit and then overshoots, which is what
# over-forcing looks like when the real problem is being forced at all.
_CORA = DATA / "waves" / "cora_waves_nj.nc"

_PREMIER_WAVES = WaveConfig(
    use_waves=True,
    wave_wind=True,
    wave_igwaves=False,
    tune_physics=True,
    wave_point_dataset=_CORA,
)

_V1_5_RARITAN: dict[str, Experiment] = {
    "naccs-premier": Experiment(
        "naccs-premier",
        _PREMIER_WAVES,
        "THE PREMIER. NACCS/CHS ADCIRC storm tide on the relocated boundary — one ocean "
        "arm plus the Verrazzano Narrows and Arthur Kill cross-sections — with CORA "
        "per-support-point waves. Lower Bay, Raritan Bay and Sandy Hook Bay are COMPUTED. "
        "Since 2026-08-21 the config includes the USACE Keansburg protection line "
        "(sfincs.weir, staged in the TEMPLATE so every arm inherits it — FINDINGS §38; "
        "user decision). "
        "The auditable claim is the flux cross-sections: Q(t) through the Narrows carries "
        "the Upper Bay + Hudson tidal prism, which is comparable against literature. "
        "Without that the relocated boundary is asserted, not measured.",
        waterlevel_geodataset="naccs_sandy_v1_5_raritan",
        # Measured on the FROZEN mesh 2026-08-14: 532 NACCS save points -> 139
        # within 2 km of a mask==2 cell -> 71 after the dry (-29) and open-coast
        # depth (-39) screens. Per arm: ocean 43, narrows 13, arthur_kill 15 —
        # no arm empty, which was gate 1. Declared on the ARM, never by relaxing
        # Domain.n_waterlevel_support (which guards the base NOAA selection).
        n_waterlevel_support=71,
    ),
    "naccs-nowaves": Experiment(
        "naccs-nowaves",
        WaveConfig(use_waves=False),
        "The premier boundary with SnapWave OFF. SnapWave is 90–95% of runtime, so this "
        "is the cheap arm for anything about LEVELS and PHASE. "
        "⚠️ Its CSI / POD / FAR are kept and flagged extent_admissible=False: SnapWave "
        "is worth ΔCSI 0.018 here, against ΔCSI 0.011 between the waves-on arms, so "
        "do not RANK it against them. FINDINGS §4.",
        waterlevel_geodataset="naccs_sandy_v1_5_raritan",
        # Measured on the FROZEN mesh 2026-08-14: 532 NACCS save points -> 139
        # within 2 km of a mask==2 cell -> 71 after the dry (-29) and open-coast
        # depth (-39) screens. Per arm: ocean 43, narrows 13, arthur_kill 15 —
        # no arm empty, which was gate 1. Declared on the ARM, never by relaxing
        # Domain.n_waterlevel_support (which guards the base NOAA selection).
        n_waterlevel_support=71,
    ),
    # "noaa-2node" — RETIRED 2026-08-20 (user decision: NACCS forcing is adopted going
    # forward). The 2-node Battery↔Atlantic City interpolant existed only to show what
    # relocation + dense forcing bought, and that result is banked: final scoring
    # 2026-08-20 in experiments/v1_5_raritan/metrics.csv (HWM RMSE 0.474 vs premier
    # 0.402; paired Δ −0.0717, CI [−0.161, −0.013], P 0.994 — STATUS 2026-08-17).
    # The run dir and its scores are KEPT; only the registry entry is gone, so no
    # future sweep can stage it. Re-instate the entry if it ever needs a rescore.
    "naccs-premier-z15": Experiment(
        "naccs-premier-z15",
        _PREMIER_WAVES,
        "The premier at a −15 m boundary instead of −10 m. ⚠️ THIS IS A DIFFERENT DOMAIN, "
        "not a knob: `mask_zmin` is half of sha(z, mask). It is staged from the "
        "v1_5_raritan_z15 registry entry, which shares one `mesh_key` with the premier "
        "and re-derives only the mask and boundary. Motivated by the open thread that the "
        "premier generates only +0.027 m of setup between the boundary and the shore with "
        "waves on — far too small — which bears directly on whether a deeper boundary "
        "buys anything. ⚠️ −2 m was considered and DROPPED: at that depth NACCS's embedded "
        "wave setup is the whole signal, so SnapWave would have to be off, and "
        "setup-at-the-boundary XOR SnapWave is the branch measured to overestimate max "
        "water depth by ~1 m.",
        waterlevel_geodataset="naccs_sandy_v1_5_raritan",
        # Measured on the FROZEN mesh 2026-08-14: 532 NACCS save points -> 139
        # within 2 km of a mask==2 cell -> 71 after the dry (-29) and open-coast
        # depth (-39) screens. Per arm: ocean 43, narrows 13, arthur_kill 15 —
        # no arm empty, which was gate 1. Declared on the ARM, never by relaxing
        # Domain.n_waterlevel_support (which guards the base NOAA selection).
        n_waterlevel_support=71,
    ),
}


# ── v4 ────────────────────────────────────────────────────────────────────────
# v3 + Delaware Bay / river, the Raritan to Manville, Newark Bay + the Meadowlands, far
# banks computed. First runs = the design's own GATE (STATUS 09-24/25): waves-off Sandy at
# +0 / +2 / +3 m — does the ring contain the water it was drawn to contain? All three use
# the connected sea-level start (nj_sfincs/sea_level.py), +0 included, so the ladder
# differs ONLY in the offset; rain off (a surge target). Read with
# scripts/overflow_check.py.
_V4_WL = dict(
    waterlevel_geodataset="naccs_sandy_v4",
    # Built 2026-09-28 on the frozen mesh (scripts/build_naccs_boundary.py): 1,957 save
    # points -> 388 within 2 km of a mask==2 cell -> 241 after the dry (-64) and
    # open-coast depth (-83) screens; every arm covered (cd_canal by one point, 0.76 km).
    n_waterlevel_support=241,
)
_V4_SLR_WHY = (
    "Waves-off Sandy with {m:+.0f} m on the whole water-level boundary and a connected "
    "start at {m:+.0f} m (dry where the sea does not reach through the subgrid sills). "
    "The v4 design GATE: the ring was drawn to contain the NACCS Sandy peak + 3 m; this "
    "reads where the model's own water reaches the ring edge, the walls and the river "
    "cuts. RAIN OFF (rivers on): the ring contains a SURGE target, and with rain on, "
    "ponding at an upland edge reads as water reaching it. Extent flagged "
    "extent_admissible=False like every waves-off arm."
)
_V4: dict[str, Experiment] = {
    "naccs-nowaves": Experiment(
        "naccs-nowaves",
        WaveConfig(use_waves=False),
        "NACCS/CHS ADCIRC storm tide on the drawn water-level line, SnapWave OFF, the "
        "template's start (zsini 0). The v4 baseline every later arm is paired against.",
        **_V4_WL,
    ),
    **{
        f"naccs-nowaves+rain-off+slr-{m}m": Experiment(
            f"naccs-nowaves+rain-off+slr-{m}m",
            WaveConfig(use_waves=False),
            _V4_SLR_WHY.format(m=m),
            rain=False,
            sea_level_offset_m=float(m),
            **_V4_WL,
        )
        for m in (0, 2, 3)
    },
}
# A+ (v4_hot_plus, user's pick 2026-10-05) = v4's arms + bed tests on its own mesh.
_V4_HOT_PLUS: dict[str, Experiment] = {
    **_V4,
    # 2026-10-05 (STATUS "Raritan Bay / harbour low in v4", Step 2): CUDEM has none of the
    # dredged harbour trench (Kill van Kull -0.2..-4 m vs a 50 ft project, Newark Bay
    # -0.6..-3.4 vs -13..-18), and the Kill van Kull is Newark Bay's only modelled inlet —
    # the Step-1 chain: choked KvK -> low, late Newark Bay -> the Arthur Kill drains western
    # Raritan Bay. The USACE eHydro surveys painted OVER the unchanged merge
    # (`rebuild_subgrid.py --overlay ehydro_harbour_v4`); paired against naccs-nowaves.
    "bed-harbour+naccs-nowaves": Experiment(
        "bed-harbour+naccs-nowaves",
        WaveConfig(use_waves=False),
        "naccs-nowaves with the surveyed harbour channels (Kill van Kull, Newark Bay, the "
        "port channels, the Arthur Kill) carved into the subgrid by overlay. The test of "
        "the Step-1 chain: Newark Bay's tide and peak should recover and western Raritan "
        "Bay rise toward the observed 4.09 m at South Amboy.",
        subgrid_from="_subgrid_kills",
        **_V4_WL,
    ),
}


#: ``domain name -> {arm name -> Experiment}``.
#:
#: ``v1_monmouth`` is deliberately EMPTY. It is a frozen port-verification fixture: its
#: one run directory is copied out of the archive and RESCORED, never staged from a
#: config and never re-run. An empty dict is the honest statement of that — a populated
#: one would invite `--experiments all` to try.
# ── v3 ────────────────────────────────────────────────────────────────────────
# The full Jersey shore. Frozen 2026-08-26; three arms (user, 2026-08-26): CORA waves,
# NACCS STWAVE waves, waves off. Same NACCS 224-point water level on all three.
_V3_CORA = DATA / "waves_v3" / "cora_waves_v3.nc"
_V3_STWAVE = DATA / "waves_v3" / "naccs_stwave_v3.nc"
# v1.5 put 7 wave support points on a 25 km open-coast edge. v3's open-coast boundary
# runs ~178 km of northing (y 4,298,500 .. 4,476,000), so 7 would be one point per
# 25 km; 36 keeps ~5 km, the CORA/STWAVE nearest-node limit in model._point_wave_bnd.
_V3_WAVE_N = 36
_V3_WL = dict(
    waterlevel_geodataset="naccs_sandy_v3",
    # Measured 2026-08-26 on the v3 mask==2 line (6,835 cells): 1,321 NACCS save points
    # -> 406 within 2 km -> 224 after the dry (-67) and open-coast depth (-115) screens.
    # Per arm: ocean 44, narrows 13, arthur_kill 15, ocean_south 154. Declared on the
    # ARM, never by relaxing Domain.n_waterlevel_support.
    n_waterlevel_support=224,
)
# The stepped-boundary wave config, hoisted so its one-flag unions below are built with
# `replace()` and cannot drift from it (STATUS 2026-09-09: three arms share this band).
_V3_SHELF_STEPS_WAVES = WaveConfig(
    use_waves=True,
    wave_wind=True,
    wave_igwaves=False,
    tune_physics=True,
    wave_point_dataset=_V3_CORA,
    snapwave_domain="v3_shelf_steps",
    # ~275 km of stepped line at ~4.6 km — the CORA nearest-node limit is 5 km.
    wave_n_support=60,
    # 17 % of the premier's SnapWave calls hit the 25-iteration cap with the
    # unconverged nodes ≈ the boundary ring; a higher cap keeps convergence from
    # masking whether the ring is fixed. Costs time only on calls that need it.
    snapwave_niter=200,
)
# ── THE ENGINE EPOCH — 2026-09-11 ───────────────────────────────────────────────
# SFINCS v2.3.3 through v2.4.1 launch the imposed boundary spectrum in the domain-mean
# WIND direction when `snapwave_wind = 1` (FINDINGS §43). Every wind-on arm scored before
# this date carries that; their rows stay in metrics.csv with `snapwave_direction = wind`
# and their metrics table is frozen as metrics_2026-09-11_pre_winddir_rebaseline.csv.
# The arms below run on the patched native engine (`nj-winddir-fix-1`,
# hpc/build_sfincs_native.sh, hpc/patches/snapwave_winddir_v2.3.3.patch).
#
# The retired v3 arms — the old `naccs-premier` (36-point isobath band, fw 0.02, IG off,
# template subgrid), `wave-stwave`, `diag-premier-norain`, `bed-buildings`,
# `wave-shelf-steps`, `wave-fw01+wave-shelf-steps`, `wave-nowind+wave-shelf-steps`,
# `BRACKET+setup-stockdon` — are not registered any more: their configs are in git
# (this file before 2026-09-11), their numbers in the CSVs, their reads in STATUS and
# FINDINGS. `premier.BRACKETS["setup-stockdon"]` stays, so the bracket dir still audits.
#
# ONE constant defines the premier's wave physics; every attribution arm is ONE field
# off it (tests/test_engine_epoch.py pins that), so the 2×2×2 reads paired and clean:
#   premier              APEX band · wind ON · IG ON · fw 0.01 · buildings subgrid
#   wave-fw02            fw 0.02 (what every arm ran to 09-10; engine default is 0.01)
#   wave-noig            IG OFF — ⚠️ a null by construction without a wavemaker (§45)
#   bed-nobuildings      the sealed template's subgrid (no footprints)
#   naccs-nowaves        SnapWave OFF, buildings subgrid (so waves-on/off is one flag)
# ⚠️ wave-fw02 / wave-noig / bed-nobuildings have NOT been run on the apex band yet
# (09-17); their scored twins were the old-band `wave-band-sandy-hook+…` rows, retired
# 2026-09-21 (rows kept in metrics.csv, arms out of the registry 09-22).
# ── THE APEX BAND — 2026-09-17 ──────────────────────────────────────────────────
# The premier's SnapWave band now runs its east leg north past Sandy Hook to the Long
# Island shore (`v3_shelf_steps_apex`, +3 support points, the open-coast demotion
# lifted). Scored as `wave-apex` against the Sandy-Hook-cut band on 09-14/17: paired
# HWM ΔRMSE −0.0145 m, 95 % CI [−0.0249, −0.0053], carried by the Sandy Hook Bay and
# Raritan Bay marks; 0.1–0.3 m more hm0 at the Lower Bay entrance on most hours; the
# coast south of Sandy Hook unchanged on cap-hit-free hours (STATUS 09-17). User
# decision 09-17: every future run shares this boundary. The runs made with the OLD
# band were renamed on disk and in metrics.csv to `wave-band-sandy-hook[+…]`, retired
# 2026-09-21 and dropped from the registry 2026-09-22 (git has the entries).
# metrics_2026-09-17_pre_apex_rebaseline.csv is the table as it stood before the rename.
_V3_PREMIER_WAVES = replace(
    _V3_SHELF_STEPS_WAVES,
    snapwave_fw=0.01,
    wave_igwaves=True,
    snapwave_domain="v3_shelf_steps_apex",
    wave_n_support=63,  # +3 for the 11.8 km leg, keeps ~4.6 km spacing
    open_coast_max_y=float("inf"),
)
_V3_BUILDINGS = dict(subgrid_from="_subgrid_buildings")

_V3: dict[str, Experiment] = {
    "naccs-premier": Experiment(
        "naccs-premier",
        _V3_PREMIER_WAVES,
        "THE v3 PREMIER, engine epoch nj-winddir-fix-1 (2026-09-11). NACCS/CHS ADCIRC "
        "storm tide on the 224-point boundary; CORA waves imposed at 63 support points "
        "on the grid-aligned shelf-steps band (~25-30 m) whose east leg runs north to "
        "the Long Island shore (the apex band, 2026-09-17), launched in the "
        "direction CORA gives them; wind growth ON; infragravity ON (engine defaults: "
        "Herbers bound long wave, gamma_ig 0.2, fw_ig 0.015); bottom friction fw 0.01 "
        "(the engine default; every arm to 09-10 ran 0.02); NJDEP building footprints in "
        "the subgrid at ground + 4 m. PRE-REGISTRATION lives in STATUS (09-11): boundary "
        "wavdir within 5 deg of .bwd every hour; entry-band transmission >= the wind-off "
        "run's; -9 m shelf >= wind-off's at every site; bay hm0 0.2-0.5 m; cap-hits "
        "<= 8 of 145; hm0ig/hm0 p99 <= 0.5 below 5 m depth, no cell hm0ig > 1 m; "
        "runtime <= 2x the wind-off run.",
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
    "wave-fw02": Experiment(
        "wave-fw02",
        replace(_V3_PREMIER_WAVES, snapwave_fw=0.02),
        "Premier with SnapWave bottom friction fw 0.01 -> 0.02, the value every arm ran "
        "to 2026-09-10. Attribution of the friction lever alone on the fixed engine: "
        "measured 09-09 on the misdirected engine as the quarter-lever (shelf ratio "
        "+0.02..+0.12); expected the same size here, bay hm0 unchanged.",
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
    "wave-noig": Experiment(
        "wave-noig",
        replace(_V3_PREMIER_WAVES, wave_igwaves=False),
        "Premier with the infragravity balance OFF, the setting every arm ran to "
        "2026-09-10. The old 'IG is a null lever' verdict (FINDINGS Closed) was measured "
        "with misdirected waves at a -10 m boundary; this is its retest on the fixed "
        "engine and the shelf-steps band. Read: open-coast HWM maxima (IG adds 0-0.1 m "
        "of runup-side level), bay pre-storm means unchanged within +-0.02 m, paired "
        "dRMSE with CI.",
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
    "wave-wavemaker": Experiment(
        "wave-wavemaker",
        replace(
            _V3_PREMIER_WAVES,
            wavemaker=True,
            wavemaker_line=DATA / "wavemakers_v3" / "v3_wavemaker_5m_mhw.geojson",
        ),
        "Premier plus the ocean-side WAVEMAKER line: 10 pieces, 142.8 km, along the "
        "MHW-5 m contour of the open coast, 600 m setback from every inlet, land on "
        "the LEFT of every piece's vertex order (checked against the bed 2026-09-18). "
        "The first arm on which the infragravity balance can touch the water level at "
        "all (FINDINGS 45: without a wavemaker IG is a null by construction), so this "
        "is the IG lever, one change from the premier. Engine: v2.3.3-winddir-igk-fix-1 "
        "(the wavemaker-orientation + IG-wavenumber backport; the premier's build "
        "injects NOTHING on a mis-oriented line, FINDINGS 47). IG knobs at the engine "
        "defaults (gamma_ig 0.2). PRE-REGISTRATION in STATUS (09-18): oceanfront HWM "
        "bias moves toward 0 (+0.05..+0.15 m on atlantic_oceanfront / south_coast / "
        "lbi_barrier / absecon_atlantic_city marks, paired), bays unchanged within "
        "+-0.02 m paired median, MOTF POD up in overwash zones, no cell zs > 5 m, "
        "nothing seaward of the line, runtime <= 1.3x the premier.",
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
    "wave-wavemaker+wind-x110": Experiment(
        "wave-wavemaker+wind-x110",
        replace(
            _V3_PREMIER_WAVES,
            wavemaker=True,
            wavemaker_line=DATA / "wavemakers_v3" / "v3_wavemaker_5m_mhw.geojson",
        ),
        "The wavemaker premier candidate with the ERA5 10 m wind scaled by 1.10 "
        "(both components; pressure untouched; SnapWave wind growth sees the same "
        "field). A forcing-SENSITIVITY probe, not a candidate: measured 2026-09-20, "
        "ERA5 matches the NDBC buoys offshore and runs ~10 % low at the exposed harbour "
        "and coast stations (Robbins Reef 0.89, Cape May 0.90), so x1.10 is the size of "
        "the shortfall over the bays. Read: dEta/dU at Great Kills / Arthur Kill mouth / "
        "the raritan_bay + sandy_hook_bay marks (paired vs wave-wavemaker), the forced "
        "Narrows unchanged, the open coast within +-0.03. PRE-REGISTRATION in STATUS "
        "(09-20). Same engine as wave-wavemaker (v2.3.3-winddir-igk-fix-1).",
        wind_scale=1.10,
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
    "bed-nobuildings": Experiment(
        "bed-nobuildings",
        _V3_PREMIER_WAVES,
        "Premier on the sealed template's subgrid (no building footprints). The "
        "buildings lever alone: measured 09-08 as paired dRMSE +0.008 [-0.027, +0.041] "
        "on the old engine; expected within +-0.02 m again.",
        **_V3_WL,
    ),
    "wave-coupled": Experiment(
        "wave-coupled",
        replace(
            _V3_PREMIER_WAVES,
            snapwave_domain=None,
            decouple_snapwave=False,
            # the SFINCS ocean arms, Rockaway leg included (the apex lesson, FINDINGS
            # §46); NOT the Narrows / Arthur Kill cuts inside the harbour
            wave_boundary_arms=("ocean", "ocean_south"),
            # northing bins, Cape May -> Rockaway Point (~181 km) at ~4.5 km
            wave_n_support=40,
        ),
        "Premier with the SnapWave boundary pulled back ONTO the water-level boundary "
        "(the pre-09-08 coupled mask, no shelf band), on the fixed engine. The band was "
        "adopted 09-08 on two reads made with the wind-direction bug in (FINDINGS §43): "
        "the -9 m shelf keeping 0.14-0.62 of the imposed Hs, and 39 % of the cells "
        "touching the -10 m boundary carrying no waves (the dead ring). The bug explained "
        "most of the first; the second was never re-measured. ONE change against the "
        "premier: where the waves enter (the Lower Bay entrance stays forced, as the apex "
        "band supplies it). PRE-REGISTRATION in STATUS 2026-09-28.",
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
    # ── WAVE COST TESTS — 2026-09-30 (plan Phase 3; STATUS "Wave cost tests") ─────────
    # SnapWave is ~97 % of the premier's wall time (FINDINGS §20). Which cheaper setting
    # keeps the waves-on gain (ΔRMSE −0.064 m vs naccs-nowaves, §48)? Full-window, scored.
    # The wind-off arms pin the 360° sector so switching wind off is ONE physics change.
    "wave-dt3600+wave-dtheta10+wave-noig": Experiment(
        "wave-dt3600+wave-dtheta10+wave-noig",
        replace(
            _V3_PREMIER_WAVES, dtwave=3600.0, snapwave_dtheta=10, wave_igwaves=False
        ),
        "Premier with the three settings that cost time without (as far as we know) "
        "buying setup: SnapWave every 60 min instead of 30 (the engine default), 10° "
        "direction bins over the full 360° (36 bins, not 72; the engine default bin), "
        "and the IG balance off (a null without a wavemaker, FINDINGS §45). Wind growth "
        "stays ON. The physics-preserving cheap configuration; scored paired against "
        "the premier and naccs-nowaves, by basin group.",
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
    "wave-dt3600": Experiment(
        "wave-dt3600",
        replace(_V3_PREMIER_WAVES, dtwave=3600.0),
        "Premier with ONE change: SnapWave every 60 min instead of 30 (5° bins and IG "
        "kept). Isolates the Cape May jetty pocket (STATUS 10-02): both dt3600+dtheta10 "
        "arms hold the water west of the Cape May Inlet south jetty ~1 m above the "
        "full-cost arms for 3-4 h at the peak. Pocket here = the update interval; "
        "absent = the 10° bins.",
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
    # 2026-10-05 (user): v3 re-run with the beds fixed on v4 the same day that fall inside
    # v3 — the §54 inland lakes (its 9 rain-pond lake marks), the 2010 lidar's sills undone
    # (Great Egg Harbor Inlet, Inside Thorofare, Compton Ck), the harbour + Raritan-corner
    # creek surveys, the Mullica / Tuckahoe GMRT holes carved (Cohansey rule) — overlaid
    # after v3's own building burn (`_subgrid_v4fixes`). Hourly SnapWave like v4. Paired
    # against wave-dt3600 (the bed alone) and its twin against naccs-nowaves.
    "bed-v4fixes+wave-dt3600": Experiment(
        "bed-v4fixes+wave-dt3600",
        replace(_V3_PREMIER_WAVES, dtwave=3600.0),
        "wave-dt3600 on v3's buildings bed plus the 10-05 v4 bed fixes inside v3: inland "
        "lakes, the 2010-lidar sills undone, harbour and creek surveys, the Mullica and "
        "Tuckahoe GMRT holes carved. Paired against wave-dt3600, it reads the beds alone.",
        subgrid_from="_subgrid_v4fixes",
        **_V3_WL,
    ),
    "bed-v4fixes+naccs-nowaves": Experiment(
        "bed-v4fixes+naccs-nowaves",
        WaveConfig(use_waves=False),
        "naccs-nowaves on the bed of bed-v4fixes+wave-dt3600 (v3 buildings + the 10-05 v4 "
        "bed fixes inside v3). Paired against naccs-nowaves: the beds alone, waves off.",
        subgrid_from="_subgrid_v4fixes",
        **_V3_WL,
    ),
    "wave-dt3600+wave-dtheta10+wave-wavemaker": Experiment(
        "wave-dt3600+wave-dtheta10+wave-wavemaker",
        replace(
            _V3_PREMIER_WAVES,
            dtwave=3600.0,
            snapwave_dtheta=10,
            wavemaker=True,
            wavemaker_line=DATA / "wavemakers_v3" / "v3_wavemaker_5m_mhw.geojson",
        ),
        "The cheap configuration's two real changes (SnapWave every 60 min, 10° bins) "
        "on wave-wavemaker: IG ON and the same ocean-side line, so the IG balance "
        "reaches the water (FINDINGS §45, §49). Does the cheap setup still deliver the "
        "shoreline IG? Engine v2.3.3-winddir-igk-fix-1, as wave-wavemaker; paired "
        "against wave-wavemaker (same binary), read at the beach (Sea Bright storm-tide "
        "sensor, USGS sandline transects), not only the pooled marks. STATUS 10-01.",
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
    "wave-nowind": Experiment(
        "wave-nowind",
        replace(_V3_PREMIER_WAVES, wave_wind=False, snapwave_sector=360),
        "Premier with SnapWave wind growth OFF, sector kept at 360°. What wind growth is "
        "worth on the FIXED engine (the only wind-off rows so far are on the misdirected "
        "engine and old band). Wind-off removes the 0.2–0.5 m bay fetch waves (§43) but "
        "also the wind-mode limit cycle; expected several times cheaper.",
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
    "wave-dt3600+wave-dtheta10+wave-noig+wave-nowind": Experiment(
        "wave-dt3600+wave-dtheta10+wave-noig+wave-nowind",
        replace(
            _V3_PREMIER_WAVES,
            dtwave=3600.0,
            snapwave_dtheta=10,
            wave_igwaves=False,
            wave_wind=False,
            snapwave_sector=360,
        ),
        "The cheapest real SnapWave: the cheap configuration above with wind growth off "
        "as well. Swell and its setup only. Scored like the others.",
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
    # The five Sandy-Hook-cut-band runs (`wave-band-sandy-hook[+…]`, renamed 09-17)
    # were RETIRED 2026-09-21 (`experiments/v3/_retired/`, maps gone, metrics rows kept)
    # and left the registry 2026-09-22 with `_V3_OLD_BAND`; both are in git history.
    "naccs-nowaves": Experiment(
        "naccs-nowaves",
        WaveConfig(use_waves=False),
        "Premier with SnapWave OFF, buildings subgrid kept so waves-on/off is ONE flag. "
        "Extent metrics flagged extent_admissible=False, never ranked against a "
        "waves-on arm (CLAUDE.md §6). Re-run on the fixed engine (52 min) so the pair "
        "shares an engine label.",
        **_V3_BUILDINGS,
        **_V3_WL,
    ),
}


# ── A+ (v4_hot_plus): the first waves-on v4 run, 2026-10-05 ───────────────────
# The v3 premier's wave physics (wind ON, IG ON, fw 0.01, 5° bins) with the user's cheap
# setting (10-05: HOURLY updates, dtwave 3600 — FINDINGS §61: half the solve, nothing at
# the marks) on v4's own band (`v4_shelf_steps`, carried south across the Delaware mouth),
# CORA at 69 support points (~4.6 km, v3's spacing; preflight
# logs/audit_v4_hot_plus_2026-10-05/snapwave_domain.txt) and no demotion north of Sandy
# Hook (the band's leg runs to Long Island, as v3's apex). Bed `_subgrid_premier`
# (logs/bedfix_2026-10-05/): the NJDEP building burn (ground + 4 m), then the 10-05
# channel fixes — the 2010 lidar's sills undone, the harbour and Raritan-corner creek
# surveys, the Cohansey at a stated depth. Named `bed-…` because A+'s own premier (the bed
# every non-bed arm shares, tests/test_bed_arms.py) is still the template's until the
# re-freeze. Paired: its waves-off twin (one flag), and naccs-nowaves (bed + waves).
_V4_CORA = DATA / "waves_v4" / "cora_waves_v4.nc"
_V4_PREMIER_WAVES = replace(
    _V3_PREMIER_WAVES,
    wave_point_dataset=_V4_CORA,
    snapwave_domain="v4_shelf_steps",
    wave_n_support=69,
    dtwave=3600.0,
)
_V4_HOT_PLUS.update(
    {
        "bed-buildings+bed-channels+naccs-premier": Experiment(
            "bed-buildings+bed-channels+naccs-premier",
            _V4_PREMIER_WAVES,
            "THE first waves-on v4 (A+) run: the v3 premier's wave physics with hourly "
            "SnapWave updates on v4's shelf-steps band, CORA at 69 points; NACCS on the "
            "drawn line; rain + infiltration; the building burn and the 10-05 channel "
            "fixes in the subgrid. Imperfect by design (mask leaks, GMRT reaches, inland "
            "lakes still open — reports/v4_refreeze_list_2026-10-05.md).",
            subgrid_from="_subgrid_premier",
            **_V4_WL,
        ),
        "bed-buildings+bed-channels+naccs-nowaves": Experiment(
            "bed-buildings+bed-channels+naccs-nowaves",
            WaveConfig(use_waves=False),
            "The waves-on run's waves-off twin (one flag): the same building + channel "
            "subgrid, SnapWave off. Against naccs-nowaves it reads the bed changes alone.",
            subgrid_from="_subgrid_premier",
            **_V4_WL,
        ),
    }
)


# ── v4_hot_plus_walls (run B, 2026-10-05): A+ + the edge audit's leak walls + four
# inflows in their channels; its OWN premier carries the whole 10-05 bed (`_subgrid_premier`
# on this domain: buildings, the 2010-lidar sills undone, harbour + Raritan-corner creek
# surveys, the Cohansey and the four GMRT reaches at a stated depth) + the §54 inland
# lakes (bed only; user 10-05, DECISIONS.md). Deferred: the building cap, lake n 0.02.
_V4_HOT_PLUS_WALLS: dict[str, Experiment] = {
    "naccs-premier": Experiment(
        "naccs-premier",
        _V4_PREMIER_WAVES,
        "Run B: the first waves-on v4 run with every 10-05 fix the user approved — A+ "
        "with the leak walls, the four inflows in their channels, and the full channel / "
        "river bed (buildings, the 2010-lidar sills undone, harbour and Raritan-corner "
        "surveys, the Cohansey and the four GMRT reaches). Waves as A+'s run A.",
        subgrid_from="_subgrid_premier",
        **_V4_WL,
    ),
    "naccs-nowaves": Experiment(
        "naccs-nowaves",
        WaveConfig(use_waves=False),
        "Run B's waves-off twin (one flag), on the same bed: SnapWave off, NACCS on the "
        "drawn line, so waves-on minus this reads the wave contribution alone.",
        subgrid_from="_subgrid_premier",
        **_V4_WL,
    ),
}


# ── v4_refreeze (2026-10-06, user): THE re-frozen v4 = v4_hot_plus_walls + the Lewes ring
# edit, on the re-freeze bed `_subgrid_refreeze` (buildings cap 10 → lakes → unpave →
# harbour / Raritan-corner surveys → back-bay unpave → Sayreville → Little Egg → the
# bed-source hierarchy LAST; n 0.02 on non-marsh NHD water; job 62308704). Every arm runs
# on that bed — it is this domain's premier bed, so no `bed-` prefix. The template carries
# the Keansburg + Overpeck weirs, the Overpeck pool start (−1.005 m, regional inifile) and
# the ERA5-bilinear meteo on the engine's corner convention; arms inherit all three by
# copytree (the SLR arms replace the start with their own connected one).
_REFREEZE_BED = "_subgrid_refreeze"
# The NACCS-blend wind + pressure (user 10-06; logs/wind_naccs_blend_2026-10-06/README.md):
# NACCS save-point field blended into ERA5 bilinear (linear Delaunay, long/land triangles
# dropped, 15 km harmonic taper, 500 m, 30 min), REPLACED after the write by
# `Experiment.meteo_from`; the template keeps the ERA5-bilinear file. Blend pressure (the
# file's default; `--pressure era5` rebuilds it with ERA5 pressure).
_NACCS_BLEND = DATA / "wind_v4" / "naccs_blend"
# 🔴 RE-BASELINED 2026-10-11 (user): `naccs-premier` / `naccs-nowaves` ARE the NACCS-blend
# pair (run 10-09 as `wind-naccs+naccs-premier` / `wind-naccs+naccs-nowaves`, renamed into
# place, uninterrupted). The ERA5-bilinear pair and the ERA5 no-infiltration test are parked
# in experiments/v4_refreeze/_pre_rebaseline_2026-10-11/ with their rows frozen in
# metrics_2026-10-11_pre_rebaseline.csv (FINDINGS part 4 (g)). The SLR gate arms keep the
# template's ERA5-bilinear meteo (rain off, waves off: a containment check, not a score).
_V4_REFREEZE: dict[str, Experiment] = {
    "naccs-premier": Experiment(
        "naccs-premier",
        _V4_PREMIER_WAVES,
        "THE v4 premier (re-baselined 2026-10-11): run B's waves (SnapWave 5°, hourly "
        "dtwave 3600, CORA at 69 points on v4_shelf_steps) and NACCS on the drawn line, "
        "the Lewes edge, the re-freeze bed, the Keansburg + Overpeck weirs, the Overpeck "
        "pool start, rain + curve-number infiltration (AMC II), and the NACCS-blend wind "
        "+ pressure (data/wind_v4/naccs_blend). Over-water lights 0.71 -> 1.06x observed "
        "vs ERA5; Raritan E-W stress 2.05x; Barnegat N-S 0.38x.",
        subgrid_from=_REFREEZE_BED,
        meteo_from=_NACCS_BLEND,
        **_V4_WL,
    ),
    "naccs-nowaves": Experiment(
        "naccs-nowaves",
        WaveConfig(use_waves=False),
        "The premier's waves-off twin (one flag): same bed, structures, start, rain, "
        "infiltration and NACCS-blend meteo, SnapWave off.",
        subgrid_from=_REFREEZE_BED,
        meteo_from=_NACCS_BLEND,
        **_V4_WL,
    ),
    **{
        f"naccs-nowaves+rain-off+slr-{m}m": replace(
            _V4[f"naccs-nowaves+rain-off+slr-{m}m"], subgrid_from=_REFREEZE_BED
        )
        for m in (0, 2, 3)
    },
}
# 2026-10-11: the LIKE-FOR-LIKE v4 counterpart of the v3 reference below — the premier pair
# with the curve-number infiltration OFF (v3 has none). One flag off its twin each. NOT a
# premier candidate: the no-infiltration gain at the coastal-lake marks is closed-basin
# rain ponding (FINDINGS part 4 (g)). (The 10-08 ERA5 `naccs-nowaves+rain-noinfil` test is
# parked with the ERA5 pair; this name now means the NACCS-wind version.)
_V4_REFREEZE.update(
    {
        f"{n}+rain-noinfil": replace(
            _V4_REFREEZE[n],
            name=f"{n}+rain-noinfil",
            description=f"{n} with the curve-number infiltration OFF (rain kept, every "
            f"drop runs off — v3's setup). Pair: {n}. Like-for-like counterpart of v3's "
            "NACCS-wind reference (2026-10-11).",
            infiltration=False,
        )
        for n in ("naccs-premier", "naccs-nowaves")
    }
)
# 2026-10-17 (user): the Deal Lake wave-OVERTOPPING sensitivity arm — the premier plus ONE
# extra point source inside Deal Lake's ocean end carrying the EurOtop (2018) mean overtopping
# discharge over the 260 m lake front, computed from the premier's OWN toe Hm0 / Tp / zs
# (scripts/eurotop_overtopping.py; logs/overtopping_2026-10-17/README.md). SFINCS + SnapWave
# has setup but no short-wave overtopping; mark 6122 (3.14 m) reads -2.37 m on the premier.
# Appended to the staged discharge file (`Experiment.extra_discharge`), so mesh, mask, bed and
# the template's 61 sources are the premier's. The forcing was derived from the UNSEEDED
# premier, so it carries that run's waves-on noise (FINDINGS §44).
_V4_REFREEZE["naccs-premier+src-deal-overtop"] = replace(
    _V4_REFREEZE["naccs-premier"],
    name="naccs-premier+src-deal-overtop",
    description="naccs-premier + an empirical wave-overtopping inflow into Deal Lake (EurOtop "
    "2018 sloping-front mean q from the premier's own toe Hm0/Tp/zs, post-storm USACE 2012 "
    "crest, 260 m frontage; peak 31.7 m3/s at 10-30 00 UTC, 0.29 Mm3) at the lake's ocean "
    "end, 841 m from mark 6122. Pair: naccs-premier. Sensitivity forcing, not a premier "
    "candidate.",
    extra_discharge=DATA / "discharge_v4" / "deal_lake_overtopping_v4_refreeze.nc",
)

# 2026-10-11 (user): the v3 reference re-run to MATCH v4 — the shared-bed-fix pair on v4's
# exact wind + pressure (the same NACCS-blend files, staged by `meteo_from`, which refuses
# if any v3 active face falls outside the blend grid). The 10-05 `bed-v4fixes` runs carry
# the pre-10-06 meteo (ERA5 sampled half a cell off, FINDINGS part 4 (e)); a run staged
# now also gets the corner-fixed AORC rain. v3 has no infiltration (Domain), as above.
_V3.update(
    {
        f"{n}+wind-naccs": replace(
            _V3[n],
            name=f"{n}+wind-naccs",
            description=f"{n} with the 10 m wind + MSL pressure replaced by v4's "
            "NACCS-blend field (data/wind_v4/naccs_blend). Pair: "
            f"{n} (pre-10-06 ERA5). Candidate v3 reference matching the v4 premier "
            "(user 2026-10-11).",
            meteo_from=_NACCS_BLEND,
        )
        for n in ("bed-v4fixes+wave-dt3600", "bed-v4fixes+naccs-nowaves")
    }
)


# ── PHASE 4 (2026-10-19, user; STATUS FINAL AUDIT): the re-baseline on the SEEDED engine ─
# Candidate names `p4-…` while they run; after the read the winners are renamed into place
# (`naccs-premier`, …) and the current runs parked with their rows frozen — the 10-11 recipe.
# The engine is not an arm field: the job sets SFINCS_BIN to the seeded build
# (`v2.3.3-winddir-igk-igseed-wmseed-1-gf11`). Every p4 arm stages from the 10-17 template
# (moved inflows) at `snapwave_niter` 200 (the premier waves' own value, user 10-17).
#   p4-premier                     the new premier: the lower-only lake-fixed bed, `cnb` 1.5,
#                                  ERA5 pressure inside the blend, and the `snapbeach` wavemaker
#   p4-premier-repeat              identical — the seeded engine must repeat it exactly
#   p4-premier+wave-nowavemaker    the wavemaker's effect (user 10-17: measured, not assumed)
#   p4-nowaves                     SnapWave off
#   p4-premier+rain-cnb1.0 / 2.38  wetter (AMC II) / drier (AMC I) soil
#   p4-premier+rain-off            no rain: the waves-ON rain / coastal split (user 10-20)
#   bed-nobuildings+p4-premier     the building burn's effect on the apex band (§55)
#   bed-breach-wreck0 / -wreck165+p4-premier   the breach sensitivity (user 10-15 / 10-17)
#   p4-premier+src-deal-overtop    the Deal Lake overtopping inflow; its forcing is from the
#                                  UNSEEDED 10-11 premier's waves (user 10-19: run it, flagged)
#   null-rhoa1.2501 / 1.2499+p4-premier   the waves-on noise band through the peak (10-17)
# Horton infiltration: dropped from Phase 4 (user 10-19; the cnb ladder brackets infiltration).
# The *_creeks beds (2026-10-21): each Phase 4 bed + Beach Creek + the Delaware Bay creek beds
# (logs/creek_beds_2026-10-20/; FINDINGS part 4 (h)). The *_creeks_cohansey beds (2026-10-24,
# user: folded into the Phase 4 re-run with the NLD Keansburg weir and the cnb netCDF fix):
# the same recipes with riverbeds_hierarchy_v4c (logs/cohansey_fix_2026-10-23/).
_P4_BED = "_subgrid_refreeze_lakes_min_creeks_cohansey"
_NACCS_BLEND_P_ERA5 = DATA / "wind_v4" / "naccs_blend_p_era5"
_P4_WAVES = replace(
    _V4_PREMIER_WAVES,
    wavemaker=True,
    wavemaker_line=DATA / "wavemakers_v4" / "v4_wavemaker_5m_mhw_snapbeach.geojson",
)
_P4_WHY = (
    " Phase 4 candidate (seeded engine, 2026-10-19); renamed into place after the read."
)
_p4 = replace(
    _V4_REFREEZE["naccs-premier"],
    name="p4-premier",
    waves=_P4_WAVES,
    description="The new v4 premier candidate: naccs-premier on the lower-only lake-fixed bed "
    "(_subgrid_refreeze_lakes_min_creeks_cohansey), the Keansburg levee system on the "
    "USACE NLD line (data/structures_v4/sfincs.weir, 10-24), curve number with recovery (cnb, AMC factor 1.5), the "
    "NACCS-blend wind with ERA5 pressure inside the blend (data/wind_v4/naccs_blend_p_era5), "
    "the moved inflows (template 10-17) and the snap-seaward-of-beach wavemaker line "
    "(8 pieces, 157.7 km; logs/wavemaker_v4_2026-10-17/)." + _P4_WHY,
    subgrid_from=_P4_BED,
    meteo_from=_NACCS_BLEND_P_ERA5,
    cnb_effective=1.5,
)


def _p4_arm(name: str, description: str, **changes) -> Experiment:
    return replace(_p4, name=name, description=description + _P4_WHY, **changes)


_V4_REFREEZE.update(
    {
        "p4-premier": _p4,
        "p4-premier-repeat": _p4_arm(
            "p4-premier-repeat",
            "p4-premier, identical: on the seeded engine it must repeat bit for bit.",
        ),
        "p4-premier+wave-nowavemaker": _p4_arm(
            "p4-premier+wave-nowavemaker",
            "p4-premier with the wavemaker OFF (IG computed but not in the water, as the "
            "10-11 premier). Pair: p4-premier — the wavemaker's effect.",
            waves=replace(_P4_WAVES, wavemaker=False),
        ),
        "p4-nowaves": _p4_arm(
            "p4-nowaves",
            "p4-premier with SnapWave off (one flag). Pair: p4-premier.",
            waves=WaveConfig(use_waves=False),
        ),
        **{
            f"p4-premier+rain-cnb{e}": _p4_arm(
                f"p4-premier+rain-cnb{e}",
                f"p4-premier with the cnb antecedent-moisture factor {e} "
                f"({'AMC II, wetter' if e == '1.0' else 'AMC I, drier'} soil than the "
                "premier's 1.5). Pair: p4-premier.",
                cnb_effective=float(e),
            )
            for e in ("1.0", "2.38")
        },
        "p4-premier+rain-off": _p4_arm(
            "p4-premier+rain-off",
            "p4-premier with the rain forcing removed (netamprfile and the infiltration "
            "keys stripped: SFINCS infiltration acts only on rain, model.py). The waves-ON "
            "twin for splitting flooding into "
            "rain and coastal: the 10-20 split had only waves-off twins (user 10-20). "
            "Pair: p4-premier.",
            rain=False,
        ),
        "bed-nobuildings+p4-premier": _p4_arm(
            "bed-nobuildings+p4-premier",
            "p4-premier on the same bed WITHOUT the building burn "
            "(_subgrid_refreeze_lakes_min_nobuildings_creeks_cohansey: the premier's recipe "
            "minus bed_buildings_v4_cap10; logs/nobuildings_2026-10-19/). Pair: p4-premier.",
            subgrid_from="_subgrid_refreeze_lakes_min_nobuildings_creeks_cohansey",
        ),
        **{
            f"bed-breach-{v}+p4-premier": _p4_arm(
                f"bed-breach-{v}+p4-premier",
                f"p4-premier on the breach bed _subgrid_breach_{v}_creeks_cohansey: Wreck Pond "
                "channel at "
                f"{'0.0' if v == 'wreck0' else '1.65'} m NAVD88 + the Mantoloking cuts "
                "(post-storm EAARL-B), n 0.025 on the cut, open all run — an upper bound "
                "(FINDINGS part 4 (h)). Pair: p4-premier.",
                subgrid_from=f"_subgrid_breach_{v}_creeks_cohansey",
            )
            for v in ("wreck0", "wreck165")
        },
        "p4-premier+src-deal-overtop": _p4_arm(
            "p4-premier+src-deal-overtop",
            "p4-premier + the Deal Lake EurOtop overtopping inflow. ⚠️ The inflow was "
            "derived from the UNSEEDED 10-11 premier's toe waves (user 10-19: run it, "
            "flagged; re-derive only if p4-premier's toe waves move much). Pair: p4-premier.",
            extra_discharge=_V4_REFREEZE[
                "naccs-premier+src-deal-overtop"
            ].extra_discharge,
        ),
        **{
            f"null-rhoa{r}+p4-premier": _p4_arm(
                f"null-rhoa{r}+p4-premier",
                f"p4-premier with rhoa {r} (template 1.25): a NULL perturbation. The two "
                "null copies give the waves-on noise band through the peak as a spread "
                "(FINDINGS §44 (e); user 10-17). Pair: p4-premier.",
                rhoa=float(r),
            )
            for r in ("1.2501", "1.2499")
        },
    }
)
# v3's reference pair, re-run on the seeded engine under NEW names (user 10-19), so the
# 10-11 unseeded runs and their rows stay beside them.
_V3.update(
    {
        "p4-ref": replace(
            _V3["bed-v4fixes+wave-dt3600+wind-naccs"],
            name="p4-ref",
            description="bed-v4fixes+wave-dt3600+wind-naccs re-run on the seeded engine "
            "(the v3 reference for Phase 4)." + _P4_WHY,
        ),
        "p4-ref-nowaves": replace(
            _V3["bed-v4fixes+naccs-nowaves+wind-naccs"],
            name="p4-ref-nowaves",
            description="bed-v4fixes+naccs-nowaves+wind-naccs re-run on the seeded engine "
            "(the v3 reference's waves-off twin)." + _P4_WHY,
        ),
    }
)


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


def _calm_arm(name: str, description: str, calm: CalmForcing) -> Experiment:
    return replace(
        _V4_REFREEZE["p4-nowaves"],
        name=name,
        description=description,
        subgrid_from="_subgrid_modern2026",
        meteo_from=None,
        rain=False,
        infiltration=False,
        cnb_effective=None,
        calm=calm,
    )


_CALM_T0 = "20121012 000000"
_STILL_TSTOP = "20121013 000000"
#: Mean LMSL -> NAVD88 over the 241 points: where the tide arms start (points_241.csv).
_TIDE_MEAN_OFFSET = -0.082
#: The tidal twin's boundary files (EC2015, logs/modern_bed_2026-10-30/tide/README.md).
_TIDE_DIR = Path("/scratch/tpj8/nj_bight_sfincs_data/modern_2026/derived/tide")
#: The collaborator's comparison (user 10-28 / 29 / 30): waves, wind, rain, rivers off, modern
#: land + beach under the Phase 4 channels and fixes; face z is SnapWave's alone, so the mesh
#: and the domain stay swz's (FINDINGS §63 (a)). Offsets 0.61 / 1.22 m are the 2 ft / 4 ft.
_CALM_ARMS: dict[str, Experiment] = {
    **{
        f"bed-modern+still-{ft}ft": _calm_arm(
            f"bed-modern+still-{ft}ft",
            f"Calm still water at VDatum MHHW + {s} m ({ft} ft): boundary constant, start on "
            "the same sloped surface, connected through the sills and weirs. Nothing holds the "
            "slope up, so it relaxes: read the start or the first zsmax block (nj_sfincs/calm.py).",
            CalmForcing(s, "mhhw", _CALM_T0, _STILL_TSTOP),
        )
        for ft, s in (("2", 0.61), ("4", 1.22))
    },
    **{
        f"bed-modern+tide-{ft}ft": _calm_arm(
            f"bed-modern+tide-{ft}ft",
            f"EC2015 astronomical tide + {s} m ({ft} ft) at the boundary, 10-12 to 11-13 (first "
            "2.5 d spin-up). Unscaled, C&D Canal point as is, rivers off (user 10-30). zsmax in "
            "3 h blocks gives the mean higher-high and the max at every face.",
            CalmForcing(
                s,
                str(_TIDE_DIR / f"sfincs_netbndbzsbzifile_tide_ec2015_{tag}.nc"),
                _CALM_T0,
                "20121113 000000",
                level_m=round(s + _TIDE_MEAN_OFFSET, 3),
                dtmapout=21600.0,
                dtmaxout=10800.0,
            ),
        )
        for ft, s, tag in (("2", 0.61, "p061"), ("4", 1.22, "p122"))
    },
}
#: 2026-11-07: the same four calm arms with the Elizabeth River South + Rahway South Branch
#: levees as weirs, re-tied to the 2026 ground (logs/walls_elizabeth_rahway_modern_2026-11-06/).
#: NEW arms, because the four above are scored runs; each pairs with its namesake without the
#: suffix (one file changed: sfincs.weir). Overpeck dam IN, as in the template's weir.
_CALM_ARMS.update(
    {
        f"{k}+weir-elizabeth-rahway": replace(
            e,
            name=f"{k}+weir-elizabeth-rahway",
            description=e.description
            + " + the Elizabeth / Rahway levees as weirs on 2026 ground (pair: "
            + k
            + ").",
            weir_from=DATA
            / "structures_v4"
            / "sfincs_modern_elizabeth_rahway_ground.weir",
        )
        for k, e in list(_CALM_ARMS.items())
    }
)


EXPERIMENTS_BY_DOMAIN: dict[str, dict[str, Experiment]] = {
    "v1_monmouth": {},
    "v1_5_raritan": _V1_5_RARITAN,
    "v1_5_raritan_z15": _V1_5_RARITAN,
    # Frozen archive fixture, score-only (scripts/score_v2_barnegat.py, retired 2026-10-15, in git history): its five
    # archived runs are RESCORED in place, never staged from a config.
    "v2_barnegat": {},
    # DONE 2026-09-24; reference = naccs-premier on the repaired mask (FINDINGS §50).
    "v3": _V3,
    # FROZEN 2026-09-28; waves-off design-gate arms only, no waves-on premier yet.
    "v4": _V4,
    # 2026-10-02: the head-of-tide variants of v4 (A / A+, the river-cut memo) run v4's
    # own arms, so each pairs against v4 and against the other run for run.
    "v4_hot": _V4,
    "v4_hot_plus": _V4_HOT_PLUS,
    "v4_hot_plus_walls": _V4_HOT_PLUS_WALLS,
    # Re-baselined 2026-10-11: naccs-premier = the NACCS-blend wind pair (above).
    "v4_refreeze": _V4_REFREEZE,
    # 2026-10-28 (FINDINGS §63): the Phase 4 premier and its waves-off twin with SnapWave on
    # the flow's bed. Pairs: p4-premier vs v4_refreeze's (the effect); p4-nowaves vs
    # v4_refreeze's must be BIT-IDENTICAL (the flow never reads face z, §63 (a)).
    # 2026-10-29 (user): the premier moved here; the null band and the lake arms re-run on it
    # (their lake answers came from the old wave bed).
    "v4_refreeze_swz": {
        k: _V4_REFREEZE[k]
        for k in (
            "p4-premier",
            "p4-nowaves",
            "p4-premier-repeat",
            "null-rhoa1.2501+p4-premier",
            "null-rhoa1.2499+p4-premier",
            "p4-premier+src-deal-overtop",
            "p4-premier+wave-nowavemaker",
        )
    }
    | {
        # 2026-10-30: the northern Arthur Kill sill test (logs/akn_sill_2026-10-30/), waves-off
        # so a bed swap is complete and the pair against p4-nowaves is well-conditioned.
        "bed-aknsill+p4-nowaves": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="bed-aknsill+p4-nowaves",
            description="p4-nowaves with a Sandy-era channel carved through the northern Arthur "
            "Kill sill (_subgrid_p4_aknsill; akn_sill_sandy_v4, ASSUMED depth). Pair: p4-nowaves.",
            subgrid_from="_subgrid_p4_aknsill",
        ),
        # 2026-11-03: the lower Mullica + the river_drain sills (logs/mullica_bed_2026-11-03/),
        # waves-off: the flow never reads face z, so the 1.0.0 wave bed can stay as it is.
        "bed-hierv4d+p4-nowaves": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="bed-hierv4d+p4-nowaves",
            description="p4-nowaves on the 1.0.0 flow bed with riverbeds_hierarchy_v4d for "
            "v4c: the lower Mullica from NOS 1935 / ENC soundings, and new hierarchy reaches "
            "on the Tuckahoe (lower), Toms, Cedar Ck (Barnegat), Westecunk, Raccoon and Mantua "
            "(most of the last four an ASSUMED sloping section). _subgrid_p4_hierv4d. "
            "Pair: p4-nowaves.",
            subgrid_from="_subgrid_p4_hierv4d",
        ),
        # 2026-11-04: bridge decks out of the bed (logs/decks_2026-11-04/), on the v4d bed,
        # waves-off: the flow never reads face z.
        "bed-decks+bed-hierv4d+p4-nowaves": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="bed-decks+bed-hierv4d+p4-nowaves",
            description="bed-hierv4d+p4-nowaves with deck_fix_v4 painted LAST, lower-only: the "
            "bridge decks and viaducts that lidar put in the bed (529 OSM bridge sites) replaced "
            "by the channel or ground either side, or by CUDEM where the USACE 2010 lidar holds "
            "the deck (an ASSUMED bed). _subgrid_p4_decks. Pair: bed-hierv4d+p4-nowaves (the "
            "decks alone) and p4-nowaves.",
            subgrid_from="_subgrid_p4_decks",
        ),
        # 2026-11-03: developed-land Manning (logs/developed_manning_2026-11-03/): NLCD 22-24
        # IN NJ -> n 0.04 on 1.0.0's exact bed, waves-off (the flow never reads face z).
        "bed-devmanning+p4-nowaves": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="bed-devmanning+p4-nowaves",
            description="p4-nowaves with NLCD developed classes 22-24 in New Jersey at "
            "Manning n 0.04 (manning_developed_v4, painted before manning_water_v4; PA / DE "
            "/ Staten Island keep NLCD n) on Model 1.0.0's flow bed (_subgrid_p4_devmanning; "
            "bed tables bit-identical). Pair: p4-nowaves.",
            subgrid_from="_subgrid_p4_devmanning",
        ),
        # 2026-11-04: v4e = v4d + the Christina's Wilmington plug opened, and the channel-Manning
        # arm on the same bed (logs/tidal_reach_2026-11-04/).
        "bed-hierv4e+p4-nowaves": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="bed-hierv4e+p4-nowaves",
            description="p4-nowaves on the 1.0.0 flow bed with riverbeds_hierarchy_v4e for v4c: v4d + the "
            "Christina's Wilmington plug opened from eHydro CR_02_UPR 2015 + NOS H10042 1982. "
            "_subgrid_p4_hierv4e. Pair: bed-hierv4d+p4-nowaves.",
            subgrid_from="_subgrid_p4_hierv4e",
        ),
        "bed-hierv4e+manchan+p4-nowaves": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="bed-hierv4e+manchan+p4-nowaves",
            description="bed-hierv4e+p4-nowaves with manning_channel_v4e: n 0.02 on every hierarchy-painted channel pixel, "
            "painted after manning_water_v4 (the reach-head channels lose the marsh n 0.03-0.14). Bed tables bit-identical "
            "to _subgrid_p4_hierv4e. _subgrid_p4_hierv4e_manchan. Pair: bed-hierv4e+p4-nowaves; also p4-nowaves.",
            subgrid_from="_subgrid_p4_hierv4e_manchan",
        ),
        # 2026-11-03: the Overpeck tidal dam bracket (logs/ironbound_overpeck_2026-11-03/),
        # waves-off so the pair against p4-nowaves is well-conditioned; one file differs
        # (sfincs.weir, through Experiment.weir_from).
        "p4-nowaves+weir-overpeck-open": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="p4-nowaves+weir-overpeck-open",
            description="p4-nowaves with the Overpeck tidal dam (NID NJ00799) weir line "
            "REMOVED: gates and stoplogs open, the creek meets the Hackensack over the bed's "
            "own lanes (0.44 m on the mesh; 1.57 m as built). Bypass sill, Keansburg system "
            "and the -1.005 m pool start unchanged. Bounds the gates-held assumption from "
            "below. Pair: p4-nowaves.",
            weir_from=DATA / "structures_v4" / "sfincs_overpeck_open.weir",
        ),
        "p4-nowaves+weir-overpeck-high": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="p4-nowaves+weir-overpeck-high",
            description="p4-nowaves with the Overpeck tidal dam crest raised 1.74 -> 3.28 m "
            "(the walkway, 11.75 ft NGVD29 via VDatum): closed to the deck, so Sandy "
            "(2.5-2.6 m outside) never overtops it and the valley fills only over the bypass "
            "sill (1.57 m on the mesh) and by rain. Bounds the dam from above. "
            "Pair: p4-nowaves.",
            weir_from=DATA / "structures_v4" / "sfincs_overpeck_high.weir",
        ),
        # 2026-11-05: Elizabeth River South (RB + LB) + Rahway South Branch RB levees as weirs
        # (logs/walls_elizabeth_rahway_2026-11-05/), on top of Overpeck open; waves-off, one file differs.
        "p4-nowaves+weir-elizabeth-rahway+weir-overpeck-open": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="p4-nowaves+weir-elizabeth-rahway+weir-overpeck-open",
            description="p4-nowaves+weir-overpeck-open plus the USACE Elizabeth River Right / Left Bank South "
            "(NLD 4505000007 / -09) and Rahway River South Branch RB (4505000027) levee + floodwall lines at the NLD "
            "crest (3.0-3.9 m), the 85 m Bayway wall (no NLD height: lidar ground), 3 end tie-ins and 11 ground "
            "guards at the lidar ridge. Gates closed. Pair: p4-nowaves+weir-overpeck-open.",
            weir_from=DATA
            / "structures_v4"
            / "sfincs_overpeck_open_elizabeth_rahway_ground.weir",
        ),
        # 2026-11-01: the first 1.x runs, on the modern bed (logs/modern_bed_2026-11-01/).
        **_CALM_ARMS,
    },
    # 2026-11-06: Model v1.1 (logs/v1_1_premier_2026-11-06/README.md): 1.0.0's premier on the v1.1c
    # flow bed, SnapWave on that bed (the domain's face z comes from _subgrid_v1_1c), the Overpeck
    # dam OPEN (user 11-05), and the Elizabeth / Rahway levees as the second option (pick after the
    # levee pair's read). The domain's own premier is named p4-premier (the same name means a different
    # model on each domain, CLAUDE.md §2). Pair: v4_refreeze_swz's p4-premier (Model 1.0.0).
    "v4_refreeze_swz_v11": {
        "p4-premier": replace(
            _V4_REFREEZE["p4-premier"],
            name="p4-premier",
            description="Model v1.1 candidate: p4-premier on the v1.1c flow bed (_subgrid_v1_1c: "
            "riverbeds v4e, deck_fix_v4b, developed-land n 0.04 in NJ, channel n 0.02, Alloway / "
            "Silver Lake pools, ehydro_fill_v4, nbi_open_v4; Little Egg overlay kept) with SnapWave "
            "on the same bed, and the Overpeck tidal dam weir line REMOVED (Keansburg system and "
            "the bypass sill kept). Pair: v4_refreeze_swz/p4-premier.",
            subgrid_from="_subgrid_v1_1c",
            weir_from=DATA / "structures_v4" / "sfincs_overpeck_open.weir",
        ),
        "p4-premier+weir-elizabeth-rahway": replace(
            _V4_REFREEZE["p4-premier"],
            name="p4-premier+weir-elizabeth-rahway",
            description="This domain's p4-premier (Overpeck open) plus the USACE Elizabeth River Right / Left "
            "Bank South (NLD 4505000007 / -09) and Rahway River South Branch RB (4505000027) "
            "levee + floodwall lines at the NLD crest, the Bayway wall, 3 end tie-ins and 11 "
            "ground guards (logs/walls_elizabeth_rahway_2026-11-05/). Gates closed. "
            "Pair: p4-premier (this domain) and v4_refreeze_swz/p4-premier.",
            subgrid_from="_subgrid_v1_1c",
            weir_from=DATA
            / "structures_v4"
            / "sfincs_overpeck_open_elizabeth_rahway_ground.weir",
        ),
        # 2026-11-06: the v1.2a bed test (logs/relevance_fixes_2026-11-06/): waves-off, Overpeck open, v1.1c
        # bed vs v1.1c + the five relevance-fix overlays. Pair: this domain's p4-nowaves.
        "p4-nowaves": replace(
            _V4_REFREEZE["p4-nowaves"],
            description="Waves-off reference on the v1.1 domain: p4-nowaves on the v1.1c flow bed with the "
            "Overpeck dam open (= this domain's p4-premier without SnapWave).",
            subgrid_from="_subgrid_v1_1c",
            weir_from=DATA / "structures_v4" / "sfincs_overpeck_open.weir",
        ),
        # 2026-11-12: the Gloucester culverts (user eye check 11-09, crests #1 / #13 / #16 of logs/crests_2026-11-09):
        # open highway culverts the bed reads as solid embankments, added as engine culverts (drnfile type 2), no bed
        # edit. Waves-off, paired with this domain's p4-nowaves. logs/culverts_drn_2026-11-12/README.md.
        "p4-nowaves+struct-culverts-gloucester": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="p4-nowaves+struct-culverts-gloucester",
            description="p4-nowaves (this domain) + 7 open culverts as SFINCS drainage structures (type 2, Q = par1 "
            "sqrt(dh), both ways, no sill), NJDOT 0817154 / 0817155 (Little Timber Creek, Moss Branch under US 130), "
            "0820166 (Little Timber Creek under I-295), 0821157 / 0821158 (Still Run under I-295 & US 130 and CR 653), "
            "0821154 / 0821156 (Pargey Creek, London Branch under I-295 & US 130): par1 9-52 m2.5/s from the NJDOT "
            "span, skew, lidar invert and an assumed rise (data/structures_v4/gloucester_culverts_v11.drn). The bed, "
            "mask and weirs are this domain's. Pair: p4-nowaves (this domain).",
            subgrid_from="_subgrid_v1_1c",
            weir_from=DATA / "structures_v4" / "sfincs_overpeck_open.weir",
            drn_from=DATA / "structures_v4" / "gloucester_culverts_v11.drn",
        ),
        "bed-v12a+p4-nowaves": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="bed-v12a+p4-nowaves",
            description="p4-nowaves (this domain) on _subgrid_v1_2a = v1.1c + raritan_mouth_fix_v4, "
            "gmrt_gap_fix_v4, nj36_deck_recut_v4, greategg_plug_fix_v4, barnegat_flat_fix_v4 (all :min; "
            "logs/relevance_fixes_2026-11-06/VERDICTS.md). Pair: p4-nowaves (this domain).",
            subgrid_from="_subgrid_v1_2a",
            weir_from=DATA / "structures_v4" / "sfincs_overpeck_open.weir",
        ),
        # 2026-11-09: the Cape May back-bay tests (logs/capemay_tests_2026-11-09/README.md; the diagnosis is
        # logs/capemay_backbay_2026-11-09/README.md). Test 1, waves-ON: Model 1.1.0 with the SnapWave boundary Hs x 1.3
        # (CORA -> STWAVE at the 8 m line); one input file differs (snapwave.bhs). Pair: p4-premier+weir-elizabeth-rahway.
        "p4-premier+wave-hs130+weir-elizabeth-rahway": replace(
            _V4_REFREEZE["p4-premier"],
            name="p4-premier+wave-hs130+weir-elizabeth-rahway",
            description="Model 1.1.0 (p4-premier+weir-elizabeth-rahway, this domain) with the SnapWave boundary wave "
            "height x 1.3 at all 69 support points (data/waves_v4/cora_waves_v4_hs130.nc: CORA hs x 1.3; Tp, direction, "
            "nodes, times unchanged). Asks whether the Cape May back-bay deficit is the incident waves (SnapWave/STWAVE "
            "0.77 at the 8 m line). A forcing sensitivity, not a candidate. Pair: p4-premier+weir-elizabeth-rahway.",
            waves=replace(
                _P4_WAVES,
                wave_point_dataset=DATA / "waves_v4" / "cora_waves_v4_hs130.nc",
            ),
            subgrid_from="_subgrid_v1_1c",
            weir_from=DATA
            / "structures_v4"
            / "sfincs_overpeck_open_elizabeth_rahway_ground.weir",
        ),
        # Test 3, waves-OFF bed arms on this domain's p4-nowaves (the flow never reads face z, FINDINGS §63 (f)).
        "bed-inlets1m+p4-nowaves": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="bed-inlets1m+p4-nowaves",
            description="p4-nowaves (this domain) on _subgrid_v1_1c_inlets1m = v1.1c + inlets_deepen1m_capemay_v4:min: the "
            "wet bed (< 0 m NAVD88) within 600 m of the Great Egg, Corson, Townsends, Hereford and Cape May Inlet axes "
            "lowered 1 m (an ASSUMED bed: a conveyance sensitivity, not a survey). Pair: p4-nowaves (this domain).",
            subgrid_from="_subgrid_v1_1c_inlets1m",
            weir_from=DATA / "structures_v4" / "sfincs_overpeck_open.weir",
        ),
        "bed-marshnhalf+p4-nowaves": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="bed-marshnhalf+p4-nowaves",
            description="p4-nowaves (this domain) on _subgrid_v1_1c_marshnhalf = v1.1c with manning_marsh_half_capemay_v4 "
            "painted after manning_developed_v4: NLCD 95 marsh in the Cape May County Atlantic back bays at n 0.0225 "
            "(half of 0.045); lake and channel n still win. Bed tables as v1.1c. Pair: p4-nowaves (this domain).",
            subgrid_from="_subgrid_v1_1c_marshnhalf",
            weir_from=DATA / "structures_v4" / "sfincs_overpeck_open.weir",
        ),
        # Test 2: the inlet-setup BRACKET and its zero-lift control (same five lines, set-up 0), waves-OFF.
        # Pairs: bracket vs p4-nowaves (what the lift buys); control vs p4-nowaves (what the lines alone do);
        # bracket vs control (the lift alone).
        "BRACKET+inlet-setup+p4-nowaves": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="BRACKET+inlet-setup+p4-nowaves",
            description="INADMISSIBLE upper bound: p4-nowaves (this domain) + NACCS's bay-minus-offshore lift "
            "(24.84 h mean, >= 0; 0.01-0.54 m, per inlet) imposed across the Great Egg, Corson, Townsends, Hereford "
            "and Cape May Inlet mouths by the engine's wavemaker set-up input (data/inlet_setup_v4/setup, wmfred 1.0). "
            "Pair: p4-nowaves and p4-nowaves+tide-inletlines0 (this domain).",
            subgrid_from="_subgrid_v1_1c",
            weir_from=DATA / "structures_v4" / "sfincs_overpeck_open.weir",
            wavemaker_setup_from=DATA / "inlet_setup_v4" / "setup",
            bracket="inlet-setup",
        ),
        "p4-nowaves+tide-inletlines0": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="p4-nowaves+tide-inletlines0",
            description="Mechanism control for BRACKET+inlet-setup: p4-nowaves (this domain) with the same five "
            "inlet-mouth wavemaker lines at ZERO set-up (data/inlet_setup_v4/setup0): what the lines alone do to the "
            "tide and the crest. Not a candidate. Pair: p4-nowaves (this domain).",
            subgrid_from="_subgrid_v1_1c",
            weir_from=DATA / "structures_v4" / "sfincs_overpeck_open.weir",
            wavemaker_setup_from=DATA / "inlet_setup_v4" / "setup0",
        ),
        # 2026-11-12 (user standing decision 11-09): the rain-OFF twin of Model 1.1.0 is the standard run for MOTF
        # comparisons (MOTF is a surge extent: it contains no rain). Waves on, one flag differs. Pair: 1.1.0.
        "p4-premier+rain-off+weir-elizabeth-rahway": replace(
            _V4_REFREEZE["p4-premier+rain-off"],
            name="p4-premier+rain-off+weir-elizabeth-rahway",
            description="Model 1.1.0 (p4-premier+weir-elizabeth-rahway, this domain) with the rain forcing removed "
            "(netamprfile and the infiltration keys stripped, as v4_refreeze's p4-premier+rain-off): the standard "
            "rain-off twin for MOTF comparisons (user 11-09). Pair: p4-premier+weir-elizabeth-rahway (this domain).",
            subgrid_from="_subgrid_v1_1c",
            weir_from=DATA
            / "structures_v4"
            / "sfincs_overpeck_open_elizabeth_rahway_ground.weir",
        ),
        # 2026-11-12 (user): Keansburg at its 2012 crests (logs/keansburg_breach_2026-11-09/README.md, "Decision
        # 2026-11-12"). Waves-OFF, so the pair is well-conditioned; one file differs (sfincs.weir), and only in 15
        # Keansburg dune vertices (the 2014 beach fill out, the Carr Ave gap open). The waves-off twin of 1.1.0
        # (Elizabeth / Rahway levees in) did not exist on this domain, so it is registered as the pair.
        "p4-nowaves+weir-elizabeth-rahway": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="p4-nowaves+weir-elizabeth-rahway",
            description="Waves-off twin of Model 1.1.0: this domain's p4-nowaves (Overpeck open) plus the "
            "Elizabeth / Rahway levees (the 1.1.0 weir file; 819 engine u/v). Pair: p4-nowaves (this domain) for "
            "the levees; p4-premier+weir-elizabeth-rahway for SnapWave.",
            subgrid_from="_subgrid_v1_1c",
            weir_from=DATA
            / "structures_v4"
            / "sfincs_overpeck_open_elizabeth_rahway_ground.weir",
        ),
        "p4-nowaves+weir-elizabeth-rahway+weir-keansburg-2012crest": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="p4-nowaves+weir-elizabeth-rahway+weir-keansburg-2012crest",
            description="p4-nowaves+weir-elizabeth-rahway (this domain) with the Keansburg bayfront dune at its "
            "2012 crests: 15 weir vertices that the 2014 USACE fill raised > 0.3 m above the 2010 pre-storm lidar "
            "set back to it (the Carr Ave gap K2 4.36-5.22 -> 2.73-4.64 m, 2 at -74.139, 3 on the K3 reach; "
            "data/structures_v4/sfincs_overpeck_open_elizabeth_rahway_keansburg_2012crest.weir, 819 engine u/v). "
            "No Pews Creek tide gate (built 2016-20; in neither the weir nor the bed). "
            "Pair: p4-nowaves+weir-elizabeth-rahway (this domain).",
            subgrid_from="_subgrid_v1_1c",
            weir_from=DATA
            / "structures_v4"
            / "sfincs_overpeck_open_elizabeth_rahway_keansburg_2012crest.weir",
        ),
        # 2026-11-13 (user decisions 11-12, logs/weirs_dikes_levees_2026-11-12/README.md "Pair prepared 11-13"): the
        # Delaware-side NLD levees + diked impoundments as weirs, Pennsauken skipped, Hancocks Bridge left open, the
        # Cohansey (Bacons Neck Rd) tide gate SHUT + a type-3 check valve. Waves-OFF, so the pair is well-conditioned;
        # two files differ (sfincs.weir: 1.1.0's lines + 25 appended polylines; + sfincs.drn). Engine u/v 3571.
        "p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-elizabeth-rahway": replace(
            _V4_REFREEZE["p4-nowaves"],
            name="p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-elizabeth-rahway",
            description="p4-nowaves+weir-elizabeth-rahway (this domain) plus, appended to the 1.1.0 weir file: the "
            "Rohm & Haas (NLD 1305000013), Chester (4805000005) and Henby Creek (1205000139 / -140) levees at the "
            "NLD crest; 20 diked-impoundment lines (Forsythe West Pool, Tuckahoe WMA x2, 9 Delaware-bayshore "
            "over-reach outlines at the r 60 m lidar ridge, 8 agri NLD / NWI alignments); and the Cohansey gate = "
            "the Bacons Neck Rd levee (NLD 1205000177) SHUT at its NLD 1.80 m across the tide-gate opening the "
            "lidar reads as open water (data/structures_v4/sfincs_overpeck_open_elizabeth_rahway_dikes_levees_"
            "cohansey_ground.weir, 3571 engine u/v). Drainage: the Cohansey gate as a type-3 check valve, Pine "
            "Mount meadow -> Cohansey side, Q = 6.2 sqrt(dh) (ASSUMED 2 x 48 in pipes; "
            "data/structures_v4/cohansey_bacons_neck_gate_checkvalve.drn). Pennsauken skipped, Hancocks Bridge "
            "open. Pair: p4-nowaves+weir-elizabeth-rahway (this domain).",
            subgrid_from="_subgrid_v1_1c",
            weir_from=DATA
            / "structures_v4"
            / "sfincs_overpeck_open_elizabeth_rahway_dikes_levees_cohansey_ground.weir",
            drn_from=DATA
            / "structures_v4"
            / "cohansey_bacons_neck_gate_checkvalve.drn",
        ),
    },
    # The breach arms, each on a domain whose face z comes from its own breach bed.
    "v4_refreeze_swz_wk0": {
        k: _V4_REFREEZE[k] for k in ("bed-breach-wreck0+p4-premier",)
    },
    "v4_refreeze_swz_wk165": {
        k: _V4_REFREEZE[k] for k in ("bed-breach-wreck165+p4-premier",)
    },
    # 2026-10-30 (user): buildings in the waves, measured. SnapWave on bare ground; p4-premier
    # keeps buildings in the flow (pair: v4_refreeze_swz's p4-premier = buildings in the waves),
    # bed-nobuildings drops them from the flow too (pair: this domain's p4-premier).
    "v4_refreeze_swz_bare": {
        k: _V4_REFREEZE[k] for k in ("p4-premier", "bed-nobuildings+p4-premier")
    },
    # nj2 (Model 2.0, 2026-11-14): the MESH domain, building then frozen — no arms (they live on
    # nj2_bed2012 / nj2_bed2026 after the freeze; logs/nj2_freeze_2026-11-14/README.md).
    "nj2": {},
    # nj3 (Model 3.0, building since 2026-12-17): the MESH domain, no arms (as nj2's).
    "nj3": {},
    # nj3r (Model 3.0 rule-built, 2026-12-19): the MESH domain, no arms yet.
    "nj3r": {},
    # nj30 (Model 3.0's frozen mesh): the MESH domain, no arms; they live on nj30_bed2012.
    "nj30": {},
    "nj30_bed2026": {},  # registered 12-28; arms wait for its structure set (Pond Creek berm)
}


# 2026-11-12 (user decisions 11-12; poster 11-13): Sandy on the 2026 bed ("if Sandy happened today"), Model 1.1.0's
# twin. Model 1.1.0 (this domain's p4-premier+weir-elizabeth-rahway: waves on, rain on, Overpeck dam open, SnapWave on
# the v1.1c wave bed) with only the ground and today's structures changed: the modern b bed (_subgrid_modern2026b,
# built from v1.1c's base tiers with v1.1c's fixes, user-approved + audited 11-06, logs/modern_bed_b_2026-11-06/;
# hard-linked here with this domain's sfincs.nc, so face z = 1.1.0's wave bed), the Elizabeth / Rahway levees re-tied to
# 2026 ground, Port Monmouth as built by 2026 with the Pews Creek tide gate SHUT (logs/portmonmouth_2026bed_2026-11-12/,
# variant b) and a type-3 check valve through it, marsh -> bay (variant c), the Overpeck dam OPEN as in 1.1.0.
# ADDITIVE: no existing arm changes. Engine weir u/v 864 (float32 rule; reports/poster_2026-11-13/weircount/).
EXPERIMENTS_BY_DOMAIN["v4_refreeze_swz_v11"][
    "bed-modernb+p4-premier+struct-pews-checkvalve+weir-elizabeth-rahway+weir-portmonmouth"
] = replace(
    EXPERIMENTS_BY_DOMAIN["v4_refreeze_swz_v11"]["p4-premier+weir-elizabeth-rahway"],
    name="bed-modernb+p4-premier+struct-pews-checkvalve+weir-elizabeth-rahway+weir-portmonmouth",
    description="Sandy on the 2026 bed, PRELIMINARY (an unvalidated bed): Model 1.1.0 (p4-premier+weir-elizabeth-"
    "rahway, this domain: 2012 storm and sea level, waves + rain on, Overpeck dam open, SnapWave on the v1.1c wave "
    "bed) on _subgrid_modern2026b (2026 topo / bathy; buildings and land cover still 2012's; "
    "logs/modern_bed_b_2026-11-06/README.md). Weirs: the Elizabeth / Rahway levees on 2026 ground, the Overpeck "
    "tidal dam line removed, + the Port Monmouth C2 / C3 lines with the Pews Creek tide gate and the Old Port "
    "Monmouth Rd gate SHUT (data/structures_v4/sfincs_modern_overpeck_open_elizabeth_rahway_portmonmouth_ground.weir, "
    "864 engine u/v); drainage: the Pews gate as a type-3 check valve, marsh -> bay, Q = 100.4 sqrt(dh) "
    "(data/structures_v4/portmonmouth_pews_gate_checkvalve.drn; logs/portmonmouth_2026bed_2026-11-12/README.md, "
    "decision 11-12). Pair: p4-premier+weir-elizabeth-rahway (Model 1.1.0, this domain).",
    subgrid_from="_subgrid_modern2026b",
    weir_from=DATA
    / "structures_v4"
    / "sfincs_modern_overpeck_open_elizabeth_rahway_portmonmouth_ground.weir",
    drn_from=DATA / "structures_v4" / "portmonmouth_pews_gate_checkvalve.drn",
)


# 2026-11-12 (user decisions 11-12): the NORMAL-WEATHER calm arms on Model 1.1.0's domain = the re-issue of the
# MHHW + 2 / + 4 ft maps for the climate hazard team, plus the +0 ft tide twins (STATUS backlog "+0 ft tidal twin:
# v1.1 bed + modern b, paired"). Normal weather = closures OPEN (logs/portmonmouth_2026bed_2026-11-12/README.md and
# logs/waackaack_gate_check_2026-11-12/README.md, "Decision"): the Waackaack navigation gate open (segments 13-16
# removed), the Pews Creek stop logs out (1.77 m trail floor), the Port Monmouth tide gate + road gate open (weir (a)),
# the 8 Elizabeth / Rahway NLD closures open (crest lowered to the lidar ground under each), and the Overpeck tidal dam
# SHUT (crest 1.74 m; user 11-12: a normally-shut tide barrier; storm runs keep 1.1.0's removal). One weir file for
# all seven: data/structures_v4/sfincs_modern_normalweather_ground.weir
# (logs/mhhw_v2_2026-11-12/build_weir.py; engine u/v in logs/mhhw_v2_2026-11-12/README.md). Same recipe as the
# 11-01 calm arms (_calm_arm: waves, wind, rain, rivers off; CalmForcing) but on THIS domain's waves-off arm
# (p4-nowaves: the v1.1c flow bed, face z = 1.1.0's wave bed, unused waves-off). The still arms are STAGE-ONLY: the
# still map is read off the connected start (user 11-02), never solved. ADDITIVE: no existing arm changes.
_NW_WEIR = DATA / "structures_v4" / "sfincs_modern_normalweather_ground.weir"
_NW_WHY = (
    " Normal weather, closures OPEN (user 11-12; logs/portmonmouth_2026bed_2026-11-12/README.md + "
    "logs/waackaack_gate_check_2026-11-12/README.md, 'Decision'): Waackaack gate open, Pews stop logs out, Port "
    "Monmouth tide + road gates open, the 8 Elizabeth / Rahway closures open, the Overpeck tidal dam SHUT (a "
    "normally-shut tide barrier; 1.1.0 removes it for storms); weir data/structures_v4/sfincs_modern_normalweather_"
    "ground.weir (logs/mhhw_v2_2026-11-12/README.md)."
)


def _nw_calm_arm(name: str, description: str, calm: CalmForcing, subgrid_from: str) -> Experiment:
    return replace(
        EXPERIMENTS_BY_DOMAIN["v4_refreeze_swz_v11"]["p4-nowaves"],
        name=name,
        description=description + _NW_WHY,
        subgrid_from=subgrid_from,
        weir_from=_NW_WEIR,
        meteo_from=None,
        rain=False,
        infiltration=False,
        cnb_effective=None,
        calm=calm,
    )


def _nw_tide(offset_m: float, tag: str) -> CalmForcing:
    return CalmForcing(
        offset_m,
        str(_TIDE_DIR / f"sfincs_netbndbzsbzifile_tide_ec2015_{tag}.nc"),
        _CALM_T0,
        "20121113 000000",
        level_m=round(offset_m + _TIDE_MEAN_OFFSET, 3),
        dtmapout=21600.0,
        dtmaxout=10800.0,
    )


EXPERIMENTS_BY_DOMAIN["v4_refreeze_swz_v11"].update(
    {
        **{
            f"bed-modernb+still-{ft}ft+weir-normalweather": _nw_calm_arm(
                f"bed-modernb+still-{ft}ft+weir-normalweather",
                f"Calm still water at VDatum MHHW + {s} m ({ft} ft) on the 2026 bed (_subgrid_modern2026b, "
                "logs/modern_bed_b_2026-11-06/README.md), Model 1.1.0's domain: boundary constant, start on the same "
                "sloped surface connected through the sills and weirs. STAGE ONLY: the map is the start "
                "(nj_sfincs/calm.py). Re-issue of v4_refreeze_swz/bed-modern+still-" + ft + "ft (the 11-04 maps; "
                "different domain, bed and weir: not a one-file pair).",
                CalmForcing(s, "mhhw", _CALM_T0, _STILL_TSTOP),
                "_subgrid_modern2026b",
            )
            for ft, s in (("2", 0.61), ("4", 1.22))
        },
        **{
            f"bed-modernb+tide-{ft}ft+weir-normalweather": _nw_calm_arm(
                f"bed-modernb+tide-{ft}ft+weir-normalweather",
                f"EC2015 astronomical tide + {s} m ({ft} ft) at the boundary on the 2026 bed (_subgrid_modern2026b), "
                "Model 1.1.0's domain, 10-12 to 11-13 (first 2.5 d spin-up; logs/modern_bed_2026-10-30/tide/"
                "README.md). zsmax in 3 h blocks -> mean higher-high + month max. Re-issue of v4_refreeze_swz/"
                "bed-modern+tide-" + ft + "ft (the 11-04 maps). Pair (same bed, offset only): "
                "bed-modernb+tide-0ft+weir-normalweather.",
                _nw_tide(s, tag),
                "_subgrid_modern2026b",
            )
            for ft, s, tag in (("2", 0.61, "p061"), ("4", 1.22, "p122"))
        },
        "bed-modernb+tide-0ft+weir-normalweather": _nw_calm_arm(
            "bed-modernb+tide-0ft+weir-normalweather",
            "+0 ft tide twin on the 2026 bed (_subgrid_modern2026b): EC2015 astronomical tide at the boundary on "
            "the NTDE 1983-2001 sea level (VDatum LMSL->NAVD88, the datum the + 2 / + 4 ft arms add to; no "
            "sea-level trend), 10-12 to 11-13, first 2.5 d spin-up (boundary file p000 = p061 - 0.61, "
            "logs/mhhw_v2_2026-11-12/make_tide_p000.py). Pair (one file changed: the subgrid): "
            "p4-nowaves+tide-0ft+weir-normalweather (1.1.0's v1.1c bed); and bed-modernb+tide-0ft-msl2026+weir-normalweather "
            "(the same at 2026 mean sea level).",
            _nw_tide(0.0, "p000"),
            "_subgrid_modern2026b",
        ),
        "p4-nowaves+tide-0ft+weir-normalweather": _nw_calm_arm(
            "p4-nowaves+tide-0ft+weir-normalweather",
            "+0 ft tide twin on Model 1.1.0's own bed (_subgrid_v1_1c): EC2015 astronomical tide at the boundary on "
            "the NTDE 1983-2001 sea level, 10-12 to 11-13, first 2.5 d spin-up (p000, as its pair). Today's "
            "structures on 2012 ground, so the pair isolates the bed. Pair (one file changed: the subgrid): "
            "bed-modernb+tide-0ft+weir-normalweather.",
            _nw_tide(0.0, "p000"),
            "_subgrid_v1_1c",
        ),
        # 2026-11-12 (user): the +0 ft twin at 2026 MEAN SEA LEVEL as well: p000 + the 1992 -> 2026 rise (34 yr x the
        # NOAA CO-OPS trend of the nearest boundary gauge, per point: +0.100 ... +0.174 m, mean 0.148;
        # logs/mhhw_v2_2026-11-12/make_tide_msl2026.py, msl2026_points.csv).
        "bed-modernb+tide-0ft-msl2026+weir-normalweather": _nw_calm_arm(
            "bed-modernb+tide-0ft-msl2026+weir-normalweather",
            "+0 ft tide twin on the 2026 bed at 2026 MEAN SEA LEVEL: EC2015 astronomical tide + VDatum LMSL->NAVD88 "
            "(NTDE 1983-2001, midpoint 1992) + the relative sea-level rise 1992 -> 2026 at each boundary point "
            "(34 yr x the NOAA CO-OPS linear trend of the nearest of Lewes, Cape May, Atlantic City, Sandy Hook, the "
            "Battery and Bergen Point (Kill van Kull arm only): +0.100 ... +0.174 m, mean 0.148 m; boundary file "
            "p000_msl2026, logs/mhhw_v2_2026-11-12/make_tide_msl2026.py), 10-12 to 11-13, first 2.5 d spin-up. "
            "Pair (one file changed: the boundary, + its start level): bed-modernb+tide-0ft+weir-normalweather.",
            _nw_tide(0.148, "p000_msl2026"),
            "_subgrid_modern2026b",
        ),
    }
)


# 2026-11-15 (user): tide twins at the 2025 NJ STAP CENTRAL sea-level projections (Table B2, Atlantic City, "~50 %
# chance" row, above the 1995-2014 mean): 2050 0.40 m (all scenarios), 2100 SSP2-4.5 0.88 m; + 0.059 m NTDE -> STAP
# baseline (Table 4) = boundary offsets 0.459 / 0.939 m on p000 (logs/slr_stap_2026-11-15/make_tide_stap.py). ADDITIVE.
EXPERIMENTS_BY_DOMAIN["v4_refreeze_swz_v11"].update(
    {
        f"bed-modernb+tide-{tag}+weir-normalweather": _nw_calm_arm(
            f"bed-modernb+tide-{tag}+weir-normalweather",
            f"EC2015 astronomical tide + {s} m at the boundary on the 2026 bed (_subgrid_modern2026b), Model 1.1.0's "
            f"domain, 10-12 to 11-13 (first 2.5 d spin-up): {why} (2025 NJ STAP, Table B2, Atlantic City, central = "
            "~50 % chance of being exceeded; + 0.059 m from the STAP 1995-2014 baseline to the NTDE 1983-2001 datum "
            "the + 2 / + 4 ft arms add to; logs/slr_stap_2026-11-15/). Offset pairs: bed-modernb+tide-0ft+..., "
            "-2ft / -4ft.",
            _nw_tide(s, ptag),
            "_subgrid_modern2026b",
        )
        for tag, s, ptag, why in (
            ("stap2050", 0.459, "p046_stap2050", "2050 central projection, 0.40 m above 2005, all emissions scenarios"),
            ("stap2100ssp245", 0.939, "p094_stap2100", "2100 central projection, intermediate emissions (SSP2-4.5), "
             "0.88 m above 2005"),
        )
    }
)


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
        EXPERIMENTS_BY_DOMAIN["v4_refreeze_swz_v11"]["p4-nowaves"],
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
            EXPERIMENTS_BY_DOMAIN["v4_refreeze_swz_v11"]["p4-nowaves"],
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
_V11_PREMIER = EXPERIMENTS_BY_DOMAIN["v4_refreeze_swz_v11"]["p4-premier+weir-elizabeth-rahway"]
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
            del _n30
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
