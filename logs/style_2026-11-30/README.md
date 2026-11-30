# Shared figure style + Tufte CSS site (2026-11-30)

- `nj_sfincs/style.py` (new): `apply("poster"|"paper"|"web")`, role table `C`, `CATEGORICAL`/`MARKERS`,
  `CMAP_RESIDUAL=vik`, `CMAP_GROUND=oleron`, `CMAP_DEPTH=devon_r`, `save`, `CREDITS`. Validator result in its docstring.
- cmcrameri 1.10 installed (conda-forge, `--freeze-installed`, nothing else changed). `env/sfincs-linux-64.lock.txt` and
  `environment.yml` NOT updated: add `cmcrameri=1.10` there.
- `reports/poster_2026-11-13/poster_style.py`, `reports/agu_2026-12/maps/agu_style.py`,
  `reports/agu_2026-12/fig_validation_style.py` are now wrappers over `nj_sfincs.style` (same public names).
  `fig4_power.FLOOD` is now Okabe-Ito sky blue. The six AGU figures were re-rendered, sizes unchanged.
- `plots_style.patch`: the guarded plots module (not edited). Apply AFTER job 64603171 starts/finishes:
  `git apply logs/style_2026-11-30/plots_style.patch` (`git apply --check` passed on a scratch copy).
- Site: `scripts/publish_gallery.py` + vendored `scripts/site_vendor/tufte-css/` (tufte-css 1.8.0, MIT; ET Book MIT).
  Preview: `/scratch/tpj8/site_preview_2026-11-30/` (`publish_gallery.py --site <dir> --current`).
