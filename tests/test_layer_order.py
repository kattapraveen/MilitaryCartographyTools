# -*- coding: utf-8 -*-

"""
Tests for terrain/_layer_order.py - where a new terrain layer lands
in the Layers panel, relative to the terrain layers already there.

The defect this file exists for, reported 2026-11-04: Contours and
Hypsometric Tint both inserted at the bottom of the tree, so whichever
was generated second went underneath the first. Generate the tint and
then the contours and the lines sit beneath an opaque full-coverage
raster - nothing drawn, no error, nothing to see.

Military Cartography Tools
"""

from qgis.core import (
    QgsProject,
    QgsVectorLayer,
)

from .qgis_test_case import QgisTestCase

from MilitaryCartographyTools.terrain._layer_order import (
    BOTTOM,
    insert_in_stack,
    rank_of,
    TOP,
)


class _StackTestCase(QgisTestCase):

    """
    Memory layers are enough here: nothing in _layer_order.py looks at
    anything but a layer's name and the tree it is being put into.
    """

    def setUp(self):

        super().setUp()

        self.project = QgsProject.instance()
        self.project.removeAllMapLayers()
        self.project.layerTreeRoot().removeAllChildren()


    def tearDown(self):

        self.project.removeAllMapLayers()
        self.project.layerTreeRoot().removeAllChildren()

        super().tearDown()


    def make(self, name, kind="Point"):

        layer = QgsVectorLayer(f"{kind}?crs=EPSG:4326", name, "memory")
        self.assertTrue(layer.isValid())

        self.project.addMapLayer(layer, False)

        return layer


    def place(self, name, fallback=TOP, kind="Point"):

        layer = self.make(name, kind)
        insert_in_stack(self.project, layer, fallback=fallback)

        return layer


    def order(self):

        """Layer names top to bottom, as the panel shows them."""

        return [
            node.layer().name()
            for node in self.project.layerTreeRoot().findLayers()
            if node.layer() is not None
        ]


class TestRankOf(_StackTestCase):

    def test_every_terrain_layer_has_a_rank(self):

        for name in (
            "Line of Sight",
            "Viewshed",
            "Tanaka Contours",
            "Contours",
            "Combined Hillshade",
            "Hypsometric Tint",
        ):
            self.assertIsNotNone(rank_of(name), name)


    def test_the_sensor_layers_match_on_their_prefix(self):

        self.assertIsNotNone(rank_of("Sensor Points - Low"))
        self.assertIsNotNone(rank_of("Sensor Coverage - Low"))


    def test_sensor_points_outrank_their_own_coverage(self):

        self.assertLess(
            rank_of("Sensor Points - Low"),
            rank_of("Sensor Coverage - Low")
        )


    def test_contours_is_not_matched_by_tanaka_contours(self):

        """
        "Tanaka Contours" ends with "Contours". They are different
        layers that belong in different places, so the exact name has
        to win over any prefix or suffix matching.
        """

        self.assertNotEqual(
            rank_of("Contours"),
            rank_of("Tanaka Contours")
        )


    def test_anything_else_has_no_rank(self):

        for name in ("UTM Grid", "Land Units", "my dem", "Contours old"):
            self.assertIsNone(rank_of(name), name)


    def test_the_stack_reads_the_way_the_guide_describes_it(self):

        ordered = [
            "Sensor Points - Low",
            "Line of Sight",
            "Tanaka Contours",
            "Contours",
            "Combined Hillshade",
            "Hypsometric Tint",
        ]

        ranks = [rank_of(name) for name in ordered]

        self.assertEqual(ranks, sorted(ranks))


