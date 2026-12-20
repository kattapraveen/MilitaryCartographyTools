# -*- coding: utf-8 -*-

"""
Tests for terrain/sensor_coverage_manager.py and
terrain/sensor_coverage_dialog.py - the setup dialog that creates the
sensor points layers, and the manager that keeps each level's coverage
in step with them.

Military Cartography Tools
"""

import os

from qgis.core import (
    QgsFeature,
    QgsGeometry,
    QgsPointXY,
    QgsProject,
    QgsRasterLayer,
    QgsSymbolLayer,
)

from .qgis_test_case import build_synthetic_ridge_dem, QgisTestCase

from MilitaryCartographyTools.terrain.sensor_coverage import (
    build_sensor_points_layer,
    color_for,
    coverage_layer_name,
    DEFAULT_MAX_DISTANCE_M,
    dem_layer_for,
    level_by_key,
    points_layer_name,
    set_dem_layer,
)

from MilitaryCartographyTools.terrain.sensor_coverage_dialog import (
    apply_dialog_values,
)

from MilitaryCartographyTools.terrain.sensor_coverage_manager import (
    SensorCoverageManager,
)


def covered_area(layer):

    """
    How much ground a coverage layer encloses.

    Coverage is a LINE layer of per-sensor perimeter arcs now, so area
    has to be recovered by closing those arcs back into polygons -
    `.area()` on a line is simply zero. Perimeter LENGTH is deliberately
    not used as a proxy: a large smooth shape can have a shorter
    perimeter than a small ragged one, which would make the nesting and
    "covers more ground" assertions meaningless.
    """

    polygons = QgsGeometry.polygonize(
        [feature.geometry() for feature in layer.getFeatures()]
    )

    if polygons is None or polygons.isEmpty():
        return 0.0

    return polygons.area()


LOW = level_by_key("low")
MEDIUM = level_by_key("medium")


class FakeMessageBar:

    def __init__(self):

        self.warnings = []
        self.messages = []


    def pushWarning(self, title, message):

        self.warnings.append((title, message))


    def pushMessage(self, title, message, level=None, duration=None):

        self.messages.append((title, message))


class FakeIface:

    def __init__(self):

        self._message_bar = FakeMessageBar()


    def messageBar(self):

        return self._message_bar


class SensorCoverageTestCase(QgisTestCase):

    def setUp(self):

        super().setUp()

        self.iface = FakeIface()
        self.manager = SensorCoverageManager(self.iface)

        self._dem_path = build_synthetic_ridge_dem(
            width=60,
            height=60,
            ridge_height=0.0
        )

        self.dem_layer = QgsRasterLayer(
            self._dem_path,
            "test_dem"
        )

        QgsProject.instance().addMapLayer(self.dem_layer)


    def tearDown(self):

        try:
            os.remove(self._dem_path)
        except OSError:
            pass


    def _lonlat_at(self, x_fraction, y_fraction=0.5):

        extent = self.dem_layer.extent()

        return QgsPointXY(
            extent.xMinimum() + extent.width() * x_fraction,
            extent.yMinimum() + extent.height() * y_fraction
        )


    def _add_sensor(self, points_layer, lonlat, max_distance=200.0, designation="", affiliation="friend"):

        """
        Adds one sensor and returns the id the PROVIDER assigned it -
        not the id of the QgsFeature built here, which is still unset
        and would silently address nothing when passed back to
        changeGeometryValues()/deleteFeatures().
        """

        feature = QgsFeature(points_layer.fields())

        feature.setGeometry(
            QgsGeometry.fromPointXY(lonlat)
        )

        feature["sensor_height"] = 5.0
        feature["detection_height"] = 1000.0
        feature["max_distance"] = max_distance
        feature["unique_designation"] = designation
        feature["affiliation"] = affiliation

        before = {f.id() for f in points_layer.getFeatures()}

        points_layer.dataProvider().addFeatures([feature])
        points_layer.updateExtents()

        after = {f.id() for f in points_layer.getFeatures()}

        return (after - before).pop()


    def _points_layer_in_project(self, level):

        return QgsProject.instance().mapLayersByName(
            points_layer_name(level)
        )[0]


    def _coverage_layers(self, level):

        return QgsProject.instance().mapLayersByName(
            coverage_layer_name(level)
        )


