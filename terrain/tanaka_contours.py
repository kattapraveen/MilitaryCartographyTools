# -*- coding: utf-8 -*-

"""
Tanaka (illuminated) contours - contour lines whose width varies by
local terrain illumination (giving a pseudo-3D relief effect without
needing a hillshade raster underneath) and whose color varies by
elevation, per the standard hypsometric ("layer tint") convention
used on topographic/military maps.

Military Cartography Tools
"""

import math
from collections import defaultdict

import processing

from qgis.core import (
    QgsCoordinateTransform,
    QgsFeature,
    QgsField,
    QgsLineSymbol,
    QgsPointXY,
    QgsProcessing,
    QgsProperty,
    QgsSymbolLayer,
    QgsVectorLayer,
)

from qgis.PyQt.QtCore import QMetaType
from qgis.PyQt.QtGui import QPainter

from ._layer_order import insert_in_stack, TOP
from ._dem_utils import (
    band_min_max as _band_min_max,
    clip_and_reproject_dem as _clip_and_reproject,
    transform_context as _transform_context,
)
from ._hypsometric_ramp import (
    hypsometric_color as _hypsometric_color,
)
from ._progress import cancelled


# Matches the default light direction QgsHillshadeRenderer/
# gdal:hillshade already use, so a Tanaka layer reads consistently
# alongside any hillshade a user layers underneath it.
DEFAULT_LIGHT_AZIMUTH = 315.0

DEFAULT_INTERVAL = 20.0
DEFAULT_SEGMENT_LENGTH = 50.0
DEFAULT_MIN_WIDTH_MM = 0.15
DEFAULT_MAX_WIDTH_MM = 0.6

# The layer name generate_tanaka_contours() always creates - shared
# with tanaka_dialog.py, which needs it to find and remove a
# previous run's layer when the user wants their edited settings
# applied in place rather than piling up a new layer each time.
OUTPUT_LAYER_NAME = "Tanaka Contours"

# Minimum distance, in the reprojected DEM's own map units (always
# metres - see _clip_and_reproject()), to sample perpendicular to a
# segment when determining which side is uphill - the actual distance
# used is widened per-DEM if needed (see UPHILL_SAMPLE_OFFSET_PIXEL_MARGIN
# below) to stay comfortably clear of the DEM's own pixel size. Too
# small risks landing on the same DEM pixel on both sides at coarse
# resolutions; too large starts sampling terrain that isn't really
# local to this segment.
UPHILL_SAMPLE_OFFSET_M = 15.0

# The real fix for exactly that "same pixel on both sides" risk - not
# just a caution in the comment above but a confirmed, dominant root
# cause of a real reported bug (a dense, near-uniform alternating
# light/dark "barcode" pattern along otherwise smooth, correctly-
# traced contour lines, reproduced on both flat AND steep terrain -
# ruling out DEM noise/low relief as the primary cause, since a steep
# hillside has plenty of true gradient signal). With a nearest-
# neighbour-reprojected DEM whose own pixel size exceeds
# UPHILL_SAMPLE_OFFSET_M (very common for real-world DEMs coarser than
# ~15m/pixel, e.g. GMRT bathymetry - confirmed live at ~60m/pixel),
# both perpendicular sample points routinely land in the exact same
# pixel, producing an exact tie; the tie-break then always resolves to
# perpendicular_a, whose real-world direction keeps rotating as a
# contour curves around a real hill or basin - producing exactly the
# observed pattern. Confirmed via a clean synthetic cone DEM with zero
# injected noise (so noise/relief can't be the explanation): flip rate
# was 52.65% at the unwidened 15m offset, falling to under 1% the
# moment the offset reached the DEM's own pixel size, and confirmed
# again against the real DEM that reported the bug (35.6% -> 4.1%).
# 1.25x rather than exactly 1x is a small safety margin against
# landing right on a pixel boundary - going substantially higher (1.5x,
# 2x) was tested and gave no further improvement, consistent with
# UPHILL_SAMPLE_OFFSET_M's own existing "too large starts sampling
# terrain that isn't really local" caution above.
UPHILL_SAMPLE_OFFSET_PIXEL_MARGIN = 1.25

# How many consecutive segments (along the same original contour
# line) to average a raw ILLUM value across - see
# _smooth_illumination()'s own docstring for why this exists. Chosen
# empirically: cut the flip rate by roughly half per doubling of this
# window size across every noise level tested, with diminishing
# returns well before this point relative to the risk of smearing
# away genuine, larger-scale illumination transitions.
ILLUMINATION_SMOOTHING_WINDOW = 9


