# -*- coding: utf-8 -*-

"""
DEM Mosaic - several DEM tiles presented to the terrain tools as one
layer.

Every terrain tool in this plugin reads exactly one raster layer.
That is fine until the ground of interest crosses a tile boundary,
and then it is quietly wrong: a viewshed from a sensor near the edge
of its tile stops in a straight line along that edge, because the
neighbouring tile - loaded in the same project, a few pixels away -
is never looked at. Raised by the maintainer 2026-11-04.

The answer is a GDAL virtual raster. gdal:buildvirtualraster writes a
small XML index naming the tiles and where each one sits; no pixel is
copied, the tiles stay where they are, and GDAL reads across the
seams as though they were not there. Point any terrain tool at the
result and the tile edges stop existing, leaving only the true outer
edge of the data.

It is also the answer to "should we split a DEM that is too large",
turned round. Splitting was looked at on 2026-10-20 and rejected -
see docs/roadmap.md. Nobody needs to split: a tool that clips to an
extent reads only the tiles that extent touches, so a mosaic of a
whole country costs a map-sheet run exactly what a map-sheet DEM
would.

This module is deliberately thin. QGIS already ships the tool, under
Raster > Miscellaneous > Build Virtual Raster; what it does not do is
refuse the inputs that produce a mosaic that looks right and is not:

- Tiles in different coordinate systems. gdalbuildvrt skips the odd
  ones with a warning in a log nobody reads, and hands back a mosaic
  with a hole in it.
- Tiles that do not fill their bounding rectangle. The hole is
  NoData, and viewshed._clamp_to_sea_level() reads NoData as sea
  level - so analysis over the gap sees flat open water where there
  is simply no data. That one is a warning rather than a refusal,
  because an L-shaped holding is a legitimate thing to have.

Military Cartography Tools
"""

import processing

from qgis.core import (
    QgsGeometry,
    QgsRasterLayer,
)


OUTPUT_LAYER_NAME = "DEM Mosaic"

# gdal:buildvirtualraster's own RESOLUTION and RESAMPLING indices.
# Highest resolution, so that joining a fine tile to a coarse one
# never degrades the fine one; nearest neighbour, so that where no
# resampling is needed - tiles of one resolution, which is the usual
# case - every elevation in the mosaic is exactly the one in its
# tile.
_RESOLUTION_HIGHEST = 1
_RESAMPLING_NEAREST = 0

# How much of the mosaic's bounding rectangle may be empty before it
# is worth a warning. Adjacent tiles routinely miss by a fraction of
# a pixel; a whole missing tile does not.
GAP_WARNING_FRACTION = 0.01

# Two pixel sizes within this ratio of each other are the same
# resolution - tiles cut from one source differ in the last decimal
# places, not in kind.
_RESOLUTION_TOLERANCE = 0.001


def distinct_tiles(layers):

    """
    `layers` with repeats removed, keeping the first of each and the
    order they came in. The same file picked twice is easy to do in a
    multiple-layer picker and is not an error worth stopping for.
    """

    seen = set()
    distinct = []

    for layer in layers:

        if layer is None:
            continue

        source = layer.source()

        if source in seen:
            continue

        seen.add(source)
        distinct.append(layer)

    return distinct


def _named(layers):

    names = [f"'{layer.name()}'" for layer in layers]

    if len(names) == 1:
        return names[0]

    return ", ".join(names[:-1]) + " and " + names[-1]