class TestApplyDialogValues(SensorCoverageTestCase):

    def test_selected_levels_get_a_points_layer_in_the_project(self):

        apply_dialog_values(
            self.iface,
            self.manager,
            self.dem_layer,
            ["low", "high"]
        )

        project = QgsProject.instance()

        self.assertTrue(
            project.mapLayersByName(points_layer_name(LOW))
        )

        self.assertTrue(
            project.mapLayersByName(points_layer_name(level_by_key("high")))
        )

        # An unselected level gets nothing.
        self.assertFalse(
            project.mapLayersByName(points_layer_name(MEDIUM))
        )


    def test_the_chosen_dem_is_remembered_on_each_layer(self):

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, ["low"]
        )

        self.assertIs(
            dem_layer_for(self._points_layer_in_project(LOW)),
            self.dem_layer
        )


    def test_running_it_twice_does_not_create_a_second_layer(self):

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, ["low"]
        )

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, ["low"]
        )

        self.assertEqual(
            len(QgsProject.instance().mapLayersByName(points_layer_name(LOW))),
            1
        )


    def test_reapplying_repoints_an_existing_layer_at_a_new_dem(self):

        # The DEM is global to a laydown, so reopening the dialog and
        # picking a different one is how a user changes it.
        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, ["low"]
        )

        other_dem = QgsRasterLayer(self._dem_path, "other_dem")

        QgsProject.instance().addMapLayer(other_dem)

        apply_dialog_values(
            self.iface, self.manager, other_dem, ["low"]
        )

        self.assertIs(
            dem_layer_for(self._points_layer_in_project(LOW)),
            other_dem
        )


    def test_no_dem_warns_and_creates_nothing(self):

        layers = apply_dialog_values(
            self.iface, self.manager, None, ["low"]
        )

        self.assertEqual(layers, [])

        self.assertFalse(
            QgsProject.instance().mapLayersByName(points_layer_name(LOW))
        )

        self.assertEqual(
            len(self.iface.messageBar().warnings),
            1
        )


