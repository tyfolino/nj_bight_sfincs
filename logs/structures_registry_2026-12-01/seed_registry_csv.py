"""One-time seed of registry.csv (2026-12-01). After today registry.csv is the hand-edited source of truth:
edit the CSV, not this script (re-running it overwrites the CSV and needs --force).

Columns
  order            canonical write order (today's premier files follow it)
  line_id          the polyline name in the storm file (split variants keep the parent's id)
  kind             weir | drn
  family           levee / floodwall / dike / seawall / bulkhead / dune-as-weir / gate / device / drain
  device           yes = a modelling device (tie at ground, lidar sill, mesh guard): not a real structure
  beds             which bed(s) the line applies to (a device fitted on one bed applies to that bed only)
  built_compose    ISO date used by compose_weirs.py; blank = stood before 2012-10-29 (dated or inferred)
  removed_compose  ISO date it stopped existing / stopped blocking; blank = still standing
  status           adopted (in a premier or the normal-weather file) | decided (user decision, not yet in a file)
                   | candidate | rejected | todo (no geometry yet)
  flag             POST2012? = build date might be after Sandy; MISSING2026 = built by Dec 2026 but absent from P26;
                   ERA = crest should differ by bed; GATE? = gate state questionable
"""

import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "registry.csv"

L_KB = "logs/keansburg_pocket_2026-10-20/README.md; logs/thornes_creek_2026-10-23/README.md; logs/waackaack_gate_check_2026-11-12/README.md; logs/keansburg_breach_2026-11-09/README.md"
L_ER = "logs/walls_elizabeth_rahway_2026-11-05/README.md; logs/walls_elizabeth_rahway_modern_2026-11-06/README.md; logs/mhhw_v2_2026-11-12/README.md"
L_DK = "logs/weirs_dikes_levees_2026-11-12/README.md; logs/nj2_edges_2026-11-14/README.md"
L_PM = "logs/portmonmouth_2026bed_2026-11-12/README.md; /scratch/tpj8/side_runs/portmonmouth_2026final/sfincs.weir"
L_INV = "logs/walls_inventory_2026-11-04/README.md"

F = ["order", "line_id", "kind", "family", "device", "structure", "system_id", "location", "crest_source", "crest_m",
     "built", "built_compose", "built_source", "modified", "removed_compose", "gate", "gate_stored", "gate_rule",
     "era_crest_differs", "beds", "status", "confidence", "flag", "evidence", "notes"]
R = []


def row(**k):
    k.setdefault("kind", "weir")
    k.setdefault("device", "no")
    k.setdefault("beds", "both")
    k.setdefault("status", "adopted")
    k["order"] = len(R) + 1
    R.append({f: k.get(f, "") for f in F})


# ---- Keansburg system (NLD 4505000021) + Overpeck --------------------------------------------------------------------
row(line_id="keansburg_levee_waackaack_gate_fixed", family="levee", structure="Keansburg levee + Waackaack/Thornes navigation closure gate (30 ft trolley gate)",
    system_id="NLD 4505000021; gate NLD 4510090001", location="Keansburg / Hazlet bayfront",
    crest_source="lidar ridge (CUDEM 1/9 in) on the bayfront crest, NLD survey top at the gate (~5.5 m)", crest_m="3.22-8.66",
    built="1973 (USACE/NJDEP Raritan Bay & Sandy Hook Bay project, Phase 2; Phase 1 1969)", built_source="NJDEP OCE project page as quoted in logs/keansburg_pocket_2026-10-20/README.md",
    modified="2013 USACE repairs (Thornes closure wing wall); 2014 USACE beach fill raised 12 dune vertices (K2 Carr Ave gap + 2 at -74.139)",
    gate="Waackaack/Thornes navigation gate", gate_stored="SHUT (storm files); open variant = segments 13-16 removed (NW file)",
    gate_rule="shut for storms, open for inundation (normally open: marina behind it)", era_crest_differs="yes (2014 fill: 2012 variant from data/structures_v4/..._keansburg_2012crest.weir)",
    confidence="H", flag="ERA", evidence=L_KB,
    notes="both premiers carry the post-2014 crests; the user decided 11-12 that the 2012 bed takes the 2010 crests (never carried into nj2)")
