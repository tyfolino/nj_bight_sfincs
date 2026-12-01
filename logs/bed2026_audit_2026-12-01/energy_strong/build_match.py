"""Match the v201 NJ in-model power sites to post-Sandy substation flood hardening.

Read-only on the asset tables; writes energy_strong_match.csv next to this script.
Station facts come from public PSE&G / NJ BPU filings (see SRC below); the match
itself (asset id -> station) is a hand decision recorded in MATCH.
"""

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
EXPO = REPO / "reports/poster_2026-11-13/exposure"

SRC = {
    "ES1_RCR13": "https://www.nj.gov/rpa/docs/recent/PUBLIC%20VERSION%20Salamone%20Appendix%20Part%20A.pdf",
    "ES1_SAL": "https://www.nj.gov/rpa/docs/recent/EO13020155_AND_GO13020156_PSE&G_Energy_Strong_Charles_Salamone_Direct_Testimony.pdf",
    "ES1_BV": "https://www.nj.gov/rpa/docs/recent/PUBLIC%20VERSION%20Salamone%20Appendix%20Part%20B.pdf",
    "ES2_2018": "https://s24.q4cdn.com/601515617/files/doc_downloads/energy_strong/2018-06-08_-_Energy_Strong_II_-_Filing.pdf",
    "ES2_2023": "https://nj.pseg.com/-/media/pseg/public-site/documents/regulatory-filings-webpage/2023-11-01---pseg---energy-strong-ii-2024-filing.ashx",
    "BPU_2017_MARION": "https://nj.gov/bpu/pdf/boardorders/2017/20170222/2-22-17-2C.pdf",
    "PR_2017": "https://www.prnewswire.com/news-releases/pseg-post-sandy-investments-are-making-new-jerseys-energy-grid-energy-strong-300543881.html",
    "TDW_2016": "https://www.tdworld.com/substations/article/20966510/pseg-invests-in-switching-station-power-plant-for-resiliency",
    "ABC_2022": "https://abc7ny.com/post/pseg-superstorm-sandy-energy-strong-project-new-jersey/12381857/",
    "HOB_2017": "https://hobokennj.gov/news/hoboken-on-track-for-resilient-reliable-energy-system-with-175-million-pse-g-project",
    "RATECASE_2018": "https://nj.pseg.com/aboutpseg/regulatorypage/-/media/80A59BC8FAD44E96B378F351C3C22306.ashx",
    "WB_NEWMILFORD": "http://web.archive.org/web/20190820032921/https://www.psegtransmission.com/reliability-projects/energy-strong/town/new-milford",
    "JCPL_2019": "https://www.nj.gov/bpu/pdf/boardorders/2019/20190508/5-8-19-2B.pdf",
}

