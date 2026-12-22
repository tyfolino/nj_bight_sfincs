"""``nj_sfincs.bedrules``: the one ordered composer of the rule-built Model 3.0 beds.

Pins (synthetic rasters only, nothing on disk is read):
* the three paint modes (``paint`` / lower-only ``min`` / height ``add``) and the source id each
  leaves;
* the ``rule:<mode>:<id>`` marker survives hydromt's elevation-list parser keys;
* R9: n 0.02 exactly where a water-bed source wins;
* the composer leaves hydromt's R1 merge untouched where no rule speaks, the paint ORDER decides
  the winner, and on a ROTATED target lattice (the nj3r frame turns 320.8°) every pixel takes the
  product pixel under its centre through the affine — the 2026-09-20 rotation trap (CLAUDE.md §5).
"""

from __future__ import annotations

import unittest

import numpy as np

from nj_sfincs import bedrules as br


def _raster(values, x0=500000.0, y1=4400000.0, res=3.0, nodata=np.nan):
    import xarray as xr

    ny, nx = values.shape
    da = xr.DataArray(
        values.astype("float32"),
        dims=("y", "x"),
        coords={
            "y": y1 - res * (np.arange(ny) + 0.5),
            "x": x0 + res * (np.arange(nx) + 0.5),
        },
    )
    da.raster.set_crs(32618)
    da.raster.set_nodata(nodata)
    return da


class TestPaint(unittest.TestCase):
    def setUp(self):
        self.z = np.array([[1.0, -2.0, np.nan], [0.5, 3.0, -1.0]])
        self.src = np.where(np.isfinite(self.z), br.BASE_ID, 0).astype(np.uint8)
        self.ov = np.array([[0.0, 0.0, 0.0], [np.nan, 10.0, np.nan]])

    def test_paint_replaces_where_valid(self):
        z, s = br.paint(self.z, self.src, self.ov, "paint", 30)
        np.testing.assert_array_equal(z, [[0.0, 0.0, 0.0], [0.5, 10.0, -1.0]])
        np.testing.assert_array_equal(s, [[30, 30, 30], [1, 30, 1]])

    def test_min_never_raises_and_fills_nodata(self):
        z, s = br.paint(self.z, self.src, self.ov, "min", 33)
        np.testing.assert_array_equal(z, [[0.0, -2.0, 0.0], [0.5, 3.0, -1.0]])
        np.testing.assert_array_equal(s, [[33, 1, 33], [1, 1, 1]])

    def test_max_never_digs_and_fills_nodata(self):
        z, s = br.paint(self.z, self.src, self.ov, "max", 60)
        np.testing.assert_array_equal(z, [[1.0, 0.0, 0.0], [0.5, 10.0, -1.0]])
        np.testing.assert_array_equal(s, [[1, 60, 60], [1, 60, 1]])

    def test_add_raises_composed_ground_only(self):
        ov = np.array([[10.0, np.nan, 10.0], [0.0, 10.0, np.nan]])
        z, s = br.paint(self.z, self.src, ov, "add", 80)
        np.testing.assert_array_equal(z, [[11.0, -2.0, np.nan], [0.5, 13.0, -1.0]])
        np.testing.assert_array_equal(s, [[80, 1, 0], [1, 80, 1]])  # a zero height marks nothing

    def test_unknown_mode_refused(self):
        with self.assertRaises(ValueError):
            br.paint(self.z, self.src, self.ov, "lift", 30)


class TestMarkersAndIds(unittest.TestCase):
    def test_marker_round_trip(self):
        m = br.rule_method("min", "r3_dem_lower")
        self.assertEqual(br.parse_rule_method(m), ("min", 33))
        self.assertIsNone(br.parse_rule_method(None))
        self.assertIsNone(br.parse_rule_method("overlay"))  # the old wrapper's marker = base tier
        with self.assertRaises(ValueError):
            br.parse_rule_method("rule:min:99")
        with self.assertRaises(ValueError):
            br.rule_method("lower", "r3_enc")

    def test_ids_unique_and_fit_uint8(self):
        ids = [s.id for s in br.SOURCES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(0 < i < 256 for i in ids))

    def test_manning_from_src(self):
        man = np.full((2, 3), 0.12)
        src = np.array([[1, 30, 50], [60, 80, 20]], dtype=np.uint8)
        got = br.manning_from_src(man, src)
        np.testing.assert_allclose(got, [[0.12, 0.02, 0.02], [0.02, 0.12, 0.12]])