# --- Cost guards -----------------------------------------------------
#
# A Tanaka run's real cost is the SPLIT and the per-segment DEM
# sampling that follows it, not the contouring: every segment gets two
# raster samples. Ask for a country at the defaults and the job does
# not fail, it simply never finishes - reported live 2026-10-20, where
# QGIS "practically hung" on Tanzania. These two guards refuse with
# the actual numbers instead.
#
# The two limits are deliberately different, because they are checked
# at different points and know different things.
#
# MAX_SEGMENT_COUNT is checked AFTER gdal:contour, where the real
# contour length is known, so no terrain assumption is needed. The
# count is a close lower bound rather than exact - the split gives
# ceil(length / segment_length) pieces PER LINE, so the prediction is
# short by up to one per contour line (measured: 1,376 predicted
# against 1,397 drawn, 18 lines). That is the right direction for a
# refusal threshold, and the shortfall is immaterial at a limit of two
# million. 2,000,000 leaves room for jobs that genuinely work: a
# 200 x 200 km sheet at the defaults is ~1.6 M, and Kenya at a
# 100 m interval with 250 m segments is ~0.93 M. It catches what
# cannot: a 300 km square at the defaults is ~3.6 M, Kenya at the
# defaults ~23 M, Tanzania ~38 M.
#
# MAX_DEM_PIXELS is a cheap pre-check, and it is checked TWICE,
# because until 2026-11-04 it was checked only in the place that
# could not help.
#
# First up front in generate_tanaka_contours(), against an estimate
# of how many of the SOURCE DEM's own pixels fall inside the
# requested extent - arithmetic off the raster header, nothing read -
# so a job that cannot finish is turned away before the warp instead
# of after it. Then again inside _generate_contour_segments(), on the
# clipped DEM, where the count is exact. Both are needed: the warp
# changes the count and can grow it, and did on the DEM in the live
# report, where 520,318,314 source pixels became 563,310,552 warped.
#
# Only the exact check refuses on its own authority. The up-front one
# declines to refuse whenever its estimate cannot be trusted, since a
# wrong refusal is worse than a late one - see
# _source_pixels_in_extent() for the cases and why.
#
# The limit itself has to be far more generous than the segment limit
# implies, because at this point the interval is not yet accounted
# for - a 300 km square (100 MP) at a 200 m interval is only ~360 k
# segments and must be allowed through. 500 MP permits roughly a
# 670 km square at SRTM 30 m whatever the interval, and still catches
# the cases that prompted this: Tanzania is ~1,600 MP and the extent
# in the live report was ~1,290 MP.
MAX_SEGMENT_COUNT = 2_000_000

MAX_DEM_PIXELS = 500_000_000


def _source_pixels_in_extent(dem_layer, extent, extent_crs, context=None):

    """
    How many of dem_layer's OWN pixels fall inside `extent`: the work
    the warp is about to do, worked out from the raster header and
    some arithmetic, with no pixel read.

    Returns None when the number cannot be trusted, and the caller
    then declines to refuse on it. This figure is only ever used to
    turn a job away, and a wrong refusal is worse than a late one -
    the exact check in _generate_contour_segments() is still there to
    catch anything this lets through. The untrusted cases are a
    missing or unusable pixel size, an extent transform that throws,
    and an extent that does not meet the DEM at all.

    A dead transform is a real possibility, not a theoretical one: a
    QgsCoordinateTransform that silently returns its input unchanged
    cost a session on 2026-11-04 (see docs/roadmap.md). That is why
    the requested box is intersected with the DEM's own extent before
    anything is divided. The estimate can then never exceed the DEM's
    width x height however the transform behaved, and a transform
    that hands back the wrong units lands outside the DEM entirely
    and returns None - late, never wrong.
    """

    units_x = dem_layer.rasterUnitsPerPixelX()
    units_y = dem_layer.rasterUnitsPerPixelY()

    if units_x <= 0 or units_y <= 0:
        return None

    dem_extent = dem_layer.extent()

    if extent is None or extent.isEmpty():
        requested = dem_extent

    elif extent_crs == dem_layer.crs():
        requested = extent

    else:

        try:
            requested = QgsCoordinateTransform(
                extent_crs,
                dem_layer.crs(),
                _transform_context(context)
            ).transformBoundingBox(extent)

        except Exception:
            return None

    wanted = requested.intersect(dem_extent)

    if wanted.isEmpty():
        return None

    return (wanted.width() / units_x) * (wanted.height() / units_y)


