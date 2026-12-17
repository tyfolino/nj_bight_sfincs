# Deltares outreach drafts (2026-12-17)

Drafts for the user to edit and send / post from their own accounts; Claude posts nothing. Short by design (user 12-17).
- `email_tim.md`: to Tim Leijnse: current status of SnapWave on GPU (only).
- `github_465_comment.md`: on draft PR #465: our spike causes (dead mask edges, `cgprev*eeprev` overshoot) and the fix.
- `github_469_comment.md`: on issue #469: our wavefront sweep is 5.7× faster for SnapWave at 16 threads (FINDINGS §20).
Fixes go upstream as PRs directly (user 12-17: Deltares can reject what they don't want). The erosion / #475 idea stays
in-house for now. Later: a `snapwave_gammax` issue after the gx06 / gx10 read.
Evidence: `logs/snapwave_tests_2026-12-14/`, `logs/snapwave_full72_2026-12-14/`, `logs/snapwave_theories_2026-12-14/REPORT.md`.
