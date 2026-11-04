# -*- coding: utf-8 -*-

"""
Tests for terrain/contours.py - plain contour lines with the usual
topographic styling.

Deliberately not Tanaka Contours: this tool emits one feature per
contour line and never splits or samples, which is what makes it
usable at small scale. See the module's own docstring.

Military Cartography Tools
"""

import os
import re

from unittest.mock import patch

from qgis.core import (
    QgsExpression,
    QgsFeatureRequest,
    QgsRasterLayer,
    QgsRuleBasedLabeling,
    QgsRuleBasedRenderer,
)

from .qgis_test_case import build_synthetic_cone_dem, QgisTestCase

from MilitaryCartographyTools.terrain import contours
from MilitaryCartographyTools.terrain.contours import (
    DEFAULT_COLOUR,
    DEFAULT_INDEX_EVERY,
    DEFAULT_INTERVAL,
    INDEX_SYMBOL_LAYER_ID,
    INTERMEDIATE_SYMBOL_LAYER_ID,
    OUTPUT_LAYER_NAME,
    _index_filter,
    generate_contours,
    round_up_nicely,
    suggested_interval,
)


class TestSuggestedInterval(QgisTestCase):

    """
    The suggestion follows published sheet practice, NOT the 0.4 mm
    legibility rule. That rule gives a floor of about 1 m at 1:50,000
    on moderate ground - far finer than anything anyone draws, and
    finer than SRTM's own vertical error can support. See
    _INTERVAL_BY_SCALE's own comment.
    """

    def test_it_matches_what_sheets_at_those_scales_actually_use(self):

        for scale, expected in (
            (25_000, 10.0),
            (50_000, 20.0),
            (250_000, 50.0),
            (1_000_000, 200.0),
        ):

            with self.subTest(scale=scale):
                self.assertEqual(suggested_interval(scale), expected)


    def test_a_scale_inside_a_band_takes_that_bands_interval(self):

        # 1:40,000 is inside the 1:50,000 band.
        self.assertEqual(suggested_interval(40_000), 20.0)


    def test_beyond_the_table_it_keeps_the_small_scale_ratio(self):

        # 1:5,000,000 / 5,000 = 1,000 m.
        self.assertEqual(suggested_interval(5_000_000), 1000.0)


    def test_a_nonsense_scale_gives_the_plain_default(self):

        for scale in (0, -1):

            with self.subTest(scale=scale):
                self.assertEqual(suggested_interval(scale), DEFAULT_INTERVAL)


    def test_it_never_suggests_something_finer_than_srtm_supports(self):

        """
        SRTM's vertical error is around +/-10 m, so a sub-10 m
        interval contours the noise. The finest band is 5 m, for
        1:10,000 work where the DEM would not be SRTM anyway.
        """

        self.assertGreaterEqual(suggested_interval(50_000), 10.0)


class TestRoundUpNicely(QgisTestCase):

    def test_rounds_up_to_one_two_or_five_times_a_power_of_ten(self):

        for value, expected in (
            (183.47, 200),
            (51.0, 100),
            (20.0, 20),
            (1234.0, 2000),
        ):

            with self.subTest(value=value):
                self.assertEqual(round_up_nicely(value), expected)


    def test_zero_and_negative_give_zero(self):

        self.assertEqual(round_up_nicely(0), 0)
        self.assertEqual(round_up_nicely(-3), 0)