class TestRegenerate(SensorCoverageTestCase):

    def _set_up_level(self, level=LOW):

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, [level.key]
        )

        return self._points_layer_in_project(level)


    def test_a_sensor_produces_a_coverage_layer_in_the_project(self):

        points = self._set_up_level()

        self._add_sensor(points, self._lonlat_at(0.5))

        coverage = self.manager.regenerate(LOW)

        self.assertIsNotNone(coverage)

        self.assertEqual(
            len(self._coverage_layers(LOW)),
            1
        )


    def test_regenerating_replaces_rather_than_stacking_up_layers(self):

        points = self._set_up_level()

        self._add_sensor(points, self._lonlat_at(0.5))

        for _ in range(3):
            self.manager.regenerate(LOW)

        self.assertEqual(
            len(self._coverage_layers(LOW)),
            1
        )


    def test_only_the_regenerated_level_is_touched(self):

        # The maintainer's own requirement: editing one level's points
        # must not recompute the other two bands.
        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, ["low", "medium"]
        )

        low_points = self._points_layer_in_project(LOW)
        medium_points = self._points_layer_in_project(MEDIUM)

        self._add_sensor(low_points, self._lonlat_at(0.5))
        self._add_sensor(medium_points, self._lonlat_at(0.5))

        self.manager.regenerate(LOW)

        self.assertEqual(len(self._coverage_layers(LOW)), 1)
        self.assertEqual(len(self._coverage_layers(MEDIUM)), 0)


    def test_deleting_every_sensor_removes_the_stale_coverage(self):

        # Leaving the old shape drawn would claim coverage over ground
        # nothing can see any more.
        points = self._set_up_level()

        sensor_id = self._add_sensor(points, self._lonlat_at(0.5))

        self.manager.regenerate(LOW)

        self.assertEqual(len(self._coverage_layers(LOW)), 1)

        points.dataProvider().deleteFeatures([sensor_id])
        points.updateExtents()

        self.assertIsNone(
            self.manager.regenerate(LOW)
        )

        self.assertEqual(
            len(self._coverage_layers(LOW)),
            0
        )


    def test_a_missing_dem_warns_and_leaves_existing_coverage_alone(self):

        # A recoverable setup problem, not a reason to throw away a
        # picture that was computed against a real DEM.
        points = self._set_up_level()

        self._add_sensor(points, self._lonlat_at(0.5))

        self.manager.regenerate(LOW)

        QgsProject.instance().removeMapLayer(self.dem_layer.id())

        self.assertIsNone(
            self.manager.regenerate(LOW)
        )

        self.assertEqual(
            len(self._coverage_layers(LOW)),
            1
        )

        self.assertEqual(
            len(self.iface.messageBar().warnings),
            1
        )


    def test_no_points_layer_at_all_is_a_quiet_no_op(self):

        self.assertIsNone(
            self.manager.regenerate(LOW)
        )

        self.assertEqual(
            self.iface.messageBar().warnings,
            []
        )


    def test_moving_a_sensor_moves_its_coverage(self):

        points = self._set_up_level()

        sensor_id = self._add_sensor(points, self._lonlat_at(0.2))

        before = self.manager.regenerate(LOW).extent().center()

        points.dataProvider().changeGeometryValues(
            {
                sensor_id: QgsGeometry.fromPointXY(self._lonlat_at(0.8))
            }
        )

        points.updateExtents()

        after = self.manager.regenerate(LOW).extent().center()

        self.assertGreater(
            after.x(),
            before.x()
        )


    def test_editing_a_sensors_range_changes_its_coverage(self):

        points = self._set_up_level()

        sensor_id = self._add_sensor(points, self._lonlat_at(0.5), max_distance=100.0)

        small = covered_area(self.manager.regenerate(LOW))

        points.dataProvider().changeAttributeValues(
            {
                sensor_id: {
                    points.fields().indexOf("max_distance"): 300.0
                }
            }
        )

        large = covered_area(self.manager.regenerate(LOW))

        self.assertGreater(large, small)


class TestDesignations(SensorCoverageTestCase):

    def _set_up_level(self, level=LOW):

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, [level.key]
        )

        return self._points_layer_in_project(level)


    def test_designations_live_on_the_coverage_layer_itself(self):

        # There used to be a third layer per level purely to carry
        # these. Collapsed 2026-08-20 at the maintainer's request -
        # "that's too many layers" - which the outline-only decision
        # made possible, since the per-sensor arcs already draw exactly
        # the perimeter the polygon had.
        points = self._set_up_level()

        self._add_sensor(
            points, self._lonlat_at(0.5), designation="RADAR A"
        )

        self.manager.regenerate(LOW)

        coverage = self._coverage_layers(LOW)[0]

        self.assertEqual(
            [f["unique_designation"] for f in coverage.getFeatures()],
            ["RADAR A"]
        )

        self.assertTrue(coverage.labelsEnabled())


    def test_only_two_layers_per_level_exist(self):

        points = self._set_up_level()

        self._add_sensor(
            points, self._lonlat_at(0.5), designation="RADAR A"
        )

        self.manager.regenerate(LOW)

        names = [l.name() for l in QgsProject.instance().mapLayers().values()]

        sensor_layers = [n for n in names if n.startswith("Sensor ")]

        self.assertEqual(
            sorted(sensor_layers),
            sorted([points_layer_name(LOW), coverage_layer_name(LOW)])
        )


    def test_an_unnamed_sensor_still_draws_its_perimeter(self):

        # Unnamed sensors used to be skipped, because the layer existed
        # only for labels. Now the same features ARE the coverage, so
        # skipping one would leave a hole in the outline.
        points = self._set_up_level()

        self._add_sensor(points, self._lonlat_at(0.5), designation="")

        coverage = self.manager.regenerate(LOW)

        self.assertIsNotNone(coverage)

        self.assertEqual(coverage.featureCount(), 1)

        self.assertGreater(
            next(coverage.getFeatures()).geometry().length(),
            0.0
        )


    def test_deleting_every_sensor_removes_the_coverage(self):

        points = self._set_up_level()

        sensor_id = self._add_sensor(
            points, self._lonlat_at(0.5), designation="RADAR A"
        )

        self.manager.regenerate(LOW)

        points.dataProvider().deleteFeatures([sensor_id])
        points.updateExtents()

        self.manager.regenerate(LOW)

        self.assertEqual(self._coverage_layers(LOW), [])