row(line_id="keansburg_thornes_reach_nld", family="levee", structure="Thornes Creek reach: embankment + ~440 m concrete I-wall, 18 flap/sluice pipe gates (drawn solid)",
    system_id="NLD 4505000021 (I-walls 4502090007/08/09)", location="Thornes Creek, Hazlet", crest_source="NLD route Z = lidar (median diff 0.00)", crest_m="see variants.csv",
    built="1973 (Phase 2)", built_source="NJDEP OCE; NLD", gate="18 pipe gates", gate_stored="shut (line solid)", gate_rule="flap gates shut against the tide in both states",
    era_crest_differs="no", confidence="H", evidence=L_KB)
row(line_id="keansburg_west_tie", family="levee", structure="west end of the Keansburg levee to high ground (316 m reach, real levee)", system_id="NLD 4505000021",
    location="West Keansburg", crest_source="lidar ridge (CUDEM)", crest_m="4.29-5.05", built="1973 (Phase 2)", built_source="NJDEP OCE",
    era_crest_differs="no", confidence="H", evidence=L_KB)
row(line_id="east_keansburg_bayfront_dune", family="dune-as-weir", structure="East Keansburg bayfront dune, weir end to the Pews levee",
    location="East Keansburg (Middletown)", crest_source="lidar ridge (CUDEM 1/9 in, 2018v2)", crest_m="4.66-8.83",
    built="pre-2012 (dune; part of the 1969-73 project frontage)", built_source="logs/keansburg_pocket_2026-10-20/README.md",
    modified="2014 USACE beach fill raised 3 vertices (67, 68, 90)", era_crest_differs="yes (2012 variant exists)", confidence="M", flag="ERA", evidence=L_KB)
row(line_id="pews_levee_gapclosed", family="levee", structure="Pews Creek west-bank levee ('the dike') + railroad stop-log closure (now the Henry Hudson Trail)",
    system_id="NLD 4505000021; closure NLD 4510090002", location="East Keansburg / Pews Creek", crest_source="lidar ridge; NLD top 4.4 m at the closure", crest_m="3.3-4.7",
    built="1973 (Phase 2: 'additional levee ... railroad stop-log closure near Pews Creek')", built_source="NJDEP OCE",
    gate="Pews railroad stop logs", gate_stored="SHUT (logs in, 4.43 m) in storm files; open variant 1.77 m (trail floor)",
    gate_rule="shut for storms, open for inundation", era_crest_differs="no (the open sill is from 2023-25 lidar)", confidence="H", flag="GATE?",
    evidence=L_KB, notes="NJDEP calls the closure 'no longer operable': it may have been OPEN in Sandy (and any storm). HWM 6154 is 2 m from this line")
row(line_id="overpeck_tidal_dam_NJ00799", family="gate", structure="Overpeck Tidal Dam (2 bascule + 4 Tainter gates + stop-log bay) under the NJ Turnpike",
    system_id="NID NJ00799", location="Overpeck Creek, Ridgefield", crest_source="1981 USACE report 6.7 ft NGVD29 -> 1.74 m NAVD88 (VDatum)", crest_m="1.74",
    built="pre-1981 (USACE Phase I inspection 1 Aug 1981); NJSEA 2016 'fully functional'", built_source="data/structures_v4/PROVENANCE.md",
    gate="the dam's gates", gate_stored="shut at 1.74 m (NW file only)",
    gate_rule="MODEL EXCEPTION: omitted from storm runs (the dam does not hold a 3 m surge; MODEL.md section 5); SHUT for inundation runs (it holds the daily tide)",
    era_crest_differs="no", confidence="H", evidence="logs/refreeze_2026-10-06/structures/README.md; logs/ironbound_overpeck_2026-11-03/README.md")
row(line_id="overpeck_bypass_sill_turnpike_east_toe", family="device", device="yes", structure="lidar sill at the Turnpike east-toe saddle (closes the mesh's bypass round the dam)",
    location="Overpeck / Turnpike", crest_source="lidar ridge per vertex", crest_m="1.30-1.91", built="n/a (device; the ground divide is pre-2012)",
    era_crest_differs="no (2012 lidar used in both)", confidence="H", evidence="logs/refreeze_2026-10-06/structures/README.md",
    notes="exists because 25 m uv_zmin lanes open the 1.30 m divide ~0.5 m low; applies to both eras")
