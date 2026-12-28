"""Model 3.0.0's mesh domain ``nj3`` and its refinement file (level-4 PLAN step 5, 2026-12-17).

Pinned without data:
* ``nj3`` is nj2w's geography with a level-4 band and a padded frame: building (no mesh,
  no fingerprint yet), scoring base level 2, frame pad 1, its own refinement file;
* ``build_refinement_nj3.a12_band`` explodes MultiPolygons, keeps every channel name,
  ungates zmin / zmax, refuses a lost name, and ``build`` refuses a name clash with nj2.

When ``data/nj3_design/refinement_nj3.geojson`` exists (gitignored; not in a fresh
worktree): every row a Polygon, max level 4, its name set = nj2's ∪ A12's 57, nj2's rows
unchanged.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import geopandas as gpd
import shapely

import nj_sfincs  # noqa: F401  (pyproj before hydromt_sfincs)
from nj_sfincs import domain

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_refinement_nj3 as brn  # noqa: E402


class TestNj30MovedGauges(unittest.TestCase):
    """The moved gauge points are for nj30 only; earlier domains keep the published ones."""

    def test_moved_a_short_way_and_nothing_else_changes(self):
        from pyproj import Geod

        have = {g.name: g for g in domain.DOMAINS["nj3r_bed2012c"].obs_gauges}
        self.assertLessEqual(set(domain.NJ30_MOVED_GAUGES), set(have))
        for name, g in have.items():
            new = domain._nj30_gauge(g)
            if name not in domain.NJ30_MOVED_GAUGES:
                self.assertIs(new, g)
                continue
            self.assertEqual((new.lon, new.lat), domain.NJ30_MOVED_GAUGES[name])
            d = Geod(ellps="GRS80").inv(g.lon, g.lat, new.lon, new.lat)[2]
            self.assertTrue(1 < d < 200, (name, d))
            self.assertEqual((new.obs_file, new.obs_station), (g.obs_file, g.obs_station))


class TestNj3Domain(unittest.TestCase):
    def setUp(self):
        self.d = domain.DOMAINS["nj3"]

    def test_mesh_domain_building(self):
        self.assertTrue(self.d.building)
        self.assertFalse(self.d.frozen)
        self.assertIsNone(self.d.mesh_key)
        self.assertIsNone(self.d.face_z_from)

    def test_scoring_base_and_frame(self):
        self.assertEqual(self.d.merged_dep_base_level, 2)
        self.assertEqual(self.d.frame_pad_cells, 1)

    def test_geography_is_nj2ws(self):
        w = domain.DOMAINS["nj2w"]
        for f in ("region", "region_source", "waterlevel_line", "mask_overrides",
                  "boundary_arms", "obs_gauges", "hwm_geojson", "snapwave_footprint_ll",
                  "elevation_list", "coarse_elevation_list"):
            self.assertEqual(getattr(self.d, f), getattr(w, f), f)
        self.assertNotEqual(self.d.refinement, w.refinement)
        self.assertEqual(self.d.refinement.name, "refinement_nj3.geojson")

    def test_every_older_domain_unpadded(self):
        padded = [n for n, d in domain.DOMAINS.items() if d.frame_pad_cells]
        # the nj3r_bed* domains = nj3r's mesh
        self.assertEqual(padded, ["nj3", "nj3r", "nj3r_bed2012", "nj3r_bed2012b", "nj3r_bed2012c", "nj30",
                                  "nj30_bed2012", "nj30_bed2026"])


class TestNj3rDomain(unittest.TestCase):
    """nj3r (2026-12-19): the rule-built 3.0 grid. No hand edits on the mask; every input
    is a deposited Step 1 product in data/nj3r_design/."""

    def setUp(self):
        self.d = domain.DOMAINS["nj3r"]

    def test_no_hand_edits(self):
        for f in ("mask_overrides", "land_boxes", "inactive_polygons_ll", "always_active_boxes_ll"):
            self.assertEqual(getattr(self.d, f), (), f)
        self.assertEqual(self.d.wall_outflow_near_forced_m, 0.0)

    def test_rules_on(self):
        self.assertEqual(self.d.wall_outflow_near_sources_m, 500.0)
        self.assertIsNone(self.d.wall_sources_geodataset)  # walls on the inflow points themselves
        self.assertEqual(self.d.discharge_geodataset, "usgs_sandy_discharge_nj3r")
        self.assertEqual(self.d.edge_closed_below_tif.name, "fill_level_nj3r.tif")
        self.assertEqual(self.d.snapwave_band.name, "wave_band_nj3r.geojson")
        self.assertEqual(self.d.frame_regions, (self.d.snapwave_band,))
        self.assertEqual(self.d.frame_pad_cells, 1)

    def test_every_input_is_deposited(self):
        dd = domain.DATA / "nj3r_design"
        for f in (self.d.region, self.d.refinement, self.d.waterlevel_line, self.d.snapwave_band,
                  self.d.edge_closed_below_tif, *(g for _n, g, _w in self.d.snapwave_footprint_ll)):
            self.assertEqual(Path(f).parent, dd, f)

    def test_arms_cut_on_its_own_line(self):
        names = [a.name for a in self.d.boundary_arms]
        self.assertEqual(names, [a.name for a in domain.DOMAINS["nj3"].boundary_arms])

    def test_only_nj3r_uses_the_new_rules(self):
        for n, d in domain.DOMAINS.items():
            if (d.mesh_key or n) not in ("nj3r", "nj30"):  # nj3r's bed domains share its mesh; nj30 = its rebuild
                self.assertEqual(d.frame_regions, (), n)
                self.assertIsNone(d.edge_closed_below_tif, n)
                self.assertIsNone(d.snapwave_band, n)


class TestNj30Domain(unittest.TestCase):
    """nj30 (2026-12-22): nj3r's rules on the rebuilt beds. Only what the rebuild makes may differ."""

    REBUILT = {"name", "region", "refinement", "edge_closed_below_tif", "snapwave_footprint_ll", "obs_gauges",
               "coarse_elevation_list", "gate_elevation_list", "boundary_arms", "waterlevel_line"}  # fmt: skip

    def test_only_the_rebuilt_inputs_differ_from_nj3r(self):
        import dataclasses

        a, b = domain.DOMAINS["nj3r"], domain.DOMAINS["nj30"]
        self.assertEqual({f.name for f in dataclasses.fields(a) if getattr(a, f.name) != getattr(b, f.name)}, self.REBUILT)

    def test_the_arms_brackets_are_nj3rs_but_the_ocean_maximum(self):
        """Smaller cells off Monmouth (user 2026-12-24); nj3r keeps its own bracket."""
        old, new = domain.DOMAINS["nj3r"].boundary_arms, domain.DOMAINS["nj30"].boundary_arms
        self.assertEqual([a.name for a in old], [a.name for a in new])
        for a, b in zip(old, new):
            if a.name == "ocean":
                self.assertEqual((a.min_cells, a.max_cells), (3_100, 3_650))
                self.assertEqual((b.min_cells, b.max_cells), (3_100, 3_850))
            else:
                self.assertEqual((a.min_cells, a.max_cells), (b.min_cells, b.max_cells))

    def test_the_line_is_nj3rs_but_the_shore_end(self):
        """The shore end moved 3 km down the beach from Cape Henlopen (user 2026-12-27): nothing else on the line moves."""
        old, new = (domain.read_waterlevel_line(domain.DOMAINS[d].waterlevel_line) for d in ("nj3r", "nj30"))
        self.assertEqual([v[0] for v in old[:2]], ["cape_henlopen", "sp_7171"])
        self.assertEqual([v[0] for v in new[:2]], ["cape_henlopen", "cape_rejoin"])
        self.assertEqual(old[2:], new[2:])

    def test_it_never_reads_nj3rs_mesh_bed_or_rebuilt_design_files(self):
        b = domain.DOMAINS["nj30"]
        for f in (b.region, b.refinement, b.waterlevel_line, b.edge_closed_below_tif, b.snapwave_footprint_ll[0][1]):
            self.assertEqual(Path(f).parent, domain.DATA / "nj30_design", f)
        for e in (*b.gate_elevation_list, b.coarse_elevation_list[0]):
            self.assertIn("bed_rules_nj30/", e["elevation"])


