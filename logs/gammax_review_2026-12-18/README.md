# Independent review of `snapwave_gammax` (Fable, 2026-12-18)

The question (user): is gammax 2 physics or a fit to Sandy? `PREREG.md` was written first; `REPORT.md` holds the
review.

Result, adopted in FINDINGS §64: keep gammax 2 as a stated NUMERICAL SAFEGUARD. The cap binds at every value because
breaking saturates, and the flow's force cap is what acts on the water. The gammax-1.0 loss comes from 4 marks. The
breaking-fix test followed (`logs/breaking_fix_2026-12-18/`).

Scripts: `clip_census.py` (🔴 md5-guarded by job 65476805), `loss_by_mark.py`, `marks_local.py`, `transects.py`.