class TestAffiliation(SensorCoverageTestCase):

    def _set_up_level(self, level=LOW):

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, [level.key]
        )

        return self._points_layer_in_project(level)


    def test_a_new_sensor_defaults_to_friend(self):

        points = self._set_up_level()

        self.assertEqual(
            points.fields().at(
                points.fields().indexOf("affiliation")
            ).name(),
            "affiliation"
        )

        self.assertEqual(
            points.defaultValueDefinition(
                points.fields().indexOf("affiliation")
            ).expression(),
            "'friend'"
        )


    def test_opposing_sides_produce_separate_coverage_features(self):

        # The maintainer's own requirement, end to end through the
        # manager rather than only at the geometry level.
        points = self._set_up_level()

        self._add_sensor(
            points, self._lonlat_at(0.48), affiliation="friend"
        )

        self._add_sensor(
            points, self._lonlat_at(0.52), affiliation="hostile"
        )

        self.manager.regenerate(LOW)

        coverage = self._coverage_layers(LOW)[0]

        self.assertEqual(
            sorted(f["affiliation"] for f in coverage.getFeatures()),
            ["friend", "hostile"]
        )


    def test_the_sensor_markers_follow_each_sensors_own_side(self):

        points = self._set_up_level()

        self._add_sensor(
            points, self._lonlat_at(0.4), affiliation="neutral"
        )

        # Held, not chained - these are layer-owned objects.
        renderer = points.renderer()
        symbol = renderer.symbol()
        symbol_layer = symbol.symbolLayer(0)
        properties = symbol_layer.dataDefinedProperties()

        feature = next(points.getFeatures())

        context = points.createExpressionContext()
        context.setFeature(feature)

        color = properties.valueAsColor(
            QgsSymbolLayer.Property.FillColor, context
        )[0]

        self.assertEqual(
            (color.red(), color.green(), color.blue()),
            color_for("neutral")
        )


class TestSaveReminder(SensorCoverageTestCase):

    def _set_up_level(self, level=LOW):

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, [level.key]
        )

        return self._points_layer_in_project(level)


    def test_starting_an_edit_says_coverage_needs_a_save(self):

        # The maintainer's own smoke test placed sensors, saw nothing,
        # and reasonably read that as the feature being broken -
        # regeneration on commit is deliberate but not discoverable.
        points = self._set_up_level()

        points.startEditing()

        self.assertEqual(
            len(self.iface.messageBar().messages),
            1
        )

        title, message = self.iface.messageBar().messages[0]

        self.assertIn("SAVE", message)
        self.assertIn(points.name(), message)

        points.rollBack()


    def test_it_is_once_per_edit_session_not_once_per_sensor(self):

        points = self._set_up_level()

        points.startEditing()

        for fraction in (0.3, 0.5, 0.7):
            self._add_sensor(points, self._lonlat_at(fraction))

        self.assertEqual(
            len(self.iface.messageBar().messages),
            1
        )

        points.rollBack()


