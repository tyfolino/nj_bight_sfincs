# Licence options (draft for the user, 2026-11-30; audit A3 F4 / F6, A6 F7)

No `LICENSE` file has been created. This page sets out the choices; the user (and, if needed, Rutgers) decides.

## 1. The engine fork: GPL-3.0, no choice

- SFINCS is GPL-3.0. The tree's `LICENSE` is the GNU GPL v3 text, the README says "open source under GNU GPL-3.0
  license" (from v2.1.2 on; older versions were a Deltares free-trial licence), and the Fortran headers say "under the
  terms of the GNU General Public License as published by the Free Software Foundation version 3" (no "or any later
  version"). The SPDX id is therefore **`GPL-3.0-only`** (checked in `/scratch/tpj8/sfincs-build/src-swomp-2`, 11-30).
- Our branch `nj/v2.3.3-swomp-2` (6 patches over v2.3.3) is a modified version, so it must stay GPL-3.0-only when we
  distribute it (source or binary). The GPL's conditions that apply: keep the licence and copyright notices, **state the
  changes** (the commit message + `hpc/patches/*.patch` + `ENGINE_RELEASE.md` do this; a short `NJ_CHANGES.md` in the
  fork would make it explicit), and give the source with any binary (the public fork + the Zenodo tarball do this).
- HydroMT-SFINCS (the model builder, unreleased commit `d8514d64` + our `quadtree_mixin_pad2.patch`) is also GPL-3
  (its `LICENSE`, pyproject classifier "GPLv3"). The patch, if published, is GPL-3 too.

## 2. This repository's own code (`nj_sfincs/`, `scripts/`, `hpc/`, `tests/`)

The package imports `hydromt_sfincs` (GPL-3). Under the FSF's reading, a Python program that imports a GPL library
and is distributed together with it forms one work that must be distributable under the GPL; licences differ on
whether a separately distributed script that only `import`s it is bound. Whatever is chosen must be GPL-3-compatible.

| option | what it means | for | against |
|---|---|---|---|
| **A. GPL-3.0-or-later** (recommended) | same family as SFINCS + HydroMT-SFINCS | no compatibility question at all; matches the two packages the model is made of; reviewers and Zenodo understand it | others who reuse a function must also release under GPL |
| B. MIT or BSD-3-Clause | permissive, GPL-compatible one way | maximal reuse of our helpers | the combined, runnable model is still effectively GPL; two licences to explain |
| C. Apache-2.0 | permissive + patent grant, compatible with GPL-3 (not GPL-2) | explicit patent terms | same as B, longer text |

Notes for any option:
- Rutgers may have a policy on licensing software written by its employees / students; check with the advisor or
  Rutgers' technology transfer office before choosing (not checked here).
- Add an SPDX line to `CITATION.cff` (`license: GPL-3.0-or-later` for A) and the `LICENSE` text at the repo root.

## 3. Docs, figures, manifests, and the model OUTPUTS this repo produces

- **CC-BY-4.0** is the usual choice for docs, figures and derived data (Zenodo's default for data). It allows reuse
  with attribution.
- Third-party INPUT data keep their own terms. The deposit should carry a table (MODEL.md §10 says "not recorded in
  the repo"). From the catalog sources, what needs a line (to verify per product before the deposit):

| input family | owner | terms to state |
|---|---|---|
| CUDEM, BlueTopo, NOS hydro surveys, ENC, CO-OPS gauges, VDatum | NOAA | US Government work, public domain; cite |
| 3DEP, NLCD, NWIS, STN high-water marks, NHD | USGS / MRLC | public domain; cite |
| eHydro surveys, NACCS / CHS, USACE 2010 topobathy, National Levee Database | USACE | public domain; cite NACCS report |
| FEMA MOTF extent, USA Structures | FEMA / ORNL | public domain; cite |
| SSURGO (CN) | USDA NRCS | public domain; cite |
| NJ 10 ft DEM, NJDEP building footprints | NJDEP / NJGIN | NJ open data terms: check |
| GMRT | Lamont / IEDA | **CC-BY-4.0**: attribution required |
| ERA5 (template meteo, pressure in some blends) | Copernicus / ECMWF | Copernicus licence: attribution required |
| AORC precipitation | NOAA OWP | public; cite |
| Microsoft US building footprints (release 2), OpenStreetMap (solar sites, `logs/de_bay_creeks_2026-10-20/raw/osm_bridges.json`) | Microsoft / OSM contributors | **ODbL-1.0**: attribution + share-alike on the derived *database*; the burned bed raster is a "produced work" (attribution only). The OSM JSON extract staged under `logs/` should carry an ODbL notice, or be left out of the release |
| STAP 2025 sea-level scenarios | NJ Science and Technical Advisory Panel / Rutgers | cite |

## 4. What the user needs to do

1. Pick the code licence (A / B / C) and the docs/data licence (CC-BY-4.0 suggested); then add `LICENSE`
   (and `LICENSES/CC-BY-4.0.txt` if both), and the `license:` key in `CITATION.cff`.
2. Confirm the third-party table above product by product (owner pages), and put it in MODEL.md §10.
3. Push + tag + archive the engine fork (`ENGINE_RELEASE.md`), keeping GPL-3.0-only there.