# ---- Elizabeth / Rahway ----------------------------------------------------------------------------------------------
for lid, nld, struct, built in [
    ("elizabeth_rb_south_nld4505000007", "NLD 4505000007", "Elizabeth River Right Bank South levee + floodwalls (Bayway side)", "1988 (NLD; USACE 1965 FCA project)"),
    ("elizabeth_lb_south_nld4505000009", "NLD 4505000009", "Elizabeth River Left Bank South levee + floodwalls", "1988 (NLD; USACE 1965 FCA project)"),
    ("rahway_south_branch_rb_nld4505000027", "NLD 4505000027", "Rahway River South Branch Right Bank levee + 2 wall segments", "1966 (NLD)"),
]:
    row(line_id=lid, family="levee", structure=struct, system_id=nld, location="Elizabeth / Rahway", crest_source="NLD route Z (gates closed)",
        crest_m="RB 3.72, LB 3.65, RW 3.72 (medians)", built=built, built_source=L_INV + " (table row 1-2)",
        gate="8 NLD closures across the 3 routes (LB street/railroad gates 1-3/2-3, RB access gate, Rahway Hazelwood panels + Milton stop logs) + 29 pipe gates",
        gate_stored="SHUT in storm files; open variant = vertices within 6 m of a closure lowered to the 2023-25 lidar ground (NW file)",
        gate_rule="shut for storms, open for inundation", era_crest_differs="NLD crest no; the OPEN variant's sills exist only on 2026 ground",
        confidence="H", evidence=L_ER)
row(line_id="bayway_elizabeth_river_wall_nld1205000013", family="floodwall", structure="85 m 'Bayway_Elizabeth River' floodwall (NLD lists no height), drawn at lidar GROUND (ER-3 a)",
    system_id="NLD 1205000013", location="Bayway, Elizabeth", crest_source="lidar ground (it blocks nothing above the ground)", crest_m="2.05-3.89 (2012); low end 1.71 (2026)",
    built="UNKNOWN (NLD: locally constructed, owner unknown)", built_source="NLD FeatureServer layer 15 (no year field)",
    era_crest_differs="yes (2012 / 2026 ground variants)", confidence="L", flag="POST2012?;ERA", evidence=L_ER,
    notes="harmless either way for dating: at ground it adds no barrier; date it if it is ever raised to a real crest")
DEV_ER = [
    ("elizabeth_rb_south_upstream_tie", "tie-in, RB upstream end to the bluff (ER-1 a, at ground)"),
    ("elizabeth_lb_south_east_tie", "tie-in, LB east end (ER-2 a, at ground; crosses no link on the 1.0.0 mesh)"),
    ("rahway_sb_rb_upstream_tie", "tie-in, Rahway upstream end to the bluff (RW-1)"),
    ("rahway_sb_west_flank_lidar_sill", "lidar sill, Rahway west flank (RW-3)"),
    ("elizabeth_rb_south_bayway_gap_lidar_sill", "lidar sill, RB south / Bayway gap (2026 variant follows a 0.08 m toe ditch: eye-check)"),
    ("elizabeth_rb_upstream_strip_lidar_sill", "lidar sill, RB upstream strip"),
    ("elizabeth_rb_south_rail_corridor_lidar_sill", "lidar sill, RB rail corridor (ER-4 stays natural ground)"),
    ("elizabeth_rb_mesh_guard_1", "mesh guard (25-100 m cells pooled a flank divide away)"),
    ("elizabeth_rb_mesh_guard_2", "mesh guard"), ("elizabeth_rb_mesh_guard_3", "mesh guard"),
    ("elizabeth_rb_mesh_guard_4", "mesh guard"), ("elizabeth_rb_mesh_guard_5", "mesh guard"),
    ("rahway_sb_mesh_guard_9", "mesh guard"), ("rahway_sb_mesh_guard_10", "mesh guard"),
]
for lid, what in DEV_ER:
    fam = "device"
    row(line_id=lid, family=fam, device="yes", structure=what, location="Elizabeth / Rahway",
        crest_source="lidar ridge (2012: NJ 10 ft; 2026: modern_land_2026 NE6County 2023-25)", built="n/a (device)",
        era_crest_differs="yes", confidence="H", flag="ERA", evidence=L_ER,
        notes="makes the mesh's flank level match the lidar's; both eras, bed-specific crests. P26 uses the 2012-ground variant today")