def _refuse_if_source_dem_too_large(
    dem_layer, extent, extent_crs, context=None
):

    """
    Raise before the warp when the source pixels inside the requested
    extent already exceed MAX_DEM_PIXELS, so a job that was never
    going to finish does not first spend a gdalwarp and a pass of
    band statistics earning the right to be refused.

    Silent when the estimate is untrustworthy - see
    _source_pixels_in_extent().
    """

    pixels = _source_pixels_in_extent(
        dem_layer, extent, extent_crs, context=context
    )

    if pixels is None or pixels <= MAX_DEM_PIXELS:
        return

    raise ValueError(
        "This DEM is too large to contour: the area you asked for "
        f"covers about {round(pixels):,} of its pixels, against a "
        f"limit of {MAX_DEM_PIXELS:,}. Nothing has been read yet - "
        "that count comes from the DEM's own pixel size. Clip the "
        "DEM, or narrow the extent, to the area you actually need - "
        "Tanaka contours are a map-sheet technique, and the "
        "illumination they encode is invisible at national scale."
    )


def _round_up_nicely(value):

    """
    The next 1, 2 or 5 times a power of ten at or above `value`, so a
    suggested interval reads as a number someone would actually type
    (50, 100, 200, 500) rather than 183.47.
    """

    if value <= 0:
        return 0

    power = math.floor(math.log10(value))

    for step in (1, 2, 5, 10):

        candidate = step * (10 ** power)

        if candidate >= value:
            return candidate

    return 10 ** (power + 1)


def _predicted_segment_count(contour_layer, segment_length):

    """
    How many pieces the split is about to produce: the total drawn
    contour length divided by the segment length. Measured rather than
    estimated - the lines already exist by this point - and far
    cheaper than running the split to find out.

    A close LOWER bound, not an exact count: the split produces
    ceil(length / segment_length) pieces per line, so this is short by
    up to one per contour line. Fine for a refusal threshold, and
    deliberately the safe direction - it will never refuse a job
    smaller than it claims.
    """

    if segment_length <= 0:
        raise ValueError(
            f"Segment length must be positive, got {segment_length}"
        )

    total_length = sum(
        feature.geometry().length()
        for feature in contour_layer.getFeatures()
    )

    return total_length / segment_length


