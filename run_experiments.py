#!/usr/bin/env python
"""Stage, run and score the experiment sweep for the ACTIVE domain.

The static build + base forcing live ONCE in ``experiments/<domain>/_template_sealed``;
each experiment copies the template, layers on its knobs, runs SFINCS, and is validated.
Metrics are aggregated into ``experiments/<domain>/metrics.csv`` and a self-contained
``report.html``.

🔴 ONLY ``--check`` IS READ-ONLY. ``--inputs-only`` / ``--no-run`` / the deprecated
``--dry-run`` all DESTROY and re-stage each experiment directory before skipping the
solver — "dry run" here never meant "touch nothing", and reading it that way cost a
premier's 1.8 GB of output once.

Examples
--------
    # Read-only: resolve paths, assert the template's domain, print the plan:
    python run_experiments.py --experiments naccs-premier --check

    # Cheap smoke test: one short-window run end-to-end:
    python run_experiments.py --experiments naccs-nowaves --tstop 2012-10-29

    # Submit to SLURM, then aggregate once the jobs finish:
    #   ⚠️ SnapWave is 90-95% of runtime; the 3 h batch default is NOT enough for a
    #   large domain or a deep boundary.
    python run_experiments.py --experiments naccs-premier --slurm \
        --slurm-args "--time=12:00:00"
    python run_experiments.py --validate-only

Run from the repo root.
"""

from __future__ import annotations

import argparse
import fcntl
import gc
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from hydromt_sfincs import SfincsModel

# Import the package first — its __init__ primes PROJ before hydromt_sfincs loads and
# asserts NJ_ROOT is this package's own repo. Keep this ahead of the hydromt_sfincs import.
from nj_sfincs import (
    boundary_points,
    calm,
    domain,
    model,
    premier,
    provenance,
    report,
    run,
    storm,
    validate,
)
from nj_sfincs.config import BaseConfig, WaveConfig, exp_root, with_window
from nj_sfincs.experiments import experiments

# Resolved once: a single invocation works on one domain, and NJ_DOMAIN is read at import
# exactly like NJ_TEMPLATE below.
EXP_ROOT = exp_root()
EXPERIMENTS = experiments()

# THE template every new experiment is staged from. Overridable via NJ_TEMPLATE for
# deliberate work on another template — the domain assert below still reports what you
# actually got.
TEMPLATE = Path(os.environ.get("NJ_TEMPLATE", premier.sealed_template()))
FLOODMAPS = EXP_ROOT / "floodmaps"
METRICS_CSV = EXP_ROOT / "metrics.csv"

NO_WAVES = WaveConfig(use_waves=False)
TEMPLATE_STAMP = TEMPLATE / ".window"


def build_template(base: BaseConfig) -> None:
    """Static build + base forcing → the template dir (written once).

    ⚠️ THIS FUNCTION rmtree's ITS TARGET. A sealed template is the base of every run staged
    from it and is NOT reproducible from BaseConfig alone (it is built against an explicit
    frozen mesh). Rebuilding it here would silently substitute a different domain under the
    same name — the exact class of failure ``premier.py`` exists to prevent.

    The guard below refuses when the template already IS the sealed domain. It does NOT
    catch a template whose fingerprint has drifted, so: do not run the sweep driver to
    "just rebuild" a template.
    """
    if premier.is_sealed(TEMPLATE):
        raise SystemExit(
            f"refusing to rebuild {TEMPLATE}: it is already the sealed template for "
            f"domain '{domain.active().name}' ({premier.expected()}).\n"
            "  Delete it deliberately if you really mean to rebuild, or point "
            "NJ_TEMPLATE somewhere else to build a scratch template."
        )
    print(f"[template] building static model + forcing in {TEMPLATE} ...")
    if TEMPLATE.exists():
        shutil.rmtree(TEMPLATE)
    model.build_static(base, TEMPLATE)

    sf = SfincsModel(str(TEMPLATE), data_libs=base.data_libs, mode="r+")
    model.add_forcing(base, sf)
    model.finalize(NO_WAVES, base, sf, TEMPLATE, None)
    del sf
    gc.collect()
    # Stamp the window so a later run with a different window rebuilds rather than
    # silently reusing a truncated (smoke-test) template.
    TEMPLATE_STAMP.write_text(base.tstop.isoformat())
    print("[template] done")


def template_matches(base: BaseConfig) -> bool:
    """True iff a built template exists for exactly this run window.

    The .window stamp is written by build_template. A sealed template built elsewhere
    carries no stamp, so fall back to its own sfincs.inp — otherwise it reads as stale and
    we would try to rebuild (and destroy) it on every invocation.
    """
    if not (TEMPLATE / "sfincs.inp").exists():
        return False
    if TEMPLATE_STAMP.exists():
        return TEMPLATE_STAMP.read_text().strip() == base.tstop.isoformat()
    return _inp_tstop(TEMPLATE) == base.tstop


