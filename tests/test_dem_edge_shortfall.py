# -*- coding: utf-8 -*-

"""
Tests for viewshed.dem_edge_shortfall() and what is built on it -
measuring where an analysis was cut short by the edge of its DEM, so
the tools can say so.

The cut is deliberate and old (see viewshed._analysis_extent()): no
coverage is ever invented past the data. What was missing until
2026-11-04 was any word that it had happened. A viewshed that stops
in a straight line along a tile boundary looks finished.

Military Cartography Tools
"""

import os

from qgis.core import (
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsRasterLayer,
)

from .qgis_test_case import build_synthetic_ridge_dem, QgisTestCase

from MilitaryCartographyTools.terrain.sensor_coverage import (
    build_sensor_points_layer,
    level_by_key,
    sensors_cut_off_by_dem_edge,
)
from MilitaryCartographyTools.terrain.viewshed import (
    dem_edge_shortfall,
    describe_dem_edge_shortfall,
    EDGE_SHORTFALL_TOLERANCE_FRACTION,
)


LOW = level_by_key("low")

# 200 x 200 pixels of 0.0001 degrees: about 2.2 km a side, the
# observer never more than ~1.1 km from an edge.
SIZE = 200
PIXEL = 0.0001


class _FlatDemTestCase(QgisTestCase):

    def setUp(self):

        super().setUp()

        self._dem_path = build_synthetic_ridge_dem(
            width=SIZE,
            height=SIZE,
            pixel_size=PIXEL,
            ridge_height=0.0
        )

        self.dem = QgsRasterLayer(self._dem_path, "flat")


    def tearDown(self):

        self.dem = None

        try:
            os.remove(self._dem_path)
        except OSError:
            pass

        super().tearDown()


    def at(self, x_fraction, y_fraction=0.5):

        extent = self.dem.extent()

        return QgsPointXY(
            extent.xMinimum() + extent.width() * x_fraction,
            extent.yMinimum() + extent.height() * y_fraction
        )


class TestDemEdgeShortfall(_FlatDemTestCase):

    def test_a_range_wholly_inside_the_dem_is_not_cut(self):

        self.assertEqual(
            dem_edge_shortfall(self.dem, self.at(0.5), 500.0),
            []
        )


    def test_a_range_past_one_edge_names_that_side_and_how_far(self):

        # 10 pixels in from the east edge is ~111 m of ground, so a
        # 1 km range falls ~889 m short on that side and no other.
        shortfall = dem_edge_shortfall(self.dem, self.at(0.95), 1000.0)

        self.assertEqual([side for side, _ in shortfall], ["east"])
        self.assertAlmostEqual(shortfall[0][1], 889.0, delta=5.0)


    def test_a_corner_names_both_sides_in_compass_order(self):

        shortfall = dem_edge_shortfall(
            self.dem, self.at(0.95, 0.95), 1000.0
        )

        self.assertEqual(
            [side for side, _ in shortfall],
            ["north", "east"]
        )


    def test_a_range_bigger_than_the_whole_dem_names_every_side(self):

        shortfall = dem_edge_shortfall(self.dem, self.at(0.5), 30000.0)

        self.assertEqual(
            [side for side, _ in shortfall],
            ["north", "east", "south", "west"]
        )


    def test_an_overrun_too_small_to_see_is_not_reported(self):

        """
        A warning that fires on a 5 m overrun of a 1 km range teaches
        people to ignore the warning.
        """

        # ~1113 m of ground to the east from the centre.
        available = 100 * PIXEL * 111320.0 * 0.9985

        barely_over = available / (
            1.0 - EDGE_SHORTFALL_TOLERANCE_FRACTION / 2.0
        )

        self.assertEqual(
            dem_edge_shortfall(self.dem, self.at(0.5), barely_over),
            []
        )


    def test_only_the_range_counts_not_the_clip_boxs_margin(self):

        """
        The DEM is clipped to a box 10% wider than the range, as
        working room. A range that fits while only that margin
        overhangs has lost nothing and must not be reported.
        """

        # ~1113 m available each way; 1050 m fits, its 1155 m padded
        # box does not.
        self.assertEqual(
            dem_edge_shortfall(self.dem, self.at(0.5), 1050.0),
            []
        )


    def test_an_observer_outside_the_dem_is_someone_elses_message(self):

        extent = self.dem.extent()

        outside = QgsPointXY(
            extent.xMaximum() + 0.01,
            extent.center().y()
        )

        self.assertEqual(
            dem_edge_shortfall(self.dem, outside, 1000.0),
            []
        )


class TestDescribeDemEdgeShortfall(QgisTestCase):

    def test_nothing_cut_is_an_empty_string(self):

        self.assertEqual(describe_dem_edge_shortfall([]), "")


    def test_one_side(self):

        self.assertEqual(
            describe_dem_edge_shortfall([("north", 12400.0)]),
            "to the north by 12.4 km"
        )


    def test_two_sides_are_joined_with_and(self):

        self.assertEqual(
            describe_dem_edge_shortfall(
                [("north", 12400.0), ("east", 3100.0)]
            ),
            "to the north by 12.4 km and to the east by 3.1 km"
        )


    def test_three_sides_read_as_a_list(self):

        self.assertEqual(
            describe_dem_edge_shortfall(
                [("north", 1000.0), ("east", 2000.0), ("south", 3000.0)]
            ),
            "to the north by 1.0 km, to the east by 2.0 km "
            "and to the south by 3.0 km"
        )


class TestSensorsCutOffByDemEdge(_FlatDemTestCase):

    def setUp(self):

        super().setUp()

        self.points = build_sensor_points_layer(LOW)


    def tearDown(self):

        self.points = None

        super().tearDown()


    def _add(self, lonlat, max_distance, designation):

        feature = QgsFeature(self.points.fields())

        feature.setGeometry(QgsGeometry.fromPointXY(lonlat))

        feature["sensor_height"] = 5.0
        feature["detection_height"] = 1000.0
        feature["max_distance"] = max_distance
        feature["unique_designation"] = designation
        feature["affiliation"] = "friend"

        self.points.dataProvider().addFeatures([feature])


    def test_only_the_sensors_that_reach_past_the_edge_are_listed(self):

        self._add(self.at(0.5), 500.0, "INSIDE")
        self._add(self.at(0.95), 1000.0, "EDGE")

        cut_off = sensors_cut_off_by_dem_edge(self.dem, self.points, LOW)

        self.assertEqual([name for name, _ in cut_off], ["EDGE"])
        self.assertEqual([side for side, _ in cut_off[0][1]], ["east"])


    def test_a_laydown_wholly_inside_lists_nobody(self):

        self._add(self.at(0.5), 500.0, "A")
        self._add(self.at(0.45), 400.0, "B")

        self.assertEqual(
            sensors_cut_off_by_dem_edge(self.dem, self.points, LOW),
            []
        )


    def test_a_sensor_off_the_dem_altogether_is_not_listed(self):

        """
        It draws no coverage at all, which is a different condition
        from coverage that was cut short.
        """

        extent = self.dem.extent()

        self._add(
            QgsPointXY(extent.xMaximum() + 0.01, extent.center().y()),
            1000.0,
            "ELSEWHERE"
        )

        self.assertEqual(
            sensors_cut_off_by_dem_edge(self.dem, self.points, LOW),
            []
        )
