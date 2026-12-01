# PSE&G Energy Strong (and other utility) flood hardening vs the v201 NJ power-site table (2026-12-01)

Research agent, saved here by the main session (the harness refused the subagent's own .md Write). Data:
`energy_strong_match.csv` (all 186 sites, wet first; `hardened` Y / P / N / blank, `match_conf`, `design_elevation`,
`completion`, `source_urls`, model level in ft NAVD88), `es_station_lists.csv` (55 named stations), `build_match.py`
(rebuilds the match; reads the asset tables only). Nothing of ours was sent to any outside service.

## Result

**Of the 52 sites wet on the 2026 bed (25 plants, 27 substations): 5 hardened, 8 partial / unconfirmed, 1 abandoned,
38 none found.** All 25 plants are outside Energy Strong (it covers PSE&G T&D stations, not generation), so the 5 are
5 of the 27 wet substations. Across all 186: 7 hardened (+ New Milford, Meadow Road, both dry on the 2026 bed), 10 P,
1 N, 168 none found / out of scope. "Hardened" = a public source says flood work at that station was done, not that the
whole yard is above water.

**Wet, hardened (Y):**

| site | measure | design elevation | done | conf |
|---|---|---|---|---|
| Essex Substation (Essex Switching Station, Newark) | raised 8 ft | not published | by Oct 2017 | H |
| Sewaren 7 (Sewaren Switching Station) | all equipment raised and rebuilt | "13 ft high", datum not stated; "FEMA + 1 ft" | in service by Jun 2016 | M |
| Hoboken Substation (16th Street) | upgraded and elevated ($130M) | not published | before Jul 2017 | M |
| Leonia Substation | raised; new 13 kV switchgear | FEMA zone AE 8 → 9 ft | 2023 | H |
| Kingsland Landfill Substation (PSE&G "Kingsland", North Arlington) | raised; new 13 kV switchgear | FEMA zone AE 9 → 10 ft | 2023 | M |

Sewaren M: the OSM name "Sewaren 7" is the 2018 generating unit, same complex. Leonia / Kingsland: the filing covers the
13 kV switchgear; whether the 230 kV yard was raised is not stated.

**Wet, partial / unconfirmed (P):** Marion (Jersey City; ES I "rebuild and raise", part in service 20 Oct 2016, no
completion date); Newport, Homestead, North Bergen, North Ave ("raised or in the process of raising" to ≥ FEMA 100-yr
+ 1 ft per the 2018 ES II filing, ordinary capital budget, no dates); Bayonne Switching Station and South Waterfront (on
the 2013 Sandy-flooded list, no public outcome); Bayway (only the 4 kV substation in the corner eliminated; no flood work
found for the 345 kV yard).

**Wet, abandoned (N):** Newark Airport (L) — ES I flood work on the Newark Airport Breaker Station abandoned 2016 (Port
Authority asked PSE&G to remove it); not confirmed that the 345 kV OSM site is that station.

**Wet, none found:** Turnpike, Foundry Street, Bergen 345 kV (on PSE&G's 2013 at-risk list, never in a program); Kearny
Substation (ambiguous, L: Kearny switching station, none found, or NJ Transit Mason, rebuild above the 500-yr planned for
Dec 2020 — don't credit without a site check); ACE Scull, Merion, Middle (no list found); JCP&L Werner, Raritan River
(JCP&L's 2019 walls went to Canoe Brook and Sussex, not in the model); Burlington, Hope Creek, Newark Energy Center,
unnamed Middlesex s3310.

**Design standard:** FEMA 1 % + 1 ft, or Sandy + 1 ft where higher. ES II published FEMA + 1 ft levels per station. PSE&G's
2013 directive requires NAVD88 design elevations, so the numbers are read as NAVD88 (an inference, not printed per number).

**Model vs design (2026-bed median water level, ft NAVD88):** Kingsland 9.5 vs 10 design; Leonia 7.7 vs 9; **Sewaren
12.9 vs "13 ft" — ~0.1 ft freeboard if the datum matches: flag.**

## Not found

Final approved ES I list (BPU order 21 May 2014 is a scanned PDF; the BPU docket site blocks automated downloads; the list
here is PSE&G's 2013 discovery answer, 31 unique stations, settlement says 29); outcomes for Bayonne, South Waterfront,
Hudson, Jersey City 230 kV, Linden; Marion completion date; design elevations for Essex, Hoboken, Marion; ACE / Rockland
lists (not searched deeply).

## Sources

- 2013 at-risk lists + PSE&G flood directive (Rate Counsel, App. A): https://www.nj.gov/rpa/docs/recent/PUBLIC%20VERSION%20Salamone%20Appendix%20Part%20A.pdf
- Rate Counsel testimony + 2012 Black & Veatch study (App. B): https://www.nj.gov/rpa/docs/recent/EO13020155_AND_GO13020156_PSE&G_Energy_Strong_Charles_Salamone_Direct_Testimony.pdf ; https://www.nj.gov/rpa/docs/recent/PUBLIC%20VERSION%20Salamone%20Appendix%20Part%20B.pdf
- Energy Strong II filing, 2018: https://s24.q4cdn.com/601515617/files/doc_downloads/energy_strong/2018-06-08_-_Energy_Strong_II_-_Filing.pdf
- Energy Strong II rate filing, Nov 2023: https://nj.pseg.com/-/media/pseg/public-site/documents/regulatory-filings-webpage/2023-11-01---pseg---energy-strong-ii-2024-filing.ashx
- BPU order, Marion partial in-service: https://nj.gov/bpu/pdf/boardorders/2017/20170222/2-22-17-2C.pdf
- PSE&G 2018 rate-case testimony (Newark Airport abandoned): https://nj.pseg.com/aboutpseg/regulatorypage/-/media/80A59BC8FAD44E96B378F351C3C22306.ashx
- Mason substation BPU order: https://nj.gov/bpu/pdf/boardorders/2017/20171121/11-21-17-2J.pdf
- Essex raised 8 ft: https://www.prnewswire.com/news-releases/pseg-post-sandy-investments-are-making-new-jerseys-energy-grid-energy-strong-300543881.html
- Sewaren: https://www.tdworld.com/substations/article/20966510/pseg-invests-in-switching-station-power-plant-for-resiliency ; https://abc7ny.com/post/pseg-superstorm-sandy-energy-strong-project-new-jersey/12381857/
- Hoboken: https://hobokennj.gov/news/hoboken-on-track-for-resilient-reliable-energy-system-with-175-million-pse-g-project
- Archived Energy Strong town pages, e.g. http://web.archive.org/web/20190820032921/https://www.psegtransmission.com/reliability-projects/energy-strong/town/new-milford
- JCP&L flood work: https://www.nj.gov/bpu/pdf/boardorders/2019/20190508/5-8-19-2B.pdf