class TestComposer(unittest.TestCase):
    def setUp(self):
        from hydromt_sfincs.workflows.merge import merge_multi_dataarrays

        self.orig = merge_multi_dataarrays

    def _compose(self, entries, like):
        return br.compose_block(self.orig, entries, da_like=like, kind="dep")

    def test_no_rule_entry_is_hydromt_exactly(self):
        base = _raster(np.random.default_rng(0).uniform(-3, 3, (40, 40)))
        like = _raster(np.zeros((20, 20)), res=6.0)
        ref = self.orig(da_list=[{"da": base}], da_like=like)
        got = self._compose([{"da": base}], like)
        np.testing.assert_array_equal(got.values, ref.values)
        self.assertTrue((br.LAST["dep"] == br.BASE_ID).all())

    def test_paint_order_decides_not_list_order(self):
        base = _raster(np.full((12, 12), 1.0))
        a = np.full((12, 12), np.nan)
        a[:, :6] = -2.0  # a sounding on the west half
        b = np.full((12, 12), np.nan)
        b[:6, :] = -5.0  # an assumed section across the north half, lower-only
        water = np.ones((12, 12))
        like = _raster(np.zeros((12, 12)))
        got = self._compose(
            [
                {"da": base},  # R5 listed BEFORE the sounding: PAINT_ORDER still paints it after
                {"da": _raster(b), "merge_method": br.rule_method("min", "r5_assumed_section")},
                {"da": _raster(a), "merge_method": br.rule_method("paint", "r3_ehydro")},
                {"da": _raster(water), "merge_method": br.WATER_MASK_METHOD},
            ],
            like,
        )
        z, s = got.values, br.LAST["dep"]
        self.assertTrue(np.all(z[:6] == -5.0) and np.all(s[:6] == 50))
        self.assertTrue(np.all(z[6:, :6] == -2.0) and np.all(s[6:, :6] == 30))
        self.assertTrue(np.all(z[6:, 6:] == 1.0) and np.all(s[6:, 6:] == br.BASE_ID))


    def test_rotated_lattice_takes_the_pixel_under_each_centre(self):
        from hydromt_sfincs import utils

        res, nx, ny = 3.0, 120, 120
        x0, y1 = 500000.0, 4400000.0
        ids = np.arange(nx * ny, dtype=np.float64).reshape(ny, nx)
        prod = _raster(ids, x0=x0, y1=y1, res=res)
        base = _raster(np.zeros((ny, nx)), x0=x0, y1=y1, res=res)
        like = utils.make_regular_grid(
            x0=x0 + 180.0, y0=y1 - 60.0, dx=25.0, dy=25.0, mmax=6, nmax=6,
            rotation=320.833, refi=16, crs=32618,
        )  # fmt: skip
        got = self._compose(
            [{"da": base}, {"da": prod, "merge_method": br.rule_method("paint", "r2_lidar")}], like
        ).values
        xc, yc = like["xc"].values, like["yc"].values
        col = np.floor((xc - x0) / res).astype(int)
        row = np.floor((y1 - yc) / res).astype(int)
        inside = (col >= 0) & (col < nx) & (row >= 0) & (row < ny)
        self.assertGreater(inside.sum(), 5000)  # most of the turned block lies on the product
        exp = ids[row[inside], col[inside]]
        # nearest through the affine: exact except where a centre sits on a pixel edge
        self.assertGreater(np.mean(got[inside] == exp), 0.999)


class TestComposeProducts(unittest.TestCase):
    """The R3 sounding priority and the mapped-water condition, on bare arrays."""

    def setUp(self):
        self.z = np.zeros((1, 4))
        self.src = np.full((1, 4), br.BASE_ID, np.uint8)
        self.water = np.array([[True, True, True, False]])

    def _run(self, prods):
        return br.compose_products(self.z, self.src, prods.get, self.water)

    def test_bluetopo_only_where_no_ehydro_and_lower_only(self):
        e = np.array([[-1.0, np.nan, np.nan, -1.0]])
        b = np.array([[-9.0, -3.0, 2.0, -9.0]])  # raising (2.0) refused; dry pixel 4 refused
        z, s = self._run({"r3_ehydro": e, "r3_bluetopo": b})
        np.testing.assert_array_equal(z, [[-1.0, -3.0, 0.0, 0.0]])
        np.testing.assert_array_equal(s, [[30, 31, 1, 1]])

    def test_enc_only_where_no_survey_tier(self):
        b = np.array([[-3.0, np.nan, np.nan, np.nan]])
        n = np.array([[-9.0, -2.0, np.nan, -2.0]])
        z, s = self._run({"r3_bluetopo": b, "r3_enc": n})
        np.testing.assert_array_equal(z, [[-3.0, -2.0, 0.0, 0.0]])
        np.testing.assert_array_equal(s, [[31, 32, 1, 1]])

    def test_dem_lower_may_lower_a_survey(self):
        e = np.array([[-1.0, -1.0, np.nan, np.nan]])
        d = np.array([[-1.5, -0.5, np.nan, np.nan]])
        z, s = self._run({"r3_ehydro": e, "r3_dem_lower": d})
        np.testing.assert_array_equal(z[0, :2], [-1.5, -1.0])
        np.testing.assert_array_equal(s[0, :2], [33, 30])

    def test_pass1_stops_before_r4(self):
        r5 = np.full((1, 4), -9.0)
        z, _ = br.compose_products(self.z, self.src, {"r5_sections": r5}.get, self.water, br.PASS1)
        np.testing.assert_array_equal(z, self.z)

    def test_sounding_tier_without_water_mask_refused(self):
        with self.assertRaises(ValueError):
            br.compose_products(self.z, self.src, {"r3_enc": self.z}.get, None)



