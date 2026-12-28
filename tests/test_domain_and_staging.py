"""The domain registry, its fingerprints, and the staging order.

Stdlib ``unittest`` — the env is pinned deliberately and pytest is not in it::

    PYTHONPATH=$PWD python -m unittest discover -s tests -v

Every test here corresponds to something that, when it broke, cost real work. The one
marked ⭐ is a regression test for a data-loss bug and asserts ORDERING, not end state.

Nothing here runs SFINCS, reads a run output, or writes into ``experiments/``.
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from nj_sfincs import domain, premier
from nj_sfincs.config import ROOT, exp_root
from nj_sfincs.experiments import EXPERIMENTS_BY_DOMAIN, experiments, sweepable

#: The domain tests that need SOME domain (to import ``run_experiments``, to resolve
#: ``exp_root``) run on. There is no library default (2026-10-01); this is the declared
#: fixture — the frozen port-verification domain, which nothing can build on.
FIXTURE_DOMAIN = "v1_monmouth"
_on_fixture = mock.patch.dict(os.environ, {"NJ_DOMAIN": FIXTURE_DOMAIN})


class _DomainEnv(unittest.TestCase):
    """Base that restores NJ_DOMAIN, which several tests set."""

    def setUp(self) -> None:
        self._saved = os.environ.get("NJ_DOMAIN")

    def tearDown(self) -> None:
        if self._saved is None:
            os.environ.pop("NJ_DOMAIN", None)
        else:
            os.environ["NJ_DOMAIN"] = self._saved


class TestDomainRegistry(_DomainEnv):
    def test_key_matches_name(self):
        for key, dom in domain.DOMAINS.items():
            self.assertEqual(key, dom.name, f"DOMAINS[{key!r}].name is {dom.name!r}")

    def test_unset_domain_is_refused(self):
        """No default (2026-10-01): an unset NJ_DOMAIN stops, it never picks one."""
        self.assertFalse(hasattr(domain, "DEFAULT_DOMAIN"))
        for unset in (None, ""):
            if unset is None:
                os.environ.pop("NJ_DOMAIN", None)
            else:
                os.environ["NJ_DOMAIN"] = unset
            with self.assertRaises(RuntimeError):
                domain.active()

    def test_active_follows_env(self):
        for name in domain.DOMAINS:
            os.environ["NJ_DOMAIN"] = name
            self.assertEqual(domain.active().name, name)

    def test_active_is_read_at_call_time(self):
        """Not cached at import — the whole registry depends on this."""
        first = next(iter(domain.DOMAINS))
        os.environ["NJ_DOMAIN"] = first
        self.assertEqual(domain.active().name, first)
        os.environ["NJ_DOMAIN"] = "v9_atlantis"
        with self.assertRaises(KeyError):
            domain.active()

    def test_unknown_domain_raises(self):
        os.environ["NJ_DOMAIN"] = "v9_atlantis"
        with self.assertRaises(KeyError):
            domain.active()

    def test_basin_rules_are_named_and_unique(self):
        for name, dom in domain.DOMAINS.items():
            if dom.acquisition_only or dom.building:
                continue  # no scored HWM set yet — see TestAcquisitionOnly / TestBuilding
            names = domain.hwm_basin_names(dom)
            self.assertTrue(names, f"{name} has no HWM basin rules")
            self.assertEqual(
                len(names),
                len(set(names)),
                f"{name} has duplicate basin names: {names}",
            )
            self.assertNotIn(
                "unassigned",
                names,
                "'unassigned' is the fallback bucket, not a rule name",
            )

    def test_waterlevel_support_is_declared(self):
        """A domain with no declared support count cannot have an inserted node caught."""
        for name, dom in domain.DOMAINS.items():
            if dom.acquisition_only or dom.building:
                continue  # must stay None until hydromt selects on the real mesh
            self.assertIsNotNone(
                dom.n_waterlevel_support,
                f"{name} does not declare n_waterlevel_support",
            )

    def test_obs_gauge_names_are_unique_per_domain(self):
        """Every his-based metric matches its station by SUBSTRING on this name."""
        for name, dom in domain.DOMAINS.items():
            names = [g.name for g in dom.obs_gauges]
            self.assertEqual(
                len(names), len(set(names)), f"{name} has duplicate gauges"
            )
            # substring matching means one name must not be contained in another
            for a in names:
                for b in names:
                    if a is not b:
                        self.assertNotIn(
                            a,
                            b,
                            f"gauge {a!r} is a substring of {b!r} on {name}: his lookup "
                            "matches by substring and would return the wrong station",
                        )

    def test_obs_gauge_series_source_is_valid(self):
        for name, dom in domain.DOMAINS.items():
            for g in dom.obs_gauges:
                self.assertIn(
                    g.series_source,
                    ("his", "map"),
                    f"{name}/{g.name} has series_source={g.series_source!r}",
                )


class TestBoxesAreFullyBounded(_DomainEnv):
    """⭐ The defect class made unrepresentable.

    Two of the previous repo's three mask overrides had UNBOUNDED sides, and one of them —
    a ``3 -> 2`` flip for everything north of a latitude, with three unbounded sides — put
    70 water-level boundary cells on dry land. An unbounded box is silently correct on the
    domain it was written for and silently wrong on the next.

    These assert the shape of the declarations, so the type cannot regress to accepting
    ``None``.
    """

    def _check(self, label, box):
        self.assertEqual(len(box), 4, f"{label}: box must be (xmin, ymin, xmax, ymax)")
        for i, v in enumerate(box):
            self.assertIsNotNone(v, f"{label}: bound {i} is None — no unbounded sides")
            self.assertTrue(
                isinstance(v, (int, float)) and v == v, f"{label}: bound {i} is {v!r}"
            )
        self.assertLess(box[0], box[2], f"{label}: xmin >= xmax")
        self.assertLess(box[1], box[3], f"{label}: ymin >= ymax")

    def test_mask_override_boxes_are_fully_bounded(self):
        for name, dom in domain.DOMAINS.items():
            for ov in dom.mask_overrides:
                self._check(f"{name}/mask_override {ov.name}", ov.box)

    def test_boundary_arms_are_fully_bounded(self):
        for name, dom in domain.DOMAINS.items():
            for arm in dom.boundary_arms:
                self._check(f"{name}/arm {arm.name}", arm.box)

    def test_no_waterlevel_boxes_are_fully_bounded(self):
        for name, dom in domain.DOMAINS.items():
            for z in dom.no_waterlevel_boxes:
                self._check(f"{name}/no_wl {z.name}", z.box)

    def test_land_boxes_are_declared_and_bounded(self):
        for name, dom in domain.DOMAINS.items():
            for lname, box, why in dom.land_boxes:
                self._check(f"{name}/land_box {lname}", box)
                self.assertTrue(why, f"{name}/land_box {lname} has no reason recorded")

    def test_boundary_arms_are_disjoint(self):
        """Overlapping arm boxes make a per-arm cell count meaningless. (Sections of one
        drawn line are disjoint by their spans instead — TestV4Crossings.)"""
        for name, dom in domain.DOMAINS.items():
            arms = list(dom.boundary_arms)
            for i, a in enumerate(arms):
                for b in arms[i + 1 :]:
                    if a.line and a.line == b.line:
                        continue
                    ax0, ay0, ax1, ay1 = a.box
                    bx0, by0, bx1, by1 = b.box
                    overlap = (ax0 < bx1 and bx0 < ax1) and (ay0 < by1 and by0 < ay1)
                    self.assertFalse(
                        overlap, f"{name}: arms {a.name!r} and {b.name!r} overlap"
                    )

    def test_mask_overrides_are_walls_off_the_river_cuts(self):
        """A live `MaskOverride` walls an edge (3 -> 1) and never reaches a declared
        river cut.

        2026-09-22: the first draft of v3's Arthur Kill corner box started at easting
        558,800 and swallowed the Raritan River cut (`no_waterlevel_boxes`, x 558.7–560.5
        km) without meaning to. Walling a river head is a decision (the cut was later
        walled on purpose, ~10,700 m³/s measured through it), never a side effect.
        """

        def overlap(a, b):
            ax0, ay0, ax1, ay1 = a
            bx0, by0, bx1, by1 = b
            return (ax0 < bx1 and bx0 < ax1) and (ay0 < by1 and by0 < ay1)

        for name, dom in domain.DOMAINS.items():
            for ov in dom.mask_overrides:
                self.assertEqual(
                    (ov.frm, ov.to), (3, 1), f"{name}/{ov.name}: not a wall"
                )
                self.assertTrue(ov.why, f"{name}/{ov.name}: no reason recorded")
                # A 3 -> 1 box may overlap an ARM box freely (it never touches a
                # mask==2 cell). One that reaches a river cut WALLS a river head, so
                # it must say so by naming the cut in its `why` (v3's
                # `wall_raritan_cut`, user decision 2026-09-22) — never by accident.
                for cut in dom.no_waterlevel_boxes:
                    if overlap(ov.box, cut.box):
                        self.assertIn(
                            cut.name,
                            ov.why,
                            f"{name}: override {ov.name!r} reaches river cut "
                            f"{cut.name!r} without declaring it",
                        )

    def test_boundary_arm_cell_bounds_are_sane(self):
        for name, dom in domain.DOMAINS.items():
            for arm in dom.boundary_arms:
                self.assertGreaterEqual(arm.min_cells, 1, f"{name}/{arm.name}")
                self.assertLess(arm.min_cells, arm.max_cells, f"{name}/{arm.name}")
                self.assertLess(
                    arm.max_bed_m,
                    0.0,
                    f"{name}/{arm.name}: max_bed_m >= 0 admits a BC on dry ground",
                )
                self.assertIn(
                    arm.btype, ("waterlevel", "outflow"), f"{name}/{arm.name}"
                )


class TestFingerprints(_DomainEnv):
    def test_every_domain_has_a_fingerprint(self):
        self.assertEqual(
            set(premier.EXPECTED),
            {
                n
                for n, d in domain.DOMAINS.items()
                if not (d.acquisition_only or d.building)
            },
            "a domain without a fingerprint audits UNRECOGNISED, which reads exactly "
            "like a real domain error and trains you to ignore the one alarm that matters",
        )

    def test_expected_resolves_per_domain(self):
        for name, dom in domain.DOMAINS.items():
            if dom.acquisition_only or dom.building:
                continue  # no mesh, so no fingerprint — the state tests pin that
            os.environ["NJ_DOMAIN"] = name
            self.assertEqual(premier.expected(), premier.EXPECTED[name])

    def test_fingerprints_are_distinct(self):
        fps = list(premier.EXPECTED.values())
        self.assertEqual(len(fps), len(set(fps)), "two domains share a fingerprint")

    def test_brackets_are_not_in_expected(self):
        """A bracket in EXPECTED would make assert_sealed_domain PASS on it.

        Asserted even while BRACKETS is empty: the invariant has to be in place before the
        first bracket exists, not added alongside it.
        """
        expected_fps = set(premier.EXPECTED.values())
        for name, brk in premier.BRACKETS.items():
            if brk.forcing_only:
                continue  # by definition ON a sealed domain; see the next test
            self.assertNotIn(
                brk.fingerprint,
                expected_fps,
                f"bracket {name!r} is registered as a legitimate domain",
            )

    def test_forcing_brackets_sit_on_their_sealed_base(self):
        """A forcing bracket's fingerprint IS its base domain's — no more, no less.

        Forcing does not enter sha(z, mask), so the guard that remains for such a bracket
        is the name + NJ_ALLOW_BRACKET; this pins that it cannot ALSO smuggle a mesh change.
        """
        for name, brk in premier.BRACKETS.items():
            if not brk.forcing_only:
                continue
            self.assertIn(brk.base_domain, premier.EXPECTED, name)
            self.assertEqual(brk.fingerprint, premier.EXPECTED[brk.base_domain], name)

    def test_bracket_base_domain_is_registered(self):
        for name, brk in premier.BRACKETS.items():
            self.assertIn(
                brk.base_domain,
                domain.DOMAINS,
                f"bracket {name!r} names an unknown base",
            )

    def test_known_covers_every_expected_fingerprint(self):
        """KNOWN is what turns a BAD line into a diagnosis instead of 'UNRECOGNISED'."""
        for name, fp in premier.EXPECTED.items():
            self.assertIn(fp, premier.KNOWN, f"{name}'s fingerprint has no KNOWN label")


class TestMeshKeySharing(_DomainEnv):
    """A shared frozen mesh is for MASK VARIANTS only.

    Replaces the previous repo's ``test_frozen_mesh_declared_per_domain``. Two domains may
    share a mesh when everything the MESH determines is identical and something the MASK
    is made from differs. Until 2026-10-02 that meant the boundary-depth pair only
    (``mask_zmin``); the user then asked for v4's head-of-tide variants (``v4_hot``,
    ``v4_hot_plus``: the same mesh, a trimmed ring), so a smaller ring INSIDE the mesh's
    own ring now qualifies too. Anything looser turns a shared mesh into a general escape
    hatch for "run this arm on that mesh", which is how a sweep ends up on the wrong
    domain — hence the mesh-determining fields below must match exactly.
    """

    MESH_FIELDS = (
        "epsg",
        "refinement",
        "nr_subgrid_pixels",
        "elevation_list",
        "coarse_elevation_list",
        "latitude",
    )
    MASK_FIELDS = (
        "mask_zmin",
        "region",
        "mask_overrides",
        "no_waterlevel_boxes",
        "discharge_geodataset",
        # 2026-10-28: face z is the other half of the fingerprint (FINDINGS §63)
        "face_z_from",
    )

    def _groups(self):
        by_mesh: dict[str, list] = {}
        for dom in domain.DOMAINS.values():
            by_mesh.setdefault(str(dom.frozen_mesh_dir()), []).append(dom)
        return {k: v for k, v in by_mesh.items() if len(v) > 1}

    def test_mesh_siblings_share_the_mesh_inputs(self):
        for key, doms in self._groups().items():
            for f in self.MESH_FIELDS:
                vals = {repr(getattr(d, f)) for d in doms}
                self.assertEqual(
                    len(vals),
                    1,
                    f"domains sharing {key} differ in {f} — a mesh-determining field; "
                    "they cannot share one frozen mesh",
                )

    def test_mesh_siblings_differ_in_the_mask(self):
        for key, doms in self._groups().items():
            masks = [tuple(repr(getattr(d, f)) for f in self.MASK_FIELDS) for d in doms]
            self.assertEqual(
                len(set(masks)),
                len(masks),
                f"domains sharing {key} have identical mask-defining fields "
                f"{[d.name for d in doms]} — then they are the same domain under two names",
            )

    def test_a_trimmed_ring_lies_inside_the_mesh_ring(self):
        import geopandas as gpd

        for key, doms in self._groups().items():
            owner = [d for d in doms if d.frozen_mesh_dir().name.endswith(d.name)]
            self.assertEqual(len(owner), 1, f"{key}: no single domain owns the mesh")
            outer = gpd.read_file(owner[0].region).to_crs(owner[0].epsg).union_all()
            for d in doms:
                if d.region == owner[0].region:
                    continue
                inner = gpd.read_file(d.region).to_crs(d.epsg).union_all()
                self.assertLess(
                    inner.difference(outer.buffer(1.0)).area,
                    1.0,
                    f"{d.name}'s ring reaches outside {owner[0].name}'s — the mesh has "
                    "no refinement or subgrid built for it there",
                )

    def test_frozen_mesh_dir_is_keyed(self):
        for name, dom in domain.DOMAINS.items():
            self.assertTrue(
                dom.frozen_mesh_dir().name.endswith(dom.mesh_key or name),
                f"{name}'s frozen mesh path is not keyed on its mesh_key — the path "
                "should make the wrong mesh impossible to pick by omission",
            )


class TestExperimentPaths(_DomainEnv):
    def test_exp_root_is_domain_scoped(self):
        seen = set()
        for name in domain.DOMAINS:
            os.environ["NJ_DOMAIN"] = name
            root = exp_root()
            self.assertEqual(root.name, name)
            self.assertEqual(root.parent, ROOT / "experiments")
            seen.add(root)
        self.assertEqual(
            len(seen),
            len(domain.DOMAINS),
            "exp_root() returned the same path for two domains — the same arm name on "
            "two domains would collide",
        )

    def test_sealed_template_lives_under_exp_root(self):
        for name in domain.DOMAINS:
            os.environ["NJ_DOMAIN"] = name
            self.assertEqual(premier.sealed_template().parent, exp_root())
            self.assertEqual(premier.sealed_template().name, premier.TEMPLATE_NAME)


class TestExperimentsAreDomainScoped(_DomainEnv):
    """``EXPERIMENTS`` used to be ONE FLAT DICT across every domain.

    By the end it held ~31 arms in one namespace, and ``--experiments all`` on a fresh
    domain meant "attempt every arm ever defined" — with forcing files, support-point
    counts and templates belonging somewhere else.
    """

    def test_experiments_are_keyed_by_domain(self):
        for dname, arms in EXPERIMENTS_BY_DOMAIN.items():
            for aname, exp in arms.items():
                self.assertEqual(
                    aname,
                    exp.name,
                    f"{dname}: key {aname!r} != Experiment.name {exp.name!r}",
                )

    def test_registered_domains_have_an_entry(self):
        for name in domain.DOMAINS:
            self.assertIn(
                name,
                EXPERIMENTS_BY_DOMAIN,
                f"domain {name!r} has no entry in EXPERIMENTS_BY_DOMAIN — even an empty "
                "dict is a statement; a missing key is an oversight",
            )

    def test_frozen_domains_have_no_arms(self):
        """A frozen domain is staged and scored, never built. An arm on it is a trap."""
        for name, dom in domain.DOMAINS.items():
            if dom.frozen:
                self.assertEqual(
                    experiments(name), {}, f"frozen domain {name!r} declares arms"
                )

    def test_sweepable_excludes_brackets(self):
        for dname in EXPERIMENTS_BY_DOMAIN:
            arms = experiments(dname)
            swept = sweepable(dname)
            for aname, exp in arms.items():
                if exp.bracket is not None:
                    self.assertNotIn(
                        aname, swept, f"{dname}: bracket {aname!r} is in the sweep set"
                    )

    def test_bracket_arms_name_a_registered_bracket(self):
        for dname, arms in EXPERIMENTS_BY_DOMAIN.items():
            for aname, exp in arms.items():
                if exp.bracket is not None:
                    self.assertIn(exp.bracket, premier.BRACKETS, f"{dname}/{aname}")

    def test_bracket_arms_carry_the_prefix(self):
        """Deliberately redundant with ``Experiment.bracket`` — belt and braces."""
        for dname, arms in EXPERIMENTS_BY_DOMAIN.items():
            for aname, exp in arms.items():
                if exp.bracket is not None:
                    self.assertTrue(
                        aname.startswith(premier.BRACKET_PREFIX),
                        f"{dname}/{aname} is a bracket but is not named "
                        f"{premier.BRACKET_PREFIX}...",
                    )


class TestWaterlevelSupportOverride(_DomainEnv):
    """``Experiment.n_waterlevel_support`` must be a DECLARATION, not a loophole.

    The failure it guards against is an arm quietly gaining a support point — which cost
    one retired arm +0.18 m of HWM bias. The temptation when the assertion fires is to
    relax ``Domain.n_waterlevel_support``, which would disable the check for EVERY arm on
    the domain.
    """

    def test_support_counts_match_pinned_table(self):
        """Replaces a test that asserted a CONSTANT where it meant STABILITY.

        The previous version asserted every domain expected exactly 2 support points. That
        is not the property — the property is that the number does not move without someone
        deciding it should. A dense ADCIRC boundary has hundreds, so the constant version
        would have to be deleted the moment it mattered, taking the guard with it.

        ⚠️ ``PINNED`` is written out by hand and NEVER computed from the Domain object.
        Deriving it would make the assertion tautological, which is what a relaxed
        assertion always becomes.
        """
        PINNED = {
            "v1_monmouth": 2,
            # The BASE (noaa_sandy_nj) selection, measured during the 2026-08-14
            # template build. ⚠️ NOT the NACCS count: the premier forces from 71 points,
            # declared on the ARM. Putting 71 here would disable the guard for every
            # other arm on the domain — see nj_sfincs/domain.py.
            "v1_5_raritan": 2,
            # Frozen archive fixture (score-only): the archive's own 60 km buffer
            # keeps Battery + Atlantic City and excludes Cape May by ~39 km.
            "v2_barnegat": 2,
            # The BASE selection on v3, 2026-08-26: noaa_sandy_nj = Battery + Atlantic
            # City + Cape May, all inside the 100 km buffer of a 178 km line. The three
            # arms force from the NACCS 224, declared on each Experiment.
            "v3": 3,
            # The BASE selection on v4, measured on the frozen mesh 2026-09-28: the
            # same three (100 km buffer). The v4 arms force from the NACCS 241.
            "v4": 3,
            # The head-of-tide variants of v4 (2026-10-02): same mesh, same water-level
            # line, so the same BASE selection; arms force from the NACCS 241.
            "v4_hot": 3,
            "v4_hot_plus": 3,
            # A+ with the 10-05 leak walls (run B): same mesh and line.
            "v4_hot_plus_walls": 3,
            # THE re-frozen v4 (10-06): run B's domain + the Lewes edge; same line.
            "v4_refreeze": 3,
            # v4_refreeze with SnapWave on the flow's bed (10-28): only face z differs.
            "v4_refreeze_swz": 3,
            # …and its two breach-bed siblings (10-29): face z only, again.
            "v4_refreeze_swz_wk0": 3,
            "v4_refreeze_swz_wk165": 3,
            # …and SnapWave on bare ground (10-30): face z only, again.
            "v4_refreeze_swz_bare": 3,
            # Model v1.1 (11-06): face z from the v1.1c bed, again.
            "v4_refreeze_swz_v11": 3,
            # Model 2.0's mesh (11-15, J2 step 4b on the frozen mask): the same three
            # (100 km buffer of the 5 forced lines). Its arms force from the NACCS 244.
            "nj2": 3,
            # Model 2.0.0, 2012 bed (11-16, GATE 2): nj2 with face z from the 2012 bed —
            # same mask and line, so the same three. Its arms force from the NACCS 244.
            "nj2_bed2012": 3,
            # nj2 + the J3 leak walls (11-17): 11 OUTFLOW faces closed, the forced line
            # (mask 2) untouched — the same three. Arms force from the NACCS 244.
            "nj2w": 3,
            "nj2w_bed2012": 3,
            # Model 2.0.0, 2026 bed (11-18): nj2w with face z from the 2026 bed — same
            # mask and line, so the same three.
            "nj2w_bed2026": 3,
            # Model 3.0's rule-built mesh (12-20): six forced lines, the same three in the
            # 100 km buffer (logs/nj3r_freeze_2026-12-20/base_support_nj3r.txt).
            "nj3r": 3,
            # nj3r with face z from the 2012 rule bed (12-20): same mask and line, the same three.
            "nj3r_bed2012": 3,
            # the same, on the 2012 bed rebuilt with rule C-T (12-21)
            "nj3r_bed2012b": 3,
            # the same, with the fixed chart-depth rule (12-21)
            "nj3r_bed2012c": 3,
            # Model 3.0's frozen mesh (12-28) and its 2012 bed: the same three; the arms force from 561.
            "nj30": 3,
            "nj30_bed2012": 3,
            "nj30_bed2026": 3,
            # Model 2.1.0 final beds (11-30): nj2w_bed2012 / nj2w_bed2026 with face z from the
            # final bed tables — same mask and line, so the same three.
            "nj2w_bed2012_final": 3,
            "nj2w_bed2026_final": 3,
            # nj2w's mesh with 1.1.0's ring + forced Narrows / KvK-east lines (11-22, the
            # harbour CSI-dip test): v4's lines, so v4's three. Its arm forces from NACCS 241.
            "nj2w_oldcut": 3,
            "nj2w_oldcut_bed2012": 3,
        }
        self.assertEqual(
            set(PINNED),
            {
                n
                for n, d in domain.DOMAINS.items()
                if not (d.acquisition_only or d.building)
            },
            "a domain is missing from PINNED — add it here DELIBERATELY, with the count "
            "you intend, rather than letting the registry answer its own question",
        )
        for name, want in PINNED.items():
            self.assertEqual(
                domain.DOMAINS[name].n_waterlevel_support,
                want,
                f"{name} expects {domain.DOMAINS[name].n_waterlevel_support} support "
                f"points, pinned at {want}. If an ARM needs a different count, declare it "
                "on the Experiment — do NOT relax the domain value.",
            )

    def test_override_defaults_to_none(self):
        from nj_sfincs.config import Experiment, WaveConfig

        e = Experiment("x", WaveConfig(use_waves=False))
        self.assertIsNone(
            e.n_waterlevel_support,
            "the override must be opt-in; None = inherit the domain",
        )

    def test_only_declared_arms_override(self):
        """Every override must be justified in the arm's description."""
        for dname, arms in EXPERIMENTS_BY_DOMAIN.items():
            for name, exp in arms.items():
                if exp.n_waterlevel_support is None:
                    continue
                # a storm-* arm's boundary is the storm's (Experiment.storm, 2026-11-24)
                self.assertTrue(
                    exp.waterlevel_geodataset is not None or exp.storm is not None,
                    f"{dname}/{name} overrides the support count but does not override "
                    "the forcing — that cannot be intentional",
                )
                self.assertGreater(
                    len(exp.description),
                    80,
                    f"{dname}/{name} overrides the support count without explaining why",
                )

    def test_check_uses_expect_over_domain(self):
        """The guard prefers an explicit expect, and still fires on a mismatch."""
        import numpy as np
        import xarray as xr

        from nj_sfincs import model

        class _FakeWL:
            def __init__(self, n):
                da = xr.DataArray(np.zeros((3, n)), dims=("time", "index"))
                self.data = xr.Dataset({"bzs": da})

        class _FakeSf:
            def __init__(self, n):
                self.water_level = _FakeWL(n)

        os.environ["NJ_DOMAIN"] = "v1_monmouth"
        self.assertEqual(model.check_waterlevel_support(_FakeSf(8), expect=8), 8)
        self.assertEqual(model.check_waterlevel_support(_FakeSf(2)), 2)
        with self.assertRaises(RuntimeError):
            model.check_waterlevel_support(_FakeSf(8))  # domain default = 2
        with self.assertRaises(RuntimeError):
            model.check_waterlevel_support(_FakeSf(7), expect=8)  # declared 8, got 7

    def test_missing_bzs_is_refused_not_defaulted(self):
        class _FakeSf:
            water_level = type("W", (), {"data": None})()

        from nj_sfincs import model

        with self.assertRaises(RuntimeError):
            model.check_waterlevel_support(_FakeSf())


