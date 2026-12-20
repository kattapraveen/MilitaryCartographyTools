# -*- coding: utf-8 -*-

"""
Keeps each level's "Sensor Coverage" perimeter in step with its own
"Sensor Points" layer, so a laydown is edited rather than re-run: drop
a sensor, drag one to better ground, correct a range in the attribute
form, and that level's coverage redraws itself.

**Why afterCommitChanges and not geometryChanged.** The maintainer
asked for automatic regeneration - "the user will deploy the sensors
when required" - not a Generate button. But a single regeneration is a
full gdal:viewshed run PER SENSOR, seconds of work on a real DEM, and
QGIS fires geometryChanged continuously while a vertex is being
dragged. Hanging that off every intermediate position would make the
drag itself unusable. Committing an edit session is the moment the
user has decided what they meant, which is exactly the moment worth
recomputing - and it keeps "automatic" honest without a Generate
button.

Only the edited level regenerates, never all three, also per the
maintainer's own request - each layer's own signal carries its own
level, so the other two bands are left exactly as they were.

Military Cartography Tools
"""

from qgis.core import Qgis, QgsProject

from ..core._layer_utils import replace_named_layer
from .sensor_coverage import (
    coverage_layer_name,
    default_insert_position,
    dem_layer_for,
    generate_sensor_coverage,
    points_layer_name,
    sensors_cut_off_by_dem_edge,
    sensors_off_the_dem,
    SENSOR_LEVELS,
)


# Long enough to read a two-line sentence without hunting for it, short
# enough not to sit over the map for a whole editing session.
EDIT_HINT_DURATION_SECONDS = 8

# A warning that lists every sensor on a long laydown runs off the end
# of the message bar; past this many it says "and N more".
MAX_SENSORS_NAMED_IN_WARNING = 4


def _who(named, total):

    """
    The sensors a warning is about, as words: up to
    MAX_SENSORS_NAMED_IN_WARNING designations, then "and N more" for
    the rest - `total` counting the unnamed ones too, which are
    counted and never listed as blanks. None when there is nobody to
    name.
    """

    listed = named[:MAX_SENSORS_NAMED_IN_WARNING]
    others = total - len(listed)

    if listed and others:
        return f"{', '.join(listed)} and {others} more"

    if listed:
        return ", ".join(listed)

    return None