def _generate_contour_segments(
    dem_layer, interval, segment_length, feedback=None, context=None
):

    """
    Contour lines from dem_layer at the given interval, split into
    roughly uniform segment_length pieces so illumination can vary
    smoothly along a line rather than in one chunk per original
    (unevenly spaced) contour vertex run.

    Raises ValueError if gdal:contour produces nothing readable,
    rather than handing an invalid layer to the split below. Measured
    2026-10-20: native:splitlinesbylength answers an invalid INPUT
    with "Could not create memory layer" - an invalid layer reports
    wkbType() == Unknown, so the sink it tries to build has no
    geometry type and cannot be created. The message names the sink,
    never the contour step that actually failed, and a live report
    spent a whole session chasing the wrong end of the pipeline
    because of it. A layer with no FEATURES is fine and is not
    guarded: a DEM flatter than one interval legitimately yields an
    empty contour layer, and the split handles that.

    Also refuses, with the real numbers, work that would not finish -
    see MAX_DEM_PIXELS and MAX_SEGMENT_COUNT above. The pixel check
    here is the EXACT one, made against the clipped DEM this is
    handed, and it runs before any contouring; what could be refused
    from the source DEM's own header was already refused before the
    clip, in generate_tanaka_contours(). The segment check runs
    between the contouring and the split, where the count is
    measured.
    """

    pixels = dem_layer.width() * dem_layer.height()

    if pixels > MAX_DEM_PIXELS:

        raise ValueError(
            f"This DEM is too large to contour: {pixels:,} pixels "
            f"({dem_layer.width():,} x {dem_layer.height():,}) against "
            f"a limit of {MAX_DEM_PIXELS:,}. Clip the DEM to the area "
            "you actually need - Tanaka contours are a map-sheet "
            "technique, and the illumination they encode is invisible "
            "at national scale."
        )

    contour_result = processing.run(
        "gdal:contour",
        {
            "INPUT": dem_layer,
            "BAND": 1,
            "INTERVAL": interval,
            "FIELD_NAME": "ELEV",
            "CREATE_3D": False,
            "IGNORE_NODATA": False,
            "NODATA": None,
            "OFFSET": 0.0,
            "EXTRA": None,
            "OPTIONS": "",
            "OUTPUT": QgsProcessing.TEMPORARY_OUTPUT
        },
        feedback=feedback,
        context=context
    )

    contour_layer = QgsVectorLayer(
        contour_result["OUTPUT"],
        "tanaka_contours_raw",
        "ogr"
    )

    if not contour_layer.isValid():

        raise ValueError(
            "Could not read the contours gdal:contour produced at "
            f"{contour_result['OUTPUT']} (interval {interval}). The "
            "contour step ran but left nothing openable, so there is "
            "nothing to split into segments."
        )

    predicted = _predicted_segment_count(contour_layer, segment_length)

    if predicted > MAX_SEGMENT_COUNT:

        suggested = _round_up_nicely(
            interval * (predicted / MAX_SEGMENT_COUNT)
        )

        raise ValueError(
            f"This would produce at least {predicted:,.0f} segments, "
            f"against a limit of {MAX_SEGMENT_COUNT:,}. Each one is "
            "sampled against the DEM twice, so the run would not "
            f"finish. Either clip the DEM, or raise the contour "
            f"interval from {interval:g} m to about {suggested:g} m "
            f"(or raise the segment length from {segment_length:g} m, "
            "which costs the same)."
        )

    split_result = processing.run(
        "native:splitlinesbylength",
        {
            "INPUT": contour_layer,
            "LENGTH": segment_length,
            "OUTPUT": QgsProcessing.TEMPORARY_OUTPUT
        },
        feedback=feedback,
        context=context
    )

    # Unlike a GDAL-wrapped algorithm, native:splitlinesbylength's
    # TEMPORARY_OUTPUT resolves to an already-loaded QgsVectorLayer
    # object directly (confirmed live), not a file path to re-wrap.
    return split_result["OUTPUT"]


def _light_vector(azimuth_degrees):

    """
    Unit vector pointing from the terrain toward the light source,
    as (easting, northing) map-unit components.
    """

    azimuth_radians = math.radians(
        azimuth_degrees
    )

    return (
        math.sin(azimuth_radians),
        math.cos(azimuth_radians)
    )


def _segment_illumination(segment_geometry, dem_provider, light_vector, sample_offset_m=UPHILL_SAMPLE_OFFSET_M):

    """
    -1 (fully shadowed) to +1 (fully lit) for one contour segment:
    the dot product of its local downhill direction (the slope's own
    aspect - the compass direction it faces, standard in every
    hillshade formula, e.g. GDAL's own `cos(azimuth - aspect)` term)
    and the light source's direction. A slope is lit when it faces
    TOWARD the light (its downhill direction points at the light
    source, i.e. the high ground behind it is on the far side, away
    from the light) - not when its uphill/peak side points at the
    light, which is the shadowed case.

    A contour segment's own bearing is always perpendicular to the
    true slope direction at that point (a contour traces constant
    elevation), so no separate aspect raster is needed - just
    whichever of the two perpendicular directions from the segment
    is lower, sampled directly from the DEM.

    sample_offset_m should be at least the DEM's own reprojected
    pixel size (see UPHILL_SAMPLE_OFFSET_PIXEL_MARGIN) - otherwise
    both perpendicular sample points routinely land in the same DEM
    pixel, and the tie-break below (always favouring perpendicular_b)
    combines with a contour's rotating tangent direction to produce a
    dense, near-uniform alternating light/dark "barcode" pattern
    regardless of true terrain relief or noise.

    Returns None if the geometry is degenerate or either sample
    point falls outside the DEM (e.g. right at its edge).
    """

    polyline = segment_geometry.asPolyline()

    if len(polyline) < 2:
        return None

    start, end = polyline[0], polyline[-1]

    dx = end.x() - start.x()
    dy = end.y() - start.y()

    length = math.hypot(dx, dy)

    if length == 0:
        return None

    tangent = (dx / length, dy / length)

    perpendicular_a = (-tangent[1], tangent[0])
    perpendicular_b = (tangent[1], -tangent[0])

    midpoint = QgsPointXY(
        (start.x() + end.x()) / 2,
        (start.y() + end.y()) / 2
    )

    point_a = QgsPointXY(
        midpoint.x() + perpendicular_a[0] * sample_offset_m,
        midpoint.y() + perpendicular_a[1] * sample_offset_m
    )

    point_b = QgsPointXY(
        midpoint.x() + perpendicular_b[0] * sample_offset_m,
        midpoint.y() + perpendicular_b[1] * sample_offset_m
    )

    value_a, ok_a = dem_provider.sample(point_a, 1)
    value_b, ok_b = dem_provider.sample(point_b, 1)

    if not (ok_a and ok_b):
        return None

    # Illumination is driven by which way the slope FACES (its aspect
    # - the downhill direction, standard in every hillshade formula,
    # e.g. GDAL's own `cos(azimuth - aspect)` term), not which way is
    # uphill - a slope whose peak sits toward the light is the one
    # turned AWAY from it, not lit by it. Confirmed live: a previous
    # version of this dotted the uphill direction directly against
    # light_vector, which put the lit/shadowed sides exactly backwards
    # relative to the chosen azimuth (e.g. with a 315 degree/NW light,
    # it lit the SE-facing slopes and shadowed the NW-facing ones -
    # the opposite of every reference hillshade convention).
    downhill = perpendicular_b if value_a >= value_b else perpendicular_a

    return (
        downhill[0] * light_vector[0]
        + downhill[1] * light_vector[1]
    )


