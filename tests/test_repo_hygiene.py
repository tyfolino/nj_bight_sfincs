"""Repo-level invariants: the archive rule, the $PROJ trap, the estimator default.

These are cheap greps over the tree, and each of them pins something that has already gone
wrong once in a way no runtime check would have caught.
"""

from __future__ import annotations

import re
import unittest

from nj_sfincs.config import ROOT

CODE_DIRS = ("nj_sfincs", "scripts", "hpc")
ARCHIVE_NAMES = ("nj_coast_sfincs", "nj_sandy_sfincs")

#: What "referencing the archive" actually means. Naming it in prose is fine and often
#: necessary — ARCHIVE.md, this module, and several docstrings do — so the test looks for
#: the name being USED: imported, put on the path, opened, or executed.
_USE = re.compile(
    r"\b(import|from|sys\.path|PYTHONPATH|NJ_ROOT|exec|eval|open|Path|subprocess|"
    r"copytree|symlink|cd)\b"
)
#: The toolchain lives behind symlinks into the other repo by design (CLAUDE.md).
_SANCTIONED = re.compile(r"micromamba|envs/sfincs|\.sif\b|hydromt_sfincs|NJ_TOOLCHAIN")


def _code_files():
    for d in CODE_DIRS:
        for p in (ROOT / d).rglob("*"):
            if p.is_file() and p.suffix in (".py", ".sh", ".slurm"):
                yield p
    for p in ROOT.glob("*.py"):
        yield p


class TestArchiveIsDataOnly(unittest.TestCase):
    """⭐ The archive is referenced for DATA and DOCS only. NEVER for code.

    ``data/`` symlinks into the archive for the read-only bulk, which is the whole point of
    keeping it. What must never happen is code reaching across: an import, a ``sys.path``
    insert, or an exec. Two copies of a module is how you end up running the one you did not
    edit — the same rule ``CLAUDE.md`` applies to the toolchain repo, for the same reason.
    """

    def test_no_code_references_the_archive(self):
        """NAMING the archive is fine; USING it is not.

        The distinction matters, because the honest documentation of this rule has to say
        which repo it is talking about. So the test flags a line only when an archive name
        appears together with something that would actually reach into it — an import, a
        path construction, a ``sys.path`` insert, an exec.
        """
        offenders = []
        for p in _code_files():
            for i, line in enumerate(p.read_text(errors="ignore").splitlines(), 1):
                stripped = line.strip()
                if stripped.startswith(("#", "*", '"""', "'''", "#:")):
                    continue
                if not any(n in line for n in ARCHIVE_NAMES):
                    continue
                if _SANCTIONED.search(line):
                    continue  # the toolchain symlinks, by design
                if _USE.search(line):
                    offenders.append(f"{p.relative_to(ROOT)}:{i}: {stripped[:90]}")
        self.assertEqual(
            offenders,
            [],
            "code REACHES INTO the archive repo:\n  " + "\n  ".join(offenders) + "\n"
            "  The archive is for DATA and DOCS. Copy what you need, or symlink it under "
            "data/ — never import from it. Two copies of a module is how you end up "
            "running the one you did not edit.",
        )

    #: The only top-level symlinks that are allowed to exist, and why.
    #:   toolchain — the conda env bakes its absolute prefix into ~79 shebangs and into the
    #:               PROJ/GDAL data paths, so it cannot be moved, only linked to.
    #:   refs      — the cited papers. DOCS, which the archive rule permits.
    #: Anything else is a code path reaching out of the repo and must be justified here
    #: before it is added, not discovered later.
    ALLOWED_TOP_LEVEL_LINKS = {
        "micromamba",
        "hydromt_sfincs",
        # 2026-09-11: ONE container image. The Galibier v2.4.0 image (sfincs-cpu.sif) was
        # deleted, link and file, because it sat beside the real engine (Faber v2.3.3,
        # sfincs-desktop.sif) with a near-identical name and size and was what the old
        # batch-script fallback silently ran. Re-pull from docker://deltares/sfincs-cpu
        # if a 2.4.x binary is ever needed; do NOT re-add it here under the old name.
        "sfincs-desktop.sif",
        "refs",
        # 2026-09-03: run dirs live on /scratch/tpj8 (1 TB tier); the target is checked by
        # test_experiments_is_writable_and_not_in_the_archive below.
        "experiments",
    }

    def test_top_level_symlinks_are_declared(self):
        """A symlink is fine under data/ and for the declared set; nothing else."""
        for p in ROOT.glob("*"):
            if p.is_symlink() and p.name not in self.ALLOWED_TOP_LEVEL_LINKS:
                self.fail(
                    f"undeclared top-level symlink {p.name} -> {p.readlink()}. Add it to "
                    "ALLOWED_TOP_LEVEL_LINKS with a reason, or put it under data/."
                )

    def test_experiments_is_writable_and_not_in_the_archive(self):
        """experiments/ may be a symlink (2026-09-03: it points at /scratch, the 1 TB
        tier), but its TARGET must be a writable directory outside the read-only archive.
        The floodmap cache, metrics.csv and every staged model are WRITES into it."""
        import os

        exp = ROOT / "experiments"
        if not exp.exists():
            return
        target = exp.resolve()
        self.assertTrue(
            target.is_dir(), f"experiments/ resolves to a non-directory: {target}"
        )
        self.assertTrue(
            os.access(target, os.W_OK),
            f"experiments/ resolves to a read-only location: {target}",
        )
        for name in ARCHIVE_NAMES:
            self.assertNotIn(
                name,
                target.parts,
                f"experiments/ resolves INTO the archive ({name}): {target}",
            )


