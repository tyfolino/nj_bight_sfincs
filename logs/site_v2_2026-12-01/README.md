# Website v2 (2026-12-01): tyfolino.github.io/nj-sfincs

Built by `scripts/build_site_v2.py` (+ `scripts/site_animation_frames.py`, `scripts/site_wind_frames.py`); preview
`/scratch/tpj8/site_v2_preview` (55,647 files, 117 MB, `check` OK), work `/scratch/tpj8/site_v2_work`. The user pushes
(fresh one-commit history pushed 12-01; repo renamed `sandy-flood-model` → `nj-sfincs` by the user 12-01).

What it has: dark full-screen map, one "Show" menu of four maps (Sandy on the 2012 / 2026 bed, sea +2 / +4 ft on the 2026
bed), NJ area cards (marsh / built-up share), power-site COUNTS only; tide gauges (50, click → observed vs model series);
high-water-mark toggle (163 marks coloured by error + scatter strip); "Play the storm" (73 hourly 60 m frames, 2012 bed) with
optional wind streaks (leaflet-velocity 2.1.4, 0.04° hourly wind the model used); river / rain water above the sea's reach
(peak level > 4.7 m NAVD88 = highest measured Sandy sea level, HWM 6415) drawn as a grey hatch, 34 / 30 km² (2012 / 2026 bed).

Jobs: 64634201, 64634390 (animation frames), 64634678 (faded re-render of the two storm maps + frames; `faded_rerender.slurm`,
md5 guarded). Screenshots: `shots/` (v2b = text fixes, v2c = gauges / HWM, v2d = animation + Vincentown). Checks:
`anim_check/` (frame and wind quiver PNGs). `shot.py` needs absolute paths and prints "wrote" even on failure.

Known limit: the fade only catches water standing higher than the sea reached; river water below 4.7 m (e.g. the lower
S Br Rancocas) stays blue — the real fix is finer cells (user 12-01: 12.5 / 6.25 m OK where needed).
