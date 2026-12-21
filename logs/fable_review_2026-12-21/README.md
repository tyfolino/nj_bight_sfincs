# Fable reviews, 2026-12-21

Two independent reviews (Fable model), files not conclusions:
- `scorer/REPORT.md` — the 12-21 north-up grid + off-map MOTF fix. Verdict: correct (brute-force checks at several
  rotations, port gate reproduced to 10 digits). Acted on: one shared MOTF sampler (`metrics.motf_gather_index`),
  the bleed docs corrected (3.68 km² was the edge clip; 0.003 km² real). `attribution/` holds its check scripts.
- `waves/REPORT.md` — the nj3r waves-on premier + rain-off twin setup (job 65680919). Verdict: no invalidating error.
  Watch items: five jittery gauges (followed up in `logs/gauge_jitter_2026-12-21/`), 3.0's wave area 5.8 M vs 3.4 M
  nodes, no 3.0 null copy yet.