class TestFrozenDomainCannotBeBuilt(_DomainEnv):
    def test_build_static_refuses_a_frozen_domain(self):
        import tempfile

        from nj_sfincs import model
        from nj_sfincs.config import BaseConfig

        frozen = [n for n, d in domain.DOMAINS.items() if d.frozen]
        if not frozen:
            self.skipTest("no frozen domain registered")
        os.environ["NJ_DOMAIN"] = frozen[0]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):
                model.build_static(BaseConfig(), Path(tmp) / "out")


class TestWavesOffIsWrittenNotAssumed(_DomainEnv):
    """A ``use_waves=False`` arm must END UP with ``snapwave = 0`` in its sfincs.inp.

    Four arms were once submitted to SLURM running SnapWave despite declaring
    ``use_waves=False``: staging copies a template that has waves ON, and ``finalize`` only
    ADDED SnapWave keys when waves were on, doing nothing when they were off — so the
    copied ``snapwave = 1`` and the snapwave.* files survived. Entirely silent; the only
    tell is ~10x runtime.
    """

    def test_source_has_the_waves_off_branch(self):
        """Pin the branch itself — the bug was its ABSENCE, which nothing detected."""
        import inspect

        from nj_sfincs import model

        src = inspect.getsource(model.finalize)
        self.assertIn(
            "snapwave':<20} = 0",
            src.replace('"', "'"),
            "finalize() no longer writes snapwave = 0 for a waves-off arm; waves-off "
            "would silently inherit the template's waves",
        )

    def test_staged_nowaves_arms_have_snapwave_off(self):
        """The REAL check: any staged nowaves arm ON DISK must have snapwave = 0.

        Read-only, and skips arms that are not currently staged, so the suite still runs on
        a clean clone. This is what would have caught the bug, because it inspects what was
        actually written rather than what was intended.
        """
        checked = 0
        for dname in domain.DOMAINS:
            os.environ["NJ_DOMAIN"] = dname
            root = exp_root()
            for name, exp in experiments(dname).items():
                if exp.waves.use_waves:
                    continue
                inp = root / name / "sfincs.inp"
                if not inp.exists():
                    continue
                checked += 1
                keys = {
                    ln.split("=")[0].strip(): ln.split("=")[1].strip()
                    for ln in inp.read_text().splitlines()
                    if "=" in ln
                }
                self.assertEqual(
                    keys.get("snapwave", "1"),
                    "0",
                    f"{inp} has waves ON but '{name}' declares use_waves=False",
                )
                for stale in ("snapwave.bnd", "snapwave.bhs", "snapwave.btp"):
                    self.assertFalse(
                        (inp.parent / stale).exists(),
                        f"{stale} survived in a waves-off arm at {inp.parent}",
                    )
        if checked == 0:
            self.skipTest("no waves-off arms staged on any domain")

    def test_nowaves_arms_declare_use_waves_false(self):
        for dname, arms in EXPERIMENTS_BY_DOMAIN.items():
            for name, exp in arms.items():
                if "nowaves" in name:
                    self.assertFalse(
                        exp.waves.use_waves,
                        f"{dname}/{name} is named 'nowaves' but has waves ON",
                    )


