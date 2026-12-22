# Streaky 25 m cells near the forced line: cause and a smoother rule (2026-12-22)

**DECISION (user 2026-12-22): adopted for the next nj3r mesh** (with whatever the mesh-buffer test decides). It smooths the bed used to CHOOSE
cell sizes only; the model's bed is untouched. In `logs/grid_rules_2026-12-20_rulebed/step1d/build_refinement_rules.py`: `--surf smooth`
(default) / `--surf raw` (the frozen 12-20 mesh's row).

**Cause.** Table S3's row "25 m where the bed is -8 to +3 m within 6 km of the forced line" is applied cell by cell. The 8 m
depth line runs through sand ridges (Atlantic City - Little Egg), detached shoals (off Cape May) and dredged channels (Lower Bay),
so the 25 m cells copy them. The round edge at Cape Henlopen is the 6 km circle itself.

**The rule ("shore" in `variants.py`).** 25 m from the shore out to the 8 m depth line of the SMOOTHED bed (Gaussian, sigma 400 m, as the
wavemaker line uses), only the part joined to the shore, whatever the depth of small troughs inside.

`variants.py` (~20 s, reads the frozen mesh + `bed25_min_lower.tif`) -> `variants.txt`, `variants.png`. It works on 25 m pixels, not on
a real mesh build: a build and a short run are still needed before a freeze. No model was run.
The hour-48 wave spikes at the Delaware mouth are NOT these patches (uniform 50 m cells, `logs/waves_diag_2026-12-22/README.md` item 6).

**Built 12-22** (`check_built.py`): `--surf raw` still gives the frozen file (all lines but the layer name); smooth = 44 polygons, 909.0 → 915.9 km² at 25 m,
29.7 dropped, 36.5 added, +11,005 cells net, deepest added ground 21.7 m (today's deepest 25 m cell: 22.2 m). Files in `/scratch/tpj8/surf_zone_2026-12-22/`. No mesh built yet.
An independent Fable review of this row and of bed-rule artifacts is running: `logs/fable_review_2026-12-22/`.