def _smooth_illumination(raw_segments):

    """
    A centred moving average of each segment's own raw ILLUM value
    along its original contour line. raw_segments is a list of dicts
    (see _build_output_layer()), each carrying "line_id"/"order" -
    native:splitlinesbylength's own "ID"/"order" output fields,
    passed through under clearer names - confirmed live that segments
    aren't necessarily emitted in globally contiguous geometric order,
    but these two fields reliably identify which original line a
    piece came from and its position along it.

    Real-world DEM regression, not a synthetic test artifact:
    _segment_illumination() decides "which side is uphill" from just
    two raw point samples a fixed UPHILL_SAMPLE_OFFSET_M apart. On
    genuinely low-relief terrain (a gentle bathymetric shelf, for
    example - confirmed live against a real GMRT DEM, where this
    showed up as a fine alternating light/dark "barcode" pattern
    along otherwise smooth, well-formed contour lines), the true
    elevation difference across that narrow sampling window can be
    smaller than ordinary DEM noise (measurement/interpolation noise,
    or reprojection quantization), making the raw per-segment
    comparison flip essentially at random from one segment to the
    next even though the *line itself* is smooth and correctly
    traced. Confirmed via synthetic reproduction before writing this
    fix (noisy, gentle-gradient DEMs run through the real pipeline,
    including the same nearest-neighbour reprojection production code
    uses): the flip rate scales directly with the noise-to-true-
    gradient ratio, and this along-line moving average consistently
    cut it substantially - roughly halving per doubling of window
    size - without smearing away genuine, larger-scale illumination
    transitions, since the default window (9 segments x the default
    50m segment length = ~450m) is small relative to any real terrain
    feature this matters for. Widening the raw sample offset instead,
    or averaging several sample points per segment, were both tried
    first and confirmed NOT reliably effective (noise doesn't average
    out just by relocating or duplicating a single noisy read) -
    smoothing the resulting sequence is the mechanism that actually
    worked.

    Known limitation, not fixed here: for a closed contour ring, this
    doesn't wrap the window across the seam where "order" resets back
    to 0 - a small, localised residual rough spot can remain right at
    that one point per ring, negligible next to the widespread
    striping this replaces.
    """

    groups = defaultdict(list)

    for index, entry in enumerate(raw_segments):

        groups[entry["line_id"]].append(
            index
        )

    smoothed = [
        entry["illum"] for entry in raw_segments
    ]

    half_window = ILLUMINATION_SMOOTHING_WINDOW // 2

    for indices in groups.values():

        indices.sort(
            key=lambda index: raw_segments[index]["order"]
        )

        values = [
            raw_segments[index]["illum"] for index in indices
        ]

        for position, index in enumerate(indices):

            window_start = max(0, position - half_window)
            window_end = min(len(values), position + half_window + 1)

            window = values[window_start:window_end]

            smoothed[index] = sum(window) / len(window)

    return smoothed