for lid in ["elizabeth_rb_mesh_guard_m1", "elizabeth_rb_mesh_guard_m2", "elizabeth_rb_mesh_guard_a1"]:
    row(line_id=lid, family="device", device="yes", beds="2026",
        structure="2026-bed mesh guard (m1/m2: Turnpike / rail embankment; a1: berm beside a diagonal ditch)", location="Elizabeth RB south",
        crest_source="lidar ridge, modern_land_2026", built="n/a (device fitted on the 2026 bed)", era_crest_differs="2026 only",
        confidence="H", flag="MISSING2026", evidence=L_ER, notes="in the normal-weather file; NOT in the 2026 storm premier (P26)")
# ---- Port Monmouth (USACE NYD, Phase II) -----------------------------------------------------------------------------
PMB = "USACE NYD fact sheet 487398 (13 Jan 2026, wayback 2026-06-08): C3 completed 31 Jul 2019, C2 Aug 2020"
for lid, fam, what, built, bc, gate in [
    ("portmonmouth_c2_pews_pumpstation_levee", "levee", "C2 levee / pump-station pad, Keansburg levee to the gate", "Aug 2020 (C2)", "2020-08-31", ""),
    ("portmonmouth_c2_pews_tide_gate", "gate", "C2 Pews Creek tide gate (2 vertical-lift leaves 24.8 x 19.5 ft)", "Aug 2020 (C2)", "2020-08-31", "Pews Creek tide gate"),
    ("portmonmouth_c2c3_east_wall", "floodwall", "C2 sheetpile + C3 floodwall along Port Monmouth Rd", "C3 Jul 2019; C2 part Aug 2020", "2020-08-31", ""),
    ("portmonmouth_c3_old_pm_rd_closure_gate", "gate", "C3 roller gate across Old Port Monmouth Rd (32 x 7.8 ft)", "Jul 2019 (C3)", "2019-07-31", "Old PM Rd roller gate"),
    ("portmonmouth_c3_floodwall_east", "floodwall", "C3 floodwall to the dune (tied into >= 3.96 m sand)", "Jul 2019 (C3)", "2019-07-31", ""),
]:
    row(line_id=lid, family=fam, beds="2026", status="decided" if gate else "adopted", structure=what, system_id="not in NLD", location="Port Monmouth (Middletown)",
        crest_source="design +13 ft NAVD88 = 3.96 m, or the 1 m lidar where higher", crest_m="3.96-5.13", built=built, built_compose=bc,
        built_source=PMB, gate=gate, gate_stored="shut (present only for gates=shut)" if gate else "",
        gate_rule="shut for storms (+ the type-3 check valve drn), line omitted for inundation runs (normally fully open)" if gate else "",
        era_crest_differs="2026 only", confidence="H", flag="MISSING2026", evidence=L_PM,
        notes="C4b / C5 (Compton Creek side) NOT built by Dec 2026: the line stays open there. Non-gate lines are already in the normal-weather file")
