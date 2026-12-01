# Input / output checksum manifests (first built 2026-11-30)

Why: paper audit A1 A3 and A3 F4 — a catalog key can be re-pointed, the fingerprint covers only `z` + `mask`, and
most inputs sit on purgeable scratch. Each manifest pins files by path, realpath, size, mtime, **md5 and sha256**.

| manifest | what | rows | unique bytes | on scratch |
|---|---|---:|---:|---:|
| `bed_nj2w_2012_final2.tsv` | every file the 2012 final2 recipe reads (47 elevation tiers + 4 roughness, VRT members and `.ovr` sidecars included), the catalog, `cn_v4` + ksat, and the built table | 947 | 65.36 GB | 53.58 GB |
| `bed_nj2w_2026_final2.tsv` | same for 2026 final2 (+ `cn_2025_v4`, which the template's `scs` was rewritten from; `cn_v4`, its `--check-from`) | 1,490 | 61.72 GB | 49.95 GB |
| `frozen_mesh_nj2.tsv` | `data/frozen_mesh_nj2` + `data/nj2_design` + `data/region_nj2.geojson` | 102 | 37.16 GB | 36.99 GB |
| `template_nj2w_bed2012.tsv`, `template_nj2w_bed2026.tsv` | the two sealed templates, every file | 29 / 30 | 35.83 GB each (shared inodes) | all |
| `runs_v2_0_1_sandy.tsv` | the 2.0.1 Sandy runs as run (2012 premier, rain-off twin, waves-off; 2026 premier: inputs AND outputs) + the forcing / validation source files they name | 229 | 193.79 GB | 193.44 GB |
| `engine_production.tsv` (+ `engine_production.git.txt`) | production binary (sha256 = the runs' `engine.txt`), BUILD_INFO, the 49 shared libraries `ldd` resolves, `hpc/patches`, `docs/upstream`, `env/`, the `src-swomp-2` source tree; git commit / tree / remotes | 448 | 0.16 GB | 0.05 GB |

**Refreshed 2026-12-01:** the md5 / sha256 / size / mtime of two rows, `data/data_catalog.yml` (header rewritten
11-30 12:34) and `env/sfincs-linux-64.lock.txt` (`cmcrameri` added 11-30 14:22). Both edits came after the hashing
and went into the 2.1.0 freeze commit; neither changes a model input. The `engine_lib` rows are the COMPUTE-node
glibc (`glibc-2.34-168.el9_6.25`); the login node has an older build, so a copy taken there does not match.

All rows `ok` (no missing, unreadable or broken file) on 2026-11-30. Union over all manifests: 2,298 inodes,
298.6 GB, 286.2 GB on scratch. Cross-check: 16/16 `frozen_mesh_nj2` and 33/33 rain-off-twin md5s equal the
11-24 `archive_manifests` lists; the engine sha256 equals `engine.txt`.

Columns: `md5 sha256 size mtime role ref path realpath status`. `path` is as opened (through `data/` symlinks;
VRT members as `<vrt dir>/<relative>` — the `../elevation` trap of CLAUDE.md §5 is resolved component by component,
as the kernel does); `realpath` is where the bytes are. A file read by two tiers of one recipe is listed once, under
the first tier that reads it. `.summary.txt` beside each: counts, bytes, bytes on scratch, every non-ok row.

Re-run (heavy; on a compute node, ≤ 8 cores): `bash data/manifests/run_manifests_2026-11-30.sh` (all) or
`ONLY=bed2012,runs bash …`. Hashes are cached by inode in `.hashcache.tsv` (not tracked), so a re-run hashes only
new or changed files. **A new bed (final3):** add one `recipe` line (its `provenance.txt`, `--key <CN key>`,
`--tree <table dir>`) and new run dirs to step 4, then `logs/archive_2026-11-30/make_pull_lists.py` for the pull.
Verify in place (paths may contain spaces): `grep -v '^#' <m>.tsv | awk -F'\t' 'NR>1 && $9=="ok"{print $1"  "$8}' | md5sum -c --quiet`
(checked on `engine_production.tsv`, 448/448 OK).