def check_tiles(layers):

    """
    Raise ValueError, in words written for the person running the
    tool, unless `layers` can be joined into one honest mosaic.

    Fewer than two is refused because a mosaic of one tile is the
    tile. An unreadable tile and a mixed band count are refused
    because gdalbuildvrt drops such tiles and carries on. A mixed
    coordinate system is refused for the same reason and is the one
    that actually happens: it names which tiles are in which, so the
    odd ones can be found.
    """

    if len(layers) < 2:

        raise ValueError(
            "Choose at least two DEM tiles. A mosaic joins "
            "neighbouring tiles into one layer; with a single tile "
            "there is nothing to join, and the tile itself is "
            "already what the terrain tools need."
        )

    unreadable = [layer for layer in layers if not layer.isValid()]

    if unreadable:

        raise ValueError(
            f"{_named(unreadable)} cannot be read as a raster. Check "
            "it opens on its own before joining it to anything."
        )

    by_crs = {}

    for layer in layers:

        authid = layer.crs().authid() or "an unknown system"

        by_crs.setdefault(authid, []).append(layer)

    if len(by_crs) > 1:

        described = "; ".join(
            f"{_named(members)} in {authid}"
            for authid, members in by_crs.items()
        )

        raise ValueError(
            "These DEM tiles are not all in the same coordinate "
            f"system: {described}. A mosaic can only join tiles that "
            "share one - the others would be left out, and the "
            "mosaic would have a hole where they belong. Reproject "
            "the odd ones first with Raster > Projections > Warp "
            "(Reproject), then join the results."
        )

    band_counts = {layer.bandCount() for layer in layers}

    if len(band_counts) > 1:

        raise ValueError(
            "These rasters do not all have the same number of bands, "
            "so they are not all DEMs of the same kind. A DEM has "
            "one band; check that nothing else was picked by "
            "mistake."
        )


def uncovered_fraction(layers):

    """
    How much of the tiles' common bounding rectangle none of them
    covers, from 0.0 (a filled rectangle) upwards.

    A mosaic is always a rectangle. Three tiles in an L leave the
    fourth corner inside it and empty, and that emptiness is what the
    terrain tools would read as sea level.
    """

    footprints = [
        QgsGeometry.fromRect(layer.extent())
        for layer in layers
    ]

    covered = QgsGeometry.unaryUnion(footprints)

    bounding = covered.boundingBox()

    whole = bounding.width() * bounding.height()

    if whole <= 0:
        return 0.0

    return max(0.0, 1.0 - covered.area() / whole)


def resolutions_differ(layers):

    """
    True when the tiles are not all at one pixel size. Not an error -
    the mosaic takes the finest - but worth saying, since the coarser
    tiles are resampled to match and gain no detail by it.
    """

    sizes = [
        abs(layer.rasterUnitsPerPixelX())
        for layer in layers
    ]

    smallest = min(sizes)

    if smallest <= 0:
        return False

    return max(sizes) / smallest > 1.0 + _RESOLUTION_TOLERANCE


def build_dem_mosaic(layers, destination, feedback=None, context=None):

    """
    Join `layers` into one virtual raster at `destination` and return
    the path written. Checks them first - see check_tiles() - and
    checks the result opens, so that a failure names this step rather
    than surfacing later in whichever terrain tool was handed an
    unreadable mosaic.

    The tiles are referenced, not copied: the file written is an
    index, and moving or deleting a tile afterwards breaks it.
    """

    check_tiles(layers)

    result = processing.run(
        "gdal:buildvirtualraster",
        {
            "INPUT": layers,
            "RESOLUTION": _RESOLUTION_HIGHEST,
            # One band holding every tile side by side. The
            # algorithm's own default is the opposite - each input
            # as a separate band - which is right for stacking
            # imagery and useless for joining a surface.
            "SEPARATE": False,
            "PROJ_DIFFERENCE": False,
            "ADD_ALPHA": False,
            "ASSIGN_CRS": None,
            "RESAMPLING": _RESAMPLING_NEAREST,
            "SRC_NODATA": "",
            "EXTRA": "",
            "OUTPUT": destination,
        },
        feedback=feedback,
        context=context
    )

    written = result.get("OUTPUT")

    if not written or not QgsRasterLayer(written, "dem_mosaic").isValid():

        raise ValueError(
            "Could not join the DEM tiles: gdal:buildvirtualraster "
            f"left nothing readable at {written or destination}. "
            "Check the folder exists and is writable, and that every "
            "tile is a file on disk - a raster stored inside a "
            "GeoPackage is one known case GDAL's tools cannot read "
            "from here."
        )

    return written