class TestRainOffIsWrittenNotMerelyNotWritten(_DomainEnv):
    """Same shape as the waves-off bug: the template has rain ON, so an arm that merely
    does not ADD rain inherits it. ``Experiment.rain=False`` must strip the key and the
    file from the staged copy — and a norain arm must be the premier in every other
    respect, or its CSI delta is not a rain delta.
    """

    def test_rain_defaults_on(self):
        from nj_sfincs.config import Experiment, WaveConfig

        e = Experiment("x", WaveConfig(use_waves=False))
        self.assertTrue(e.rain)

    def test_norain_arms_declare_rain_false_and_premier_waves(self):
        seen = 0
        for dname, arms in EXPERIMENTS_BY_DOMAIN.items():
            for name, exp in arms.items():
                if "norain" not in name:
                    continue
                seen += 1
                self.assertFalse(
                    exp.rain, f"{dname}/{name} is named 'norain' but rain is ON"
                )
                prem = arms.get("naccs-premier")
                self.assertIsNotNone(
                    prem, f"{dname}: norain arm but no premier to diff"
                )
                self.assertEqual(
                    exp.waves,
                    prem.waves,
                    f"{dname}/{name} differs from the premier in WAVES, not only rain",
                )
                self.assertEqual(exp.waterlevel_geodataset, prem.waterlevel_geodataset)
        # No `seen >= 1` since 2026-09-11: the v3 `diag-premier-norain` arm was retired
        # with the engine epoch (its FINDINGS §39 measurement stands as recorded). The
        # contract above still binds any norain arm that is registered again.
        del seen

    def test_source_has_the_rain_off_branch(self):
        import inspect

        from nj_sfincs import model

        src = inspect.getsource(model.finalize)
        self.assertIn("if not rain:", src)
        self.assertIn("netamprfile", src)
        self.assertIn("sfincs_netampr.nc", src)

    def test_staged_norain_arms_have_no_precipitation(self):
        """Read-only; skips arms not currently staged (clean clone)."""
        checked = 0
        for dname in domain.DOMAINS:
            os.environ["NJ_DOMAIN"] = dname
            root = exp_root()
            for name, exp in experiments(dname).items():
                if exp.rain:
                    continue
                inp = root / name / "sfincs.inp"
                if not inp.exists():
                    continue
                checked += 1
                keys = {
                    ln.split("=")[0].strip()
                    for ln in inp.read_text().splitlines()
                    if "=" in ln
                }
                self.assertFalse(
                    keys & {"netamprfile", "amprfile", "precipfile"},
                    f"{inp} names a precipitation file but '{name}' has rain=False",
                )
                self.assertFalse(
                    (inp.parent / "sfincs_netampr.nc").exists(),
                    f"sfincs_netampr.nc survived in a rain-off arm at {inp.parent}",
                )
        if checked == 0:
            self.skipTest("no rain-off arms staged on any domain")