class TestRegenerateAll(SensorCoverageTestCase):

    def test_it_rebuilds_every_level_that_has_sensors(self):

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, ["low", "medium"]
        )

        for level in (LOW, MEDIUM):
            self._add_sensor(
                self._points_layer_in_project(level), self._lonlat_at(0.5)
            )

        regenerated = self.manager.regenerate_all()

        self.assertEqual(
            [level.key for level in regenerated],
            ["low", "medium"]
        )

        self.assertEqual(len(self._coverage_layers(LOW)), 1)
        self.assertEqual(len(self._coverage_layers(MEDIUM)), 1)


    def test_a_level_with_no_sensors_is_skipped_not_failed(self):

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, ["low", "medium"]
        )

        self._add_sensor(
            self._points_layer_in_project(LOW), self._lonlat_at(0.5)
        )

        self.assertEqual(
            [level.key for level in self.manager.regenerate_all()],
            ["low"]
        )


    def test_nothing_set_up_at_all_returns_nothing(self):

        self.assertEqual(self.manager.regenerate_all(), [])


    def test_it_works_without_the_dialog_being_opened(self):

        # The whole point: a reopened project has its layers but no
        # connections, and the maintainer found the only way to revive
        # it was to nudge a sensor until Save lit up.
        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, ["low"]
        )

        points = self._points_layer_in_project(LOW)

        self._add_sensor(points, self._lonlat_at(0.5))

        # A manager that has never seen this project, standing in for
        # the one a freshly-loaded project would have.
        fresh = SensorCoverageManager(self.iface)

        self.assertTrue(fresh.regenerate_all())

        self.assertEqual(len(self._coverage_layers(LOW)), 1)


class TestAutoWiring(SensorCoverageTestCase):

    def test_a_layer_added_to_the_project_is_wired_without_the_dialog(self):

        # Until 2026-08-21 the connections were only made when the setup
        # dialog was opened, so a reopened project looked complete but
        # was inert - saving an edit did nothing at all.
        fresh = SensorCoverageManager(self.iface)

        fresh.install()

        try:

            layer = build_sensor_points_layer(LOW)

            set_dem_layer(layer, self.dem_layer)

            QgsProject.instance().addMapLayer(layer)

            self.assertIn(layer.id(), fresh._wired_layer_ids)

            # And it really regenerates on a commit, with no dialog and
            # no explicit wire() call anywhere.
            layer.startEditing()

            self._add_sensor(layer, self._lonlat_at(0.5))

            layer.commitChanges()

            self.assertEqual(len(self._coverage_layers(LOW)), 1)

        finally:

            fresh.uninstall()


    def test_uninstall_stops_it_listening(self):

        fresh = SensorCoverageManager(self.iface)

        fresh.install()
        fresh.uninstall()

        layer = build_sensor_points_layer(LOW)

        QgsProject.instance().addMapLayer(layer)

        self.assertNotIn(layer.id(), fresh._wired_layer_ids)


    def test_uninstalling_twice_is_harmless(self):

        # unload() calls it, and a project teardown can leave the
        # signals already gone.
        fresh = SensorCoverageManager(self.iface)

        fresh.install()
        fresh.uninstall()
        fresh.uninstall()