# ---- the 2.0 dike set ------------------------------------------------------------------------------------------------
DK = [
    ("rohm_haas_nld1305000013_00", "levee", "Rohm & Haas plant levee, Bristol PA", "NLD 1305000013", "NLD route Z", "pre-2012 (walls inventory; NLD locally constructed, no year)", "M", ""),
    ("chester_nld4805000005_redraw_2026-11-14", "levee", "Chester PA levee + 7 wall segments (redrawn 11-14 off Chester Creek)", "NLD 4805000005", "NLD route Z on cell edges", "1954 (walls inventory)", "H", ""),
    ("henby_creek_nld1205000139_00", "levee", "Henby Creek levee (Chambers Works, Carneys Point)", "NLD 1205000139", "NLD route Z; ridge where NLD < ridge - 1 m", "pre-2012 inferred (industrial levee; NLD has no year; 'terrain 2018' is the NLD leveed-area terrain, not a build date)", "M", ""),
    ("henby_creek_nld1205000140_00", "levee", "Henby Creek RB levee", "NLD 1205000140", "NLD route Z", "pre-2012 inferred (as above)", "M", ""),
    ("forsythe_brigantine_r1303_p0_r60_sw_2026-11-14", "dike", "Forsythe NWR Brigantine West Pool impoundment dike (SW corner hand-fixed 11-14)", "not in NLD (region 1303)", "max bed pixel within 60 m of the over-reach outline; notches <= 60 m filled", "pre-2012 (refuge impoundment); Sandy damage / later repair NOT checked", "M", ""),
    ("tuckahoe_wma_r1283_p0_r60", "dike", "Tuckahoe WMA (Corbin City) impoundment dike", "not in NLD (region 1283)", "lidar locator, r 60 m", "pre-2012 inferred", "M", ""),
    ("tuckahoe_wma_r1286_p0_r60_ridge_2026-11-14", "dike", "Tuckahoe WMA impoundment dike (re-routed onto the diagonal dike 11-14)", "not in NLD (region 1286)", "lidar locator + hand ridge", "pre-2012 inferred", "M", ""),
    ("dbay_de_kent_r1148_r1148_p0_r60", "dike", "Delaware (Kent) diked impoundment", "NWI diked (region 1148)", "lidar locator, r 60 m", "pre-2012 inferred", "M", ""),
    ("dbay_de_kent_r1150_r1150_p0_r60", "dike", "Delaware (Kent) diked impoundment", "region 1150", "lidar locator", "pre-2012 inferred", "M", ""),
    ("dbay_de_newcastle_r1054_r1054_p0_r60_gate_open_2026-11-16_a", "dike", "Augustine WA impoundment N of Port Penn DE (piece a)", "region 1054", "lidar locator", "pre-2012 inferred", "M", "r1054"),
    ("dbay_de_newcastle_r1054_r1054_p0_r60_gate_open_2026-11-16_b", "dike", "Augustine WA impoundment N of Port Penn DE (piece b)", "region 1054", "lidar locator", "pre-2012 inferred", "M", "r1054"),
    ("dbay_nj_salem_r1153_r1153_p0_r60", "dike", "Salem NJ diked meadow", "region 1153", "lidar locator", "pre-2012 inferred", "M", ""),
    ("dbay_de_kent_r1157_r1157_p0_r60", "dike", "Delaware (Kent) diked impoundment", "region 1157", "lidar locator", "pre-2012 inferred", "M", ""),
    ("dbay_de_newcastle_r1047_r1047_p0_r60", "dike", "Delaware (New Castle) diked impoundment", "region 1047", "lidar locator", "pre-2012 inferred", "M", "r1047"),
    ("dbay_de_kent_r1149_r1149_p0_r60", "dike", "Delaware (Kent) diked impoundment", "region 1149", "lidar locator", "pre-2012 inferred", "M", ""),
    ("dbay_nj_salem_r1078_r1078_p0_r60", "dike", "Salem NJ diked meadow", "region 1078", "lidar locator", "pre-2012 inferred", "M", ""),
    ("dbay_nj_salem_r1069_r1069_p0_r60", "dike", "Salem NJ diked meadow", "region 1069", "lidar locator", "pre-2012 inferred", "M", ""),
    ("agri_nld_430034000066_0", "dike", "Cumberland NJ meadow bank (agri session NLD alignment)", "NLD alignment 430034000066", "lidar ridge +-20 m (agri bed)", "pre-2012 (salt-hay banks, centuries old)", "H", ""),
    ("agri_nld_430034000045_0", "dike", "Cumberland NJ meadow bank", "NLD alignment 430034000045", "lidar ridge (agri bed)", "pre-2012", "H", ""),
    ("agri_nld_430034000073_0", "dike", "Cumberland NJ meadow bank", "NLD alignment 430034000073", "lidar ridge (agri bed)", "pre-2012", "H", ""),
    ("agri_nld_430034000050_0", "dike", "Salem NJ meadow bank", "NLD alignment 430034000050", "lidar ridge (agri bed)", "pre-2012", "H", ""),
    ("agri_nwi_E0024_0", "dike", "Delaware NWI impoundment perimeter (creek segments removed)", "NWI E0024", "lidar (agri bed), raw notches kept", "pre-2012 inferred", "M", ""),
    ("agri_nwi_E0025_0", "dike", "Delaware NWI impoundment perimeter", "NWI E0025", "lidar (agri bed)", "pre-2012 inferred", "M", ""),
    ("agri_nwi_E0026_0", "dike", "Delaware NWI impoundment perimeter", "NWI E0026", "lidar (agri bed)", "pre-2012 inferred", "M", ""),
    ("agri_nwi_E0030_0", "dike", "Delaware NWI impoundment perimeter", "NWI E0030", "lidar (agri bed)", "pre-2012 inferred", "M", ""),
]
for lid, fam, what, sysid, cs, built, conf, tag in DK:
    gate, gs, gr, flag, notes = "", "", "", "", ""
    if fam == "dike":
        gate, gs, gr = "filled crest notches (likely culverts / tide gates)", "shut (filled)", "shut in both states (user tide-gate rule 11-12)"
    if tag == "r1054":
        gate, gs = "Port Penn northern tide gate (broken since <= 2016)", "OPEN (30 m gap between pieces a and b)"
        gr = "open in both beds and both states until a rebuild is seen (user 11-14)"
        flag, notes = "GATE?", "DFW planned a rebuild in 2016 (no timeline): one imagery check for the Dec 2026 state"
    if tag == "r1047":
        notes = "Port Penn study: a dike breached in Sandy was repaired early 2015 (S dike N of W Market St) - which ring is not established"
    row(line_id=lid, family=fam, structure=what, system_id=sysid, location="Delaware estuary / NJ back bays", crest_source=cs,
        crest_m="see variants.csv", built=built, built_source="logs/walls_inventory_2026-11-04/README.md; " + L_DK, gate=gate,
        gate_stored=gs, gate_rule=gr, era_crest_differs="not re-read: 1.1.0's 2012-bed crest used on both beds", confidence=conf,
        flag=flag, evidence=L_DK, notes=notes)