class TestToolchainIsOneSetting(unittest.TestCase):
    """The toolchain directory is named through ONE setting, ``NJ_TOOLCHAIN`` (2026-11-07).

    ``~/nj_sandy_sfincs`` stopped being a repo on 2026-11-04 (archived on GitHub) but stays
    on disk as the TOOLCHAIN: the conda env bakes its absolute prefix into its shebangs and
    PROJ / GDAL paths, so it cannot move. Every path into it reads
    ``${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}`` (shell) or
    ``os.environ.get("NJ_TOOLCHAIN") or ~/nj_sandy_sfincs`` (Python), so the day it does
    move is one export, not a grep. ``hpc/production_engine.txt`` keeps its absolute path on
    purpose: it is a record of WHICH binary, guarded by md5s and named in engine.txt.
    """

    def test_paths_into_the_toolchain_read_nj_toolchain(self):
        pat = re.compile(r"nj_sandy_sfincs[/\"']")
        offenders = []
        for p in _code_files():
            for i, line in enumerate(p.read_text(errors="ignore").splitlines(), 1):
                if line.strip().startswith("#"):
                    continue
                if pat.search(line) and "NJ_TOOLCHAIN" not in line:
                    offenders.append(f"{p.relative_to(ROOT)}:{i}: {line.strip()[:90]}")
        self.assertEqual(
            offenders,
            [],
            "a path into the toolchain bypasses NJ_TOOLCHAIN:\n  "
            + "\n  ".join(offenders)
            + "\n  Write ${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/... (shell) or "
            'os.environ.get("NJ_TOOLCHAIN") or os.path.expanduser("~/nj_sandy_sfincs").',
        )


class TestNoProjEnvInHpc(unittest.TestCase):
    """⭐ ``$PROJ`` must never be read as the repo root.

    The login profile on this account exports ``PROJ=$HOME/nj_sandy_sfincs`` — the TOOLCHAIN
    directory, not a repo — and the batch scripts used to do ``PROJ="${PROJ:-$PWD}"``
    followed by ``export NJ_ROOT="$PROJ"``. Whenever the variable was already set (on an
    interactive node it always is) that pointed NJ_ROOT and PYTHONPATH at another tree
    entirely, silently, with everything still resolving.

    ``PROJ`` is also not read by the PROJ library — that is ``PROJ_LIB`` / ``PROJ_DATA`` —
    so the export never did any work in the first place.
    """

    def test_no_proj_env_in_hpc(self):
        offenders = []
        pat = re.compile(r"\$\{?PROJ\}?[^_A-Z]|(?<![_A-Z])PROJ=")
        for p in sorted((ROOT / "hpc").rglob("*")):
            if not p.is_file() or p.suffix not in (".sh", ".slurm"):
                continue
            for i, line in enumerate(p.read_text(errors="ignore").splitlines(), 1):
                code = line.split("#", 1)[0]  # comments may DISCUSS the trap
                if not code.strip():
                    continue
                if "PROJ_LIB" in code or "PROJ_DATA" in code:
                    continue
                if pat.search(code + " "):
                    offenders.append(f"{p.relative_to(ROOT)}:{i}: {line.strip()[:90]}")
        self.assertEqual(
            offenders,
            [],
            "hpc scripts use a $PROJ shell variable:\n  "
            + "\n  ".join(offenders)
            + "\n"
            '  Locate the repo instead: in a .slurm, `cd "${SLURM_SUBMIT_DIR:-$PWD}"` '
            'then `REPO="$PWD"` (sbatch copies the script to the spool dir, so '
            "BASH_SOURCE is wrong there); in a .sh, "
            '`REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"`.',
        )

    def test_package_asserts_nj_root(self):
        """The runtime half of the same guard."""
        src = (ROOT / "nj_sfincs" / "__init__.py").read_text()
        self.assertIn("NJ_ROOT", src)
        self.assertIn("raise RuntimeError", src)


