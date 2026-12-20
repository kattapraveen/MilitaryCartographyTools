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
- Tiles whose bands are described differently inside their files -
  a different number type, or a different "colour interpretation".
  The second sounds irrelevant to a DEM and is the one that bites:
  a GeoTIFF's single band is marked Gray, and the same heights held
  in a GeoPackage, DTED or .hgt file are marked Undefined.
  gdalbuildvrt will not join the two, skips the odd one with a
  warning, and QGIS reports "Process completed successfully". Found
  2026-11-13 against a real pair cut from the Tanzania DEM, one
  GeoTIFF and one GeoPackage: this tool, as first written, handed
  back a valid mosaic of one tile and said nothing.
- Tiles that do not fill their bounding rectangle. The hole is
  NoData, and viewshed._clamp_to_sea_level() reads NoData as sea
  level - so analysis over the gap sees flat open water where there
  is simply no data. That one is a warning rather than a refusal,
  because an L-shaped holding is a legitimate thing to have.

Those are the skips known about. gdalbuildvrt has others, and may
grow more, so nothing here relies on having listed them all: after
the mosaic is built, build_dem_mosaic() reads it back and refuses
unless every tile it was given is actually in it. See
tiles_left_out().

Military Cartography Tools
"""

import os

# Bandit flags this import (B405) and the parse in tiles_left_out()
# (B314) as XML from an untrusted source. It is not: the only file
# ever parsed is the .vrt gdal:buildvirtualraster has just written
# from the tiles the user picked, read back to check none was
# dropped. And the expat QGIS ships (2.7.4 with 3.44.12, 2.8.3 with
# 4.2.2) has refused runaway entity expansion since 2.4, while
# ElementTree never fetches external entities. Asking GDAL for the
# VRT's file list instead was tried and rejected 2026-12-20: it adds
# each source's sidecar files, which breaks the source count the
# last check in tiles_left_out() depends on. Bandit reads `nosec`
# only from the flagged line itself, hence the two markers.
import xml.etree.ElementTree as ElementTree  # nosec B405

import processing

from qgis.core import (
    QgsGeometry,
    QgsProviderRegistry,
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
    order they came in. The same raster picked twice is easy to do in
    a multiple-layer picker and is not an error worth stopping for.

    "The same raster" is judged as check_tiles() judges it - the real
    file, plus the archive member or GeoPackage table inside it - not
    by comparing source strings. Until 2026-12-20 it compared the
    strings, so one file reached through two spellings of its path (a
    symlinked folder, say) survived as two tiles and was then refused
    by check_tiles() as "two rasters kept in one GeoPackage".
    """

    seen = set()
    distinct = []

    for layer in layers:

        if layer is None:
            continue

        identity = _raster_of(layer.source())

        if identity in seen:
            continue

        seen.add(identity)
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
    tile. Everything else is refused because gdalbuildvrt drops such
    tiles and carries on: an unreadable tile, two rasters in one
    file, a mixed coordinate system, a mixed band count, and bands
    that differ in number type or colour interpretation. Each names
    the tiles concerned, so the odd ones can be found.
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

    # Before the same-file check, so a zip of tiles is told the real
    # reason rather than the GeoPackage one. QGIS's own
    # gdal:buildvirtualraster writes a tile inside an archive to
    # GDAL's input list as the archive alone - the member name is
    # dropped - so GDAL is asked to open the zip itself, cannot, and
    # builds nothing. Measured 2026-12-20 on QGIS 4.2.2 and 3.44.12;
    # gdal.BuildVRT() called directly joins the same members fine,
    # which is how the first fix for this went wrong.
    archived = [
        layer for layer in layers
        if _archive_member(layer.source())
    ]

    if archived:

        raise ValueError(
            f"{_named(archived)} "
            f"{'is' if len(archived) == 1 else 'are'} still inside "
            "a compressed archive. QGIS can show a tile straight "
            "from a zip, but the tool that builds the mosaic is "
            "handed the archive rather than the tile inside it, and "
            "cannot open that. Extract the tiles to a folder, load "
            "them from there, and join those."
        )

    by_file = {}

    for layer in layers:
        by_file.setdefault(_file_of(layer.source()), []).append(layer)

    sharing = [
        members for members in by_file.values() if len(members) > 1
    ]

    if sharing:

        raise ValueError(
            f"{_named(sharing[0])} are stored in the same file. "
            "GDAL's tools are handed the file, not the raster "
            "inside it, so they cannot join two rasters kept in one "
            "GeoPackage. Save each as its own GeoTIFF - right-click "
            "the layer > Export > Save As - and join those."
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

    # Each with its own cure. Until 2026-12-20 the two shared one
    # message, written for the colour interpretation case - "save the
    # odd ones as GeoTIFF" - which does nothing for the commonest
    # number-type clash there is: Int16 SRTM next to Float32
    # Copernicus, both already GeoTIFF.
    for describe, what, cure in (
        (
            _number_type,
            "kind of number",
            "It usually means the tiles came from different sources - "
            "SRTM stores whole metres, Copernicus decimals. Convert "
            "every tile to decimals with Raster > Conversion > "
            "Translate (Convert Format), choosing Float32 as the "
            "output data type, and join those; nothing is lost going "
            "that way round."
        ),
        (
            _colour_interpretation,
            "colour interpretation",
            "It usually means the tiles are in different file "
            "formats. Save every tile that is not already a GeoTIFF "
            "as one - right-click the layer > Export > Save As, "
            "format GeoTIFF - and join those."
        ),
    ):

        by_description = {}

        for layer in layers:
            by_description.setdefault(describe(layer), []).append(layer)

        if len(by_description) > 1:

            described = "; ".join(
                f"{_named(members)} as {description}"
                for description, members in by_description.items()
            )

            raise ValueError(
                "These DEM tiles do not all describe their heights "
                f"the same way inside their files - the {what} "
                f"differs: {described}. GDAL will not join tiles "
                "that differ in it; it leaves the odd ones out and "
                f"reports success. {cure}"
            )


def _number_type(layer):

    """The band's data type as a word - Int16, Float32 and so on."""

    data_type = layer.dataProvider().dataType(1)

    return getattr(data_type, "name", None) or str(int(data_type))


def _colour_interpretation(layer):

    """
    The band's colour interpretation as GDAL names it - "Gray" for a
    single-band GeoTIFF, "Undefined" for the same heights in most
    other formats. Meaningless for elevation, and one of the things
    gdalbuildvrt silently skips a tile over.
    """

    return layer.dataProvider().colorInterpretationName(1) or "Undefined"


def _file_of(source):

    """
    The file GDAL is handed for a raster source string: the real path
    on disk, plus the member inside it when the file is an archive. A
    raster in a GeoPackage is addressed as GPKG:<file>:<table>, a tile
    in a zip as /vsizip/<file>/<member>; the provider registry knows
    how to take both apart.

    Two tables of one GeoPackage give the same answer - that is the
    point, since gdalbuildvrt is handed the .gpkg and cannot tell
    them apart. Two members of one zip do NOT: they are different
    files, and distinct_tiles() must not merge them. Until 2026-12-20
    the member was dropped here, and two tiles from one zip were
    refused as "two rasters kept in one GeoPackage". They are still
    refused - see check_tiles() - but for the real reason.
    """

    parts = QgsProviderRegistry.instance().decodeUri("gdal", source)

    path = os.path.realpath(parts.get("path") or source)

    return (
        (parts.get("vsiPrefix") or "")
        + path
        + (parts.get("vsiSuffix") or "")
    )


def _archive_member(source):

    """
    The member's path inside an archive when `source` is a tile read
    straight out of one (/vsizip/, /vsitar/ and the like), or an
    empty string when it is an ordinary file.
    """

    return QgsProviderRegistry.instance().decodeUri(
        "gdal", source
    ).get("vsiSuffix") or ""


def _raster_of(source):

    """
    One raster's identity: its file as _file_of() gives it, and the
    table inside that file when there is one. Two GeoPackage tables
    share a file but are different rasters.
    """

    table = QgsProviderRegistry.instance().decodeUri(
        "gdal", source
    ).get("layerName") or ""

    return _file_of(source), table


def tiles_left_out(mosaic_path, layers):

    """
    The tiles among `layers` that the mosaic at mosaic_path does NOT
    contain - an empty list when all of them are in it.

    gdalbuildvrt skips any tile it will not join, prints a warning,
    and exits successfully; QGIS then reports the run as completed.
    check_tiles() refuses the reasons known about, in words. This is
    the net under it for every other reason, present and future: it
    reads the mosaic's own list of sources back and compares.

    Matched by file. Two tiles that are two tables of one GeoPackage
    share a file and cannot be told apart that way, so a short count
    with every file present reports the tiles sharing a file.
    """

    vrt_directory = os.path.dirname(os.path.abspath(mosaic_path))

    present = []

    # nosec: our own freshly written .vrt - see the import's note.
    vrt = ElementTree.parse(mosaic_path)  # nosec B314

    for element in vrt.iter("SourceFilename"):

        source = (element.text or "").strip()

        if element.get("relativeToVRT") == "1":
            source = os.path.join(vrt_directory, source)

        present.append(_file_of(source))

    left_out = [
        layer for layer in layers
        if _file_of(layer.source()) not in present
    ]

    if left_out or len(present) >= len(layers):
        return left_out

    # Fewer sources than tiles, yet every file is there: tiles that
    # share one file, of which only some made it in.
    files = [_file_of(layer.source()) for layer in layers]

    return [
        layer for layer in layers
        if files.count(_file_of(layer.source())) > 1
    ]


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
            "tile is a file on disk."
        )

    left_out = tiles_left_out(written, layers)

    if left_out:

        # An incomplete mosaic left where the user asked for a
        # mosaic is worse than none: it opens, it looks right, and
        # every analysis run against it stops at a tile edge the
        # user believes is gone.
        try:
            os.remove(written)

        except OSError:
            pass

        raise ValueError(
            f"GDAL left {_named(left_out)} out of the mosaic, "
            "without stopping and without saying why here - the "
            "reason is in the log above, on a line containing "
            "\"Skipping\". The incomplete mosaic has been removed "
            "rather than kept. The usual cure is to save the tiles "
            "it left out as GeoTIFF - right-click the layer > "
            "Export > Save As - and join those. Two rasters stored "
            "in the SAME GeoPackage cannot be joined from there at "
            "all, and need exporting for the same reason."
        )

    return written