def _inp_tstop(model_dir: Path) -> datetime | None:
    """Parse ``tstop`` out of a sfincs.inp (``YYYYMMDD HHMMSS``)."""
    for line in (model_dir / "sfincs.inp").read_text().splitlines():
        key, _, value = line.partition("=")
        if key.strip() == "tstop":
            try:
                return datetime.strptime(value.strip(), "%Y%m%d %H%M%S")
            except ValueError:
                return None
    return None


def check_template_domain(name: str) -> None:
    """Assert the TEMPLATE is on the domain `name` requires — WITHOUT touching anything.

    ⚠️ CALL THIS BEFORE ANY DESTRUCTIVE STEP. The staged arm's domain IS the template's
    domain (``copytree`` is exact), so checking the template is equivalent to checking the
    copy and costs nothing but the hash.

    This ordering is the whole point. The check used to run on the destination AFTER
    ``rmtree`` + ``copytree``, so a domain mismatch could only ever be reported once the
    destination had already been destroyed — which is exactly how a run directory's output
    was lost, to a command whose author believed it was read-only.
    """
    exp = EXPERIMENTS[name]
    # A BRACKET takes the opposite check: it is SUPPOSED to be an inadmissible domain, so
    # assert_sealed_domain would (correctly) refuse it. assert_bracket confirms it is the
    # bracket it claims to be AND that the caller passed NJ_ALLOW_BRACKET.
    if exp.bracket:
        premier.assert_bracket(
            TEMPLATE,
            exp.bracket,
            context=f"staging bracket '{name}' from {TEMPLATE.name}",
        )
        print(
            f"[{name}] *** INADMISSIBLE BRACKET '{exp.bracket}' "
            f"({premier.BRACKETS[exp.bracket].bound} bound) — bounds a quantity, "
            "is not a candidate configuration"
        )
    else:
        premier.assert_sealed_domain(
            TEMPLATE, context=f"staging '{name}' from {TEMPLATE.name}"
        )


MERGED_DEP = Path("subgrid") / "dep_subgrid_merged.tif"


def missing_merged_dep(src: Path, template: Path | None = None) -> str | None:
    """Why ``src`` cannot replace the template's subgrid, or None when it can.

    ``validate.load_floodmap`` prefers ``subgrid/dep_subgrid_merged.tif`` (every active
    face) and, on a mesh whose finest level is 3, falls back SILENTLY to
    ``dep_subgrid_lev3.tif``, which covers only the faces refined to level 3 (a finer
    mesh raises instead, ``core.subgrid_dep``). A swapped-in subgrid without the merged
    raster therefore scores on a truncated bed: on v3 that was 94 → 83 marks and a CSI
    that looked like a win (STATUS 2026-09-08). The rule is coverage parity: if the
    template carries a merged raster, the source must too. A domain whose template has
    none (v1.5, where lev3 covers every mark) is unaffected.
    """
    template = TEMPLATE if template is None else Path(template)
    if (template / MERGED_DEP).is_file() and not (Path(src) / MERGED_DEP).is_file():
        return (
            f"{Path(src).name} has no {MERGED_DEP} but the template does — the scorer "
            "would fall back to dep_subgrid_lev3.tif, which covers only the faces "
            "refined to level 3 (or refuse, on a mesh finer than level 3); run "
            f"scripts/build_merged_subgrid_dep.py --subgrid-dir {Path(src) / 'subgrid'}"
        )
    return None


def swap_subgrid(exp_dir: Path, src: Path, name: str) -> None:
    """Replace a staged arm's subgrid products with those of a ``rebuild_subgrid.py`` dir.

    The only way a bed/roughness edit reaches a run (see ``Experiment.subgrid_from``).
    Hard-links (same filesystem) with a copy fallback; the copytree'd originals are
    unlinked first, so nothing is written through to the template — and
    ``model.finalize`` gives the links private inodes before ``sf.write()``, which would
    otherwise write through to ``src`` and every arm sharing it. Refuses a source
    built on any mesh but the sealed one — a subgrid table is only meaningful on the
    mesh it was cut for.
    """
    if not (src / "sfincs_subgrid.nc").exists() or not (src / "subgrid").is_dir():
        raise SystemExit(
            f"[{name}] subgrid_from={src.name}: no sfincs_subgrid.nc + subgrid/ there — "
            "build it with scripts/rebuild_subgrid.py first"
        )
    gap = missing_merged_dep(src)
    if gap:
        raise SystemExit(f"[{name}] subgrid_from refused: {gap}")
    premier.assert_sealed_domain(src, context=f"subgrid_from '{src.name}' for '{name}'")
    prov = src / "provenance.txt"
    print(
        f"[{name}] subgrid ← {src}"
        + (f" ({prov.read_text()[:120]!r}...)" if prov.exists() else "")
    )

    def _link(a: Path, b: Path) -> None:
        b.unlink(missing_ok=True)
        try:
            os.link(a, b)
        except OSError:
            shutil.copy2(a, b)

    _link(src / "sfincs_subgrid.nc", exp_dir / "sfincs_subgrid.nc")
    # A template frozen MESH-ONLY (nj3r, 2026-12-20: tables per bed date) has no ``sbgfile``
    # key, and hydromt reads (and SFINCS runs) a subgrid only through that key: without it
    # the swapped table would sit unread and the arm would solve WITHOUT a subgrid.
    inp = exp_dir / "sfincs.inp"
    if not re.search(r"^\s*sbgfile\s*=", inp.read_text(), re.M):
        text = inp.read_text()
        inp.unlink()  # never write through a hard link into the template
        inp.write_text(text)
        model.set_inp_keys(inp, {"sbgfile": "sfincs_subgrid.nc"})
        print(f"[{name}] sbgfile = sfincs_subgrid.nc added (template had none)")
    shutil.rmtree(exp_dir / "subgrid", ignore_errors=True)
    (exp_dir / "subgrid").mkdir()
    for f in sorted((src / "subgrid").iterdir()):
        _link(f, exp_dir / "subgrid" / f.name)
    for f in ("subgrid_diff.json", "provenance.txt"):
        if (src / f).exists():
            shutil.copy2(src / f, exp_dir / f"subgrid_{f}")