def _toy_a12():
    a = shapely.box(500_000, 4_400_000, 500_050, 4_400_200)
    b = shapely.box(500_100, 4_400_000, 500_150, 4_400_200)
    c = shapely.box(501_000, 4_401_000, 501_050, 4_401_300)
    return gpd.GeoDataFrame(
        {
            "name": ["river_4_A", "river_4_B"],
            "refinement_level": [4, 4],
            "zmin": [-100.0, -100.0],
            "zmax": [100.0, 100.0],
            "why": ["a", "b"],
        },
        geometry=[shapely.MultiPolygon([a, b]), c],
        crs="EPSG:32618",
    )


def _toy_nj2():
    return gpd.GeoDataFrame(
        {"name": ["low_water"], "refinement_level": [2], "zmin": [-100.0],
         "zmax": [3.0], "why": ["w"]},
        geometry=[shapely.box(499_000, 4_399_000, 502_000, 4_402_000)],
        crs="EPSG:32618",
    )


class TestBuildRefinementNj3(unittest.TestCase):
    def test_explode_keeps_names_and_ungates(self):
        band = brn.a12_band(_toy_a12())
        self.assertEqual(len(band), 3)
        self.assertEqual(set(band.geom_type), {"Polygon"})
        self.assertEqual(set(band["name"]), {"river_4_A", "river_4_B"})
        self.assertTrue((band["zmin"] == -brn.UNGATED).all())
        self.assertTrue((band["zmax"] == brn.UNGATED).all())
        self.assertLess(-brn.UNGATED, -20000)  # hydromt skips its bed min/max past ±20000

    def test_wrong_level_refused(self):
        a = _toy_a12()
        a.loc[0, "refinement_level"] = 3
        with self.assertRaises(ValueError):
            brn.a12_band(a)

    def test_duplicate_names_refused(self):
        a = _toy_a12()
        a.loc[1, "name"] = "river_4_A"
        with self.assertRaises(ValueError):
            brn.a12_band(a)

    def test_build_keeps_nj2_rows_first(self):
        out = brn.build(_toy_nj2(), _toy_a12())
        self.assertEqual(len(out), 4)
        self.assertEqual(out.iloc[0]["name"], "low_water")
        self.assertTrue(out.iloc[0].geometry.equals(_toy_nj2().geometry.iloc[0]))
        self.assertEqual(out.iloc[0]["zmax"], 3.0)

    def test_name_clash_refused(self):
        a = _toy_a12()
        a.loc[0, "name"] = "low_water"
        with self.assertRaises(ValueError):
            brn.build(_toy_nj2(), a)


FILE = domain.DOMAINS["nj3"].refinement


@unittest.skipUnless(FILE.exists(), f"{FILE} not built here (gitignored data)")
class TestNj3RefinementFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = gpd.read_file(FILE)

    def test_all_polygons(self):
        self.assertEqual(set(self.g.geom_type), {"Polygon"})

    def test_levels(self):
        self.assertEqual(int(self.g["refinement_level"].max()), 4)
        self.assertEqual(set(self.g["refinement_level"]), {1, 2, 3, 4})

    def test_names(self):
        lev4 = set(self.g.loc[self.g["refinement_level"] == 4, "name"])
        self.assertEqual(len(lev4), brn.A12_N_CHANNELS)
        if brn.A12_FILE.exists():
            self.assertEqual(lev4, set(gpd.read_file(brn.A12_FILE)["name"]))
        if brn.NJ2_FILE.exists():
            nj2 = gpd.read_file(brn.NJ2_FILE)
            self.assertEqual(set(self.g["name"]) - lev4, set(nj2["name"]))
            head = self.g.iloc[: len(nj2)]
            self.assertTrue(
                all(a.equals(b) for a, b in zip(head.geometry, nj2.geometry))
            )


if __name__ == "__main__":
    unittest.main()