class TestPremierArm(unittest.TestCase):
    def test_version_one_is_the_swz_premier(self):
        from nj_sfincs import premier

        self.assertEqual(premier.premier_arm("v4_refreeze_swz"), "p4-premier")
        self.assertEqual(premier.premier_arm("v3"), "naccs-premier")
        self.assertIn("p4-premier", experiments("v4_refreeze_swz"))
        self.assertEqual(premier.V4_REFREEZE_SWZ.sha_z_mask, "90cc7468614a5814")

    def test_version_one_one_is_the_levee_arm(self):
        from nj_sfincs import premier

        arm = premier.premier_arm("v4_refreeze_swz_v11")
        self.assertEqual(arm, "p4-premier+weir-elizabeth-rahway")
        self.assertIn(arm, experiments("v4_refreeze_swz_v11"))
        self.assertEqual(premier.MODEL_VERSION, "2.0.0")

    def test_version_two_is_the_dike_set_premier(self):
        from nj_sfincs import premier

        arm = premier.premier_arm("nj2w_bed2012")
        self.assertEqual(
            arm,
            "p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright",
        )
        self.assertIn(arm, experiments("nj2w_bed2012"))
        arm26 = premier.premier_arm("nj2w_bed2026")
        self.assertTrue(arm26.endswith("+weir-nwbulkhead+weir-seabright"), arm26)
        self.assertIn(arm26, experiments("nj2w_bed2026"))


class TestNoInfiltrationIsWrittenNotMerelyNotWritten(_DomainEnv):
    """Same shape again: the template has infiltration ON, so ``Experiment.infiltration
    = False`` must reach ``finalize`` and strip the keys on the staged copy — and a
    ``rain-noinfil`` arm must be its waves-off twin in every other respect.
    """

    def test_infiltration_defaults_on(self):
        from nj_sfincs.config import Experiment, WaveConfig

        self.assertTrue(Experiment("x", WaveConfig(use_waves=False)).infiltration)

    def test_noinfil_arms_differ_from_their_twin_only_in_infiltration(self):
        import dataclasses

        seen = 0
        for dname, arms in EXPERIMENTS_BY_DOMAIN.items():
            for name, exp in arms.items():
                if exp.calm is not None:  # no rain to infiltrate (nj_sfincs/calm.py)
                    continue
                if "rain-noinfil" not in name:
                    self.assertTrue(exp.infiltration, f"{dname}/{name}")
                    continue
                seen += 1
                self.assertFalse(exp.infiltration, f"{dname}/{name}")
                self.assertTrue(exp.rain, f"{dname}/{name}: noinfil needs rain ON")
                twin = arms[name.replace("+rain-noinfil", "")]
                diff = {
                    f.name
                    for f in dataclasses.fields(exp)
                    if getattr(exp, f.name) != getattr(twin, f.name)
                }
                self.assertEqual(diff, {"name", "description", "infiltration"}, name)
        self.assertGreaterEqual(seen, 1)

    def test_finalize_passes_the_flag_to_the_key_patcher(self):
        import inspect

        from nj_sfincs import model

        src = inspect.getsource(model.finalize)
        self.assertIn("infiltration: bool = True", src)
        self.assertIn("and rain and infiltration", src)
        drv = (Path(__file__).resolve().parents[1] / "run_experiments.py").read_text()
        self.assertIn("infiltration=exp.infiltration", drv)

    def test_staged_noinfil_arms_have_rain_and_no_infiltration(self):
        """Read-only; skips arms not currently staged (clean clone)."""
        checked = 0
        for dname in domain.DOMAINS:
            os.environ["NJ_DOMAIN"] = dname
            root = exp_root()
            for name, exp in experiments(dname).items():
                if exp.infiltration or exp.calm is not None:
                    continue
                inp = root / name / "sfincs.inp"
                if not inp.exists():
                    continue
                checked += 1
                keys = {
                    ln.split("=")[0].strip()
                    for ln in inp.read_text().splitlines()
                    if "=" in ln
                }
                self.assertIn("netamprfile", keys, f"{inp}: rain missing")
                self.assertFalse(
                    keys & {"infiltration_file", "infiltration_type", "scsfile"},
                    f"{inp} carries infiltration keys but '{name}' has it OFF",
                )
        if checked == 0:
            self.skipTest("no noinfil arms staged on any domain")


@_on_fixture
class TestForcingBracketIsRefusedByName(_DomainEnv):
    def test_sealed_template_is_not_mistaken_for_a_forcing_bracket(self):
        """The 2026-09-09 trap: a forcing bracket shares the sealed fingerprint, and the
        first `--check` refused the sealed TEMPLATE as 'the bracket'. Pin both halves."""
        tpl = exp_root() / "_template_sealed"
        if not (tpl / "sfincs.nc").is_file():
            self.skipTest("no sealed template on disk")
        premier.assert_sealed_domain(tpl, context="test")  # must NOT raise
        fake = tpl.parent / "BRACKET+setup-stockdon"
        if fake.exists():
            self.skipTest("bracket dir exists; not touching it")
        # a dir NAMED as a bracket is refused even with the sealed mesh inside it
        try:
            fake.symlink_to(tpl)
            with self.assertRaises(premier.WrongDomainError):
                premier.assert_sealed_domain(fake, context="test")
        finally:
            if fake.is_symlink():
                fake.unlink()


@_on_fixture
class TestBracketRowsStayOutOfMetrics(unittest.TestCase):
    def test_split(self):
        import pandas as pd

        import run_experiments as rx

        df = pd.DataFrame.from_dict(
            {
                "naccs-premier": {"domain": "v3", "x": 1},
                "BRACKET+setup-stockdon": {
                    "domain": "BRACKET:setup-stockdon INADMISSIBLE",
                    "x": 2,
                },
            },
            orient="index",
        )
        cand, brk = rx._split_brackets(df)
        self.assertEqual(list(cand.index), ["naccs-premier"])
        self.assertEqual(list(brk.index), ["BRACKET+setup-stockdon"])


@_on_fixture
class TestMetricsMergeKeepsOtherArms(unittest.TestCase):
    """``--validate-only --experiments X`` updates X's row, not the whole table."""

    def test_merge_replaces_named_rows_and_keeps_the_rest(self):
        import tempfile

        import pandas as pd

        import run_experiments as rx

        with tempfile.TemporaryDirectory() as td:
            csv = Path(td) / "metrics.csv"
            pd.DataFrame(
                {"motf_csi": [0.71, 0.70], "hwm_rmse": [0.38, 0.43]},
                index=["naccs-premier", "naccs-nowaves"],
            ).to_csv(csv)
            new = pd.DataFrame(
                {"motf_csi": [0.72, 0.75], "extra": ["x", "y"]},
                index=["naccs-nowaves", "diag-premier-norain"],
            )
            out = rx._merge_metrics(new, csv)
            self.assertEqual(
                sorted(out.index),
                ["diag-premier-norain", "naccs-nowaves", "naccs-premier"],
            )
            self.assertEqual(out.loc["naccs-premier", "motf_csi"], 0.71)  # kept
            self.assertEqual(out.loc["naccs-nowaves", "motf_csi"], 0.72)  # replaced
            self.assertTrue(pd.isna(out.loc["naccs-nowaves", "hwm_rmse"]))  # not stale
            self.assertEqual(out.loc["diag-premier-norain", "extra"], "y")

    def test_merge_without_existing_csv_is_identity(self):
        import pandas as pd

        import run_experiments as rx

        df = pd.DataFrame({"a": [1]}, index=["x"])
        out = rx._merge_metrics(df, Path("/nonexistent/metrics.csv"))
        self.assertTrue(out.equals(df))

    def test_write_outputs_serialises_on_a_lock_file(self):
        """Chained per-solve validates can finish together; the merge must not race.

        The writer takes an exclusive POSIX ``lockf`` on ``metrics.lock`` beside the
        table for the whole read-merge-write, so a second job blocks instead of
        overwriting the row the first one just folded in (2026-09-14). 🔴 ``lockf``, not
        ``flock``: BSD flock is node-local on GPFS and the validates run on different
        nodes — three flock-"serialised" writes lost the premier's row on 2026-09-14.
        """
        import fcntl
        import tempfile
        from unittest import mock

        import pandas as pd

        import run_experiments as rx

        with tempfile.TemporaryDirectory() as td:
            csv = Path(td) / "metrics.csv"
            pd.DataFrame({"motf_csi": [0.71]}, index=["naccs-premier"]).to_csv(csv)
            seen = {}

            def lockf(fd, op, *a):
                if op == fcntl.LOCK_UN:
                    seen["unlocked"] = True
                    return
                seen["op"] = op
                seen["exists_before_write"] = not csv.read_text().count("wave-noig")

            with (
                mock.patch.object(rx, "METRICS_CSV", csv),
                mock.patch.object(
                    rx, "BRACKET_METRICS_CSV", Path(td) / "bracket_metrics.csv"
                ),
                mock.patch.object(rx, "EXP_ROOT", Path(td)),
                mock.patch.object(fcntl, "lockf", side_effect=lockf),
                mock.patch.object(
                    fcntl,
                    "flock",
                    side_effect=AssertionError("flock is node-local on GPFS"),
                ),
            ):
                rx._write_outputs(
                    pd.DataFrame({"motf_csi": [0.70]}, index=["wave-noig"])
                )
            self.assertEqual(seen["op"], fcntl.LOCK_EX)
            self.assertTrue(seen["exists_before_write"])  # lock taken BEFORE the read
            self.assertTrue(seen["unlocked"])
            self.assertTrue((Path(td) / "metrics.lock").exists())
            out = pd.read_csv(csv, index_col=0)
            self.assertEqual(sorted(out.index), ["naccs-premier", "wave-noig"])