row(line_id="cohansey_bacons_neck_rd_gate_nld1205000177", family="gate", structure="Bacons Neck Rd (CR 642) causeway with sheet-pile walls and a tide gate under the road",
    system_id="NLD 1205000177 'Pine Mount Bacons Neck Rd' (Cumberland County, locally constructed)", location="Cohansey, Greenwich Twp",
    crest_source="NLD route Z 5.9 ft = 1.80 m (road top, not the sheet-pile top)", crest_m="1.80 (ridge up to 4.86 at the W tie)",
    built="UNKNOWN (NLD gives no year; the sheet-pile walls seen on Street View are undated)", built_source="NLD layer 15/16",
    gate="the road tide gate", gate_stored="shut (+ type-3 check valve drn)", gate_rule="shut in both states (Overpeck rule: shut against the flood tide)",
    era_crest_differs="no", confidence="L", flag="POST2012?", evidence=L_DK)
# ---- open-coast walls ------------------------------------------------------------------------------------------------
for lid in ["seabright_seawall_south_monmouth_beach", "seabright_seawall_north_sea_bright"]:
    row(line_id=lid, family="seawall", structure="Sea Bright - Monmouth Beach seawall (40.309-40.395 N); Edgewater club frontage left OPEN",
        location="Sea Bright / Monmouth Beach", crest_source="2012 merged bed transect crest; 2010-tier notches capped to intact neighbours",
        crest_m="3-9 (p50 ~4.6)", built="pre-2012 (state seawall, mid-20th century)", built_source="logs/seabright_fable_2026-11-23/README.md ('a real pre-2012 wall')",
        modified="2019 'rock wall rebuilt, gaps closed' (logs/bed2026_audit_2026-12-01/REPORT.md, NJDEP case-study page; not verified)",
        era_crest_differs="possibly (2026 uses the 2012 crests)", confidence="M", flag="POST2012?",
        evidence="logs/seabright_fable_2026-11-23/README.md; logs/seawall_crest_scan_2026-11-22/README.md",
        notes="if the 2019 work closed real gaps, the 2012 line (notches capped) is a little too tight for 2012")
row(line_id="seabright_seawall_club_frontage_ground", family="seawall", status="rejected", structure="line across the Edgewater club frontage at its transect ground",
    location="Sea Bright", crest_source="bed transect crest", crest_m="3.00-3.08", built="n/a", era_crest_differs="no", confidence="H",
    evidence="logs/seabright_fable_2026-11-23/README.md", notes="user 11-24: club gap OPEN; kept for the record only")
