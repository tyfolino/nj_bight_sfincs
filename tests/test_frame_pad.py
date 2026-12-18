"""``model.create_quadtree_frame``: padding the quadtree frame on its far side (3.0, 2026-12-17).

hydromt fits the frame as the smallest rotated rectangle around the region ring, so the ring
touches the last row / column, where hydromt's per-level subgrid tifs lose their outer
half-cell (``tests/test_toy_five_levels.py`` canary; 28 active nj2 faces). ``Domain.
frame_pad_cells`` grows ``mmax`` / ``nmax`` without moving the origin. Pinned on a small
rotated region with a refinement box:

* pad 0 is hydromt's ``create_from_region`` frame exactly;
* pad 1 keeps x0, y0, rotation, dx and adds one cell to mmax and nmax;
* every face of the pad-0 grid is a face of the pad-1 grid at the same coordinates and
  level, so the padded mesh only ADDS cells beyond the old last row / column;
* a negative pad is refused.

~5 s, no DEM (refinement ungated).
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

import nj_sfincs  # noqa: F401  (pyproj before hydromt_sfincs)

EPSG = 32618


def _region(path: Path) -> None:
    """A tilted quadrilateral (~2 x 1.4 km) so hydromt fits a ROTATED frame."""
    import geopandas as gpd
    import shapely

    poly = shapely.Polygon(
        [
            (500_000, 4_400_000),
            (502_000, 4_400_060),
            (501_960, 4_401_400),
            (499_970, 4_401_350),
        ]
    )
    gpd.GeoDataFrame(geometry=[poly], crs=f"EPSG:{EPSG}").to_file(path)


def _refinement():
    import geopandas as gpd
    import shapely

    return gpd.GeoDataFrame(
        {"refinement_level": [1]},
        geometry=[shapely.box(500_700, 4_400_500, 501_300, 4_400_900)],
        crs=f"EPSG:{EPSG}",
    )


class TestFramePad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hydromt_sfincs import SfincsModel

        from nj_sfincs.model import create_quadtree_frame

        cls.tmp = Path(tempfile.mkdtemp(prefix="frame_pad_"))
        region = cls.tmp / "region.geojson"
        _region(region)
        cls.grids = {}
        for pad in (0, 1):
            sf = SfincsModel(root=str(cls.tmp / f"pad{pad}"), mode="w+")
            create_quadtree_frame(
                sf,
                region={"geom": str(region)},
                res=200,
                rotated=True,
                crs=EPSG,
                refinement_polygons=_refinement(),
                elevation_list=None,
                pad_cells=pad,
            )
            cls.grids[pad] = sf.quadtree_grid
        # hydromt's own call, for the pad-0 identity
        sf = SfincsModel(root=str(cls.tmp / "hydromt"), mode="w+")
        sf.quadtree_grid.create_from_region(
            region={"geom": str(region)},
            res=200,
            rotated=True,
            crs=EPSG,
            refinement_polygons=_refinement(),
        )
        cls.grids["hydromt"] = sf.quadtree_grid

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @staticmethod
    def _attrs(g):
        return {k: g.data.attrs.get(k) for k in ("x0", "y0", "dx", "dy", "rotation")}

    @staticmethod
    def _dims(g):
        return int(g.data.attrs["mmax"]), int(g.data.attrs["nmax"])

    @staticmethod
    def _faces(g):
        xy = g.data.grid.face_coordinates
        lev = np.asarray(g.data["level"].values)
        return {
            (round(float(x), 3), round(float(y), 3), int(lv))
            for (x, y), lv in zip(xy, lev)
        }

    def test_pad0_is_hydromts_frame(self):
        a, b = self.grids[0], self.grids["hydromt"]
        self.assertEqual(self._attrs(a), self._attrs(b))
        self.assertEqual(self._dims(a), self._dims(b))
        self.assertEqual(self._faces(a), self._faces(b))

    def test_rotated(self):
        attrs = self._attrs(self.grids[0])
        self.assertTrue(all(v is not None for v in attrs.values()), attrs)
        self.assertNotAlmostEqual(float(attrs["rotation"]), 0.0)

    def test_pad1_grows_far_side_only(self):
        a, b = self.grids[0], self.grids[1]
        self.assertEqual(self._attrs(a), self._attrs(b))
        (m0, n0), (m1, n1) = self._dims(a), self._dims(b)
        self.assertEqual((m1, n1), (m0 + 1, n0 + 1))

    def test_every_unpadded_face_kept(self):
        f0, f1 = self._faces(self.grids[0]), self._faces(self.grids[1])
        self.assertLessEqual(f0, f1)
        self.assertGreater(len(f1), len(f0))
        self.assertTrue(any(lv == 1 for _, _, lv in f0))

    def test_negative_pad_refused(self):
        from nj_sfincs.model import create_quadtree_frame

        with self.assertRaises(ValueError):
            create_quadtree_frame(None, {}, 200, True, EPSG, None, None, pad_cells=-1)


if __name__ == "__main__":
    unittest.main()