@_on_fixture
class TestStagingIsSafeBeforeItIsDestructive(_DomainEnv):
    """⭐ THE REGRESSION TEST FOR THE DATA-LOSS BUG.

    ``prepare_experiment`` used to ``rmtree`` the destination and ``copytree`` the template
    BEFORE asserting the domain, so a wrong-domain refusal could only ever be reported once
    the destination was already gone. That destroyed a run directory's 1.8 GB of solver
    output, from a command whose author believed it was read-only.

    The fix is ORDERING, so this test asserts ordering.
    """

    def test_domain_is_checked_before_anything_destructive(self):
        """Assert ORDERING, not just the end state.

        ``shutil.rmtree``/``copytree`` are SPIED rather than allowed to run: under the old
        ordering a real ``copytree`` would clone the multi-GB template into a temp dir
        before the test could catch anything. Spying records the sequence, which is the
        property actually under test — and it fails loudly on the old code, where 'rmtree'
        lands in the log before 'domain-check'.

        ⚠️ The arm is SYNTHETIC, deliberately. This must never skip just because the active
        domain happens to have no arms registered — the property under test belongs to
        ``prepare_experiment``, not to any particular experiment, and a data-loss
        regression test that quietly skips is worth nothing.
        """
        import shutil as _shutil
        import tempfile

        import run_experiments as rx
        from nj_sfincs.config import Experiment, WaveConfig

        name = "_synthetic_ordering_probe"
        events: list[str] = []

        def refuse(*_a, **_k):
            events.append("domain-check")
            raise premier.WrongDomainError("simulated wrong domain")

        with tempfile.TemporaryDirectory() as tmp:
            fake_root = Path(tmp) / "experiments"
            victim = fake_root / name
            victim.mkdir(parents=True)
            canary = victim / "sfincs_map.nc"
            canary.write_text("precious solver output")

            saved = (
                rx.EXP_ROOT,
                dict(rx.EXPERIMENTS),
                premier.assert_sealed_domain,
                premier.assert_bracket,
                _shutil.rmtree,
                _shutil.copytree,
            )
            rx.EXP_ROOT = fake_root
            rx.EXPERIMENTS[name] = Experiment(
                name, WaveConfig(use_waves=False), "probe"
            )
            premier.assert_sealed_domain = refuse
            premier.assert_bracket = refuse
            _shutil.rmtree = lambda *a, **k: events.append("rmtree")
            _shutil.copytree = lambda *a, **k: events.append("copytree")
            try:
                with self.assertRaises(premier.WrongDomainError):
                    rx.prepare_experiment(name, object())
            finally:
                (
                    rx.EXP_ROOT,
                    _exps,
                    premier.assert_sealed_domain,
                    premier.assert_bracket,
                    _shutil.rmtree,
                    _shutil.copytree,
                ) = saved
                rx.EXPERIMENTS.clear()
                rx.EXPERIMENTS.update(_exps)

            self.assertEqual(
                events[0],
                "domain-check",
                f"the domain check must come FIRST; got {events}. This is the data-loss "
                "bug: a wrong-domain refusal that only fires after the destination is "
                "already destroyed.",
            )
            self.assertNotIn(
                "rmtree",
                events,
                f"nothing destructive may run after a refusal; got {events}",
            )
            self.assertTrue(canary.exists())
            self.assertEqual(canary.read_text(), "precious solver output")

    def test_check_template_domain_touches_nothing(self):
        """The read-only path must not create EXP_ROOT as a side effect."""
        import tempfile

        import run_experiments as rx
        from nj_sfincs.config import Experiment, WaveConfig

        name = "_synthetic_readonly_probe"
        with tempfile.TemporaryDirectory() as tmp:
            fake_root = Path(tmp) / "experiments"  # deliberately absent
            saved_root, saved_assert = rx.EXP_ROOT, premier.assert_sealed_domain
            premier.assert_sealed_domain = lambda *_a, **_k: None
            rx.EXP_ROOT = fake_root
            rx.EXPERIMENTS[name] = Experiment(
                name, WaveConfig(use_waves=False), "probe"
            )
            try:
                rx.check_template_domain(name)
            finally:
                rx.EXP_ROOT, premier.assert_sealed_domain = saved_root, saved_assert
                rx.EXPERIMENTS.pop(name, None)
            self.assertFalse(
                fake_root.exists(), "check_template_domain created directories"
            )

    def test_all_sweep_requires_confirmation(self):
        """``--experiments all`` rmtree's every destination. It must not be the default.

        The previous driver defaulted ``--experiments`` to ``"all"``, so a bare
        ``python run_experiments.py`` WAS a full destructive sweep — and its only
        confirmation was that you had typed the command.

        Two properties: omitting ``--experiments`` is an error, and ``all`` without a tty
        and without ``--yes`` is refused rather than assumed.
        """
        import run_experiments as rx
        from nj_sfincs.config import Experiment, WaveConfig

        name = "_synthetic_sweep_probe"
        rx.EXPERIMENTS[name] = Experiment(name, WaveConfig(use_waves=False), "probe")
        try:
            with self.assertRaises(SystemExit):
                rx.main([])  # no --experiments at all
            with self.assertRaises(SystemExit):
                rx.main(["--experiments", "all"])  # no tty, no --yes
        finally:
            rx.EXPERIMENTS.pop(name, None)


class TestDryLandBoxes(unittest.TestCase):
    """Invariant 8 — the POSITIVE bed check.

    🔴 Why this test exists: on 2026-08-14 `cudem_nj` was found to be missing the Ward
    Point headland, truncating New York State at lat 40.49982 and backfilling ~230 m of it
    as -3 to -5.5 m of bay, while Conference House Park read -0.06 m off 50 m GMRT.
    **Every domain invariant was green**, because the NoData check (invariant 6) asks only
    whether data exists, and a coarse fallback tier always has data. The defect was caught
    by eye, on a figure, after a mesh had already been built on it.

    So the replacement check has to be positive, and it has to be SEEN TO FAIL. An assert
    nobody has watched fire is a decoration.
    """

    #: A tiny synthetic grid in EPSG:26918 around Ward Point, so the test needs no raster.
    CRS = "EPSG:26918"

    def _grid(self):
        import numpy as np
        from pyproj import Transformer

        t = Transformer.from_crs(4326, self.CRS, always_xy=True)
        lons = np.linspace(-74.2490, -74.2468, 6)
        lats = np.linspace(40.4985, 40.4994, 5)
        lo, la = np.meshgrid(lons, lats)
        fx, fy = t.transform(lo.ravel(), la.ravel())
        return np.asarray(fx), np.asarray(fy)

    BOX = (
        "ward_point_headland",
        (-74.2492, 40.4983, -74.2465, 40.4996),
        0.5,
        "test box",
    )

    def test_passes_when_the_declared_land_is_land(self):
        import numpy as np

        from nj_sfincs.model import check_dry_land_boxes

        fx, fy = self._grid()
        zb = np.full(fx.shape, 2.5)  # what CoNED reports there
        self.assertEqual(check_dry_land_boxes((self.BOX,), self.CRS, fx, fy, zb), [])

    def test_FIRES_on_the_actual_cudem_bed(self):
        """The regression that motivated the check: CUDEM's phantom water at Ward Point."""
        import numpy as np

        from nj_sfincs.model import check_dry_land_boxes

        fx, fy = self._grid()
        zb = np.full(fx.shape, -4.96)  # what cudem_nj reports there
        fail = check_dry_land_boxes((self.BOX,), self.CRS, fx, fy, zb)
        self.assertEqual(len(fail), 1)
        self.assertIn("ward_point_headland", fail[0])
        self.assertIn("says WATER on ground declared to be LAND", fail[0])

    def test_FIRES_on_nodata(self):
        """NoData must fail too — `zb >= min_z` is False for NaN, and that is deliberate."""
        import numpy as np

        from nj_sfincs.model import check_dry_land_boxes

        fx, fy = self._grid()
        zb = np.full(fx.shape, np.nan)
        fail = check_dry_land_boxes((self.BOX,), self.CRS, fx, fy, zb)
        self.assertEqual(len(fail), 1)
        self.assertIn("NoData", fail[0])

    def test_FIRES_on_an_empty_box(self):
        """🔴 The characteristic failure of a positive check: a box with no faces in it
        asserts nothing and passes forever. It must be an error, not silence."""
        import numpy as np

        from nj_sfincs.model import check_dry_land_boxes

        fx, fy = self._grid()
        far = ("nowhere", (-70.0, 30.0, -69.99, 30.01), 0.5, "test box")
        fail = check_dry_land_boxes((far,), self.CRS, fx, fy, np.full(fx.shape, 5.0))
        self.assertEqual(len(fail), 1)
        self.assertIn("asserts nothing", fail[0])

    def test_the_registered_boxes_are_inside_the_coned_tier_box(self):
        """A dry-land box outside `coned_sw_raritan`'s clip would assert against ground
        the tier does not cover, which is a trap rather than a check."""
        from nj_sfincs import domain as _domain

        dom = _domain.DOMAINS["v1_5_raritan"]
        if not dom.dry_land_boxes_ll:
            self.skipTest("no dry-land boxes registered on v1_5_raritan")
        tier = (-74.3120, 40.4640, -74.2320, 40.5340)  # build_coned_sw_raritan.BOX
        for name, (lo0, la0, lo1, la1), _min_z, _why in dom.dry_land_boxes_ll:
            self.assertTrue(
                tier[0] <= lo0 and lo1 <= tier[2] and tier[1] <= la0 and la1 <= tier[3],
                f"dry-land box {name!r} is not inside the CoNED tier's clip box",
            )


if __name__ == "__main__":
    unittest.main()