class SensorCoverageManager:

    """
    Owns the points-layer-to-coverage-layer connections for the life of
    the plugin. One instance, created by plugin.py.
    """

    def __init__(self, iface):

        self.iface = iface

        # Layer ids already connected, so re-attaching (on project read,
        # or when a layer is added) cannot wire the same layer twice and
        # regenerate it once per duplicate connection.
        self._wired_layer_ids = set()

        # What the DEM-edge warning last said for each level, so it
        # speaks when that changes and not on every save. See
        # _warn_if_cut_off_by_dem_edge().
        self._last_edge_warning = {}

        # The same, for sensors standing off the DEM altogether.
        self._last_off_dem_warning = {}


    def wire(self, points_layer, level):

        if points_layer.id() in self._wired_layer_ids:
            return

        points_layer.afterCommitChanges.connect(
            lambda: self.regenerate(level)
        )

        points_layer.editingStarted.connect(
            lambda: self._remind_to_save(points_layer)
        )

        self._wired_layer_ids.add(
            points_layer.id()
        )


    def _remind_to_save(self, points_layer):

        """
        Say, at the moment it matters, that coverage only redraws on
        SAVE. Regenerating on commit rather than continuously is a
        deliberate decision (see this module's own docstring), but it
        is not a discoverable one: the maintainer's own smoke test
        2026-08-20 placed sensors, saw no coverage, and reasonably read
        that as the feature being broken - "since there is no generate
        or re-generate button as such, it was not showing up". The
        setup dialog does say it, but it is read once at setup and not
        again when a sensor is actually being placed.

        Fired on editingStarted rather than on every feature added, so
        it appears once per edit session rather than once per sensor,
        and it expires on its own.
        """

        self.iface.messageBar().pushMessage(
            "Military Cartography Tools",
            f'Coverage for "{points_layer.name()}" redraws when you SAVE '
            "this layer's edits - placing or moving a sensor on its own "
            "does not update it.",
            level=Qgis.MessageLevel.Info,
            duration=EDIT_HINT_DURATION_SECONDS
        )


    def install(self):

        """
        Listen for layers arriving, so a laydown is live without the
        user having to open the setup dialog first.

        Signal connections do not survive a project load - they belong
        to the layer objects, and reading a project builds new ones -
        so until 2026-08-21 a reopened project looked complete (points
        and coverage both there) but was inert: moving a sensor and
        saving did nothing, and the only way to revive it was to open
        the Sensor Coverage dialog, which called attach_existing() on
        the way past. The maintainer found that during smoke testing
        and asked for it bound rather than explained - "we are already
        throwing a lot of messages to the user for this use case".

        `layersAdded` covers both cases at once: layers restored by a
        project read, and a points layer added at any other time.
        attach_existing() is idempotent, so the extra calls cost
        nothing.
        """

        project = QgsProject.instance()

        project.layersAdded.connect(self._on_layers_added)

        # Layer ids are new after a project read, so anything remembered
        # from the previous project would keep a dead id alive and stop
        # its replacement being wired.
        project.readProject.connect(self._on_project_read)

        # What the DEM warnings last said belongs to the project they
        # said it in. QgsProject.clear() runs at the start of every
        # project read as well as on File > New, so this one signal
        # covers both.
        project.cleared.connect(self._forget_what_was_said)


    def uninstall(self):

        project = QgsProject.instance()

        for signal, slot in (
            (project.layersAdded, self._on_layers_added),
            (project.readProject, self._on_project_read),
            (project.cleared, self._forget_what_was_said),
        ):

            try:
                signal.disconnect(slot)
            except (TypeError, RuntimeError):
                # Never connected, or the project object is already
                # gone during shutdown - neither is worth failing over.
                pass


    def _on_layers_added(self, layers):

        self.attach_existing()


    def _on_project_read(self, *args):

        self._wired_layer_ids.clear()

        self._forget_what_was_said()

        self.attach_existing()


    def _forget_what_was_said(self, *args):

        """
        Clear the once-per-change memory of both DEM warnings.

        It is keyed by level only, so until 2026-12-20 it outlived the
        project it was about: open another project in the same session
        with a laydown cut off the same way, and nothing was said in a
        project where the warning had never been seen. Found in review.
        """

        self._last_edge_warning.clear()
        self._last_off_dem_warning.clear()


    def regenerate_all(self):

        """
        Rebuild every level this project has a points layer for, and
        return the levels actually regenerated.

        This is what the Regenerate action calls. The maintainer asked
        for it 2026-08-21 after finding that a reopened project would
        not redraw coverage until a sensor was nudged far enough to
        re-enable Save: "I think we need to delink saving the point and
        generating coverage but rather give a generate sensor coverage
        button".
        """

        self.attach_existing()

        regenerated = []

        for level in SENSOR_LEVELS:

            if self._points_layer(level) is None:
                continue

            if self.regenerate(level) is not None:
                regenerated.append(level)

        return regenerated


    def attach_existing(self):

        """
        Wire up any sensor points layer already in the project - a
        project reopened from disk, or one where the user added the
        layers in an earlier session. Matched by layer NAME, the same
        way every replace_named_layer() feature in this plugin
        identifies its own layers.
        """

        project = QgsProject.instance()

        for level in SENSOR_LEVELS:

            for layer in project.mapLayersByName(points_layer_name(level)):

                self.wire(layer, level)


    def _points_layer(self, level):

        existing = QgsProject.instance().mapLayersByName(
            points_layer_name(level)
        )

        return existing[0] if existing else None


    def _remove_named(self, name):

        project = QgsProject.instance()

        for layer in project.mapLayersByName(name):

            project.removeMapLayer(
                layer.id()
            )


    def regenerate(self, level):

        """
        Rebuild one level's coverage from its own points layer, in
        place - preserving wherever the user has dragged the coverage
        layer in the Layers panel (see replace_named_layer()).

        Returns the new coverage layer, or None if there was nothing to
        draw or nothing to draw it against.
        """

        points_layer = self._points_layer(level)

        if points_layer is None:
            return None

        dem_layer = dem_layer_for(points_layer)

        if dem_layer is None:

            # The DEM was never chosen, or has since been removed from
            # the project. Whatever coverage is already drawn was
            # computed against a real DEM and is still the best picture
            # available, so it is left alone rather than deleted over a
            # recoverable setup problem.
            self.iface.messageBar().pushWarning(
                "Military Cartography Tools",
                f'"{points_layer.name()}" has no DEM set - reopen Sensor '
                "Coverage to choose one before its coverage can be updated."
            )

            return None

        def generate():

            return generate_sensor_coverage(
                dem_layer,
                points_layer,
                level
            )

        coverage = replace_named_layer(
            coverage_layer_name(level),
            generate,
            default_insert_position
        )

        # Whether or not anything was drawn: a laydown with EVERY
        # sensor off the DEM draws nothing at all, and that is the
        # case most in need of a word.
        self._warn_if_off_the_dem(dem_layer, points_layer, level)

        if coverage is None:

            # Nothing is visible from anywhere on this level any more -
            # every sensor deleted, or all of them off the DEM. Leaving
            # the previous coverage drawn would show ground that is no
            # longer covered by anything.
            self._remove_named(coverage_layer_name(level))

            # Nothing drawn, so nothing cut: the next laydown to reach
            # past the edge is news again.
            self._last_edge_warning.pop(level.key, None)

        else:
            self._warn_if_cut_off_by_dem_edge(
                dem_layer,
                points_layer,
                level
            )

        return coverage


    def _warn_if_off_the_dem(self, dem_layer, points_layer, level):

        """
        One message naming the sensors that stand outside the DEM
        altogether and so drew no coverage.

        They are skipped on purpose - one misplaced sensor should not
        take the whole laydown down with it - but until 2026-11-13
        they were skipped in silence. Said once per change, for the
        reason given in _warn_if_cut_off_by_dem_edge().
        """

        off = sensors_off_the_dem(dem_layer, points_layer, level)

        said = tuple(sorted(off))

        if said == self._last_off_dem_warning.get(level.key, ()):
            return

        self._last_off_dem_warning[level.key] = said

        if not off:
            return

        count = len(off)
        who = _who([name for name in off if name], count)

        subject = (
            f"{count} sensor{'s' if count != 1 else ''} on "
            f'"{points_layer.name()}" '
            f"{'is' if count == 1 else 'are'} outside the DEM"
        )

        if who:
            subject += f" ({who})"

        self.iface.messageBar().pushWarning(
            "Military Cartography Tools",
            f"{subject} and {'draws' if count == 1 else 'draw'} no "
            "coverage. A sensor can only be analysed where the DEM "
            "has heights for the ground it stands on. Move a sensor "
            "onto the DEM to include it - or, if it stands on a "
            "neighbouring tile, join the tiles with Terrain Analysis "
            "> DEM Mosaic and choose the mosaic in Sensor Coverage."
        )


    def _warn_if_cut_off_by_dem_edge(self, dem_layer, points_layer, level):

        """
        One message naming the sensors whose coverage was cut short by
        the edge of the DEM, after a regeneration that drew something.

        One message for the whole layer rather than one per sensor: a
        laydown along the edge of a tile can easily have a dozen of
        them, and a dozen warnings is a message bar nobody reads.

        And said ONCE PER CHANGE, not once per regeneration. Until
        2026-11-13 this condition was deliberately not warned about
        at all, and the user guide said why: coverage regenerates on
        every save, so "a message on every regeneration would quickly
        become noise". That objection is right and is kept. What it
        cost was that the cut was only discoverable by someone who
        already knew a straight edge meant something - so the warning
        now appears when which sensors are cut, or on which sides,
        differs from the last time it was said, and otherwise stays
        quiet. Nudging a sensor that was already cut on the same side
        says nothing new and so says nothing.
        """

        cut_off = sensors_cut_off_by_dem_edge(
            dem_layer,
            points_layer,
            level
        )

        said = tuple(sorted(
            (name, tuple(side for side, _metres in shortfall))
            for name, shortfall in cut_off
        ))

        if said == self._last_edge_warning.get(level.key, ()):
            return

        self._last_edge_warning[level.key] = said

        if not cut_off:
            return

        count = len(cut_off)

        who = _who(
            [name for name, _shortfall in cut_off if name],
            count
        )

        subject = (
            f"{count} sensor{'s' if count != 1 else ''} on "
            f'"{points_layer.name()}" '
            f"reach{'es' if count == 1 else ''} past the edge of the DEM"
        )

        if who:
            subject += f" ({who})"

        self.iface.messageBar().pushWarning(
            "Military Cartography Tools",
            f"{subject}. Nothing beyond the DEM is analysed, so that "
            "coverage stops at the edge of the data, not at the edge "
            "of what the sensor can see. If you hold the neighbouring "
            "DEM tiles, join them with Terrain Analysis > DEM Mosaic "
            "and choose the mosaic in Sensor Coverage."
        )