def prepare_experiment(name: str, base: BaseConfig) -> Path:
    """Copy the template and apply the experiment's knobs. Returns the exp dir."""
    exp = EXPERIMENTS[name]
    exp_dir = EXP_ROOT / name
    # Domain check FIRST — nothing below this line is reversible.
    check_template_domain(name)
    if exp.boundary_arm_offsets and exp.calm is not None:
        # calm.apply REPLACES the boundary file after finalize: the in-memory arm offsets would be silently lost.
        raise SystemExit(
            f"[{name}] boundary_arm_offsets on a calm arm would be overwritten by its boundary — "
            "use boundary_point_offsets (applied to the written file)"
        )
    print(f"[{name}] preparing ({exp.description})")
    if exp_dir.exists():
        shutil.rmtree(exp_dir)
    shutil.copytree(TEMPLATE, exp_dir)
    # Re-assert on the copy: cheap next to a solve, and it catches a truncated or
    # partially-written copytree that the template check cannot see.
    if exp.bracket:
        premier.assert_bracket(exp_dir, exp.bracket, context=f"staged bracket '{name}'")
    else:
        premier.assert_sealed_domain(exp_dir, context=f"staged '{name}'")
    if exp.subgrid_from:
        swap_subgrid(exp_dir, EXP_ROOT / exp.subgrid_from, name)

    sf = SfincsModel(str(exp_dir), data_libs=base.data_libs, mode="r+")
    sf.read()
    # ``Experiment.storm`` (storm-* arms, 2026-11-24): ANOTHER STORM's window + boundary + rivers + rain, in
    # memory, before anything writes; waves and meteo follow below on the storm's clock. ``base`` becomes the
    # storm's window for THIS arm only (the template check above used the template's).
    waves = exp.waves
    if exp.storm is not None:
        storm.apply_in_memory(sf, base, exp, exp_dir)
        base = storm.storm_base(base, exp.storm)
        waves = storm.storm_waves(exp.waves, exp.storm)
    # Optional per-experiment water-level forcing swap (a forcing A/B). Re-runs
    # water_level.create on the boundary cells the template already carved; merge=False
    # REPLACES the template's forcing (merge=True would append and leave the stale bnd in
    # place). finalize() below loads + writes it.
    if exp.waterlevel_geodataset is not None:
        print(f"[{name}] overriding water-level forcing → {exp.waterlevel_geodataset}")
        sf.water_level.create(
            geodataset=exp.waterlevel_geodataset,
            buffer=base.waterlevel_buffer,
            merge=False,
        )
        # Same guard as the template build: a forcing swap RE-RUNS the buffered gauge
        # selection, so it is another place an extra support point can appear with no other
        # symptom. An arm whose whole point IS a different node count declares it on the
        # Experiment; everything else still gets the domain invariant.
        model.check_waterlevel_support(sf, expect=exp.n_waterlevel_support)
    # ``Experiment.boundary_arm_offsets`` (tide-* arms, 2026-11-18): a constant on the support points that force
    # one named boundary arm, in memory, after any forcing swap and before finalize writes it.
    bnd_offsets = model.apply_boundary_arm_offsets(sf, exp.boundary_arm_offsets)
    sw = model.add_waves(waves, base, sf) if waves.use_waves else None
    model.finalize(
        waves,
        base,
        sf,
        exp_dir,
        sw,
        rain=exp.rain,
        wind_scale=exp.wind_scale,
        sea_level_offset_m=exp.sea_level_offset_m,
        # a storm's meteo pair (storm.conflicts refuses a storm arm with its own meteo_from)
        meteo_from=exp.meteo_from if exp.storm is None else exp.storm.meteo_from,
        infiltration=exp.infiltration,
        cnb_effective=exp.cnb_effective,
        extra_discharge=exp.extra_discharge,
        weir_from=exp.weir_from,
        discharge_from=exp.discharge_from,
    )
    # hydromt's writer drops crsfile/storevel; put them back so a staged arm carries the
    # flux cross-sections — which on a relocated-boundary domain are the headline result,
    # not a diagnostic.
    model.restore_diagnostics(exp_dir)
    model.record_boundary_arm_offsets(exp_dir, bnd_offsets)
    # ``Experiment.drn_from`` (struct-* arms, 2026-11-12): drainage structures (culverts) on the written inp.
    if exp.drn_from is not None:
        model.apply_drainage(exp_dir, exp.drn_from)
    # ``Experiment.wavemaker_setup_from`` (the Cape May inlet-setup bracket, 2026-11-09): on the written inp,
    # after finalize stripped every wave key from this waves-off arm.
    if exp.wavemaker_setup_from is not None:
        model.apply_wavemaker_setup(exp_dir, exp.wavemaker_setup_from)
    # ``Experiment.rhoa`` (null-* arms): last, on the written inp, so no writer above can put
    # the template's 1.25 back.
    if exp.rhoa is not None:
        model.set_inp_keys(exp_dir / "sfincs.inp", {"rhoa": f"{exp.rhoa}"})
        print(f"[{name}] rhoa = {exp.rhoa} on the staged copy (null perturbation)")
    # ``Experiment.calm`` (still-* / tide-* arms): after every writer, for the same reason.
    if exp.calm is not None and exp.cold_start is not None:
        raise SystemExit(f"[{name}] cold_start and calm both set a window — pick one")
    if exp.calm is not None:
        calm.apply(exp_dir, exp.calm)
    # ``Experiment.cold_start`` (spin-* arms, 2026-11-23): a later cold start on the template's forcing, last.
    if exp.cold_start is not None:
        model.apply_cold_start(exp_dir, exp.cold_start)
    # ``Experiment.boundary_point_offsets`` (2026-11-24): per-support-point constants on the WRITTEN boundary file,
    # after every writer that can replace it (finalize, calm.apply), so a calm arm's tide file carries them too.
    if exp.boundary_point_offsets is not None:
        boundary_points.apply(exp_dir, exp.boundary_point_offsets)
    # ``Experiment.storm``: LAST — refuse a staged dir that is not entirely the storm (window, coverage, no
    # template forcing file left), then add the storm's own gauges to sfincs.obs and seal storm.json.
    if exp.storm is not None:
        storm.verify_staged(exp_dir, exp.storm, template_dir=TEMPLATE)
    del sf
    gc.collect()
    return exp_dir