# columns: es_station, program, measure, design_elev, completion, src keys, conf, hardened, note
# hardened: Y = flood work on site documented as done; P = partial / scope not the whole
# yard / status not confirmed complete; N = documented none or abandoned; "" = not found
MATCH = {
    "s2504": ("Essex Switching Station (Essex 230kV), Newark", "ES I",
              "raised (elevated 8 ft)", "not published (ES I std: FEMA 1%+1 ft or Sandy+1 ft)",
              "by Oct 2017", "PR_2017;ES1_RCR13", "H", "Y", ""),
    "s3277": ("Sewaren Switching Station (Sewaren 230kV), Woodbridge", "ES I",
              "raised and rebuilt (all equipment)", "'13 ft high' (datum not stated); 'FEMA flood plain + 1 ft'",
              "in service by Jun 2016 (first ES station)", "TDW_2016;ABC_2022;ES1_RCR13", "M", "Y",
              "OSM name 'Sewaren 7' = the 2018 gen unit; same Sewaren complex"),
    "s2503": ("Marion Switching Station (Marion 230kV), Jersey City", "ES I",
              "rebuild and raise", "not published (B&V 2012 Irene study: FEMA 7 / design 8 ft, pre-Sandy)",
              "portion in service 20 Oct 2016; completion not found", "BPU_2017_MARION;ES1_SAL;ES1_BV", "H", "P", ""),
    "s2139": ("Hoboken (16th Street) substation, Hoboken", "ES I",
              "upgraded and elevated ($130M)", "not published",
              "before Jul 2017", "HOB_2017;ES1_RCR13", "M", "Y",
              "Madison St + Marshall St (also ES I) consolidated into an elevated Madison St station, separate project"),
    "s2569": ("Bayonne (station), Bayonne", "ES I",
              "in ES I Sandy-impacted list; measure not found", "", "not found", "ES1_RCR13", "M", "P",
              "ES I final per-station outcome not found in public text"),
    "s2023": ("South Waterfront, Jersey City", "ES I",
              "in ES I Sandy-impacted list; measure not found", "", "not found", "ES1_RCR13", "H", "P",
              "ES I final per-station outcome not found in public text"),
    "s2753": ("Bayway Sw/Sub, Elizabeth", "ES I",
              "4 kV substation ELIMINATED (load to 13 kV); switching-station yard: no flood work found",
              "", "by 2018", "ES2_2018;ES1_BV;ES1_SAL", "M", "P",
              "the 4 kV sub sat in the NE corner of the larger Bayway switching station"),
    "s3343": ("Newark Airport Breaker Station, Newark", "ES I",
              "flood mitigation ABANDONED 2016 (Port Authority asked for removal)", "", "abandoned 2016",
              "RATECASE_2018;ES1_RCR13", "L", "N",
              "OSM tags 345 kV; the ES I site is a breaker station; location match not verified"),
    "s3261": ("Newport Substation, Jersey City", "PSE&G base capital",
              "raised to >= FEMA BFE + 1 ft", "FEMA BFE + 1 ft (value not published)",
              "raised or in progress as of Jun 2018", "ES2_2018;ES1_RCR13", "H", "P", ""),
    "s728": ("Homestead Substation, North Bergen", "PSE&G base capital",
             "raised to >= FEMA BFE + 1 ft", "FEMA BFE + 1 ft (value not published)",
             "raised or in progress as of Jun 2018", "ES2_2018;ES1_RCR13", "H", "P", ""),
    "s730": ("North Bergen Substation, North Bergen", "PSE&G base capital",
             "raised to >= FEMA BFE + 1 ft", "FEMA BFE + 1 ft (value not published)",
             "raised or in progress as of Jun 2018", "ES2_2018;ES1_RCR13", "H", "P", ""),
    "s3006": ("North Avenue Substation, Elizabeth", "PSE&G base capital",
              "raised to >= FEMA BFE + 1 ft", "FEMA BFE + 1 ft (value not published)",
              "raised or in progress as of Jun 2018", "ES2_2018;ES1_RCR13", "H", "P", ""),
    "s729": ("Penhorn Substation, Jersey City", "PSE&G base capital",
             "raised to >= FEMA BFE + 1 ft", "FEMA BFE + 1 ft (value not published)",
             "raised or in progress as of Jun 2018", "ES2_2018;ES1_RCR13", "H", "P", ""),
    "s2860": ("Leonia Substation, Leonia (489 Willow Tree Rd)", "ES II",
              "raised (new 13 kV switchgear + contingency switchgear on raised pads)",
              "FEMA AE 8 ft -> design FEMA+1 = 9 ft (ft, FEMA datum = NAVD88 assumed)",
              "in service 2023", "ES2_2018;ES2_2023", "H", "Y",
              "scope = 13 kV switchgear; 230 kV yard not stated"),
    "s726": ("Kingsland Substation, North Arlington", "ES II",
             "raised (new 13 kV switchgear)",
             "FEMA AE 9 ft -> design FEMA+1 = 10 ft (NAVD88 assumed)",
             "in service 2023", "ES2_2018;ES2_2023", "M", "Y",
             "OSM name 'Kingsland Landfill Substation'; scope = 13 kV switchgear"),
    "s755": ("Meadow Road Substation, Edison", "ES II",
             "raised (new 13 kV switchgear)", "FEMA zone A (54 ft) -> design 55 ft (NAVD88 assumed)",
             "in service 2023", "ES2_2018;ES2_2023", "H", "Y", ""),
    "s2290": ("New Milford Switching Station, New Milford", "ES I",
              "rebuild and raise: new indoor 230 kV GIS", "not published",
              "planned in service Nov 2017", "WB_NEWMILFORD;ES1_SAL", "H", "Y", "Irene (river) station"),
    "s2719": ("Foundry Street Substation, Newark", "none (2013 FEMA at-risk list only)",
              "none found", "", "", "ES1_RCR13", "H", "", ""),
    "s193": ("Turnpike Substation, Kearny", "none (2013 FEMA at-risk list only)",
             "none found", "", "", "ES1_RCR13", "H", "", ""),
    "s2505": ("Bergen Switching Station, Ridgefield (Park)", "none (2013 FEMA at-risk list only)",
              "none found", "", "", "ES1_RCR13", "M", "", ""),
    "s2553": ("Warinanco Substation, Linden", "none (2013 FEMA at-risk list only)",
              "none found", "", "", "ES1_RCR13", "H", "", ""),
    "s713": ("Camden Switching Station, Pennsauken", "none (2013 FEMA at-risk list only)",
             "none found", "", "", "ES1_RCR13", "M", "", ""),
    "s716": ("Gloucester Switching Station, Gloucester", "none (2013 FEMA at-risk list only)",
             "none found", "", "", "ES1_RCR13", "M", "", ""),
    "s2162": ("Cuthbert Blvd Substation, Cherry Hill", "none (2013 FEMA at-risk list only)",
              "none found", "", "", "ES1_RCR13", "H", "", ""),
    "s698": ("Beaver Brook Substation", "none (2013 FEMA at-risk list only)",
             "none found", "", "", "ES1_RCR13", "M", "", ""),
    "s741": ("Linden (Linden 230kV), Linden", "ES I",
             "in ES I Sandy-impacted list; measure not found", "", "not found", "ES1_RCR13", "L", "P",
             "OSM 'Linden Substation' tagged 26 kV; which Linden yard the ES I entry means is not verified"),
    "s75": ("(Kearny Switching Station, South Kearny?) / (NJT Mason substation, Kearny?)", "unclear",
            "none found for Kearny Switching (FEMA list only); Mason rebuild above 500-yr flood planned (in service Dec 2020 planned)",
            "Mason: 500-yr flood elevation (value not published)", "", "ES1_RCR13;ES1_SAL", "L", "",
            "location ambiguous; do not credit without a site check"),
}