class TestAcquisitionOnly(_DomainEnv):
    """An acquisition-only domain exists to resolve a download bbox. Nothing else.

    These replace the three registry guards such a domain skips (fingerprint, per-domain
    fingerprint resolution, basin rules). They are strictly harder to satisfy by accident:
    the skipped guards are satisfied by TYPING a value, these by NOT typing one.
    """

    def _acq(self):
        return {n: d for n, d in domain.DOMAINS.items() if d.acquisition_only}

    def test_v3_has_left_this_state(self):
        """v3 was the acquisition domain 2026-08-24 a.m.; its polygon landed p.m.; it
        was FROZEN 2026-08-26 (fingerprint in premier.EXPECTED)."""
        self.assertNotIn("v3", self._acq())
        self.assertFalse(domain.DOMAINS["v3"].building)
        self.assertIn("v3", premier.EXPECTED)

    def test_inert_fields(self):
        """Re-asserts domain._check_acquisition_only from outside the module.

        It runs at import, so a regression there would be invisible: the module would
        simply stop raising and every other test would still pass.
        """
        for name, dom in self._acq().items():
            domain._check_acquisition_only(dom)
            self.assertIsNone(dom.mesh_key, name)
            self.assertFalse(dom.frozen, name)
            self.assertEqual(dom.boundary_arms, (), name)
            self.assertEqual(dom.hwm_rules, (), name)
            self.assertIsNone(dom.n_waterlevel_support, name)

    def test_check_rejects_a_domain_that_declares_a_mesh(self):
        import dataclasses

        bad = dataclasses.replace(
            domain.DOMAINS["v3"],
            acquisition_only=True,
            building=False,
            region=domain.DATA
            / "region_v9_PROVISIONAL_bbox.geojson",  # name only; never read
            mesh_key="borrowed",
        )
        with self.assertRaises(ValueError):
            domain._check_acquisition_only(bad)

    def test_has_no_fingerprint(self):
        """🔴 The one that matters. A fingerprint on a domain with no mesh would make
        assert_sealed_domain PASS on something that does not exist."""
        for name in self._acq():
            self.assertNotIn(name, premier.EXPECTED, name)
            self.assertNotIn(name, premier.BRACKETS, name)

    def test_declares_no_arms(self):
        for name in self._acq():
            self.assertIn(name, EXPERIMENTS_BY_DOMAIN, name)
            self.assertEqual(EXPERIMENTS_BY_DOMAIN[name], {}, name)

    def test_assert_buildable_refuses_it(self):
        for name, dom in self._acq().items():
            with self.assertRaises(RuntimeError, msg=name):
                domain.assert_buildable(dom)

    def test_assert_buildable_passes_a_real_domain(self):
        """The guard has to let the normal case through, or it is just a wall."""
        dom = domain.DOMAINS["v1_5_raritan"]
        self.assertIs(domain.assert_buildable(dom), dom)

    def test_region_is_the_provisional_rectangle(self):
        """If someone points an acquisition domain at a real polygon they must also
        clear the flag; a 5-vertex rectangle is the tell that they have not."""
        import json

        for name, dom in self._acq().items():
            self.assertIn("PROVISIONAL", dom.region.name, name)
            g = json.loads(dom.region.read_text())
            ring = g["features"][0]["geometry"]["coordinates"][0]
            self.assertEqual(len(ring), 5, f"{name}: not a rectangle any more")


class TestBuilding(_DomainEnv):
    """A building domain: real polygon, no mesh. The state between acquisition and sealed.

    It must be BUILDABLE (that is what it is for) and must NOT carry anything only a
    frozen mesh can justify — a fingerprint, a support count, a mesh_key.
    """

    def _bld(self):
        return {n: d for n, d in domain.DOMAINS.items() if d.building}

    def test_no_domain_is_building(self):
        """v3 was the building domain 2026-08-24..26 and froze 2026-08-26; v4 was building
        2026-09-27..28 and froze 2026-09-28 (premier.V4). Any domain that appears here
        must be added deliberately. nj2 (Model 2.0) was building 2026-11-14..15 and froze
        2026-11-15 (premier.NJ2). nj3 (Model 3.0) is building since 2026-12-17; nj3r (the
        rule-built 3.0 grid) was building 2026-12-19..20 and froze 2026-12-20 (premier.NJ3R).
        nj30 (its rebuild) was building 2026-12-22..28 and froze 2026-12-28 (premier.NJ30)."""
        self.assertEqual(set(self._bld()), {"nj3"})

    def test_one_state_at_a_time(self):
        for name, dom in domain.DOMAINS.items():
            self.assertFalse(dom.acquisition_only and dom.building, name)
            self.assertFalse(dom.building and dom.frozen, name)

    def test_check_matches_import_time_guard(self):
        import dataclasses

        for name, dom in self._bld().items():
            domain._check_building(dom)
            self.assertNotIn("PROVISIONAL", dom.region.name, name)
            self.assertIsNone(dom.mesh_key, name)
            self.assertIsNone(dom.n_waterlevel_support, name)
        # the guard itself, exercised on a synthetic building domain
        synthetic = dataclasses.replace(
            domain.DOMAINS["v3"], building=True, n_waterlevel_support=None
        )
        domain._check_building(synthetic)
        bad = dataclasses.replace(synthetic, mesh_key="borrowed")
        with self.assertRaises(ValueError):
            domain._check_building(bad)

    def test_region_is_the_gated_ring(self):
        import json

        for name, dom in self._bld().items():
            ring = json.loads(dom.region.read_text())["features"][0]["geometry"]
            self.assertGreater(len(ring["coordinates"][0]), 5, f"{name}: a rectangle")

    def test_has_no_fingerprint(self):
        for name in self._bld():
            self.assertNotIn(name, premier.EXPECTED, name)
            self.assertNotIn(name, premier.BRACKETS, name)

    def test_assert_buildable_passes_it(self):
        for name, dom in self._bld().items():
            self.assertIs(domain.assert_buildable(dom), dom, name)

    def test_own_outputs_not_the_archive(self):
        """Every pull for a building domain lands in its own dir, never the archive's."""
        for name, dom in self._bld().items():
            self.assertNotIn(name, domain.ARCHIVED_TIER_DOMAINS)
            self.assertNotEqual(dom.hwm_geojson.parent.name, "validation", name)
            self.assertNotEqual(dom.motf_tif.parent.name, "validation", name)
            self.assertNotEqual(dom.discharge_geodataset, "usgs_sandy_discharge", name)


class TestV4Crossings(unittest.TestCase):
    """v4's boxes are ENVELOPES of the lines in `data/v4_design/v4_crossings.geojson`.

    The lines are the design (checked by `scripts/audit_region_v4.py`); the boxes are what
    the mask builder reads. These assert the two still agree, so moving a line in the
    geojson without moving its box — or dropping a crossing from the registry — fails here
    instead of in a 30 h run.
    """

    #: Declared in the geojson with no box: the edge route is ordinary high land edge;
    #: the sea south of the mouth is seaward of the drawn water-level line (tested below).
    NO_BOX = {"upper_bay_hudson_route", "ocean_south_de"}
    #: crossing name → override name where they differ (the rest are wall_<name>)
    WALL_NAME = {"jamaica_bay_wall": "wall_jamaica_bay", "bayonne_wall": "wall_bayonne"}

    @classmethod
    def setUpClass(cls):
        import json

        from pyproj import Transformer

        t = Transformer.from_crs(4326, 32618, always_xy=True)
        gj = json.loads(
            (domain.DATA / "v4_design" / "v4_crossings.geojson").read_text()
        )
        cls.lines = {
            f["properties"]["name"]: (
                f["properties"]["kind"],
                [t.transform(*xy) for xy in f["geometry"]["coordinates"]],
            )
            for f in gj["features"]
        }
        cls.v4 = domain.DOMAINS["v4"]

    @staticmethod
    def _inside(pts, box):
        xmin, ymin, xmax, ymax = box
        return all(xmin < x < xmax and ymin < y < ymax for x, y in pts)

    def test_region_is_the_csv(self):
        self.assertIsNone(domain.region_source_mismatch(self.v4))

    def test_stale_region_is_refused(self):
        import dataclasses
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            csv = Path(d) / "ring.csv"
            csv.write_bytes(self.v4.region_source.read_bytes() + b"# edited\n")
            stale = dataclasses.replace(self.v4, region_source=csv)
            self.assertIn("different", domain.region_source_mismatch(stale))
            with self.assertRaises(RuntimeError):
                domain.assert_buildable(stale)

    def test_every_forced_line_is_inside_its_arm(self):
        import numpy as np
        import shapely

        arms = {a.name: a for a in self.v4.boundary_arms}
        for name, (kind, pts) in self.lines.items():
            if kind != "forced":
                continue
            self.assertIn(name, arms, f"forced line {name} has no arm")
            arm = arms[name]
            if not arm.line:
                self.assertTrue(self._inside(pts, arm.box), name)
                continue
            # a section: every interior point of the crossing is claimed by it (the
            # ends are land anchors, and the line's two terminal ends are flat)
            ln = shapely.LineString(pts)
            p = shapely.line_interpolate_point(ln, np.linspace(0.02, 0.98, 60), True)
            got = arm.contains(shapely.get_x(p), shapely.get_y(p))
            self.assertTrue(got.all(), f"{name}: {int((~got).sum())} of 60 unclaimed")

    def test_every_cut_and_wall_is_walled(self):
        walls = {o.name: o for o in self.v4.mask_overrides}
        for name, (kind, pts) in self.lines.items():
            if kind not in ("cut", "wall"):
                continue
            key = self.WALL_NAME.get(name, f"wall_{name}")
            self.assertIn(key, walls, f"{kind} {name} has no wall override")
            ov = walls[key]
            self.assertEqual((ov.frm, ov.to), (3, 1), name)
            self.assertTrue(self._inside(pts, ov.box), name)

    def test_river_cuts_forbid_a_water_level(self):
        zones = {z.name: z.box for z in self.v4.no_waterlevel_boxes}
        for name, (kind, pts) in self.lines.items():
            if kind == "cut" and name != "cape_henlopen":
                self.assertIn(name, zones, name)
                self.assertTrue(self._inside(pts, zones[name]), name)

    def test_every_crossing_is_accounted_for(self):
        arms = {a.name for a in self.v4.boundary_arms}
        walls = {o.name for o in self.v4.mask_overrides}
        missing = {
            n
            for n in set(self.lines) - self.NO_BOX
            if n not in arms and self.WALL_NAME.get(n, f"wall_{n}") not in walls
        }
        self.assertEqual(missing, set())

    def test_arm_boxes_are_disjoint(self):
        arms = self.v4.boundary_arms
        for i, a in enumerate(arms):
            for b in arms[i + 1 :]:
                if a.line and a.line == b.line:
                    continue
                ax0, ay0, ax1, ay1 = a.box
                bx0, by0, bx1, by1 = b.box
                overlap = ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1
                self.assertFalse(overlap, f"{a.name} / {b.name}")

    def test_line_sections_tile_the_line(self):
        """The four sections cover the drawn line end to end, in order, once."""
        import numpy as np
        import shapely

        secs = [a for a in self.v4.boundary_arms if a.line]
        self.assertEqual(
            [a.name for a in secs],
            ["delaware_mouth", "ocean", "lower_bay_entrance", "rockaway_inlet"],
        )
        ln = shapely.LineString(secs[0].line)
        self.assertEqual(secs[0].span_m[0], 0.0)
        self.assertAlmostEqual(secs[-1].span_m[1], ln.length, places=3)
        for a, b in zip(secs, secs[1:]):
            self.assertEqual(a.span_m[1], b.span_m[0], f"{a.name} / {b.name}")
        # every point just landward-or-seaward of the line is claimed exactly once
        s = np.linspace(500.0, ln.length - 500.0, 4000)  # clear of the flat ends
        p = shapely.line_interpolate_point(ln, s)
        for off in (-150.0, 0.0, 150.0):
            x, y = shapely.get_x(p) + off, shapely.get_y(p)
            n = sum(a.contains(x, y).astype(int) for a in self.v4.boundary_arms)
            self.assertLessEqual(int(n.max()), 1, f"offset {off}: claimed twice")
            self.assertEqual(int((n == 0).sum()), 0, f"offset {off}: unclaimed")

    def test_section_ends_are_flat(self):
        """Past a line's terminal vertex (along the wall it comes ashore on) nothing is
        claimed; beyond the corridor nothing is claimed."""
        import numpy as np

        arm = domain.BoundaryArm(
            "toy",
            (-1000.0, -1000.0, 2000.0, 1000.0),
            line=((0.0, 0.0), (1000.0, 0.0)),
            span_m=(0.0, 1000.0),
            corridor_m=300.0,
        )
        got = arm.contains(
            np.array([500.0, -100, 1100, 500]), np.array([0.0, 0, 0, 400])
        )
        self.assertEqual(got.tolist(), [True, False, False, False])

    def test_sea_polygon_splits_the_ring(self):
        """Seaward of the drawn line = inactive; landward = ONE active piece holding the
        water v4 exists to compute, at any depth (user 09-27)."""
        import geopandas as gpd
        import shapely

        name, verts, _why = domain.sea_polygon(self.v4)
        self.assertIn(name, [n for n, _v, _w in domain.inactive_polygons(self.v4)])
        sea = shapely.Polygon(verts)
        self.assertTrue(sea.is_valid, shapely.is_valid_reason(sea))
        ring = gpd.read_file(self.v4.region).to_crs(4326).geometry.iloc[0]
        land = ring.difference(sea)
        self.assertEqual(land.geom_type, "Polygon", "landward side is not one piece")
        for what, lo, la in (
            ("Cape May Point, bay side", -74.965, 38.925),
            ("Delaware Bay", -75.10, 39.10),
            ("Delaware ship channel off Marcus Hook", -75.40, 39.81),
            ("Ambrose Channel by Sandy Hook", -73.98, 40.47),
            ("Barnegat Inlet", -74.105, 39.765),
            ("Kill van Kull", -74.12, 40.645),
        ):
            p = shapely.Point(lo, la)
            self.assertTrue(land.contains(p), what)
        for what, lo, la in (
            ("shelf off Atlantic City", -74.20, 39.30),
            ("sea off the Henlopen beach", -75.07, 38.75),
        ):
            p = shapely.Point(lo, la)
            self.assertTrue(ring.contains(p) and sea.contains(p), what)

    def test_the_isobath_no_longer_shapes_the_mask(self):
        """With a drawn line the ring is the include polygon; the step-2 deep-channel
        boxes and `delaware_sea` existed only to undo the -10 m cut, and are retired."""
        self.assertIsNotNone(self.v4.waterlevel_line)
        self.assertEqual(self.v4.always_active_boxes_ll, ())
        self.assertEqual(self.v4.inactive_polygons_ll, ())

    def test_inflow_walls_are_on(self):
        self.assertGreater(self.v4.wall_outflow_near_sources_m, 248)  # max edge_m 09-26