def collect_metrics(names: list[str]) -> pd.DataFrame:
    """Validate each existing experiment dir and aggregate to a DataFrame."""
    FLOODMAPS.mkdir(parents=True, exist_ok=True)
    rows = {}
    for name in names:
        exp_dir = EXP_ROOT / name
        if not (exp_dir / "sfincs_map.nc").exists():
            print(f"[{name}] no sfincs_map.nc — skipping validation")
            continue
        print(f"[{name}] validating ...")
        try:
            rows[name] = validate.evaluate(
                exp_dir, gallery_tif=FLOODMAPS / f"{name}_hmax_lev3.tif"
            )
        except Exception as e:  # noqa: BLE001
            print(f"[{name}] validation failed: {e}")
            rows[name] = {"error": str(e)}
        # The engine epoch (2026-09-11, FINDINGS §43): WHICH binary solved this run,
        # whether SnapWave launched the boundary waves in the imposed direction or in the
        # WIND direction (every wind-on run on the unpatched engine), and which subgrid
        # table it solved on. Strings; the report's best-value mask skips them.
        rows[name]["engine"] = provenance.engine_label(exp_dir)
        rows[name]["snapwave_direction"] = provenance.snapwave_direction(exp_dir)
        # Which STORM the row measures (2026-11-24): "sandy2012" = the template's; a storm-* arm's storm.json
        # names its own, and its gauges / marks were that storm's (validate.evaluate). Never rank across it.
        rows[name]["storm"] = storm.label(exp_dir)
        try:
            rows[name]["subgrid"] = provenance.subgrid_label(exp_dir)
            rows[name]["wind_scale"] = provenance.wind_scale_label(exp_dir)
            rows[name]["sea_level_offset"] = provenance.sea_level_offset_label(exp_dir)
            rows[name]["meteo"] = provenance.meteo_label(exp_dir)
            rows[name]["weir"] = provenance.weir_label(exp_dir)
            rows[name]["drainage"] = provenance.drainage_label(exp_dir)
            rows[name]["infiltration"] = provenance.infiltration_label(exp_dir)
            rows[name]["engine_seed"] = provenance.engine_seed_label(exp_dir)
            rows[name]["extra_discharge"] = provenance.extra_discharge_label(exp_dir)
        except Exception as e:  # noqa: BLE001
            rows[name]["subgrid"] = f"unavailable ({e})"
        # Stamp the domain onto every row. A metrics table whose numbers do not say which
        # domain they came from is how a voided A/B got compared against a premier it never
        # shared a mesh with. Scoring an off-domain run stays legal — silently is not.
        exp = EXPERIMENTS.get(name)
        if exp is not None and exp.bracket:
            rows[name]["domain"] = f"BRACKET:{exp.bracket} INADMISSIBLE"
            print(
                f"[{name}] bracket row — writes to the bracket report, never metrics.csv"
            )
            continue
        sealed = premier.is_sealed(exp_dir)
        dom = domain.active().name
        rows[name]["domain"] = dom if sealed else f"NOT-{dom}"
        # A waves-off arm's extent metrics are KEPT, and flagged. Scoring a waves-off run
        # against MOTF is a legitimate standalone measurement — Grimley et al. 2025 run
        # exactly that configuration (FINDINGS §22) — and the reader decides whether it
        # answers their question. `extent_admissible` carries the caveat; it used to also
        # DELETE the values, which threw away a real number to make a point.
        #
        # What the flag means: not "this run is wrong" but "this CSI is not on the same
        # footing as a waves-on CSI". Measured on v1.5 (2026-08-20), SnapWave is worth
        # ΔCSI 0.018 — against ΔCSI 0.011 between the two waves-on arms, so a mixed
        # ranking puts a bigger effect in the table than the one under test. (Measured
        # on the container engine with misdirected waves — FINDINGS §43; the size, not
        # the sign, is what the flag rests on.)
        if exp is not None and not exp.waves.use_waves:
            rows[name]["extent_admissible"] = False
            print(
                f"[{name}] waves OFF — CSI/POD/FAR kept, extent_admissible=False. "
                "Not on the same footing as a waves-on CSI; see FINDINGS §4."
            )
        else:
            rows[name]["extent_admissible"] = True
        if not sealed:
            print(
                f"[{name}] *** WARNING: not on domain '{dom}' "
                f"({premier.domain_fingerprint(exp_dir)}) — not comparable. "
                "See nj_sfincs/premier.py."
            )
    return pd.DataFrame.from_dict(rows, orient="index")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "--experiments",
        default=None,
        help="comma-separated arm names, or 'all'. No default: naming what you are "
        f"staging is cheap and a wrong sweep is not. Choices: {', '.join(EXPERIMENTS)}",
    )
    p.add_argument(
        "--yes",
        action="store_true",
        help="confirm '--experiments all' non-interactively (for a batch job).",
    )
    p.add_argument(
        "--rebuild-template", action="store_true", help="force-rebuild the template"
    )
    p.add_argument(
        "--no-run", action="store_true", help="build inputs but do not run the solver"
    )
    p.add_argument(
        "--inputs-only",
        action="store_true",
        help="WRITES INPUTS (destroys and re-stages each experiment dir), then skips "
        "solver AND validation. For a read-only check use --check.",
    )
    p.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        help="DEPRECATED alias for --inputs-only. It is NOT read-only — it rmtree's each "
        "experiment dir. Use --check instead.",
    )
    p.add_argument(
        "--check",
        action="store_true",
        help="read-only: resolve paths, assert the template's domain, print the plan. "
        "Writes and deletes NOTHING.",
    )
    p.add_argument(
        "--slurm",
        action="store_true",
        help="submit each experiment via hpc/sfincs_run.slurm instead of running locally "
        "(validate later with --validate-only)",
    )
    p.add_argument(
        "--slurm-args",
        default=None,
        # NB the doubled %% — argparse runs help through %-formatting, and a bare % here
        # raises "badly formed help string" at parse time, i.e. the CLI dies before doing
        # anything. Caught by tests/test_all_sweep_requires_confirmation.
        help="extra sbatch flags, space-separated, e.g. '--time=12:00:00 --mem=128G'. "
        "sbatch CLI flags beat the script's #SBATCH lines. ⚠️ The 3 h default is NOT "
        "enough for a large domain: SnapWave is 90-95%% of runtime.",
    )
    p.add_argument(
        "--validate-only",
        action="store_true",
        help="skip build/run; just (re)aggregate metrics + report",
    )
    p.add_argument(
        "--tstop",
        default=None,
        help="override the run end date (YYYY-MM-DD) for a short smoke test; forces a "
        "template rebuild",
    )
    p.add_argument(
        "--no-gallery",
        action="store_true",
        help="skip the run-gallery figures (nj_sfincs/gallery.py) that are otherwise "
        "drawn for every validated arm, one subprocess per arm, after metrics.csv is "
        "written. A gallery failure only warns.",
    )
    args = p.parse_args(argv)

    if not EXPERIMENTS:
        p.error(
            f"domain '{domain.active().name}' has no experiments registered. See "
            "nj_sfincs/experiments.py — arms are per-domain, and an arm that has not been "
            "thought about for this domain deliberately does not exist."
        )
    if args.experiments is None:
        p.error(
            "--experiments is required. Name the arm(s), or pass 'all' with --yes. "
            f"Choices: {', '.join(EXPERIMENTS)}"
        )

    if args.experiments == "all":
        # 'all' must NEVER pick up a bracket: sweeping one would put a known-wrong domain
        # into a candidate table, which is the failure an inadmissible-but-good-scoring
        # boundary condition taught us to design against.
        # Derived from EXPERIMENTS, not from sweepable(), so the two cannot disagree about
        # WHY an arm was left out — "not in the sweep set" and "is a bracket" are different
        # statements and the message must not conflate them.
        names = [n for n, e in EXPERIMENTS.items() if e.bracket is None]
        skipped = [n for n, e in EXPERIMENTS.items() if e.bracket is not None]
        if skipped:
            print(f"[sweep] excluding {len(skipped)} bracket(s) from 'all': {skipped}")
        if not args.yes:
            # A sweep is hours of compute and it rmtree's every destination. Say what it
            # will do and make the caller agree.
            print(
                f"[sweep] '--experiments all' on domain '{domain.active().name}' would"
            )
            print(
                f"        DESTROY and re-stage {len(names)} directories under {EXP_ROOT}:"
            )
            for n in names:
                mark = (
                    "  (has output)"
                    if (EXP_ROOT / n / "sfincs_map.nc").exists()
                    else ""
                )
                print(f"          {n}{mark}")
            if not sys.stdin.isatty():
                p.error("refusing '--experiments all' with no tty; pass --yes.")
            if input("        proceed? [y/N] ").strip().lower() not in ("y", "yes"):
                print("aborted.")
                return 1
    else:
        names = [n.strip() for n in args.experiments.split(",")]
    unknown = [n for n in names if n not in EXPERIMENTS]
    if unknown:
        p.error(f"unknown experiment(s): {unknown}. Choices: {list(EXPERIMENTS)}")

    if args.dry_run:
        print(
            "⚠️  --dry-run is DEPRECATED and is NOT read-only: it rmtree's each\n"
            "    experiment dir before re-staging it. Use --inputs-only if that is\n"
            "    what you meant, or --check for a genuinely read-only pass.",
            file=sys.stderr,
        )

    base = BaseConfig()
    if args.tstop:
        base = with_window(base, datetime.strptime(args.tstop, "%Y-%m-%d"))
        print(f"[window] short run: tstop = {base.tstop:%Y-%m-%d}")

    # ── check: read-only, must come BEFORE any mkdir/write ───────────────────
    if args.check:
        print(f"[check] NJ_DOMAIN   = {domain.active().name}")
        print(f"[check] expected    = {premier.expected()}")
        print(f"[check] EXP_ROOT    = {EXP_ROOT}")
        print(
            f"[check] TEMPLATE    = {TEMPLATE}"
            f"{'' if TEMPLATE.exists() else '   ** MISSING **'}"
        )
        stale = (
            ""
            if template_matches(base)
            else "   ** template window MISMATCH: a real run would REBUILD "
            "(rmtree) the template **"
        )
        print(f"[check] window ends = {base.tstop:%Y-%m-%d}{stale}")
        bad = 0
        for name in names:
            exp_dir = EXP_ROOT / name
            try:
                check_template_domain(name)
                verdict = "OK"
                sub = EXPERIMENTS[name].subgrid_from
                if sub and not (EXP_ROOT / sub / "sfincs_subgrid.nc").exists():
                    verdict = (
                        f"OK but subgrid_from={sub} is NOT BUILT — staging would refuse; "
                        "run scripts/rebuild_subgrid.py first"
                    )
                elif sub and (gap := missing_merged_dep(EXP_ROOT / sub)):
                    verdict = f"OK but staging would refuse: {gap}"
                st = EXPERIMENTS[name].storm
                if st is not None:
                    gaps = storm.check_inputs(EXPERIMENTS[name])
                    t0, t1 = storm.window(st)
                    verdict += (
                        f"; storm {st.name} {t0:%Y-%m-%d %H:%M} -> {t1:%Y-%m-%d %H:%M}"
                        + (
                            " — staging would refuse: " + "; ".join(gaps)
                            if gaps
                            else ", every storm input + validation file present"
                        )
                    )
                    bad += bool(gaps)
            except Exception as e:  # noqa: BLE001 — report every arm, don't stop at one
                verdict, bad = f"REFUSED — {type(e).__name__}: {e}", bad + 1
            print(f"[check] {name}: {verdict}")
            if exp_dir.exists():
                print(f"          would DESTROY and re-stage {exp_dir}")
        print(
            f"\n[check] read-only; nothing written. {len(names) - bad}/{len(names)} "
            "would stage."
        )
        return 1 if bad else 0

    EXP_ROOT.mkdir(parents=True, exist_ok=True)

    # ── validate-only: just re-aggregate ─────────────────────────────────────
    if args.validate_only:
        _write_outputs(collect_metrics(names))
        build_galleries(names, enabled=not args.no_gallery)
        return 0

    # ── build template (once) ────────────────────────────────────────────────
    if args.rebuild_template or not template_matches(base):
        build_template(base)
    else:
        print(
            f"[template] reusing existing {TEMPLATE} for window ending "
            f"{base.tstop:%Y-%m-%d} (pass --rebuild-template to force a rebuild)"
        )

    # ── per-experiment prepare + run ─────────────────────────────────────────
    # The engine is ALWAYS explicit (2026-10-15): SFINCS_BIN selects a native build,
    # SFINCS_SIF a container; exactly one. The old silent default to `base.container_sif`
    # (the UNPATCHED Faber engine — FINDINGS §43 wind-direction bug, §44 unseeded IG) is
    # gone. Staging-only modes solve nothing and need no engine.
    solving = not (args.inputs_only or args.dry_run or args.no_run)
    binary = os.environ.get("SFINCS_BIN") or None
    sif = os.environ.get("SFINCS_SIF") or None
    if solving and bool(binary) == bool(sif):
        print(
            "[engine] REFUSING: set exactly one of SFINCS_BIN (native build; production: "
            "SFINCS_BIN=$(cat hpc/production_engine.txt)) or SFINCS_SIF"
        )
        return 2
    if solving:
        print(f"[engine] {'bin:' + binary if binary else 'sif:' + sif}")
    submitted = {}
    for name in names:
        exp_dir = prepare_experiment(name, base)
        if args.inputs_only or args.dry_run or args.no_run:
            print(f"[{name}] inputs written to {exp_dir} (solver skipped)")
            continue
        if args.slurm:
            job = run.submit_slurm(
                exp_dir,
                sif=sif,
                binary=binary,
                extra_args=args.slurm_args.split() if args.slurm_args else None,
            )
            submitted[name] = job
            print(f"[{name}] submitted SLURM job {job}")
        else:
            result = run.run_sfincs(exp_dir, sif=sif, binary=binary)
            print(f"[{name}] solver return code {result.returncode}")

    if args.inputs_only or args.dry_run or args.no_run:
        print("Done (inputs only).")
        return 0
    if args.slurm:
        print("\nSubmitted:", submitted)
        print("When the jobs finish, run:  python run_experiments.py --validate-only")
        return 0

    # ── local: validate + aggregate ──────────────────────────────────────────
    _write_outputs(collect_metrics(names))
    build_galleries(names, enabled=not args.no_gallery)
    return 0