SCOPE_NOTE = {
    "plant": "generation, not in Energy Strong (PSE&G T&D) scope",
    "ACE": "Atlantic City Electric territory: no station flood-hardening list found",
    "JCPL": "JCP&L territory: Reliability Plus flood work only at Canoe Brook + Sussex (not in model)",
}
ACE_COUNTIES = {"Atlantic", "Cape May", "Cumberland", "Salem", "Gloucester"}


def main():
    rows26 = {r["asset"]: r for r in csv.DictReader(open(EXPO / "v201_2026bed_assets.csv"))}
    rows12 = {r["asset"]: r for r in csv.DictReader(open(EXPO / "v201_2012bed_assets.csv"))}
    keep = [r for r in rows26.values()
            if r["us_state"] == "NJ" and r["state"] in ("wet", "dry", "on_water")]
    out = []
    for r in keep:
        a = r["asset"]
        m = MATCH.get(a)
        if m:
            st, prog, meas, elev, comp, src, conf, hard, note = m
            urls = " ".join(SRC[k] for k in src.split(";"))
        else:
            st, prog, elev, comp, urls, conf, hard = "", "", "", "", "", "", ""
            if r["klass"] == "plant":
                meas, note = "n/a", SCOPE_NOTE["plant"]
            elif r["county"] in ACE_COUNTIES and float(r["kv_max"] or 0) <= 138:
                meas, note = "none found", SCOPE_NOTE["ACE"]
            elif r["county"] == "Monmouth" or r["county"] == "Ocean" or r["name"] in (
                    "Werner Substation", "Raritan River (Sayreville) Substation"):
                meas, note = "none found", SCOPE_NOTE["JCPL"]
            else:
                meas, note = "none found", "no match in ES I / ES II / PSE&G 2013 FEMA at-risk lists"
        out.append({
            "asset": a, "klass": r["klass"], "name": r["name"], "county": r["county"],
            "kv_max": r["kv_max"], "state_2026": r["state"],
            "state_2012": rows12.get(a, {}).get("state", ""),
            "depth_max_2026_m": r["depth_max"],
            "level_median_2026_ft_navd88": (
                f"{float(r['level_median']) / 0.3048:.1f}" if r["level_median"] else ""),
            "es_station": st, "program": prog, "measure": meas,
            "design_elevation": elev, "completion": comp, "hardened": hard,
            "match_conf": conf, "source_urls": urls, "note": note,
        })
    order = {"wet": 0, "on_water": 1, "dry": 2}
    out.sort(key=lambda d: (order[d["state_2026"]], d["hardened"] == "", d["klass"], d["county"], d["name"]))
    with open(HERE / "energy_strong_match.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    wet = [d for d in out if d["state_2026"] == "wet"]
    for lab, sub in (("wet 2026", wet), ("all 186", out)):
        c = {k: sum(d["hardened"] == k for d in sub) for k in ("Y", "P", "N", "")}
        print(lab, len(sub), "Y", c["Y"], "P", c["P"], "N", c["N"], "notfound/na", c[""])


if __name__ == "__main__":
    main()