class TestIndexFilter(QgisTestCase):

    """
    ELEV is a double written by gdal:contour, so an exact `% == 0` is
    a coin toss: 1500.0 % 500 can land on 499.99999999 as easily as
    on 0. The filter compares against a tolerance instead, and this
    is the regression test for that.
    """

    def _matches(self, elevation, interval, index_every):

        expression = QgsExpression(
            _index_filter(interval, index_every).replace(
                '"ELEV"', str(elevation)
            )
        )

        return bool(expression.evaluate())


    def test_a_multiple_of_the_index_interval_is_an_index_contour(self):

        for elevation in (0.0, 250.0, 500.0, 1000.0, 1500.0, 2500.0):

            with self.subTest(elevation=elevation):
                self.assertTrue(self._matches(elevation, 50.0, 5))


    def test_a_line_between_index_contours_is_not_one(self):

        for elevation in (50.0, 100.0, 150.0, 200.0, 1450.0):

            with self.subTest(elevation=elevation):
                self.assertFalse(self._matches(elevation, 50.0, 5))


    def test_floating_point_drift_still_counts_as_an_index_contour(self):

        """The whole reason the comparison is tolerant."""

        self.assertTrue(self._matches(1500.0000000001, 50.0, 5))
        self.assertTrue(self._matches(1499.9999999999, 50.0, 5))


    def test_negative_elevations_work_too(self):

        self.assertTrue(self._matches(-500.0, 50.0, 5))
        self.assertFalse(self._matches(-475.0, 50.0, 5))