def build_galleries(names: list[str], enabled: bool = True) -> None:
    """The run gallery for each validated arm (``nj_sfincs/gallery.py``), AFTER
    ``metrics.csv`` is written, so each manifest carries the arm's fresh row.

    One SUBPROCESS per arm: the scorer's memos are cleared first and the child's
    rasters die with it, so the gallery never stacks on validation's peak. A failure
    WARNS and never fails the run or the scoring (warn, never gate). Brackets are
    skipped (they never enter metrics.csv). ``--no-gallery`` turns it off; re-draw
    later with ``python scripts/build_gallery.py``.
    """
    if not enabled:
        print("[gallery] skipped (--no-gallery)")
        return
    from nj_sfincs import gallery

    validate.cache_clear()
    gc.collect()
    for name in names:
        exp = EXPERIMENTS.get(name)
        if exp is not None and exp.bracket:
            continue
        if not (EXP_ROOT / name / "sfincs_map.nc").exists():
            continue
        try:
            rc = gallery.build_in_subprocess(domain.active().name, name)
            if rc != 0:
                print(
                    f"[{name}] ⚠️ gallery exited {rc} — figures incomplete; scoring "
                    "is unaffected (re-draw: scripts/build_gallery.py)"
                )
        except Exception as e:  # noqa: BLE001 — the gallery never fails a run
            print(f"[{name}] ⚠️ gallery not built: {e}")