class TestWiring(SensorCoverageTestCase):

    def test_committing_an_edit_regenerates_that_levels_coverage(self):

        # The whole "automatic, no Generate button" requirement, end to
        # end: digitize a sensor, save edits, coverage appears.
        points = self._set_up_layer()

        points.startEditing()

        feature = QgsFeature(points.fields())

        feature.setGeometry(
            QgsGeometry.fromPointXY(self._lonlat_at(0.5))
        )

        feature["sensor_height"] = 5.0
        feature["detection_height"] = 1000.0
        feature["max_distance"] = 200.0

        points.addFeature(feature)

        points.commitChanges()

        self.assertEqual(
            len(self._coverage_layers(LOW)),
            1
        )


    def _set_up_layer(self):

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, ["low"]
        )

        return self._points_layer_in_project(LOW)


    def test_wiring_the_same_layer_twice_connects_it_only_once(self):

        points = self._set_up_layer()

        # apply_dialog_values() already wired it; attach_existing()
        # runs every time the dialog is opened, and a second connection
        # would regenerate twice per commit.
        self.manager.attach_existing()
        self.manager.wire(points, LOW)

        self.assertEqual(
            len(self.manager._wired_layer_ids),
            1
        )


    def test_attach_existing_picks_up_a_layer_the_manager_never_saw(self):

        # Stands in for a project reopened from disk: the layer is
        # there, but no signal connection is.
        points = build_sensor_points_layer(LOW)

        set_dem_layer(points, self.dem_layer)

        QgsProject.instance().addMapLayer(points)

        self.manager.attach_existing()

        self.assertIn(
            points.id(),
            self.manager._wired_layer_ids
        )


    def test_defaults_let_a_sensor_be_placed_without_touching_the_form(self):

        # A user who digitizes a point and just saves should still get
        # coverage, using the field defaults.
        points = self._set_up_layer()

        points.startEditing()

        feature = QgsFeature(points.fields())

        feature.setGeometry(
            QgsGeometry.fromPointXY(self._lonlat_at(0.5))
        )

        feature["sensor_height"] = 5.0
        feature["detection_height"] = 1000.0
        feature["max_distance"] = DEFAULT_MAX_DISTANCE_M

        points.addFeature(feature)
        points.commitChanges()

        self.assertEqual(
            len(self._coverage_layers(LOW)),
            1
        )


class TestCutOffByTheDemEdge(SensorCoverageTestCase):

    """
    Sensor coverage cut short by the edge of the DEM must say which
    sensors, in ONE message. See viewshed.dem_edge_shortfall().

    The fixture DEM is 60 pixels, about 660 m a side, so a sensor in
    the middle has ~330 m of ground each way.
    """

    def _set_up_level(self, level=LOW):

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, [level.key]
        )

        return self._points_layer_in_project(level)


    def test_coverage_inside_the_dem_says_nothing(self):

        points = self._set_up_level()

        self._add_sensor(points, self._lonlat_at(0.5), max_distance=200.0)

        self.assertIsNotNone(self.manager.regenerate(LOW))
        self.assertEqual(self.iface.messageBar().warnings, [])


    def test_a_sensor_past_the_edge_is_named(self):

        points = self._set_up_level()

        self._add_sensor(
            points, self._lonlat_at(0.5),
            max_distance=200.0, designation="INSIDE"
        )
        self._add_sensor(
            points, self._lonlat_at(0.9),
            max_distance=300.0, designation="EDGE"
        )

        self.assertIsNotNone(self.manager.regenerate(LOW))

        self.assertEqual(len(self.iface.messageBar().warnings), 1)

        _title, message = self.iface.messageBar().warnings[0]

        self.assertIn("1 sensor on", message)
        self.assertIn("reaches past the edge of the DEM", message)
        self.assertIn("(EDGE)", message)
        self.assertNotIn("INSIDE", message)
        self.assertIn("DEM Mosaic", message)


    def test_a_whole_laydown_past_the_edge_is_still_one_message(self):

        points = self._set_up_level()

        for index in range(7):

            self._add_sensor(
                points,
                self._lonlat_at(0.2 + index * 0.1),
                max_distance=2000.0,
                designation=f"S{index}"
            )

        self.assertIsNotNone(self.manager.regenerate(LOW))

        self.assertEqual(len(self.iface.messageBar().warnings), 1)

        _title, message = self.iface.messageBar().warnings[0]

        self.assertIn("7 sensors on", message)
        self.assertIn("reach past the edge of the DEM", message)
        # Four named, the rest counted - a message bar is one line.
        self.assertIn("S0, S1, S2, S3 and 3 more", message)


    def test_unnamed_sensors_are_counted_not_listed_as_blanks(self):

        points = self._set_up_level()

        self._add_sensor(
            points, self._lonlat_at(0.5),
            max_distance=2000.0, designation=""
        )

        self.assertIsNotNone(self.manager.regenerate(LOW))

        _title, message = self.iface.messageBar().warnings[0]

        self.assertIn("1 sensor on", message)
        self.assertNotIn("()", message)


    def test_saving_again_with_nothing_changed_does_not_say_it_again(self):

        """
        Coverage regenerates on every save. The guide's own objection
        to warning here at all, before 2026-11-13, was that "a message
        on every regeneration would quickly become noise" - so it is
        said once per change, not once per save.
        """

        points = self._set_up_level()

        self._add_sensor(
            points, self._lonlat_at(0.9),
            max_distance=300.0, designation="EDGE"
        )

        for _ in range(4):
            self.manager.regenerate(LOW)

        self.assertEqual(len(self.iface.messageBar().warnings), 1)


    def test_a_second_sensor_reaching_the_edge_is_news(self):

        points = self._set_up_level()

        self._add_sensor(
            points, self._lonlat_at(0.9),
            max_distance=300.0, designation="FIRST"
        )

        self.manager.regenerate(LOW)

        self._add_sensor(
            points, self._lonlat_at(0.1),
            max_distance=300.0, designation="SECOND"
        )

        self.manager.regenerate(LOW)

        self.assertEqual(len(self.iface.messageBar().warnings), 2)
        self.assertIn("SECOND", self.iface.messageBar().warnings[1][1])


    def test_a_laydown_brought_back_inside_can_warn_again_later(self):

        points = self._set_up_level()

        edge = self._add_sensor(
            points, self._lonlat_at(0.9),
            max_distance=300.0, designation="EDGE"
        )

        self.manager.regenerate(LOW)

        # Pulled back inside: nothing cut, nothing said - and the
        # slate is clean.
        points.dataProvider().changeAttributeValues(
            {edge: {points.fields().indexOf("max_distance"): 50.0}}
        )

        self.manager.regenerate(LOW)

        self.assertEqual(len(self.iface.messageBar().warnings), 1)

        points.dataProvider().changeAttributeValues(
            {edge: {points.fields().indexOf("max_distance"): 300.0}}
        )

        self.manager.regenerate(LOW)

        self.assertEqual(len(self.iface.messageBar().warnings), 2)


