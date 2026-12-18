"""W4: decide every water-side candidate by rule, pick <= 8 eye checks, write candidates.csv + fix rows.

Consequence (pre-registered, REPORT.md): A_rank = deep (> 0.10 m) normally-dry ground in the plateau, below the
Sandy peak H at the spill (km2). Classes: high >= 0.25, moderate >= 0.05, low >= 0.005, nil below.
A tidal-only plateau (A_rank < 0.005) counts as LOW when A_tidal >= 0.10 km2 and its crest stands at or above
MHHW - 0.3 m (it cuts the high tide off), else nil.  Overtopped = H >= level + 0.10 (the static cut does not
hold at Sandy's peak: conveyance / timing only) -> one class lower; overtopped by >= 0.5 m -> nil (added after the first read, REPORT.md).
S5 ridges (R) that coincide (<= 25 m) with a plateau spill inherit its consequence; the rest do not control any
2-D path at pixel scale (the floodplain bypasses them below the crest): consequence = in-channel only -> nil.

Structure class (first that holds):
  REGISTRY   a weir / drainage structure of the 2.1.0 set within 30 m                      -> S
  DAM        OSM dam / weir / dyke / wall within 20 m, or a lake pool within 60 m (a mill-pond road, an
             impoundment dike), and no OSM bridge                                              -> S
  DECK       OSM bridge (road / rail / footway) within 20 m, or an NBI water crossing that is not a culvert -> C3
  CULVERT    OSM culvert, NBI culvert (43B = 19), or an OSM road / rail without a bridge within 20 m  -> S
  FLAT       no structure; the crest is flat (range <= 0.05 m within 6 m): a lidar water surface    -> C1
  NONE       no structure, not flat                                                              -> X
OPEN = an independent elevation source (not the bed's own era: 2012 bed -> 2015-24 lidar, NJ 10 ft DEM, eHydro,
the 2026 bed; 2026 bed -> CUDEM, NJ 10 ft DEM, eHydro, the 2012 bed) reads >= 0.50 m below the crest within 6 m.

Decision (consequence >= low unless said):
  decided earlier (<= 50 m)            -> that decision (KEEP / open), not re-opened; "still blocked" noted
  REGISTRY / DAM                       -> auto-leave (the structure / pool is real; barrier side owns structures)
  DECK                                 -> auto-fix: lower-only to the lower side level (deck-sweep "sides"), C3
  CULVERT + OPEN                       -> auto-fix: lower-only slot to the independent level, 6 m (or NBI span)
  CULVERT, NBI box span >= 3 m         -> auto-fix: slot of the NBI span at the lower side level
  CULVERT otherwise                    -> EYE CHECK if moderate+ and not overtopped, else auto-leave
                                          (embankment kept; listed as a drainage-structure candidate)
  FLAT / NONE + OPEN                   -> auto-fix: lower-only to the independent source, inside the mapped line
  FLAT / NONE otherwise                -> EYE CHECK if moderate+ and not overtopped, else auto-leave
  nil consequence                      -> auto-leave (one line)
  S5 ridge, nil, OSM bridge            -> auto-leave (C3 would paint it, consequence in-channel only)
EYE CHECKS: at most 8 distinct sites (both beds merged within 100 m), highest A_rank first; the overflow keeps
its rule default (auto-leave, confidence low) and is listed.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

W = Path("/cache/home/tpj8/nj_bight_sfincs/logs/bed_sweep_2026-12-18/water")
OUT = W / "out"
NEYE = 8


def cls_of(a):
    return np.select(
        [a >= 0.25, a >= 0.05, a >= 0.005], ["high", "moderate", "low"], "nil"
    )


LOWER = {"high": "moderate", "moderate": "low", "low": "nil", "nil": "nil"}
RANK = {"high": 3, "moderate": 2, "low": 1, "nil": 0}


def main():
    C = pd.read_parquet(OUT / "candidates_evidence.parquet").reset_index(drop=True)
    P = C[C.check == "P"]
    # S5 ridges -> nearest plateau spill on the same bed
    C["matched_pid"] = np.nan
    for b in ["2012", "2026"]:
        r = C.index[(C.check == "R") & (C.bed == b)]
        p = P[P.bed == b]
        d, i = cKDTree(p[["x", "y"]].values).query(C.loc[r, ["x", "y"]].values)
        ok = d <= 25
        C.loc[r[ok], "matched_pid"] = p.pid.values[i[ok]]
    # R rows that match a P row: carry the R's channel info onto the P row, drop the R row
    m = C[(C.check == "R") & C.matched_pid.notna()]
    for _, r in m.iterrows():
        k = C.index[(C.check == "P") & (C.bed == r.bed) & (C.pid == r.matched_pid)]
        C.loc[k, "a12_name"] = r.a12_name
        C.loc[k, "s5_pond_m"] = r.pond_max_m
    C = C.drop(m.index).reset_index(drop=True)

    own = {
        "2012": ["ind_lidar1524", "ind_nj10ft", "ind_ehydro_latest", "other_bed_min"],
        "2026": [
            "ind_cudem_nj",
            "ind_cudem_de",
            "ind_nj10ft",
            "ind_ehydro_latest",
            "other_bed_min",
        ],
    }
    names = {
        "ind_lidar1524": "2015-24 lidar",
        "ind_nj10ft": "NJ 10 ft DEM (2014-19)",
        "ind_ehydro_latest": "eHydro",
        "other_bed_min": "other bed",
        "ind_cudem_nj": "CUDEM 1/9in",
        "ind_cudem_de": "CUDEM 1/9in (DE)",
    }
    ind_min, ind_src = [], []
    for _, r in C.iterrows():
        v = {k: r[k] for k in own[r.bed] if pd.notna(r[k])}
        if v:
            k = min(v, key=v.get)
            ind_min.append(v[k])
            ind_src.append(names[k])
        else:
            ind_min.append(np.nan)
            ind_src.append("")
    C["ind_min"], C["ind_src"] = ind_min, ind_src
    # OPEN: the along-line sill test (w3b_open.py) where it ran; the point test (min within 6 m) is NOT used
    # for a decision (it can reach past a narrow road onto the channel beyond)
    C["open"] = False
    op = OUT / "open_profiles.parquet"
    if op.exists():
        O = pd.read_parquet(op).set_index("idx")
        srcmap = {
            "2012": [
                "sill_lidar1524",
                "sill_nj10ft",
                "sill_ehydro_latest",
                "sill_other_bed",
            ],
            "2026": [
                "sill_cudem_nj",
                "sill_cudem_de",
                "sill_nj10ft",
                "sill_ehydro_latest",
                "sill_other_bed",
            ],
        }
        nm = {
            "sill_lidar1524": "2015-24 lidar",
            "sill_nj10ft": "NJ 10 ft DEM (2014-19)",
            "sill_ehydro_latest": "eHydro",
            "sill_other_bed": "other bed",
            "sill_cudem_nj": "CUDEM 1/9in",
            "sill_cudem_de": "CUDEM 1/9in (DE)",
        }
        for i in O.index.intersection(C.index):
            o = O.loc[i]
            if not o.get("line", False) or not np.isfinite(o.bed_sill):
                continue
            v = {
                k: o[k] for k in srcmap[C.at[i, "bed"]] if k in o and np.isfinite(o[k])
            }
            C.at[i, "bed_sill"] = o.bed_sill
            if v:
                k = min(v, key=v.get)
                C.at[i, "ind_min"], C.at[i, "ind_src"] = v[k], nm[k]
                C.at[i, "open"] = bool(v[k] <= o.bed_sill - 0.50)
            C.at[i, "side_a"], C.at[i, "side_b"] = o.bed_up, o.bed_dn

    # consequence
    isP = C.check == "P"
    A = C.A_rank.fillna(0.0)
    cons = cls_of(A.values)
    tidal_low = (
        isP
        & (A < 0.005)
        & (C.A_tidal.fillna(0) >= 0.10)
        & (C.level >= C.mhhw_spill.fillna(0.7) - 0.3)
    )
    cons = np.where(tidal_low, "low", cons)
    over = isP & (C.H_sandy >= C.level + 0.10)
    cons = np.where(over, [LOWER[c] for c in cons], cons)
    # added after the first read of the numbers (stated in REPORT.md): a crest Sandy overtopped by >= 0.5 m cuts
    # nothing at the peak -> nil (conveyance only)
    cons = np.where(isP & (C.H_sandy >= C.level + 0.50), "nil", cons)
    cons = np.where(isP, cons, "nil")  # unmatched S5 ridges: in-channel only
    C["consequence"], C["overtopped"] = cons, over

    nbi_culv = C.nbi_type43.astype(str).str.zfill(2).eq("19")
    nbi_water = C.nbi_und.astype(str).str[:1].isin(list("56789"))
    road = (C.osm_road != "") | (C.osm_culvert != "")
    stype = np.select(
        [
            C.registry_weir.notna() | (C.registry_drn_m <= 30),
            ((C.osm_dam != "") | C.lake_60m) & (C.osm_bridge == ""),
            (C.osm_bridge != "") | (C.nbi_struct.notna() & nbi_water & ~nbi_culv),
            road | nbi_culv,
            C.crest_flat_range <= 0.05,
        ],
        ["REGISTRY", "DAM", "DECK", "CULVERT", "FLAT"],
        "NONE",
    )
    C["stype"] = stype
    C["rule"] = C.stype.map(
        {
            "REGISTRY": "S",
            "DAM": "S",
            "DECK": "C3",
            "CULVERT": "S",
            "FLAT": "C1",
            "NONE": "X",
        }
    )

    side = np.fmin(C.side_a, C.side_b)
    dec, fix, conf, why = [], [], [], []
    for i, r in C.iterrows():
        c = r.consequence
        prior = (
            r.decided
            if isinstance(r.decided, str) and r.decided not in ("nan", "")
            else None
        )
        if prior:
            op = any(k in prior.lower() for k in ("open", "remove", "paint", "lower"))
            dec.append("auto-fix" if (op and c != "nil") else "auto-leave")
            fix.append("lower-only" if (op and c != "nil") else "none")
            conf.append("high")
            why.append(
                f"decided earlier ({r.decided_key}: {prior}); not re-opened"
                + (
                    "; STILL BLOCKED in this bed: carry the decided fix"
                    if op and c != "nil"
                    else ""
                )
            )
            continue
        if c == "nil":
            dec.append("auto-leave")
            fix.append("none")
            conf.append("high")
            why.append(
                "nil consequence"
                + (
                    " (S5 ridge bypassed at pixel scale: in-channel only)"
                    if r.check == "R"
                    else ""
                )
            )
            continue
        st = r.stype
        if st in ("REGISTRY", "DAM"):
            dec.append("auto-leave")
            fix.append("none")
            conf.append("medium")
            why.append(
                "registry structure: barrier side"
                if st == "REGISTRY"
                else "dam / lake outlet: the pool is real (C2)"
            )
        elif st == "DECK":
            dec.append("auto-fix")
            fix.append("lower-only")
            conf.append(
                "high"
                if (r.open or (pd.notna(r.crest_width_m) and r.crest_width_m <= 60))
                else "medium"
            )
            why.append(
                f"deck on mapped water (OSM {r.osm_bridge or 'NBI ' + str(r.nbi_struct)}): lower to the side level "
                f"{side[i]:.2f} m"
                + (f"; {r.ind_src} sees {r.ind_min:.2f} m" if r.open else "")
            )
        elif st == "CULVERT":
            span = pd.to_numeric(r.nbi_maxspan48, errors="coerce")
            if r.open:
                dec.append("auto-fix")
                fix.append("lower-only")
                conf.append("medium")
                why.append(
                    f"road / culvert crossing; {r.ind_src} sees an opening at {r.ind_min:.2f} m: 6 m slot"
                )
            elif nbi_culv[i] and pd.notna(span) and span >= 3:
                dec.append("auto-fix")
                fix.append("lower-only")
                conf.append("medium")
                why.append(
                    f"NBI box culvert {r.nbi_struct}, span {span:.1f} m: slot at the side level"
                )
            elif RANK[c] >= 2:
                dec.append("EYE CHECK")
                fix.append("lower-only")
                conf.append("low")
                why.append(
                    "road over mapped water, no bridge / span / opening in any source"
                )
            else:
                dec.append("auto-leave")
                fix.append("none")
                conf.append("medium")
                why.append(
                    "culvert road, low consequence: embankment kept (drainage-structure candidate)"
                )
        else:  # FLAT / NONE
            if r.open and RANK[c] >= 3 and r.bed == "2012" and r.ind_src != "eHydro":
                dec.append("EYE CHECK")
                fix.append("lower-only")
                conf.append("low")
                why.append(
                    f"high consequence; only a post-2012 source ({r.ind_src}, {r.ind_min:.2f} m) sees a way "
                    "through: was it open before Sandy?"
                )
            elif r.open:
                dec.append("auto-fix")
                fix.append("lower-only")
                conf.append("medium")
                why.append(
                    f"{'lidar water surface' if st == 'FLAT' else 'ridge'} on mapped water; {r.ind_src} reads "
                    f"{r.ind_min:.2f} m (crest {r.level:.2f}): lower-only inside the mapped line"
                )
            elif RANK[c] >= 2:
                dec.append("EYE CHECK")
                fix.append("lower-only")
                conf.append("low")
                why.append(
                    f"{'flat water surface' if st == 'FLAT' else 'ridge'} on mapped water, no structure, "
                    "no source sees lower"
                )
            else:
                dec.append("auto-leave")
                fix.append("none")
                conf.append("medium")
                why.append("no structure, no independent opening, low consequence")
    C["decision"], C["proposed_fix"], C["confidence"], C["why"] = dec, fix, conf, why
    # target level of a lower-only fix: decks / decided / NBI box -> the lower side level along the mapped line
    # but never below the downstream connection level f_down; an OPEN source -> that source's sill along the line
    sideL = np.where(
        np.isfinite(side), np.fmax(side, C.f_down), C.f_down
    )  # no deeper than the path needs
    use_src = (
        C.open
        & C.stype.isin(["CULVERT", "NONE", "FLAT"])
        & ~C.why.str.contains("decided earlier")
    )
    C["fix_level_m"] = np.where(
        C.proposed_fix == "lower-only", np.where(use_src, C.ind_min, sideL), np.nan
    )
    span = pd.to_numeric(C.nbi_maxspan48, errors="coerce")
    C["fix_width_m"] = np.where(
        C.proposed_fix != "lower-only",
        np.nan,
        np.where(
            C.stype == "CULVERT",
            np.where(np.isfinite(span) & (span >= 3), span, 6.0),
            np.fmax(C.width.fillna(6.0), 6.0),
        ),
    )

    # eye checks: <= NEYE sites, both beds merged within 50 m
    e = C[C.decision == "EYE CHECK"].sort_values("A_rank", ascending=False)
    picked, sites = [], []
    for i, r in e.iterrows():
        if any(np.hypot(r.x - x, r.y - y) < 100 for x, y in sites):
            picked.append(i)
            continue
        if len(sites) < NEYE:
            sites.append((r.x, r.y))
            picked.append(i)
    over_ = e.index.difference(picked)
    C.loc[over_, "decision"] = "auto-leave"
    C.loc[over_, "proposed_fix"] = "none"
    C.loc[over_, "why"] = (
        C.loc[over_, "why"] + " [eye-check overflow: rule default = keep]"
    )
    eye_id = {}
    for k, (x, y) in enumerate(sites, 1):
        for i in picked:
            if np.hypot(C.at[i, "x"] - x, C.at[i, "y"] - y) < 100:
                eye_id[i] = f"W{k}"
    C["eye_id"] = pd.Series(eye_id)
    C["gearth"] = [
        f"https://earth.google.com/web/@{la:.5f},{lo:.5f},30a,600d,35y,0h,0t,0r"
        if i in eye_id
        else ""
        for i, (lo, la) in enumerate(zip(C.lon, C.lat))
    ]

    # schema
    st4 = C.state.isin(["DE", "PA", "NY"])
    prim = np.where(
        C.check == "R",
        "S5",
        np.where(
            C.a12_name.fillna("") != "", "S5", np.where(C.stype == "FLAT", "S2", "S1")
        ),
    )
    C["check_id"] = [p + (";S4" if s else "") for p, s in zip(prim, st4)]
    near_sw = C.H_sandy.notna() & (C.H_sandy > C.mhhw_spill.fillna(0.7) + 0.3)
    what = []
    for _, r in C.iterrows():
        s = {
            "DECK": f"deck ({r.osm_bridge or r.nbi_carried})",
            "CULVERT": f"road over water ({r.osm_road or r.osm_culvert or r.nbi_carried})",
            "DAM": f"dam / pool outlet ({r.osm_dam or 'lake pool'})",
            "REGISTRY": f"registry structure ({r.registry_weir})",
            "FLAT": "flat lidar water surface across the channel",
            "NONE": "ridge, no mapped structure",
        }[r.stype]
        if r.check == "R":
            s += f"; A12 {r.a12_name} thalweg pond {r.pond_max_m:.2f} m over {r.pond_len_m:.0f} m"
        elif isinstance(r.a12_name, str) and r.a12_name:
            s += f"; A12 {r.a12_name}"
        what.append(s)
    ev = []
    for _, r in C.iterrows():
        ev.append(
            f"crest {r.level:.2f}; down {r.f_down:.2f}; H {r.H_sandy:.2f}; A_conn {r.A_conn:.3f}; "
            f"A_tidal {r.A_tidal:.3f}; flat {r.crest_flat_range:.2f}; width {r.crest_width_m:.0f} m; "
            f"ind {r.ind_src} {r.ind_min:.2f}; {r.why}"
        )
    out = pd.DataFrame(
        dict(
            id=[f"{b[2:]}{c}{i:04d}" for i, (b, c) in enumerate(zip(C.bed, C.check))],
            bed=C.bed,
            check=C.check_id,
            rule=C.rule,
            lon=C.lon.round(5),
            lat=C.lat.round(5),
            what=what,
            independent_source=[
                s if o else ("OSM bridge" if t == "DECK" else "")
                for s, o, t in zip(C.ind_src, C.open, C.stype)
            ],
            proposed_fix=C.proposed_fix,
            consequence_km2=C.A_rank.round(4),
            level_m=C.H_sandy.round(2),
            near_sandy_water=near_sw,
            near_asset=(
                C.near_asset.fillna("")
                + np.where(
                    C.near_obs.fillna("") != "", " | " + C.near_obs.fillna(""), ""
                )
            ).str.strip(" |"),
            decision=C.decision,
            confidence=C.confidence,
            evidence=ev,
            consequence_class=C.consequence,
            overtopped=C.overtopped,
            stype=C.stype,
            crest_m=C.level.round(2),
            side_level_m=side.round(2),
            fix_level_m=C.fix_level_m.round(2),
            fix_width_m=C.fix_width_m.round(1),
            A_m06_km2=C.A_m06.round(4),
            A_tidal_km2=C.A_tidal.round(4),
            state=C.state,
            eye_id=C.eye_id,
            google_earth=C.gearth,
        )
    )
    out = out.sort_values(["consequence_km2"], ascending=False)
    out.to_csv(W / "candidates.csv", index=False)
    C.to_parquet(OUT / "decided.parquet")
    print(out.groupby(["bed", "decision"]).size().unstack(fill_value=0))
    print(
        out[out.consequence_class != "nil"]
        .groupby(["bed", "stype", "decision"])
        .size()
        .unstack(fill_value=0)
    )
    print(out.groupby(["bed", "consequence_class"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main()
