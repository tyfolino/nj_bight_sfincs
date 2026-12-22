# Housekeeping, 2026-12-22

Asked by the user. Originals before the trim: `STATUS_before.md`, `CLAUDE_before.md`, `memory_before/`.
- `docs/STATUS.md` 294 -> ~115 lines (`trim_status.py`): live items, decisions in force, open questions that carry over to 3.0.
- `CLAUDE.md`: per-domain history moved unchanged to `docs/DOMAINS.md`; the old serial engine's node rules dropped; a new trap on
  timeouts (`trim_claude.py`).
- Memory: three notes merged into others, `MEMORY.md` halved.
- Eight loose files in `logs/` filed by month or campaign; two stay because FINDINGS cites them.
- Deleted (user OK 12-22): `experiments/nj3r/_subgrid_nj3r_2026_preCHART` (42 G, replaced by the 12-22 rebuild) and
  `/scratch/tpj8/engine_gate/alpha_2026-12-21` (5 G, read); small records in `deleted/`. Plus the three merged memory notes.
- `~/nj_sandy_sfincs`: the first repo's own code removed (user OK), the toolchain kept. Every file matched GitHub `2a75f19` except four,
  copied to `deleted/nj_sandy_sfincs/`; its README rewritten.