class TestChartDepth(unittest.TestCase):
    """R3's chart tier (12-21): soundings of the same depth area, not the area's shallow limit."""

    d1, d2, dredged = np.array([2.0, 2.0, 0.0, 3.3]), np.array([15.0, 5.0, 18.2, np.nan]), np.array([False] * 3 + [True])

    def _run(self, area, x, y, sa=(), sx=(), sy=(), sd=()):
        return br.chart_depth(np.array(area), x, y, self.d1, self.d2, self.dredged, np.array(sa), sx, sy, sd)

    def test_channel_between_soundings_keeps_its_depth(self):
        # a 2-15 m channel with soundings of 6 m at both ends: 6 m between them, not DRVAL1
        np.testing.assert_allclose(self._run([0, 0], [50.0, 1.0], [0.0, 0.0], [0, 0], [0, 100], [0, 0], [6, 6]), 6.0)

    def test_nearest_sounding_dominates(self):
        d = self._run([0], [1.0], [0.0], [0, 0], [0.0, 100.0], [0.0, 0.0], [4.0, 10.0])
        self.assertAlmostEqual(d[0], 4.0, places=2)

    def test_never_shallower_than_the_area(self):
        self.assertEqual(self._run([0], [0.0], [0.0], [0], [0.0], [0.0], [1.0])[0], 2.0)

    def test_another_areas_sounding_does_not_count(self):
        # area 1 (2-5 m) holds none: its midpoint, although area 0's 9 m sounding is right there
        self.assertEqual(self._run([1], [0.0], [0.0], [0], [0.0], [0.0], [9.0])[0], 3.5)

    def test_chart_acts_only_where_the_dem_contradicts_it(self):
        # area 2-5 m deep (limit -2): a DEM at -0.5 is wrong, one at -3 is inside the range and stays; DEM void: chart
        np.testing.assert_array_equal(br.chart_acts([-0.5, -3.0, np.nan], -2.0), [True, False, True])
        np.testing.assert_array_equal(br.chart_acts([-0.5], [np.nan]), [False])
        # within CHART_TOL_M above the limit is no contradiction: no one-metre drop for a DEM 0.1 m too high
        np.testing.assert_array_equal(br.chart_acts([-1.9, -1.7], -2.0), [False, True])

    def test_compose_reads_the_limit_and_old_products_still_compose(self):
        z, src, water = np.array([-0.5, -3.0, 0.0]), np.full(3, br.BASE_ID, np.uint8), np.ones(3, bool)
        prods = {"r3_enc": np.array([-4.0, -4.0, -4.0])}
        zz, ss = br.compose_products(z, src, prods.get, water, products=("r3_enc",))
        np.testing.assert_array_equal(zz, [-4.0, -4.0, -4.0])  # no limit raster: the pre-12-21 lower-only paint
        prods[br.CHART_LIMIT] = np.array([-2.0, -2.0, np.nan])
        zz, ss = br.compose_products(z, src, prods.get, water, products=("r3_enc",))
        np.testing.assert_array_equal(zz, [-4.0, -3.0, 0.0])
        np.testing.assert_array_equal(ss, [br.BY_NAME["r3_enc"].id, br.BASE_ID, br.BASE_ID])

    def test_far_sounding_does_not_reach_up_a_creek(self):
        # a coarse chart's 0-18.2 m area, its 14 m soundings 1.5 km off in the bay: the capped midpoint, not 14 m
        d = self._run([2, 2], [0.0, 1400.0], [0.0, 0.0], [2, 2], [1500.0, 9000.0], [0.0, 0.0], [14.0, 2.0])
        np.testing.assert_allclose(d, [br.CHART_MID_CAP_M, 14.0])

    def test_no_sounding_midpoint_is_capped_and_dredged_keeps_drval1(self):
        d = self._run([2, 3, -1], [0.0] * 3, [0.0] * 3)
        np.testing.assert_array_equal(d, [br.CHART_MID_CAP_M, 3.3, np.nan])