class TestGitignore(unittest.TestCase):
    def test_gitignore_does_not_ignore_itself(self):
        """The previous repo carried a bare ``.gitignore`` line, so a fresh clone got NO
        ignore rules at all and every staged model, raster and log showed up untracked."""
        gi = ROOT / ".gitignore"
        if not gi.exists():
            self.skipTest("no .gitignore")
        lines = [ln.strip() for ln in gi.read_text().splitlines()]
        self.assertNotIn(".gitignore", lines)

    def test_experiments_and_data_bulk_are_ignored(self):
        gi = (ROOT / ".gitignore").read_text()
        # No trailing slash: experiments/ is a symlink to /scratch (2026-09-03), and a
        # `dir/` pattern never matches a symlink.
        self.assertRegex(gi, r"(?m)^experiments$")
        self.assertIn("data/*", gi)


class TestEstimatorDefault(unittest.TestCase):
    """🔴 The HWM estimator decides the SIGN of the bias, and therefore every ranking.

    Under ``max`` one reference arm is +0.32 m (too wet) and arms that remove water win;
    under ``median`` it is −0.21 m and the same arms lose. ``max`` is also unbounded in the
    radius — adding candidates can only push it up, so it has no converged value, and its
    argmax sat on the search window's OUTER RING for essentially every mark.
    """

    def test_hwm_estimator_default_is_median(self):
        from nj_sfincs.validate import HWM_ESTIMATOR_DEFAULT, HWM_ESTIMATORS

        self.assertEqual(HWM_ESTIMATOR_DEFAULT, "median")
        self.assertIn("max", HWM_ESTIMATORS, "max stays available for diagnosis")

    def test_every_hwm_row_is_stamped(self):
        """A bias with no estimator and radius beside it is not comparable to anything."""
        import inspect

        from nj_sfincs.validate import metrics

        src = inspect.getsource(metrics.hwm_metrics)
        self.assertIn('"hwm_estimator": estimator', src)
        self.assertIn('"hwm_radius_m": float(radius_m)', src)

    def test_unknown_estimator_raises(self):
        import numpy as np

        from nj_sfincs.validate import hwm_metrics

        with self.assertRaises(ValueError):
            hwm_metrics(np.zeros((2, 2)), np.zeros((2, 2)), estimator="mean")


class TestProvenanceIsWiredIn(unittest.TestCase):
    """An UNCALLED provenance module reads like coverage and provides none.

    If this ever fails, the honest fix is to delete ``provenance.py``, not to silence it.
    """

    def test_finalize_writes_a_manifest(self):
        import inspect

        from nj_sfincs import model

        src = inspect.getsource(model.finalize)
        self.assertIn("provenance", src)
        self.assertIn("provenance.txt", src)


class TestNoDanglingScriptPaths(unittest.TestCase):
    """Every ``scripts/…`` or ``hpc/…`` path the live docs and code name must exist.

    Two cleanups (2026-08, 09-20) deleted scripts on a "zero references" claim that was
    wrong for eight of them, and the docs went on citing deleted tools for weeks. A path
    to a retired file is fine when its line SAYS so ("retired", "git history",
    "git show") or when ``reports/cleanup/retired_scripts_*.txt`` lists it; anything
    else is a dangling reference.

    Not scanned: ``ARCHIVE.md`` (it describes the other repo) and ``reports/cleanup/``
    (a deletion manifest names deleted files by design).
    """

    SCANNED = (
        "CLAUDE.md",
        "README.md",
        "docs/FINDINGS.md",
        "docs/STATUS.md",
        "data/data_catalog.yml",
        "run_experiments.py",
    )
    SCANNED_DIRS = ("nj_sfincs", "scripts", "hpc", "tests")
    _PATH = re.compile(r"(?<![\w/.-])((?:scripts|hpc)/[\w.-]+\.(?:py|sh|slurm|md))")
    _RETIRED = re.compile(r"retired|git history|git show", re.IGNORECASE)

    def _files(self):
        for rel in self.SCANNED:
            p = ROOT / rel
            if p.exists():
                yield p
        for d in self.SCANNED_DIRS:
            for p in sorted((ROOT / d).rglob("*")):
                if p.is_file() and p.suffix in (".py", ".sh", ".slurm", ".md"):
                    yield p

    def _listed(self):
        return {
            line.strip()
            for p in (ROOT / "reports" / "cleanup").glob("retired_scripts_*.txt")
            for line in p.read_text().splitlines()
            if line.strip() and not line.startswith("#")
        }

    def test_retired_list_names_only_missing_files(self):
        back = sorted(r for r in self._listed() if (ROOT / r).exists())
        self.assertEqual(back, [], "restored files: take them off the retired list")

    def test_named_paths_exist(self):
        dangling = []
        listed = self._listed()
        for p in self._files():
            for i, line in enumerate(p.read_text(errors="ignore").splitlines(), 1):
                for rel in self._PATH.findall(line):
                    if (ROOT / rel).exists() or rel in listed:
                        continue
                    if self._RETIRED.search(line):
                        continue
                    dangling.append(f"{p.relative_to(ROOT)}:{i}: {rel}")
        self.assertEqual(
            dangling,
            [],
            "paths to files that do not exist:\n  " + "\n  ".join(dangling) + "\n"
            "  Fix the path, or say on the same line that the file was retired "
            "(convention: 'retired <date>, in git history').",
        )