class TestWallOutflowNearPoints(unittest.TestCase):
    """The v4 inflow-wall rule, on a toy mask (no mesh, no hydromt)."""

    def test_only_outflow_faces_within_radius_move(self):
        import numpy as np

        from nj_sfincs.model import wall_outflow_near_points

        fx = np.array([0.0, 100, 200, 600, 100, 50])
        fy = np.zeros(6)
        mask = np.array([3, 3, 2, 3, 1, 0])
        new, n = wall_outflow_near_points(
            mask, fx, fy, np.array([0.0]), np.array([0.0]), 500.0
        )
        # outflow at 0 and 100 → 1; mask 2 at 200, active, inactive untouched; 600 is out
        self.assertEqual(new.tolist(), [1, 1, 2, 3, 1, 0])
        self.assertEqual(n.tolist(), [2])
        self.assertEqual(mask.tolist(), [3, 3, 2, 3, 1, 0])  # input not mutated


class TestInflowWallsStayPut(unittest.TestCase):
    """Moving an inflow must not move its wall: the walls are MASK (2026-10-15)."""

    def test_default_walls_follow_the_inflows(self):
        from types import SimpleNamespace

        from nj_sfincs.model import wall_sources_key

        base = SimpleNamespace(discharge_geodataset="arm_points")
        self.assertEqual(wall_sources_key(domain.DOMAINS["v4"], base), "arm_points")

    def test_v4_refreeze_walls_on_the_old_points(self):
        from types import SimpleNamespace

        from nj_sfincs.model import wall_sources_key

        rf = domain.DOMAINS["v4_refreeze"]
        old = domain.DOMAINS["v4_hot_plus_walls"].discharge_geodataset
        self.assertNotEqual(rf.discharge_geodataset, old)
        base = SimpleNamespace(discharge_geodataset=rf.discharge_geodataset)
        self.assertEqual(wall_sources_key(rf, base), old)


class TestBreakHardlinks(unittest.TestCase):
    """A staged arm's write must not reach the runs it shares inodes with (10-01: one
    staging rewrote the premier's ``sfincs_subgrid.nc`` through a ``swap_subgrid`` link)."""

    def test_write_after_break_does_not_reach_the_other_link(self):
        import tempfile

        from nj_sfincs.model import break_hardlinks

        with tempfile.TemporaryDirectory() as td:
            src, arm = Path(td) / "src", Path(td) / "arm"
            src.mkdir()
            arm.mkdir()
            (src / "sfincs_subgrid.nc").write_bytes(b"premier")
            os.link(src / "sfincs_subgrid.nc", arm / "sfincs_subgrid.nc")
            (arm / "sfincs.inp").write_text("private")
            os.symlink(src / "sfincs_subgrid.nc", arm / "link.nc")

            self.assertEqual(break_hardlinks(arm), ["sfincs_subgrid.nc"])
            self.assertEqual((arm / "sfincs_subgrid.nc").read_bytes(), b"premier")
            self.assertEqual((arm / "sfincs_subgrid.nc").stat().st_nlink, 1)
            with open(arm / "sfincs_subgrid.nc", "wb") as f:  # how a writer truncates
                f.write(b"arm")
            self.assertEqual((src / "sfincs_subgrid.nc").read_bytes(), b"premier")
            self.assertTrue((arm / "link.nc").is_symlink())
            self.assertEqual(
                sorted(p.name for p in arm.iterdir()),
                ["link.nc", "sfincs.inp", "sfincs_subgrid.nc"],
            )

    def test_finalize_breaks_links_before_it_writes(self):
        import inspect

        from nj_sfincs import model

        src = inspect.getsource(model.finalize)
        self.assertLess(
            src.index("break_hardlinks(model_dir)"), src.index("\n    sf.write()\n")
        )


@_on_fixture
class TestSwapSubgridAddsSbgfile(unittest.TestCase):
    """A mesh-only template (nj3r, 2026-12-20) has no ``sbgfile`` key; hydromt reads and SFINCS runs a subgrid only
    through it, so ``swap_subgrid`` adds it — and never writes through the template's hard link."""

    def _run(self, inp_text: str) -> tuple[str, str]:
        import tempfile

        import run_experiments as rx

        with tempfile.TemporaryDirectory() as td:
            src, tpl, arm = Path(td) / "bed", Path(td) / "tpl", Path(td) / "arm"
            for d in (src / "subgrid", tpl, arm):
                d.mkdir(parents=True)
            (src / "sfincs_subgrid.nc").write_bytes(b"tables")
            (src / "subgrid" / "dep_subgrid_lev0.tif").write_bytes(b"x")
            (tpl / "sfincs.inp").write_text(inp_text)
            os.link(tpl / "sfincs.inp", arm / "sfincs.inp")  # the worst case: a linked inp
            with (
                mock.patch.object(rx, "missing_merged_dep", return_value=None),
                mock.patch.object(rx.premier, "assert_sealed_domain"),
            ):
                rx.swap_subgrid(arm, src, "t")
            return (arm / "sfincs.inp").read_text(), (tpl / "sfincs.inp").read_text()

    def test_missing_key_is_added_without_touching_the_template(self):
        inp = "qtrfile              = sfincs.nc\n"
        arm, tpl = self._run(inp)
        self.assertIn("sbgfile              = sfincs_subgrid.nc", arm)
        self.assertEqual(tpl, inp)

    def test_present_key_is_left_alone(self):
        inp = "qtrfile              = sfincs.nc\nsbgfile              = sfincs_subgrid.nc\n"
        arm, _ = self._run(inp)
        self.assertEqual(arm, inp)