class TestTheReportedDefect(_StackTestCase):

    def test_contours_generated_after_a_tint_are_above_it(self):

        """
        The reported case, and the reason this module exists. Both
        used to insert at the bottom, so the contours went under the
        tint and drew nothing.
        """

        self.place("Hypsometric Tint", fallback=BOTTOM)
        self.place("Contours", fallback=BOTTOM, kind="LineString")

        self.assertEqual(self.order(), ["Contours", "Hypsometric Tint"])


    def test_a_tint_generated_after_contours_is_below_them(self):

        self.place("Contours", fallback=BOTTOM, kind="LineString")
        self.place("Hypsometric Tint", fallback=BOTTOM)

        self.assertEqual(self.order(), ["Contours", "Hypsometric Tint"])


    def test_the_order_generated_in_no_longer_decides_the_result(self):

        """
        The property worth having, stated directly: six terrain layers
        in two different generation orders must give the same panel.
        """

        names = [
            ("Hypsometric Tint", BOTTOM, "Point"),
            ("Combined Hillshade", BOTTOM, "Point"),
            ("Contours", BOTTOM, "LineString"),
            ("Tanaka Contours", TOP, "LineString"),
            ("Viewshed", TOP, "Polygon"),
        ]

        for name, fallback, kind in names:
            self.place(name, fallback=fallback, kind=kind)

        forwards = self.order()

        self.project.removeAllMapLayers()
        self.project.layerTreeRoot().removeAllChildren()

        for name, fallback, kind in reversed(names):
            self.place(name, fallback=fallback, kind=kind)

        self.assertEqual(forwards, self.order())


class TestPlacement(_StackTestCase):

    def test_a_lone_layer_falls_back_to_the_bottom(self):

        self.place("Grid", kind="Point")       # not a terrain layer
        self.place("Hypsometric Tint", fallback=BOTTOM)

        self.assertEqual(self.order(), ["Grid", "Hypsometric Tint"])


    def test_a_lone_layer_falls_back_to_the_top(self):

        self.place("Grid", kind="Point")
        self.place("Viewshed", fallback=TOP, kind="Polygon")

        self.assertEqual(self.order(), ["Viewshed", "Grid"])


    def test_a_non_terrain_layer_is_never_placed_against(self):

        """
        The stack orders the terrain layers against each other and
        leaves everything else alone - grids and symbology have their
        own placement.
        """

        self.place("UTM Grid", kind="Point")
        self.place("Land Units", kind="Point")
        self.place("Contours", fallback=BOTTOM, kind="LineString")

        self.assertEqual(
            self.order(),
            ["Land Units", "UTM Grid", "Contours"]
        )


    def test_a_hillshade_lands_directly_above_a_tint(self):

        """
        Its Overlay blend only combines with the tint if it is in
        front of it. This used to be special-cased in
        hillshade_combination.py and now falls out of the stack.
        """

        self.place("Hypsometric Tint", fallback=BOTTOM)
        self.place("Combined Hillshade", fallback=BOTTOM)

        self.assertEqual(
            self.order(),
            ["Combined Hillshade", "Hypsometric Tint"]
        )


    def test_a_hillshade_with_no_tint_falls_to_the_bottom(self):

        self.place("Grid", kind="Point")
        self.place("Combined Hillshade", fallback=BOTTOM)

        self.assertEqual(self.order(), ["Grid", "Combined Hillshade"])


    def test_a_layer_goes_above_the_base_it_is_read_against(self):

        """
        With terrain layers on both sides, a new layer goes on top of
        the base it is meant to be read against rather than under it.
        """

        self.place("Viewshed", fallback=TOP, kind="Polygon")
        self.place("Hypsometric Tint", fallback=BOTTOM)
        self.place("Contours", fallback=BOTTOM, kind="LineString")

        self.assertEqual(
            self.order(),
            ["Viewshed", "Contours", "Hypsometric Tint"]
        )


    def test_tanaka_goes_between_the_analysis_layers_and_contours(self):

        self.place("Viewshed", fallback=TOP, kind="Polygon")
        self.place("Contours", fallback=BOTTOM, kind="LineString")
        self.place("Tanaka Contours", fallback=TOP, kind="LineString")

        self.assertEqual(
            self.order(),
            ["Viewshed", "Tanaka Contours", "Contours"]
        )


    def test_analysis_layers_do_not_place_each_other(self):

        """
        They share a rank, so the newest simply goes on top - which is
        what all three did before the stack existed.
        """

        self.place("Hypsometric Tint", fallback=BOTTOM)
        self.place("Line of Sight", fallback=TOP, kind="LineString")
        self.place("Viewshed", fallback=TOP, kind="Polygon")

        self.assertEqual(
            self.order(),
            ["Viewshed", "Line of Sight", "Hypsometric Tint"]
        )


    def test_sensor_points_stay_above_their_coverage(self):

        self.place("Sensor Coverage - Low", fallback=TOP, kind="LineString")
        self.place("Sensor Points - Low", fallback=TOP)

        self.assertEqual(
            self.order(),
            ["Sensor Points - Low", "Sensor Coverage - Low"]
        )