row(line_id="north_wildwood_beachfront_bulkhead_2nd_16th_ave_2026bed", family="bulkhead", beds="2026", structure="North Wildwood beachfront steel bulkhead, 2nd -> 16th Ave (1,164 m)",
    location="North Wildwood", crest_source="+12 ft NAVD88 = 3.66 m (city code ch. 178; datum unstated in press)", crest_m="3.66",
    built="in stages: 2nd-12.5th Ave 2019-2022 (absent in 2017/2019 lidar, present Nov 2022); 12.5th-15th spring 2026 (city); beach-patrol emergency piece earlier",
    built_compose="2026-05-31", built_source="logs/nw_bulkhead_2026-11-24/README.md (city pages)", era_crest_differs="2026 only",
    confidence="M", evidence="logs/nw_bulkhead_2026-11-24/README.md",
    notes="one polyline: a date between 2022 and May 2026 cannot select the older 857 m alone (split if a mid-2020s bed is ever built)")
row(line_id="pvsc_newark_bay_plant_perimeter_floodwall", family="floodwall", beds="2026", status="todo",
    structure="PVSC Newark Bay plant perimeter floodwall: two closed rings (12,590 ft) either side of Doremus Ave, 9 vehicle + 1 rail gate",
    location="Newark (40.714 N, -74.125)", crest_source="design (STV/Mott MacDonald proposal, BODR 2016): 19 / 20 / 21 ft NAVD88", crest_m="5.79-6.40",
    built="May 2026 (STV 2026-05-21 'completion'; PVSC press 2026-04-06)", built_compose="2026-05-21", built_source="logs/bed2026_audit_2026-12-01/pvsc/README.md",
    gate="10 gates (top assumed = wall crest)", gate_stored="no geometry", gate_rule="shut for storms; for inundation, gates open = the ring is open at the gate openings (sills unknown)",
    era_crest_differs="2026 only", confidence="H (built) / L (alignment)", flag="MISSING2026",
    evidence="logs/bed2026_audit_2026-12-01/REPORT.md; logs/bed2026_audit_2026-12-01/pvsc/README.md",
    notes="TODO: trace both rings on imagery (picker), predict u/v per bed with engine_snap_f32.py")
# ---- drainage structures ---------------------------------------------------------------------------------------------
row(line_id="cohansey_bacons_neck_gate_checkvalve", kind="drn", family="drain", structure="type-3 check valve marsh -> Cohansey through the Bacons Neck Rd gate (coef 6.2, ASSUMED 2 x 48 in)",
    location="Cohansey", crest_source="n/a", built="= the Bacons Neck Rd gate (UNKNOWN)", gate_rule="present in both states (drains seaward only)",
    era_crest_differs="no", confidence="L", flag="POST2012?", evidence=L_DK)
row(line_id="portmonmouth_pews_gate_checkvalve", kind="drn", family="drain", beds="2026", status="decided", structure="type-3 check valve marsh -> bay through the Pews Creek tide gate (coef 100.4)",
    location="Port Monmouth", built="Aug 2020 (C2)", built_compose="2020-08-31", built_source=PMB, gate_rule="storm runs only, with the gate line shut (user 11-12)",
    era_crest_differs="2026 only", confidence="M", flag="MISSING2026", evidence=L_PM,
    notes="user decided 11-12 'gate shut + (c) the check valve' for storm runs; the 12-01 PM side run has the gate but NOT this valve; drn face centres were picked on the v4 mesh: re-check on nj2")
row(line_id="gloucester_culverts_v11", kind="drn", family="drain", status="candidate", structure="7 open type-2 culverts (NJDOT 0817154/55, 0820166, 0821154/56/57/58) into held valleys",
    location="Gloucester County (US 130 / I-295)", built="pre-2012 (road culverts)", era_crest_differs="no", confidence="M",
    evidence="logs/culverts_drn_2026-11-12/README.md; logs/capemay_tests_2026-11-09/README.md", notes="tested on v1.1 only; in no 2.x premier")

if __name__ == "__main__":
    if OUT.exists() and "--force" not in sys.argv:
        sys.exit(f"{OUT} exists: it is hand-edited now; pass --force to overwrite")
    with open(OUT, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=F)
        w.writeheader()
        w.writerows(R)
    print(len(R), "rows ->", OUT)
