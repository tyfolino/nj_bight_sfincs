# Production engine: tag, release, archive (PREPARED 2026-11-30, NOTHING RUN; audit A3 F4 item 1, F6)

## Where things stand (checked 11-30, read-only)

| fact | value | how checked |
|---|---|---|
| production binary | `hpc/production_engine.txt` → `…/sfincs-native/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-gf11/bin/sfincs`, sha256 `dd78d82a…60fa7` | `data/manifests/engine_production.tsv` = the runs' `engine.txt` |
| source | `/scratch/tpj8/sfincs-build/src-swomp-2`, branch `nj/v2.3.3-swomp-2`, commit `54764fb9` (tree `b98fd807`), parent `091f531a` = tag v2.3.3, clean | `data/manifests/engine_production.git.txt` |
| binary ↔ commit | built from `091f531` + working diff (BUILD_INFO `diff=f4b340d5…`); `54764fb` commits that diff (6 files, +517 −86) | A3 reproduced the source from the tracked patches, 0 differing lines |
| **public fork** | `github.com/tyfolino/SFINCS` (PUBLIC, fork of Deltares/SFINCS) **already has branch `nj/v2.3.3-swomp-2` at `54764fb9`** | `gh api repos/tyfolino/SFINCS/branches` (read) — A3 F4's "not pushed" is out of date |
| tags on the fork | none | `gh api repos/tyfolino/SFINCS/tags` |
| local copies of the branch | only on scratch (`src-swomp-2`, 90-day purge); `~/nj_sandy_sfincs/SFINCS-src` does NOT have it | `git log nj/v2.3.3-swomp-2` there fails |
| licence | GPL-3.0-only (`LICENSE`, README, headers "version 3") | `LICENSE_OPTIONS.md` §1 |
| `sfincs-build` env (netCDF-C the binary links) | no lock file | A3 F4 |

So "push" is done; what is left is a **tag**, a **release**, a **Zenodo DOI**, a home copy of the branch, and an env lock.

## Commands (the user runs them; fish-safe; HTTPS remote, no ssh)

```fish
# 0. keep a home copy of the branch (scratch is purged): fetch it into the home clone
cd ~/nj_sandy_sfincs/SFINCS-src
git fetch /scratch/tpj8/sfincs-build/src-swomp-2 nj/v2.3.3-swomp-2:nj/v2.3.3-swomp-2
git rev-parse nj/v2.3.3-swomp-2          # must print 54764fb90adc05ab918375579341527a1ab48372

# 1. annotated tag on the exact production commit, pushed over HTTPS
git tag -a nj-v2.3.3-swomp-2 54764fb90adc05ab918375579341527a1ab48372 -m "NJ-SFINCS production engine: SFINCS v2.3.3 + nj-winddir-fix-1, nj-igk-fix-1, nj-igseed-1, nj-wmseed-1, nj-swomp-1, nj-swomp-2. Binary sha256 dd78d82a40480c6ef5fe0a8bbb8cd77df2cfbc336c77c37d9662e48eb1560fa7 (gfortran 11.5, -fopenmp -O3 -fallow-argument-mismatch -w). GPL-3.0-only."
git push https://github.com/tyfolino/SFINCS.git nj-v2.3.3-swomp-2

# 2. lock the build env the binary links against (then git add it in nj_bight_sfincs)
micromamba env export -n sfincs-build --explicit > ~/nj_bight_sfincs/env/sfincs-build-linux-64.lock.txt
```

### 3a. Zenodo, manual upload (recommended: no extra commit, the DOI points at exactly 54764fb)

```fish
cd ~/nj_sandy_sfincs/SFINCS-src
git archive --format=tar.gz --prefix=SFINCS-nj-v2.3.3-swomp-2/ -o ~/SFINCS-nj-v2.3.3-swomp-2.tar.gz 54764fb90adc05ab918375579341527a1ab48372
sha256sum ~/SFINCS-nj-v2.3.3-swomp-2.tar.gz
```

Then on zenodo.org (web, signed in): New upload → files: the tarball, `hpc/patches/*.patch` (the six NJ patches +
`quadtree_mixin_pad2.patch` for HydroMT), `BUILD_INFO`, `hpc/build_sfincs_native.sh`, `env/sfincs-build-linux-64.lock.txt`
→ type Software, title "SFINCS v2.3.3, NJ-SFINCS production fork (nj-v2.3.3-swomp-2)", licence GPL-3.0-only,
creators = the Deltares SFINCS authors as upstream cites them + the user for the patches, "related identifiers":
`is derived from` github.com/Deltares/SFINCS tag v2.3.3, `is supplement to` this repo. Reserve the DOI first, put it
in `CITATION.cff` (`references:` → the SFINCS fork entry) and in the fork's release notes, then publish.

### 3b. Zenodo, GitHub integration (alternative)

On zenodo.org → GitHub → switch ON `tyfolino/SFINCS` (forks are listed for their owner), THEN:

```fish
gh release create nj-v2.3.3-swomp-2 --repo tyfolino/SFINCS --verify-tag \
  --title "NJ-SFINCS production engine (SFINCS v2.3.3 + 6 patches)" \
  --notes-file ~/nj_bight_sfincs/logs/archive_2026-11-30/engine_release_notes.md \
  ~/nj_bight_sfincs/hpc/patches/snapwave_winddir_v2.3.3.patch \
  ~/nj_bight_sfincs/hpc/patches/snapwave_igk_wavemaker_v2.3.3.patch \
  ~/nj_bight_sfincs/hpc/patches/snapwave_igseed_wmseed_v2.3.3.patch \
  ~/nj_bight_sfincs/hpc/patches/snapwave_swomp_v2.3.3.patch \
  ~/nj_bight_sfincs/hpc/patches/snapwave_swomp2_on_swomp1_v2.3.3.patch
```

Zenodo archives the release's source zip and takes metadata from a `CITATION.cff` / `.zenodo.json` at the tag if
present (there is none at 54764fb, so it falls back to GitHub metadata; edit on Zenodo before it is final). The
release must be created AFTER the switch is on, or Zenodo never sees it.

## The two unfiled upstream issues (`docs/upstream/`)

| draft | what | filing needs |
|---|---|---|
| `sfincs_reproducibility_issue.md` + `sfincs_reproducibility_main.patch` | IG (Herbers) and wavemaker `RANDOM_NUMBER` never seeded → runs not repeatable; wavemaker phase restarts from `tstart` on a restart. 32-line patch against `main` `f3647fc` | (1) re-check on CURRENT upstream `main` that the three draws are still unseeded and re-apply the patch (`git apply --check`); (2) duplicate search again (last 10-26: none); (3) the toy evidence `logs/upstream_repro_2026-10-26/` (now staged in git) linked or summarised; (4) the user's GitHub account opens it on Deltares/SFINCS (optionally as a PR from the fork); (5) record the issue number in FINDINGS §44 and CITATION/MODEL |
| `wavemaker_freq_offset_issue.md` | QUESTION: `dphi = 2π·1e-6/f` acts as a frequency offset that moves the lowest IG components out of their bins; intended? | same (1)–(2) and (4)–(5); numbers from `logs/upstream_repro_2026-10-26/README.md` |
| `snapwave_winddir_issue.md` | already FILED (#362, PR #363) and fixed upstream (PR #371, merged 2026-10-08) | nothing; cite #362 / #371 |
