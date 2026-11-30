"""The 2.0.2 (provisional) final-bed domains (2026-11-30, user decision D1; logs/final_beds_2026-11-30/README.md).

``nj2w_bed2012_final`` / ``nj2w_bed2026_final`` are face-z variants of the 2.0.1 bed domains: same mesh, mask and
counts, a new sha, and nothing else may differ. The 2012 bed's recipe is final2's plus exactly two overlays (the water
rule FIRST, the notch fill LAST). File checks skip where the scratch inputs are not visible.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
import unittest

import yaml

from nj_sfincs import domain, premier
from nj_sfincs.config import ROOT

PAIRS = {
    "nj2w_bed2012_final": ("nj2w_bed2012", "_subgrid_nj2_2012_final3"),
    "nj2w_bed2026_final": ("nj2w_bed2026", "_subgrid_nj2_2026_final2"),
}
LOG = ROOT / "logs" / "final_beds_2026-11-30"
NEW_KEYS = ("water_lower_2012_nj2", "seawall_notch_fix_2012")


def _catalog() -> dict:
    return yaml.safe_load((ROOT / "data" / "data_catalog.yml").read_text())


class TestFinalBedDomains(unittest.TestCase):
    def test_registered_as_face_z_variants_only(self):
        for name, (src, bed) in PAIRS.items():
            with self.subTest(domain=name):
                d, s = domain.DOMAINS[name], domain.DOMAINS[src]
                self.assertEqual(d.face_z_from, bed)
                self.assertEqual(d.mesh_key, "nj2")
                diff = {
                    f.name
                    for f in dataclasses.fields(d)
                    if getattr(d, f.name) != getattr(s, f.name)
                }
                self.assertEqual(diff, {"name", "face_z_from"})

    def test_cn_follows_the_bed_era(self):
        self.assertEqual(domain.DOMAINS["nj2w_bed2026_final"].cn_dataset, "cn_2025_v4")
        self.assertEqual(
            domain.DOMAINS["nj2w_bed2012_final"].cn_dataset,
            domain.DOMAINS["nj2w_bed2012"].cn_dataset,
        )

    def test_fingerprints_registered_and_distinct(self):
        w = premier.EXPECTED["nj2w"]
        others = {n: fp for n, fp in premier.EXPECTED.items() if n not in PAIRS}
        for name in PAIRS:
            with self.subTest(domain=name):
                fp = premier.EXPECTED[name]
                self.assertEqual(
                    (fp.n_faces, fp.n_boundary_edges), (w.n_faces, w.n_boundary_edges)
                )
                self.assertRegex(
                    fp.sha_z_mask,
                    r"^[0-9a-f]{16}$",
                    "a placeholder, not a predicted sha",
                )
                self.assertIn(fp, premier.KNOWN)
                self.assertNotIn(fp, others.values())
        self.assertNotEqual(
            premier.EXPECTED["nj2w_bed2012_final"],
            premier.EXPECTED["nj2w_bed2026_final"],
        )


class TestFinalBedInputs(unittest.TestCase):
    def test_new_overlays_carry_md5(self):
        cat = _catalog()
        for k in NEW_KEYS:
            with self.subTest(key=k):
                src = cat[k]["metadata"]["source"]
                m = re.search(r"md5 ([0-9a-f]{32})", src)
                self.assertIsNotNone(m, f"{k}: no md5 in the catalog entry")
                f = ROOT / "data" / cat[k]["uri"]
                if not f.exists():
                    self.skipTest(f"{f} not visible here")
                self.assertEqual(hashlib.md5(f.read_bytes()).hexdigest(), m.group(1))

    def test_production_tiers_not_labelled_test(self):
        cat = _catalog()
        for k in (
            "manning_developed_v4",
            "manning_channel_v4e",
            "littleegg_channel_v4",
        ):
            with self.subTest(key=k):
                src = cat[k]["metadata"]["source"].lstrip()
                self.assertFalse(src.startswith(("TEST", "OPTIONAL")), src[:60])
                self.assertTrue(src.startswith("PRODUCTION"), src[:60])

    def test_nj_10ft_dem_is_not_called_pre_sandy(self):
        cat = _catalog()
        self.assertNotIn(
            "lidar DEM (pre-Sandy)", cat["gmrt_gap_fix_v4"]["metadata"]["source"]
        )
        self.assertIn("POST-Sandy", cat["nj_10ft_dem_v4"]["metadata"]["source"])

    def test_2012_recipe_is_final2_plus_two_overlays(self):
        prov = ROOT / "experiments/nj2w_bed2012/_subgrid_nj2_2012_final2/provenance.txt"
        pred = LOG / "out" / "predict_final3_2012.json"
        if not (prov.exists() and pred.exists()):
            self.skipTest("final2 provenance / the prediction not visible here")
        f2 = json.JSONDecoder().raw_decode(prov.read_text())[0]["overlay_tiers"]
        recipe = json.loads(pred.read_text())["recipe"]
        self.assertEqual(
            recipe, ["water_lower_2012_nj2:min", *f2, "seawall_notch_fix_2012"]
        )
        self.assertEqual(
            json.loads(pred.read_text())["sha"],
            premier.EXPECTED["nj2w_bed2012_final"].sha_z_mask,
        )


class TestFinalBedJob(unittest.TestCase):
    def test_job_names_the_domains_and_guards(self):
        job = LOG / "run_final_beds.slurm"
        if not job.exists():
            self.skipTest("job script not visible here")
        t = job.read_text()
        for s in (
            "--exclude=halk[0001-0159]",
            "EXPECT_MD5",
            "STALE FILES",
            "SLURM_RESTART_COUNT",
            "setup_face_z.py --from $S --bed $B",
            "stage_face_z nj2w_bed2012_final nj2w_bed2012 $NEW",
            "stage_face_z nj2w_bed2026_final nj2w_bed2026 $B",
            "gate_final3.py 2012",
            "gate_final3.py 2026",
        ):
            self.assertIn(s, t)
        listed = (LOG / "md5_files.txt").read_text().split()
        for f in (
            "nj_sfincs/premier.py",
            "nj_sfincs/domain.py",
            "data/data_catalog.yml",
            "logs/final_beds_2026-11-30/out/predict_final3_2012.npz",
            "data/bed_fixes_2026-11-30/overlay/water_lower_2012_nhd_v1.tif",
        ):
            self.assertIn(f, listed)


if __name__ == "__main__":
    unittest.main()