def _merge_metrics(df: pd.DataFrame, csv: Path = None) -> pd.DataFrame:
    """Fold freshly validated rows INTO the existing metrics table.

    ``--validate-only --experiments X`` used to overwrite ``metrics.csv`` with X's row
    alone, silently dropping every other arm's scores from the table and the report.
    Re-scoring one arm should update one row. Rows for the arms just validated are
    replaced; every other arm's row is carried forward untouched (it was scored on the
    same domain — ``metrics.csv`` is domain-scoped under ``exp_root()``).
    """
    csv = METRICS_CSV if csv is None else csv
    if not Path(csv).exists():
        return df
    old = pd.read_csv(csv, index_col=0)
    old = old.drop(index=[n for n in df.index if n in old.index])
    if old.empty:
        return df
    return pd.concat([old, df], sort=False)


def hwm_count_mismatches(
    df: pd.DataFrame, ref: str = premier.PREMIER_NAME
) -> list[str]:
    """Arms whose ``hwm_n_scored`` differs from the premier's — one line each.

    On one domain every arm scores the SAME marks; the count moves only when the
    scorer's view of the grid moved, and that has meant a wrong bed raster every time
    (STATUS 2026-08-29: lev3-only dep, 63 marks; 2026-09-08: bed-buildings, 83). A
    different count is not a result, it is a warning, and it is printed as one.
    """
    col = "hwm_n_scored"
    if col not in df.columns or ref not in df.index:
        return []
    n_ref = df.loc[ref, col]
    if pd.isna(n_ref):
        return []
    out = []

    # another storm scores another mark file: its count is its own (storm.json, 2026-11-24). A row from before
    # the column existed is the template's storm.
    def _storm_of(arm):
        v = df.at[arm, "storm"] if "storm" in df.columns else None
        return storm.TEMPLATE_STORM if v is None or pd.isna(v) else str(v)

    for name, n in df[col].items():
        if name == ref or pd.isna(n) or int(n) == int(n_ref):
            continue
        if _storm_of(name) != _storm_of(ref):
            continue
        out.append(
            f"🔴 {name}: hwm_n_scored={int(n)} but {ref} scores {int(n_ref)} — the "
            "scorer saw a different grid (missing subgrid/dep_subgrid_merged.tif?); "
            "this row is NOT comparable until that is explained"
        )
    return out