def _build_output_layer(
    segment_layer,
    dem_layer,
    light_azimuth_deg,
    crs,
    min_elevation,
    max_elevation,
    feedback=None
):

    """
    A new memory layer holding every segment with a valid
    illumination value, plus its elevation, ready for styling.

    min_elevation/max_elevation come from dem_layer's own raw pixel
    range (see generate_tanaka_contours()), not from the drawn
    contour lines' own elevation range - contour levels are quantised
    to the interval, so they rarely reach the DEM's true min/max,
    which previously made Tanaka's colours normalise against a
    narrower range than hypsometric tint's (which already used the
    raw DEM range), a real, confirmed-live mismatch between the two
    layers over the same area. Using the same source for both fixes
    that: an identical DEM/extent now produces identical colours in
    both.

    Two passes rather than one: every segment's raw illumination is
    computed first, then smoothed along its own original contour line
    (see _smooth_illumination()) before any feature is built - the
    smoothed value needs to see every raw value on its line, including
    ones after it, so it can't be computed as each feature is built
    one at a time.

    dem_layer here is already the clipped/reprojected DEM (see
    generate_tanaka_contours()), so its own rasterUnitsPerPixelX() is
    a real metre pixel size - used to widen the perpendicular sampling
    offset passed to _segment_illumination() (see
    UPHILL_SAMPLE_OFFSET_PIXEL_MARGIN) so both sample points don't
    collapse onto the same pixel on coarse DEMs.
    """

    output_layer = QgsVectorLayer(
        f"LineString?crs={crs.authid()}",
        OUTPUT_LAYER_NAME,
        "memory"
    )

    output_layer.dataProvider().addAttributes(
        [
            QgsField("ELEV", QMetaType.Type.Double),
            QgsField("ILLUM", QMetaType.Type.Double),
            QgsField("R", QMetaType.Type.Int),
            QgsField("G", QMetaType.Type.Int),
            QgsField("B", QMetaType.Type.Int),
        ]
    )

    output_layer.updateFields()

    dem_provider = dem_layer.dataProvider()

    light_vector = _light_vector(
        light_azimuth_deg
    )

    sample_offset_m = max(
        UPHILL_SAMPLE_OFFSET_M,
        UPHILL_SAMPLE_OFFSET_PIXEL_MARGIN * dem_layer.rasterUnitsPerPixelX()
    )

    raw_segments = []

    # This loop is the slow part of the whole tool - two DEM samples
    # per segment, hundreds of thousands of segments on a sheet - and
    # it is pure Python, so no child algorithm's own feedback reaches
    # it. Cancel has to be tested here or pressing it does nothing
    # for the longest stretch of the run.
    total = segment_layer.featureCount()

    for done, segment in enumerate(segment_layer.getFeatures()):

        if cancelled(feedback):
            return None

        if feedback is not None and total > 0 and done % 500 == 0:
            feedback.setProgress(100.0 * done / total)

        illumination = _segment_illumination(
            segment.geometry(),
            dem_provider,
            light_vector,
            sample_offset_m
        )

        if illumination is None:
            continue

        raw_segments.append(
            {
                "geometry": segment.geometry(),
                "elevation": segment["ELEV"],
                "illum": illumination,
                "line_id": segment["ID"],
                "order": segment["order"],
            }
        )

    smoothed_illumination = _smooth_illumination(
        raw_segments
    )

    features = []

    for entry, illumination in zip(raw_segments, smoothed_illumination):

        if cancelled(feedback):
            return None

        red, green, blue = _hypsometric_color(
            entry["elevation"],
            min_elevation,
            max_elevation
        )

        feature = QgsFeature(
            output_layer.fields()
        )

        feature.setGeometry(
            entry["geometry"]
        )

        feature.setAttributes(
            [
                entry["elevation"],
                illumination,
                red,
                green,
                blue
            ]
        )

        features.append(
            feature
        )

    output_layer.dataProvider().addFeatures(
        features
    )

    output_layer.updateExtents()

    return output_layer


# Monochrome mode's grayscale range - dark shadow-grey to near-white
# lit, not full 0-255 black-to-white, so even a fully-shadowed
# segment stays legible against a white page background rather than
# vanishing into pure black.
MONOCHROME_SHADOW_GRAY = 40
MONOCHROME_LIT_GRAY = 235