class TestScriptsIndex(unittest.TestCase):
    """``scripts/README.md`` lists every script, and only scripts that exist."""

    _ROW = re.compile(r"^\| `([\w.-]+\.(?:py|sh))` \|", re.M)

    def test_index_matches_directory(self):
        index = set(self._ROW.findall((ROOT / "scripts" / "README.md").read_text()))
        on_disk = {
            p.name
            for p in (ROOT / "scripts").iterdir()
            if p.is_file() and p.suffix in (".py", ".sh")
        }
        self.assertEqual(
            sorted(on_disk - index), [], "scripts missing from scripts/README.md"
        )
        self.assertEqual(
            sorted(index - on_disk), [], "scripts/README.md rows for missing files"
        )


class TestEngineIsExplicit(unittest.TestCase):
    """The batch script has NO engine fallback (2026-09-11). The old default to
    sfincs-cpu.sif (Galibier) silently ran a different engine than the sealed premier's;
    now a job with no SFINCS_SIF / SFINCS_BIN exits before touching the model dir, and
    every finished run is stamped with the engine that solved it."""

    def setUp(self):
        self.src = (ROOT / "hpc" / "sfincs_run.slurm").read_text()

    def test_no_container_fallback(self):
        self.assertNotIn("sfincs-cpu.sif", self.src)
        self.assertNotIn(":-$REPO/sfincs", self.src)

    def test_refuses_without_an_engine(self):
        self.assertIn("REFUSING: no engine", self.src)
        self.assertIn("REFUSING: both SFINCS_SIF and SFINCS_BIN", self.src)

    def test_records_the_engine(self):
        self.assertIn("record_engine.py", self.src)
        self.assertRegex(self.src, r"record_engine\.py.*--bin")
        self.assertRegex(self.src, r"record_engine\.py.*--sif")

    def test_drivers_pass_the_engine_explicitly(self):
        src = (ROOT / "run_experiments.py").read_text()
        self.assertIn("SFINCS_BIN", src)
        self.assertIn("binary=binary", src)


class TestExpectMd5SurvivesARequeue(unittest.TestCase):
    """A preemption REQUEUE re-runs a job script from the top, EXPECT_MD5 check
    included: job 63524748 (2026-11-04) refused on its restart over an additive edit
    made while it ran, and lost 3.5 h.  Every hpc script that checks EXPECT_MD5 must
    branch on SLURM_RESTART_COUNT and WARN-and-continue there — and keep ``|| true`` on
    the warning pipeline, or ``set -e`` + pipefail exits the job on the warning itself.
    """

    def test_every_guarded_hpc_script_handles_a_restart(self):
        missing = []
        for p in sorted((ROOT / "hpc").glob("*.slurm")):
            src = p.read_text(errors="ignore")
            if "md5sum -c" not in src:
                continue
            if not (
                re.search(r'"\$\{SLURM_RESTART_COUNT:-0\}" -gt 0', src)
                and "changed since submit — continuing" in src
                and re.search(r"grep -v ': OK\$' \|\| true", src)
            ):
                missing.append(p.name)
        self.assertEqual(
            missing,
            [],
            "hpc scripts whose EXPECT_MD5 check would kill a requeued job "
            "(copy the block from hpc/job_template.slurm):\n  " + "\n  ".join(missing),
        )


if __name__ == "__main__":
    unittest.main()