BRACKET_METRICS_CSV = EXP_ROOT / "bracket_metrics.csv"


def _split_brackets(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(candidate rows, bracket rows). A bracket row is stamped ``domain=BRACKET:...``."""
    if "domain" not in df.columns:
        return df, df.iloc[0:0]
    is_brk = df["domain"].astype(str).str.startswith("BRACKET:")
    return df[~is_brk], df[is_brk]


#: metrics.csv label columns checked on read-back (``_write_outputs_locked``).
_ROUNDTRIP_LABELS = (
    "storm",
    "engine",
    "snapwave_direction",
    "engine_seed",
    "meteo",
    "infiltration",
    "subgrid",
    "hwm_lake_flag_rule",
    "hwm_lake_outlet_blocked_ids",
)


def _write_outputs(df: pd.DataFrame) -> None:
    if df.empty:
        print("No metrics to write (no completed runs found).")
        return
    # Several `--validate-only` jobs can finish within the same minute (one chained per
    # solve), and each one folds its rows INTO the shared table below with a
    # read-merge-write. Serialise them on a lock file so the last writer cannot drop a
    # row another job merged a moment earlier (2026-09-14).
    # 🔴 POSIX ``lockf``, NOT BSD ``flock``: on GPFS a flock is honoured only WITHIN one
    # node, and the per-arm validates run on different nodes. Three of them wrote within
    # two seconds of each other on 2026-09-14 (three nodes), the flock serialised nothing,
    # and the premier's freshly scored row was dropped by the next writer's stale read.
    # A POSIX record lock is cluster-wide on GPFS and taking it also revalidates the
    # client's cached view of the file.
    METRICS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(METRICS_CSV.with_suffix(".lock"), "a+") as lock:
        fcntl.lockf(lock, fcntl.LOCK_EX)
        try:
            _write_outputs_locked(df)
        finally:
            fcntl.lockf(lock, fcntl.LOCK_UN)


def _write_outputs_locked(df: pd.DataFrame) -> None:
    # Bracket rows NEVER enter metrics.csv or the report: an inadmissible bound beside
    # candidate numbers is exactly the table that once ranked a known-wrong boundary first.
    df, brk = _split_brackets(df)
    if not brk.empty:
        brk = _merge_metrics(brk, BRACKET_METRICS_CSV)
        brk.to_csv(BRACKET_METRICS_CSV)
        print(
            f"\nwrote {BRACKET_METRICS_CSV} ({len(brk)} INADMISSIBLE bracket row(s), "
            "kept out of metrics.csv)"
        )
    if df.empty:
        return
    df = _merge_metrics(df)
    df.to_csv(METRICS_CSV)
    print(f"\nwrote {METRICS_CSV}")
    # Read it back: a row this job scored that is not in the table is a lost write, and
    # a lost write that only shows up as a stale engine label weeks later is the
    # 2026-09-14 failure. Loud, not fatal — the numbers are still in this log.
    back = pd.read_csv(METRICS_CSV, index_col=0)
    for name in df.index:
        if name not in back.index:
            print(
                f"🔴 {name}: row MISSING from {METRICS_CSV} after the write — "
                "another writer clobbered it; re-run --validate-only for this arm"
            )
            continue
        # …and its LABELS must read back as written (2026-10-15): a stale engine / seed /
        # forcing label beside fresh numbers is the same lost write, only quieter.
        for col in _ROUNDTRIP_LABELS:
            if col in df.columns and str(df.at[name, col]) != str(back.at[name, col]):
                print(
                    f"🔴 {name}: {col} reads back {back.at[name, col]!r}, this job "
                    f"wrote {df.at[name, col]!r} — another writer; re-run --validate-only"
                )
    for line in hwm_count_mismatches(df, premier.premier_arm()):
        print(line)
    try:
        rpt = report.generate_html_report(df, EXP_ROOT)
        print(f"wrote {rpt}")
    except Exception as e:  # noqa: BLE001
        print(f"(report generation skipped: {e})")
    with pd.option_context("display.width", 200, "display.max_columns", 50):
        print("\n" + df.to_string())


if __name__ == "__main__":
    sys.exit(main())
