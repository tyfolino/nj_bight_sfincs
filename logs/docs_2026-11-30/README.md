# Docs rewrite for 2.0.x / 2.1.0 (2026-11-30)

Agent G (parallel effort, brief `../parallel_2026-11-30/BRIEF.md`) acting on the pre-paper audit
(`../paper_audit_fable_2026-11-30/SYNTHESIS.md`): `docs/MODEL.md` rewritten from the staged 2.0.1 files in the
rule + exceptions form; `CHANGELOG.md` 2.0.1 + 2.1.0 (final beds frozen 11-30, filled by the coordinator);
`docs/BED_QUALITY.md` (rule set, what governed each fix, fix + vintage tables); minimal `docs/FINDINGS.md`
corrections; `reports/paper_plan_2026-11-30.md` (11-24 plan marked superseded).

Here: `make_bed_tables.py` → `bed_fix_table.csv` (54 rows; the "how found" column is the agent's reading of the
catalog + log text — the user should confirm it) and `bed_vintage_table.csv` (14 rows). Cells marked *verify* in
MODEL.md §14 (licences, NACCS / CORA releases, PR #371 merge) are still open.
