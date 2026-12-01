# Are the post-Sandy flood defences in the 2026 bed? (2026-12-01)

Independent Fable audit (read-only) + two follow-up research agents. Nothing in the model changed.

- [REPORT.md](REPORT.md) — the audit: inventory of post-Sandy works (status Dec 2026, sources), whether each is in the 2026
  bed (lidar / weir / partly / missing), ranked gaps. Verdict: dunes IN (lidar, ~6.7 m design); Sea Bright seawall +
  N Wildwood bulkhead IN (weirs); real gaps = **PVSC floodwall**, **Energy Strong** (exposure, not bed), **Long Slip**
  east end, small utility rings. Helper scripts: `check_bed*.py/.txt`, `check_longslip.txt`.
- [pvsc/README.md](pvsc/README.md) — PVSC Newark Bay plant perimeter floodwall: crest **19–21 ft NAVD88 (5.8–6.4 m)**
  (design / RFP values), alignment described for tracing (two rings either side of Doremus Ave), gates, status (complete
  2025–26). Model today floods the plant ~1–2 m; Sandy peak there ~3.55 m.
- [energy_strong/README.md](energy_strong/README.md) — PSE&G Energy Strong etc. matched to the 186 NJ power sites: of the
  52 wet on the 2026 bed, 5 hardened (Essex, Sewaren, Hoboken 16th St, Leonia, Kingsland), 8 partial, 1 abandoned,
  38 none found (all 25 plants out of scope). `energy_strong_match.csv`.

User 12-01: Long Slip east end ~90 % land today → paint the fill; chase PVSC crest + Energy Strong (done); poster
Conclusion 2 adds "at least 5 of the 27 substations have since been raised". Next: trace the PVSC rings (picker) → weir.