class TestV4Refreeze(unittest.TestCase):
    """``v4_refreeze`` (user 2026-10-06) = ``v4_hot_plus_walls`` + the Lewes ring edit, its
    own bed, and two domain-level obs fixes. Pins that the new domain differs from run B's
    in EXACTLY those fields, and that run B's domain (and v3/v4) did not move."""

    RF = domain.DOMAINS["v4_refreeze"]
    WALLS = domain.DOMAINS["v4_hot_plus_walls"]
    HOLE = {
        "usgs_tidal_inside_thorofare": "2012-10-29 03:54",
        "usgs_tidal_tuckerton": "2012-10-29 03:54",
        "usgs_tidal_absecon_creek": "2012-10-29 03:54",
        "usgs_tidal_avalon": "2012-10-28 03:54",
        "usgs_tidal_ship_bottom": "2012-10-29 03:54",
        "usgs_tidal_sea_isle": "2012-10-29 03:54",
        "usgs_tidal_stone_harbor": "2012-10-29 03:54",
    }

    def test_only_the_intended_fields_differ_from_run_b(self):
        import dataclasses

        diff = {
            f.name
            for f in dataclasses.fields(self.RF)
            if getattr(self.RF, f.name) != getattr(self.WALLS, f.name)
        }
        self.assertEqual(
            diff,
            {
                "name",
                "mask_overrides",
                "waterlevel_line_sea_closure_ll",
                "obs_gauges",
                # 2026-10-15: inflows moved, walls kept on run B's points
                "discharge_geodataset",
                "wall_sources_geodataset",
                "ksat_dataset",  # cnb arms (2026-10-15)
            },
        )
        self.assertEqual(self.RF.mesh_key, "v4")

    def test_lewes_wall_box(self):
        rf = {o.name: o for o in self.RF.mask_overrides}
        wl = {o.name: o for o in self.WALLS.mask_overrides}
        self.assertEqual(list(rf), list(wl))
        changed = [n for n in rf if rf[n] != wl[n]]
        self.assertEqual(changed, ["wall_henlopen_atlantic"])
        self.assertEqual(
            rf["wall_henlopen_atlantic"].box, (491_500, 4_286_700, 493_050, 4_294_500)
        )

    def test_lewes_closure_vertices(self):
        self.assertEqual(
            self.RF.waterlevel_line_sea_closure_ll,
            self.WALLS.waterlevel_line_sea_closure_ll
            + (
                ("lewes_canal_e_s", -75.0822, 38.715),
                ("lewes_canal_e_n", -75.0848, 38.750),
            ),
        )

    def test_run_b_and_its_siblings_are_unchanged(self):
        """The edit is v4_refreeze's ONLY (run B's comparison jobs read its domain)."""
        for name in ("v4", "v4_hot", "v4_hot_plus", "v4_hot_plus_walls"):
            d = domain.DOMAINS[name]
            self.assertEqual(len(d.waterlevel_line_sea_closure_ll), 4, name)
            box = {o.name: o.box for o in d.mask_overrides}["wall_henlopen_atlantic"]
            self.assertEqual(box[2], 492_700, name)
            self.assertEqual(d.obs_gauges, domain.V4.obs_gauges, name)
        for g in domain.V3.obs_gauges:
            if g.name in self.HOLE:
                self.assertIsNone(g.record_ends, g.name)

    def test_hole_gauges_carry_record_ends(self):
        rf = {g.name: g for g in self.RF.obs_gauges}
        for name, end in self.HOLE.items():
            self.assertEqual(rf[name].record_ends, end, name)
            self.assertFalse(rf[name].survives_crest, name)
        for g, w in zip(self.RF.obs_gauges, self.WALLS.obs_gauges):
            self.assertEqual(g.name, w.name)
            if g.name not in self.HOLE and g.name not in self.NUDGED_10_20:
                self.assertEqual(g, w, g.name)

    NUDGED_10_20 = (
        "noaa_cape_may",
        "usgs_tidal_cape_may_harbor",
        "usgs_tidal_barnegat_light",
        "usgs_tidal_sluice_creek",  # 10-22, on the *_creeks bed
    )

    def test_dry_face_gauges_are_nudged_not_moved(self):
        from pyproj import Transformer

        t = Transformer.from_crs(4326, 32618, always_xy=True)
        rf = {g.name: g for g in self.RF.obs_gauges}
        wl = {g.name: g for g in self.WALLS.obs_gauges}
        for n in self.NUDGED_10_20:
            (x0, y0), (x1, y1) = (
                t.transform(wl[n].lon, wl[n].lat),
                t.transform(rf[n].lon, rf[n].lat),
            )
            d = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            self.assertGreater(d, 1.0, n)
            self.assertLess(d, 130.0, f"{n}: a nudge, not a different station")
            self.assertEqual(rf[n].obs_station, wl[n].obs_station, n)
            self.assertEqual(rf[n].record_ends, wl[n].record_ends, n)

    def test_absecon_creek_is_nudged_not_moved(self):
        from pyproj import Transformer

        t = Transformer.from_crs(4326, 32618, always_xy=True)
        rf = {g.name: g for g in self.RF.obs_gauges}["usgs_tidal_absecon_creek"]
        wl = {g.name: g for g in self.WALLS.obs_gauges}["usgs_tidal_absecon_creek"]
        (x0, y0), (x1, y1) = t.transform(wl.lon, wl.lat), t.transform(rf.lon, rf.lat)
        d = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        self.assertGreater(d, 1.0)
        self.assertLess(d, 130.0, "a nudge, not a different station (v4's ~130 m rule)")
        self.assertEqual(rf.obs_station, wl.obs_station)

    def test_arms(self):
        import dataclasses

        arms = EXPERIMENTS_BY_DOMAIN["v4_refreeze"]
        walls = EXPERIMENTS_BY_DOMAIN["v4_hot_plus_walls"]
        v4 = EXPERIMENTS_BY_DOMAIN["v4"]
        # The core arms must exist; a later one-flag test arm (e.g. -noinfil, 10-08) may
        # join without editing this list — it is covered by the loop below and its own
        # twin test. An exact-set pin here blocked the noinfil staging job (62360884).
        self.assertLessEqual(
            {
                "naccs-premier",
                "naccs-nowaves",
                "naccs-nowaves+rain-off+slr-0m",
                "naccs-nowaves+rain-off+slr-2m",
                "naccs-nowaves+rain-off+slr-3m",
            },
            set(arms),
        )
        # RE-BASELINED 2026-10-11 (user): the premier pair carries the NACCS-blend wind +
        # pressure; the SLR gate arms keep the template's ERA5-bilinear meteo.
        blend = domain.DATA / "wind_v4" / "naccs_blend"
        for name, exp in arms.items():
            if "p4-" in name:  # the Phase 4 candidates: test_phase4_arms
                continue
            self.assertEqual(exp.subgrid_from, "_subgrid_refreeze", name)
            self.assertEqual(exp.meteo_from, None if "slr-" in name else blend, name)
            self.assertEqual(exp.wind_scale, 1.0, name)
        self.assertFalse(
            any(n.startswith("wind-") for n in arms), "pre-rebaseline names"
        )
        self.assertEqual(arms["naccs-premier"].waves, walls["naccs-premier"].waves)
        self.assertEqual(arms["naccs-premier"].waves.dtwave, 3600.0)
        self.assertFalse(arms["naccs-nowaves"].waves.use_waves)
        for m in (0, 2, 3):
            n = f"naccs-nowaves+rain-off+slr-{m}m"
            self.assertEqual(dataclasses.replace(arms[n], subgrid_from=None), v4[n])
        # ... and is otherwise run B's arm: only the bed and the meteo differ.
        for name in ("naccs-premier", "naccs-nowaves"):
            a, w = arms[name], walls[name]
            self.assertEqual(
                dataclasses.replace(
                    a, description="", subgrid_from=None, meteo_from=None
                ),
                dataclasses.replace(w, description="", subgrid_from=None),
                name,
            )

    def test_phase4_arms(self):
        """The p4- family (2026-10-19): p4-premier = naccs-premier + exactly the declared
        changes; every other p4 arm = p4-premier + its one named change."""
        import dataclasses

        arms = EXPERIMENTS_BY_DOMAIN["v4_refreeze"]
        p4, old = arms["p4-premier"], arms["naccs-premier"]
        self.assertEqual(p4.subgrid_from, "_subgrid_refreeze_lakes_min_creeks_cohansey")
        self.assertEqual(p4.meteo_from, domain.DATA / "wind_v4" / "naccs_blend_p_era5")
        self.assertEqual(p4.cnb_effective, 1.5)
        self.assertTrue(p4.waves.wavemaker)
        self.assertEqual(
            p4.waves.wavemaker_line.name, "v4_wavemaker_5m_mhw_snapbeach.geojson"
        )
        self.assertEqual(p4.waves.snapwave_niter, 200)
        self.assertIsNone(p4.rhoa)
        self.assertEqual(
            dataclasses.replace(
                p4.waves, wavemaker=False, wavemaker_line=old.waves.wavemaker_line
            ),
            old.waves,
        )
        strip = dict(
            name="",
            description="",
            waves=None,
            subgrid_from=None,
            meteo_from=None,
            cnb_effective=None,
        )
        self.assertEqual(
            dataclasses.replace(p4, **strip), dataclasses.replace(old, **strip)
        )
        # one named change each
        change = {
            "p4-premier-repeat": {},
            "p4-premier+wave-nowavemaker": {"waves"},
            "p4-nowaves": {"waves"},
            "p4-premier+rain-cnb1.0": {"cnb_effective"},
            "p4-premier+rain-cnb2.38": {"cnb_effective"},
            "p4-premier+rain-off": {"rain"},
            "bed-nobuildings+p4-premier": {"subgrid_from"},
            "bed-breach-wreck0+p4-premier": {"subgrid_from"},
            "bed-breach-wreck165+p4-premier": {"subgrid_from"},
            "p4-premier+src-deal-overtop": {"extra_discharge"},
            "null-rhoa1.2501+p4-premier": {"rhoa"},
            "null-rhoa1.2499+p4-premier": {"rhoa"},
        }
        self.assertEqual(set(change) | {"p4-premier"}, {n for n in arms if "p4-" in n})
        for name, fields in change.items():
            a = arms[name]
            diff = {
                f.name
                for f in dataclasses.fields(a)
                if f.name not in ("name", "description")
                and getattr(a, f.name) != getattr(p4, f.name)
            }
            self.assertEqual(diff, set(fields), name)
        self.assertFalse(arms["p4-premier+wave-nowavemaker"].waves.wavemaker)
        self.assertFalse(arms["p4-premier+rain-off"].rain)
        self.assertFalse(arms["p4-nowaves"].waves.use_waves)
        self.assertEqual(
            sorted(arms[n].rhoa for n in arms if n.startswith("null-")),
            [1.2499, 1.2501],
        )

    def test_fingerprint_shares_counts_with_run_b(self):
        rf, wl = premier.EXPECTED["v4_refreeze"], premier.EXPECTED["v4_hot_plus_walls"]
        self.assertEqual(
            (rf.n_faces, rf.n_boundary_edges), (wl.n_faces, wl.n_boundary_edges)
        )
        self.assertNotEqual(rf.sha_z_mask, wl.sha_z_mask)
