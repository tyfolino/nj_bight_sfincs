# PVSC Newark Bay plant perimeter floodwall: crest, alignment, gates (2026-12-01)

Research agent (read-only), saved here by the main session. Data in this dir: `pvsc_floodwall_facts.json` (crests ft + m,
design table, gates, status, source URLs with page numbers), `stv2_proposal_excerpt_pages9-35.txt`, three page PNGs,
`fema_ea_2014_text.txt`, `pvsc_2022_10yearsAfterSandy_text.txt`, `pvsc_2020_business_update_text.txt`,
`pvsc_press_20260406_text.txt`, `treasury_monitor_guidehouse_apr2024_text.txt`, `osm_reference_lines.csv` (tracing aids,
NOT a weir line), `pvsc_area_read.py` / `.txt` / `pvsc_area_grid.csv` (model read).

## Crest (design, NAVD88)

Source: STV / Mott MacDonald design proposal, NJ Comptroller Sandy-transparency site,
https://nj.gov/comptroller/sandytransparency/contracts/pdf/stv2_proposal.pdf — p16 design table, p18 prose, p12 datum
(NJ State Plane NAD83, NAVD88). Basis: AECOM+HDR Basis of Design Report, 2016-05-16 ("the elevation of the flood wall will
be as indicated in the RFP/BODR"). **Design / RFP values; as-built drawings not online.**

Design criteria (ft NAVD88, both rings): 500-yr BFE 14.1 + SLR 2.6 + freeboard 2.0 = DFE 18.7.

| segment | top of wall, ft NAVD88 | m NAVD88 |
|---|---|---|
| East wall, bay / river side (wave run-up + overtopping) | 21.0 | 6.40 |
| East wall, transition | 20.0 | 6.10 |
| East wall, west part | 19.0 | 5.79 |
| West wall | 19.0 | 5.79 |

No stations for the 21 / 20 / 19 breakpoints. Cross-check: FEMA EA (May 2014) 6–12 ft above grade; PVSC 2022 "10-to-12-foot
high"; bed ground ~2.4–3.3 m → consistent.

## Alignment (no coordinates online; trace on imagery)

Two closed rings, 12,590 ft total, either side of Doremus Avenue.
- **East Ring (main plant):** W = Doremus Ave (encroaches on its ROW near station 1+50 by the pumping facility); E = west
  bank of the lower Passaic where it opens into Newark Bay (the 21 ft reach, ~3 ft design wave); S = atop the berm shared
  with the Lehigh Valley RR Oak Island Yard (~4 ft above it); N = near the Doremus / river corner, ~40.724 N. South limit
  uncertain, ~40.705–40.708 near Delancy St (clarifiers to 40.706): one imagery check.
- **West Ring:** between Avenue P and Doremus Ave, along Nutley Street, tying into an existing earthen berm; automatic gate at
  Avenue P / Rutherford St (~40.7133 −74.1363).
- OSM tracing aids: Doremus 40.7047 −74.1354 → 40.7118 −74.1311 → 40.7201 −74.1261 → 40.7275 −74.1224; Avenue P
  40.7133 −74.1363 → 40.7202 −74.1317 → 40.7278 −74.1279; model bank ~−74.1225 at 40.711, −74.1205 at 40.707.
- The river-side reach sits on the bank: predict the engine u/v count per bed with `engine_snap_f32.py`.

## Gates and pumps

RFP: 9 vehicular gates (#3 is a 65 ft sliding gate; #7 pictured; 9–10 run from the cake silo building), 1 rail gate,
personnel doors, T- / L-walls at each opening. Gate sills / tops not found (assume top = wall crest; an assumption). 3
stormwater pump stations (45 ft wet wells), capacity not published (earlier concept: ~4.7 and ~9.5 m³/s). For Sandy the wall
is ≥ 2.2 m above the model's peak, so gate and pump details do not matter: a closed-ring weir is enough.

## Status

B203 Railroad Construction–Posillico JV, NTP 2020-03-04; floodwall "nearly complete" end 2023 (Treasury monitor, Apr 2024);
HDR: floodwall + stormwater done 2025; PVSC press 2026-04-06 "2.4-mile floodwall" built; STV 2026-05-21 "completion".
Standby power / cabling still open (not part of the wall).

## Model today (2026 bed, `nj2w_bed2026/p4-premier+…+weir-seabright`, 60 m cells inside OSM-approximated rings)

| ring | land cells | ground p50 | Sandy zsmax p50 (p90) | share wet | depth p50 / p90 |
|---|---|---|---|---|---|
| East | 267 | 2.41 m | 3.55 (3.77) m | 83 % | 1.31 / 1.91 m |
| West | 164 | 3.28 m | 3.57 m | 59 % | 0.89 / 1.43 m |

Open process tanks show as ~2 m "ground" (lidar water surface).

## Not found / next

As-built crests and breakpoint stations; wall vertices; gate elevations and final count; pump capacities; exact N / S limits
of the East Ring. Ask PVSC Engineering for B041 sheets S-111 to S-160 (perimeter plan + wall elevations, zones 1–50) and
S-201 to S-209 (gates), or the record drawings.