class TestRolesStillHoldAgainstTheRestOfTheProject(_StackTestCase):

    """
    The stack orders terrain layers against EACH OTHER. It must not
    undo the role placement it was built on: a full-coverage raster
    still belongs at the foot of the panel, under the grids and the
    symbology, and an analysis overlay still belongs at the head.

    Found in review 2026-12-20. The first rule put a new layer
    directly below the last terrain layer that outranked it - and a
    lone Viewshed sits at index 0, so a tint generated after it
    landed at index 1, above everything the user had.
    """

    def test_a_tint_after_a_viewshed_still_goes_under_the_grids(self):

        self.place("Viewshed", fallback=TOP, kind="Polygon")
        self.place("UTM Grid", kind="Polygon")       # TOP: under Viewshed
        self.place("Land Units", kind="Point")

        self.assertEqual(
            self.order(), ["Land Units", "UTM Grid", "Viewshed"]
        )

        # Rearranged the way a user would have it: overlay first,
        # then their own layers.
        root = self.project.layerTreeRoot()
        viewshed = root.findLayers()[2]
        clone = viewshed.clone()
        root.insertChildNode(0, clone)
        root.removeChildNode(viewshed)

        self.assertEqual(
            self.order(), ["Viewshed", "Land Units", "UTM Grid"]
        )

        self.place("Hypsometric Tint", fallback=BOTTOM)

        self.assertEqual(
            self.order(),
            ["Viewshed", "Land Units", "UTM Grid", "Hypsometric Tint"]
        )


    def test_a_hillshade_after_contours_still_goes_under_the_grids(self):

        self.place("UTM Grid", kind="Polygon")
        self.place("Contours", fallback=BOTTOM, kind="LineString")

        self.assertEqual(self.order(), ["UTM Grid", "Contours"])

        self.place("Combined Hillshade", fallback=BOTTOM)

        self.assertEqual(
            self.order(), ["UTM Grid", "Contours", "Combined Hillshade"]
        )


    def test_tanaka_after_a_tint_still_goes_over_the_grids(self):

        """
        The other direction. Tanaka is an overlay; with only a tint
        below it in the stack, it belongs at the head of the panel
        where it always went, not tucked directly on the tint under
        the user's grids.
        """

        self.place("Hypsometric Tint", fallback=BOTTOM)
        self.place("UTM Grid", kind="Polygon")

        self.assertEqual(self.order(), ["UTM Grid", "Hypsometric Tint"])

        self.place("Tanaka Contours", fallback=TOP, kind="LineString")

        self.assertEqual(
            self.order(),
            ["Tanaka Contours", "UTM Grid", "Hypsometric Tint"]
        )


    def test_the_whole_stack_with_a_grid_in_it_is_order_independent(self):

        """
        The order-independence property again, with a non-terrain
        layer in the tree - which is where the first rule broke.
        """

        names = [
            ("Hypsometric Tint", BOTTOM, "Point"),
            ("Combined Hillshade", BOTTOM, "Point"),
            ("Contours", BOTTOM, "LineString"),
            ("Tanaka Contours", TOP, "LineString"),
            ("Viewshed", TOP, "Polygon"),
        ]

        def build(sequence):

            self.project.removeAllMapLayers()
            self.project.layerTreeRoot().removeAllChildren()

            self.place("UTM Grid", kind="Polygon")

            for name, fallback, kind in sequence:
                self.place(name, fallback=fallback, kind=kind)

            return self.order()

        expected = [
            "Viewshed", "Tanaka Contours", "UTM Grid",
            "Contours", "Combined Hillshade", "Hypsometric Tint",
        ]

        self.assertEqual(build(names), expected)
        self.assertEqual(build(list(reversed(names))), expected)


class TestPlacementInsideAGroup(_StackTestCase):

    def test_a_layer_follows_its_neighbour_into_a_group(self):

        """
        A layer is placed beside its neighbour wherever the user has
        put it, including inside a group. This is what let the
        hillshade special case be deleted rather than reimplemented.
        """

        root = self.project.layerTreeRoot()
        group = root.addGroup("Terrain")

        tint = self.make("Hypsometric Tint")
        group.addLayer(tint)

        hillshade = self.make("Combined Hillshade")
        insert_in_stack(self.project, hillshade, fallback=BOTTOM)

        names = [node.layer().name() for node in group.findLayers()]

        self.assertEqual(
            names,
            ["Combined Hillshade", "Hypsometric Tint"]
        )