# The three contour styling modes - see _apply_style()'s own
# docstring for what each one does.
STYLE_ELEVATION_COLOR = "elevation_color"
STYLE_MONOCHROME = "monochrome"
STYLE_ILLUMINATED_OVERLAY = "illuminated_overlay"

DEFAULT_STYLE_MODE = STYLE_ELEVATION_COLOR


def _apply_style(layer, min_width_mm, max_width_mm, style_mode=DEFAULT_STYLE_MODE):

    """
    One line symbol whose width is always data-defined by each
    feature's own ILLUM value - thick where a segment faces directly
    toward OR directly away from the light (extreme illumination or
    extreme shadow), thin only where it's perpendicular/grazing to
    the light (ILLUM near 0). Confirmed against multiple independent
    descriptions of the classic Tanaka technique (Manifold's own
    docs, the anitagraser.com tutorial) that this is meant to be
    symmetric in the *magnitude* of illumination, not a plain ramp
    from one extreme to the other - a segment fully facing the light
    should be exactly as thick as one fully in shadow, not the
    thinnest line on the map.

    Color is data-defined three different ways depending on
    style_mode:
    - STYLE_ELEVATION_COLOR (default): each feature's own precomputed
      R/G/B hypsometric-tint fields (see _hypsometric_color()) -
      color carries elevation, independently of the illumination-
      driven width. Not how any conventional Tanaka source actually
      does it (see STYLE_ILLUMINATED_OVERLAY below), but this is the
      look already shipped and approved - kept as the default.
    - STYLE_MONOCHROME: a soft grayscale blend driven by ILLUM (dark
      where shadowed, light where lit) - the classic monochrome
      Tanaka look, using MONOCHROME_SHADOW_GRAY/MONOCHROME_LIT_GRAY
      rather than full black/white so a fully-shadowed line stays
      legible standing alone against a white page.
    - STYLE_ILLUMINATED_OVERLAY: the conventional "colourful Tanaka"
      technique multiple independent sources use to combine
      elevation colour with illumination - the line itself carries
      full 0-255 black/white by ILLUM (not the softened monochrome
      range; both Overlay and Soft Light blending need true black/
      white to drive properly) and the layer's own blend mode is set
      to Soft Light, so its actual displayed colour comes from
      compositing against whatever's underneath (a Hypsometric Tint
      layer, ideally) at render time, rather than carrying independent
      elevation colour that could drift out of sync with it. Soft
      Light rather than Overlay - confirmed live against a real DEM
      with densely-packed 200m contour rings on steep terrain: Overlay
      applies its full darken/lighten swing per segment, and with many
      short (50m) segments flipping between strongly lit and strongly
      shadowed as a ring's bearing rotates around a peak, the shadowed
      sides darkened the tint's own light peak colours into a muddy
      dark red/maroon rather than the clean bright highlights
      references show. Soft Light applies a gentler version of the
      same darken/lighten effect (never pushes all the way to black/
      white the way Overlay can), which keeps the tint's own hue
      recognisable through the shading instead of overpowering it.
    """

    symbol = QgsLineSymbol.createSimple(
        {
            "color": "128,128,128",
            "width": str(min_width_mm),
            "width_unit": "MM"
        }
    )

    symbol_layer = symbol.symbolLayer(0)

    symbol_layer.setDataDefinedProperty(
        QgsSymbolLayer.Property.StrokeWidth,
        QgsProperty.fromExpression(
            f'scale_linear(abs("ILLUM"), 0, 1, {min_width_mm}, {max_width_mm})'
        )
    )

    if style_mode == STYLE_MONOCHROME:

        color_expression = (
            "color_mix_rgb("
            f"color_rgb({MONOCHROME_SHADOW_GRAY}, {MONOCHROME_SHADOW_GRAY}, {MONOCHROME_SHADOW_GRAY}), "
            f"color_rgb({MONOCHROME_LIT_GRAY}, {MONOCHROME_LIT_GRAY}, {MONOCHROME_LIT_GRAY}), "
            'scale_linear("ILLUM", -1, 1, 0, 1))'
        )

    elif style_mode == STYLE_ILLUMINATED_OVERLAY:

        color_expression = (
            "color_mix_rgb("
            "color_rgb(0, 0, 0), "
            "color_rgb(255, 255, 255), "
            'scale_linear("ILLUM", -1, 1, 0, 1))'
        )

    else:

        color_expression = 'color_rgb("R", "G", "B")'

    symbol_layer.setDataDefinedProperty(
        QgsSymbolLayer.Property.StrokeColor,
        QgsProperty.fromExpression(
            color_expression
        )
    )

    layer.renderer().setSymbol(
        symbol
    )

    # Soft Light only for the illuminated-overlay mode - explicitly
    # set back to the ordinary compositing mode for the other two
    # rather than relying on a fresh layer's own default, since this
    # is the one place that owns this layer's rendering.
    layer.setBlendMode(
        QPainter.CompositionMode.CompositionMode_SoftLight
        if style_mode == STYLE_ILLUMINATED_OVERLAY
        else QPainter.CompositionMode.CompositionMode_SourceOver
    )

    layer.triggerRepaint()