class TestLidarDateRule(unittest.TestCase):
    """R2's priority list (user DECISION 2026-12-20): newest flown by D first, then the earliest after D."""

    def test_2012_before_newest_first_then_after_oldest_first(self):
        s = br.lidar_sources("2012")
        years = [x.year for x in s]
        d = br.BED_DATES["2012"].year
        k = next(i for i, y in enumerate(years) if y > d)
        self.assertTrue(all(y <= d for y in years[:k]))
        self.assertTrue(all(y > d for y in years[k:]))
        self.assertEqual(years[:k], sorted(years[:k], reverse=True))
        self.assertEqual(years[k:], sorted(years[k:]))

    def test_strict_list_has_nothing_after_D(self):
        d = br.BED_DATES["2012"].year
        self.assertTrue(all(x.year <= d for x in br.lidar_sources("2012", after=False)))

    def test_2026_is_the_modern_projects_newest_first(self):
        s = br.lidar_sources("2026")
        self.assertEqual({x.name for x in s}, {x.name for x in br.LIDAR_MODERN})
        self.assertEqual([x.year for x in s], sorted((x.year for x in s), reverse=True))



class TestAuditFixes(unittest.TestCase):
    """The 12-20 Fable audit fixes (logs/fable_audit_bedrules_2026-12-20/REPORT.md F2-F4)."""

    def test_r2_first_source_decides_even_when_it_refuses(self):
        seen = np.zeros(3, bool)
        trimmed_new = np.array([True, True, False])  # pixel 2: newest has no data
        ok_new = np.array([True, False, False])  # pixel 1: newest says below MHHW
        land = np.zeros(3, bool)
        take, seen = br.r2_take(ok_new, trimmed_new, seen, land)
        np.testing.assert_array_equal(take, [True, False, False])
        take_old, seen = br.r2_take(np.ones(3, bool), np.ones(3, bool), seen, land)
        np.testing.assert_array_equal(take_old, [False, False, True])  # only the void falls through

    def test_r2_refusal_in_water_leaves_the_shoreface_open(self):
        # re-check N1: a land lidar refuses its sea surface; the older topobathy lidar keeps the shoreface
        water = np.array([False, True, True])
        trimmed = np.ones(3, bool)
        take, seen = br.r2_take(np.array([True, False, False]), trimmed, np.zeros(3, bool), water)
        np.testing.assert_array_equal(take, [True, False, False])
        np.testing.assert_array_equal(seen, [True, False, False])
        take_old, _ = br.r2_take(np.array([True, True, False]), trimmed, seen, water)
        np.testing.assert_array_equal(take_old, [False, True, False])

    def test_r5_tidal_needs_the_pixel_below_high_water(self):
        # table QA 12-20: a reach marked tidal by a 25 m minimum keeps its 10 m banks out of the tidal cut
        tidal = np.array([True, True, True, False])
        z = np.array([0.5, 1.2, 10.0, 0.0])
        mhhw = np.array([1.0, 1.0, 1.0, 1.0])
        np.testing.assert_array_equal(br.r5_tidal(tidal, z, mhhw, 0.25), [True, True, False, False])

    def test_soundings_never_act_where_r2_painted(self):
        """F2 (12-20) + C-T (12-21): on R2's lidar, only an eHydro survey > LIDAR_SURFACE_GAP_M below
        it acts (a water-surface return); BlueTopo / ENC never do; off the lidar R3 runs as before."""
        z = np.array([1.0, 1.0, 1.0, 1.0, 1.0])
        src = np.full(5, br.BASE_ID, np.uint8)
        prods = {"r2_lidar": np.array([0.1, -1.8, 0.5, np.nan, np.nan]),
                 "r3_ehydro": np.array([-7.0, -2.3, np.nan, -3.0, np.nan]),
                 "r3_enc": np.array([-5.0, -5.0, -3.0, -5.0, -5.0])}  # fmt: skip
        water = np.ones(5, bool)
        zz, ss = br.compose_products(z, src, prods.get, water, products=tuple(prods))
        self.assertEqual(zz[0], -7.0)  # lidar +0.1 over a -7 m survey: the water surface -> survey
        self.assertEqual(ss[0], br.BY_NAME["r3_ehydro"].id)
        self.assertEqual(zz[1], -1.8)  # a 0.5 m gap is a bed difference, not a surface return: lidar
        self.assertEqual(zz[2], 0.5)  # ENC never acts on the lidar, whatever the gap
        self.assertEqual(zz[3], -3.0)  # off the lidar: eHydro paints, ENC (unsurveyed only) does not
        self.assertEqual(zz[4], -5.0)
        self.assertEqual(br.LIDAR_SURFACE_GAP_M, 2.0)

    def test_r4_gap_cap(self):
        t = np.array([-5.0, -1.0, -5.0, -1.0, -5.0])
        anchor = np.array([True, False, True, False, True])
        x = np.array([0.0, 500, 1000, 2500, 4000])
        y = np.zeros(5)
        idx, tgt = br.r4_sills(t, anchor, x, y, tol=0.1, max_gap=2000.0)
        np.testing.assert_array_equal(idx, [1])  # the 1 km gap closes; the 3 km gap does not
        np.testing.assert_array_equal(tgt, [-5.0])