class TestSensorsOffTheDem(SensorCoverageTestCase):

    """
    A sensor standing outside the DEM altogether is skipped, on
    purpose, so one misplaced sensor does not take the laydown down
    with it. Until 2026-11-13 it was skipped without a word.
    """

    def _set_up_level(self, level=LOW):

        apply_dialog_values(
            self.iface, self.manager, self.dem_layer, [level.key]
        )

        return self._points_layer_in_project(level)


    def _off_the_dem(self, pixels_east=30):

        extent = self.dem_layer.extent()

        return QgsPointXY(
            extent.xMaximum() + pixels_east * 0.0001,
            extent.center().y()
        )


    def _off_dem_warnings(self):

        return [
            message
            for _title, message in self.iface.messageBar().warnings
            if "outside the DEM" in message
        ]


    def test_a_sensor_off_the_dem_is_named_and_the_rest_still_draw(self):

        points = self._set_up_level()

        self._add_sensor(
            points, self._lonlat_at(0.5),
            max_distance=200.0, designation="INSIDE"
        )
        self._add_sensor(
            points, self._off_the_dem(),
            max_distance=200.0, designation="ADRIFT"
        )

        # The laydown is still drawn - that part was always right.
        self.assertIsNotNone(self.manager.regenerate(LOW))

        warnings = self._off_dem_warnings()

        self.assertEqual(len(warnings), 1)
        self.assertIn("1 sensor on", warnings[0])
        self.assertIn("is outside the DEM (ADRIFT)", warnings[0])
        self.assertIn("draws no coverage", warnings[0])
        self.assertNotIn("INSIDE", warnings[0])
        self.assertIn("DEM Mosaic", warnings[0])


    def test_a_laydown_wholly_off_the_dem_says_so_too(self):

        """
        Nothing is drawn at all in this case, which is exactly when
        an explanation is most wanted.
        """

        points = self._set_up_level()

        self._add_sensor(
            points, self._off_the_dem(30), designation="A"
        )
        self._add_sensor(
            points, self._off_the_dem(60), designation="B"
        )

        self.assertIsNone(self.manager.regenerate(LOW))

        warnings = self._off_dem_warnings()

        self.assertEqual(len(warnings), 1)
        self.assertIn("2 sensors on", warnings[0])
        self.assertIn("are outside the DEM (A, B)", warnings[0])
        self.assertIn("draw no coverage", warnings[0])


    def test_a_laydown_on_the_dem_says_nothing(self):

        points = self._set_up_level()

        self._add_sensor(points, self._lonlat_at(0.5), max_distance=200.0)

        self.manager.regenerate(LOW)

        self.assertEqual(self._off_dem_warnings(), [])


    def test_it_is_said_once_not_on_every_save(self):

        points = self._set_up_level()

        self._add_sensor(
            points, self._lonlat_at(0.5), max_distance=200.0
        )
        self._add_sensor(
            points, self._off_the_dem(), designation="ADRIFT"
        )

        for _ in range(4):
            self.manager.regenerate(LOW)

        self.assertEqual(len(self._off_dem_warnings()), 1)


    def test_a_sensor_off_the_dem_is_not_also_reported_as_cut_off(self):

        """
        Two different conditions with two different cures. A sensor
        that drew nothing has not had its coverage cut short.
        """

        points = self._set_up_level()

        self._add_sensor(
            points, self._lonlat_at(0.5), max_distance=200.0
        )
        self._add_sensor(
            points, self._off_the_dem(),
            max_distance=5000.0, designation="ADRIFT"
        )

        self.manager.regenerate(LOW)

        self.assertEqual(len(self.iface.messageBar().warnings), 1)
        self.assertIn(
            "outside the DEM",
            self.iface.messageBar().warnings[0][1]
        )