class TestGenerateContours(QgisTestCase):

    def setUp(self):

        super().setUp()

        self._dem_path = build_synthetic_cone_dem(
            width=120,
            height=120,
            pixel_size=0.00035,
            peak_elevation=1200.0,
            slope_per_pixel=8.0
        )

        self.dem = QgsRasterLayer(self._dem_path, "cone")


    def tearDown(self):

        try:
            os.remove(self._dem_path)
        except OSError:
            pass

        super().tearDown()


    def _generate(self, **kwargs):

        return generate_contours(
            self.dem,
            self.dem.extent(),
            self.dem.crs(),
            **kwargs
        )


    def test_it_produces_a_named_valid_layer_with_contours_in_it(self):

        layer = self._generate(interval=50.0)

        self.assertTrue(layer.isValid())
        self.assertEqual(layer.name(), OUTPUT_LAYER_NAME)
        self.assertGreater(layer.featureCount(), 0)


    def test_every_contour_is_a_multiple_of_the_interval(self):

        layer = self._generate(interval=50.0)

        for feature in layer.getFeatures():

            with self.subTest(elevation=feature["ELEV"]):
                self.assertAlmostEqual(feature["ELEV"] % 50.0, 0.0, places=6)


    def test_it_styles_index_and_intermediate_contours_differently(self):

        layer = self._generate(interval=50.0)

        renderer = layer.renderer()

        self.assertIsInstance(renderer, QgsRuleBasedRenderer)

        rules = renderer.rootRule().children()

        self.assertEqual(
            [rule.label() for rule in rules],
            ["Index contour", "Intermediate contour"]
        )

        index_width = rules[0].symbol().symbolLayer(0).width()
        intermediate_width = rules[1].symbol().symbolLayer(0).width()

        self.assertGreater(index_width, intermediate_width)


    def test_the_symbol_layers_carry_the_ids_the_label_mask_needs(self):

        """
        A text mask references a symbol layer by id, so these cannot
        be left to QGIS's generated ones.
        """

        # The layer MUST be held in a local. Calling .renderer() on a
        # temporary gives "RuntimeError: wrapped C/C++ object of type
        # QgsRuleBasedRenderer has been deleted" - the layer is
        # collected and takes the renderer with it.
        layer = self._generate(interval=50.0)

        rules = layer.renderer().rootRule().children()

        self.assertEqual(
            rules[0].symbol().symbolLayer(0).id(),
            INDEX_SYMBOL_LAYER_ID
        )
        self.assertEqual(
            rules[1].symbol().symbolLayer(0).id(),
            INTERMEDIATE_SYMBOL_LAYER_ID
        )


    def test_only_the_index_contours_are_labelled(self):

        """
        On a real sheet only the index lines carry their height.
        Labelling every line at a 20 m interval buries the map.
        """

        layer = self._generate(interval=50.0, index_every=5)

        labeling = layer.labeling()

        self.assertIsInstance(labeling, QgsRuleBasedLabeling)
        self.assertTrue(layer.labelsEnabled())

        rules = labeling.rootRule().children()

        self.assertEqual(len(rules), 1)
        self.assertEqual(
            rules[0].filterExpression(),
            _index_filter(50.0, 5)
        )


    def test_the_label_cuts_a_gap_in_the_line_rather_than_sitting_on_it(self):

        layer = self._generate(interval=50.0)

        # Every step held in its own local. Chaining
        # settings.format().mask() SEGFAULTS: format() hands back a
        # temporary QgsTextFormat, mask() returns a reference into it,
        # and the temporary is collected before maskedSymbolLayers()
        # reads from it. Confirmed by crash, 2026-10-26.
        labeling = layer.labeling()
        rule = labeling.rootRule().children()[0]
        settings = rule.settings()
        text_format = settings.format()
        mask = text_format.mask()

        self.assertTrue(mask.enabled())
        self.assertGreater(mask.size(), 0)

        # symbolLayerIdV2() gives the plain string that was set;
        # symbolLayerId() returns a QgsSymbolLayerId, which is not
        # even hashable.
        masked = {
            reference.symbolLayerIdV2()
            for reference in mask.maskedSymbolLayers()
        }

        self.assertIn(INDEX_SYMBOL_LAYER_ID, masked)


    def test_the_label_has_no_thousands_separator(self):

        """
        A contour labelled "1,000" is not how any sheet draws it.
        """

        layer = self._generate(interval=50.0)

        settings = layer.labeling().rootRule().children()[0].settings()

        self.assertNotIn("format_number", settings.fieldName)
        self.assertIn("to_string", settings.fieldName)


    def test_the_colour_reaches_both_rules_and_the_label(self):

        layer = self._generate(interval=50.0, colour="#112233")

        rules = layer.renderer().rootRule().children()

        for rule in rules:

            with self.subTest(rule=rule.label()):
                self.assertEqual(
                    rule.symbol().color().name(),
                    "#112233"
                )

        labeling = layer.labeling()
        rule = labeling.rootRule().children()[0]
        settings = rule.settings()
        text_format = settings.format()

        self.assertEqual(text_format.color().name(), "#112233")


    def test_the_default_colour_is_the_topographic_brown(self):

        layer = self._generate(interval=50.0)

        self.assertEqual(
            layer.renderer().rootRule().children()[0].symbol().color().name(),
            DEFAULT_COLOUR
        )


    def test_index_every_changes_which_lines_are_index_contours(self):

        layer = self._generate(interval=50.0, index_every=2)

        index = [
            feature["ELEV"]
            for feature in layer.getFeatures(
                QgsFeatureRequest(QgsExpression(_index_filter(50.0, 2)))
            )
        ]

        self.assertTrue(index)

        for elevation in index:

            with self.subTest(elevation=elevation):
                self.assertAlmostEqual(elevation % 100.0, 0.0, places=6)


    def test_a_nonpositive_interval_is_refused(self):

        for interval in (0.0, -10.0):

            with self.subTest(interval=interval):

                with self.assertRaises(ValueError):
                    self._generate(interval=interval)


    def test_index_every_below_one_is_refused(self):

        with self.assertRaises(ValueError):
            self._generate(interval=50.0, index_every=0)


    def test_there_is_no_pixel_limit_on_this_tool(self):

        """
        Deliberately so, and the regression test for a real mistake.

        The first version imported Tanaka Contours' own
        MAX_DEM_PIXELS, which gated the exact capability this tool
        exists to provide: gdal:contour handled the whole of Tanzania
        (2,376,271,908 pixels, 40,668 x 58,431) at a 250 m interval
        perfectly well, while this tool refused a far smaller area.
        Tanaka's limit exists because Tanaka splits every contour and
        samples the DEM twice per segment; this tool does neither.
        """

        self.assertFalse(hasattr(contours, "MAX_DEM_PIXELS"))


    def test_too_many_contour_lines_is_refused_with_a_way_out(self):

        """
        What actually costs here is the number of lines QGIS has to
        draw and label, checked after contouring where it is exact.
        """

        with patch.object(contours, "MAX_CONTOUR_FEATURES", 5):

            with self.assertRaises(ValueError) as raised:
                self._generate(interval=50.0)

        message = str(raised.exception)

        self.assertIn("contour lines", message)
        self.assertIn("interval", message)


    def test_the_refusal_suggests_a_coarser_interval(self):

        with patch.object(contours, "MAX_CONTOUR_FEATURES", 5):

            with self.assertRaises(ValueError) as raised:
                self._generate(interval=50.0)

        suggested = re.search(r"to about ([0-9.]+) m", str(raised.exception))

        self.assertIsNotNone(suggested)
        self.assertGreater(float(suggested.group(1)), 50.0)


    def test_the_defaults_are_usable_on_their_own(self):

        layer = self._generate()

        self.assertTrue(layer.isValid())
        self.assertGreater(layer.featureCount(), 0)
        self.assertEqual(
            layer.labeling().rootRule().children()[0].filterExpression(),
            _index_filter(DEFAULT_INTERVAL, DEFAULT_INDEX_EVERY)
        )


    def test_the_layer_comes_back_in_the_dems_own_crs(self):

        """
        Not in the UTM zone the contouring ran in.

        A layer handed back in a far-off zone has to be reprojected by
        the project on every draw. On 2026-11-03 a project whose own
        CRS was EPSG:4326 showed a blank canvas over 14,623 perfectly
        good contours, because its transform into that zone returned
        its input unchanged and the canvas then asked for features in
        a box a few metres across. In the DEM's own CRS there is no
        transform to go wrong.
        """

        layer = self._generate(interval=50.0)

        self.assertEqual(layer.crs().authid(), self.dem.crs().authid())


    def test_the_contouring_still_runs_in_a_projected_crs(self):

        """
        The negative control for the test above. Coming back in the
        DEM's CRS must not mean the contouring HAPPENED there - a
        geographic CRS would make gdal:contour's metre interval
        meaningless.
        """

        seen = []
        real_clip = contours.clip_and_reproject_dem

        def recording(*args, **kwargs):
            clipped = real_clip(*args, **kwargs)
            seen.append(
                (clipped.crs().authid(), clipped.crs().isGeographic())
            )
            return clipped

        with patch.object(contours, "clip_and_reproject_dem", recording):
            layer = self._generate(interval=50.0)

        self.assertEqual(len(seen), 1)

        authid, contoured_in_degrees = seen[0]

        # A UTM zone: 326xx north of the equator, 327xx south of it.
        # The synthetic cone sits in the SOUTHERN hemisphere, so
        # testing for 326 alone fails - as it did on first run.
        self.assertRegex(authid, r"^EPSG:32[67]\d\d$")

        # The point of the test: metres, not degrees.
        self.assertFalse(contoured_in_degrees)

        self.assertNotEqual(authid, layer.crs().authid())


    def test_the_label_mask_names_the_layer_that_is_returned(self):

        """
        The mask references its symbol layers by LAYER id, so styling
        has to happen after the reprojection. Styling first would
        leave every reference naming a layer the caller never
        receives, and no gap would be cut for the label to sit in.
        """

        layer = self._generate(interval=50.0)

        # Each step in its own local - see
        # test_the_label_cuts_a_gap_in_the_line_rather_than_sitting_on_it
        # for the segfault that chaining these causes.
        labeling = layer.labeling()
        rule = labeling.rootRule().children()[0]
        settings = rule.settings()
        text_format = settings.format()
        mask = text_format.mask()

        layer_ids = {
            reference.layerId()
            for reference in mask.maskedSymbolLayers()
        }

        self.assertEqual(layer_ids, {layer.id()})


    def test_a_canvas_rect_finds_every_feature(self):

        """
        The symptom itself: a project asks the layer for the features
        inside the visible rectangle and gets none of them.
        """

        layer = self._generate(interval=50.0)

        found = len(list(layer.getFeatures(
            QgsFeatureRequest().setFilterRect(layer.extent())
        )))

        self.assertEqual(found, layer.featureCount())


    def test_a_dem_already_in_the_contouring_crs_is_not_reprojected(self):

        """
        The common map-sheet case, where the DEM is already in the
        zone the clip would warp it to. Nothing should be paid for it.
        """

        layer = self._generate(interval=50.0)

        with patch.object(contours, "processing") as fake_processing:

            unchanged = contours._back_to_source_crs(layer, layer.crs())

        self.assertIs(unchanged, layer)
        fake_processing.run.assert_not_called()