class TestLakePool(unittest.TestCase):
    def test_a_dammed_lake_is_not_tidal(self):
        """12-22: Union Lake (raster says tidal, pool +8.1 m) holds its pool; a real tidal pond does not."""
        got = br.r6_holds_pool([8.1, 0.9, 1.1, 3.0, np.nan, 8.0], [0.99, 1.0, 1.0, 0.1, 0.0, 0.9],
                               [0.9, 0.9, 0.9, 0.9, 0.9, np.nan], 0.25)  # fmt: skip
        self.assertEqual(got.tolist(), [True, False, False, True, False, False])


class TestSlopingRiver(unittest.TestCase):
    s = np.arange(0.0, 20001.0, 100.0)

    def prof(self, measured, floor=2.0, tidal=None):
        tidal = np.ones(len(self.s), bool) if tidal is None else tidal
        return br.r5_profile(self.s, measured, tidal, np.full(len(self.s), floor))

    def test_slopes_to_the_floor_at_the_head_of_tide(self):
        m = np.where(self.s <= 4000, 6.0, np.nan)
        d = self.prof(m, tidal=self.s <= 12000)
        self.assertAlmostEqual(d[self.s == 8000][0], 4.0)
        self.assertAlmostEqual(d[self.s == 12000][0], 2.0)
        self.assertAlmostEqual(d[-1], 2.0)

    def test_a_shallow_bar_does_not_set_the_river_above_it(self):
        m = np.where(self.s <= 1000, 0.5, np.nan)
        d = self.prof(m)
        self.assertTrue((d[self.s > 1000] == 2.0).all())
        self.assertAlmostEqual(d[0], 0.5)

    def test_linear_between_two_measured_reaches(self):
        m = np.full(len(self.s), np.nan)
        m[self.s == 2000], m[self.s == 6000] = 5.0, 3.0
        self.assertAlmostEqual(self.prof(m)[self.s == 4000][0], 4.0)

    def test_nothing_measured_is_the_floor(self):
        self.assertTrue((self.prof(np.full(len(self.s), np.nan)) == 2.0).all())

    def test_floors_and_section(self):
        self.assertAlmostEqual(float(br.r5_floor_axis(500.0, "slope")), 2.0)
        np.testing.assert_allclose(br.r5_floor_axis([50, 100, 300, 900], "slope_width"), np.array([1.2, 1.5, 1.7, 2.6]) / 0.6)
        xi = np.linspace(0, 1, 100001)
        self.assertAlmostEqual(float(br.r5_shape(xi).mean()) * br.R5_MEAN_TO_AXIS, 1.0, places=4)

    def test_a_shallow_dem_bed_is_not_a_measurement(self):
        got = br.r5_measured([0.51, 9.0, 0.51, np.nan, 9.0], [0, 0, 8, 0, 0], [8, 8, 0, 8, 1], [10] * 5, 0.5)
        self.assertEqual(got.tolist(), [0, 2, 1, 0, 0])

    def test_a_chart_range_is_not_a_measurement(self):
        a = np.array([0, 0, 1, 2, -1])
        got = br.chart_range_only(a, [0, 5000, 0, 0, 0], [0, 0, 0, 0, 0], [False, False, True, False], [0], [0.0], [0.0], [2.0])
        self.assertEqual(got.tolist(), [False, True, True, False, False])  # row 2 is dredged


if __name__ == "__main__":
    unittest.main()