class TestWarningsBelongToTheirProject(SensorCoverageTestCase):

    """
    The once-per-change memory of the two DEM warnings is keyed by
    level. Until 2026-12-20 nothing cleared it, so it outlived the
    project it was about. Found in review.
    """

    def _cut_off_laydown(self, dem_layer):

        apply_dialog_values(
            self.iface, self.manager, dem_layer, [LOW.key]
        )

        points = self._points_layer_in_project(LOW)

        extent = dem_layer.extent()

        self._add_sensor(
            points,
            QgsPointXY(
                extent.xMinimum() + extent.width() * 0.9,
                extent.center().y()
            ),
            max_distance=300.0,
            designation="EDGE"
        )


    def _edge_warnings(self):

        return [
            message
            for _title, message in self.iface.messageBar().warnings
            if "past the edge of the DEM" in message
        ]


    def test_a_new_project_hears_the_warning_again(self):

        self.manager.install()

        try:

            self._cut_off_laydown(self.dem_layer)
            self.manager.regenerate(LOW)

            self.assertEqual(len(self._edge_warnings()), 1)

            # File > New, or the start of opening another project:
            # the project owns its layers and deletes them, so the
            # DEM has to be brought in again.
            QgsProject.instance().clear()
            self.dem_layer = None

            dem_again = QgsRasterLayer(self._dem_path, "test_dem")
            QgsProject.instance().addMapLayer(dem_again)

            self._cut_off_laydown(dem_again)
            self.manager.regenerate(LOW)

            self.assertEqual(len(self._edge_warnings()), 2)

        finally:

            self.manager.uninstall()


    def test_uninstall_lets_go_of_the_cleared_signal(self):

        self.manager.install()
        self.manager.uninstall()

        # A second clear must not reach a manager that has gone.
        self.manager._last_edge_warning["low"] = ("kept",)

        QgsProject.instance().clear()

        self.assertEqual(self.manager._last_edge_warning, {"low": ("kept",)})

        # The fixture's DEM went with the project.
        self.dem_layer = None