def default_insert_position(project, layer):

    """
    In the terrain stack - above Contours and the two rasters, below
    the analysis results - wherever those already are. With no
    terrain layer to place against, the top of the tree as before,
    since it's a vector overlay meant to sit above the coarser
    grid/raster layers. Only used when there's no previous layer's
    position to inherit (see core/_layer_utils.py's
    replace_named_layer()). See terrain/_layer_order.py.
    """

    insert_in_stack(project, layer, fallback=TOP)


def generate_tanaka_contours(
    dem_layer,
    extent,
    extent_crs,
    interval=DEFAULT_INTERVAL,
    segment_length=DEFAULT_SEGMENT_LENGTH,
    light_azimuth_deg=DEFAULT_LIGHT_AZIMUTH,
    min_width_mm=DEFAULT_MIN_WIDTH_MM,
    max_width_mm=DEFAULT_MAX_WIDTH_MM,
    style_mode=DEFAULT_STYLE_MODE,
    feedback=None,
    context=None
):

    """
    Build a Tanaka (illuminated) contour layer from dem_layer,
    clipped to extent. Line width is always data-defined by local
    terrain illumination relative to light_azimuth_deg (thick where a
    segment faces directly toward or away from the light, thin only
    where perpendicular/grazing to it). Color/blend mode depend on
    style_mode - see _apply_style()'s own docstring for what each of
    STYLE_ELEVATION_COLOR/STYLE_MONOCHROME/STYLE_ILLUMINATED_OVERLAY
    does. Returns the layer, or None if `feedback` reported a
    cancellation partway - see terrain/_progress.py.

    Raises ValueError, before reading anything, when the source
    pixels inside `extent` already exceed MAX_DEM_PIXELS. A run too
    large to finish can still be refused later, once the clip has
    made the count exact - see MAX_DEM_PIXELS for why it takes both.
    """

    # Before the warp, not after it. The exact pixel check lives in
    # _generate_contour_segments(), which only runs once the warp and
    # the band statistics have finished - so on 2026-11-04 a live run
    # over an India DEM spent the whole expensive part of the job
    # before reporting that the job had never been possible. That
    # DEM's own 520,318,314 pixels were already over the limit and
    # knowable from its header. docs/user-guide.md promised this was
    # refused up front; this is the line that makes that true.
    _refuse_if_source_dem_too_large(
        dem_layer,
        extent,
        extent_crs,
        context=context
    )

    # The warp, the contour, the split, and the per-segment
    # illumination pass, which is the slow one by a wide margin. All
    # four are handed the parent's own feedback - see
    # terrain/_progress.py for why they get no slice of it each. The
    # illumination pass drives the bar itself, since it is pure
    # Python and has no child algorithm to do it.
    clipped_dem = _clip_and_reproject(
        dem_layer,
        extent,
        extent_crs,
        feedback=feedback,
        context=context
    )

    if cancelled(feedback):
        return None

    min_elevation, max_elevation = _band_min_max(
        clipped_dem
    )

    segment_layer = _generate_contour_segments(
        clipped_dem,
        interval,
        segment_length,
        feedback=feedback,
        context=context
    )

    if cancelled(feedback):
        return None

    output_layer = _build_output_layer(
        segment_layer,
        clipped_dem,
        light_azimuth_deg,
        clipped_dem.crs(),
        min_elevation,
        max_elevation,
        feedback=feedback
    )

    if output_layer is None or cancelled(feedback):
        return None

    _apply_style(
        output_layer,
        min_width_mm,
        max_width_mm,
        style_mode=style_mode
    )

    return output_layer
