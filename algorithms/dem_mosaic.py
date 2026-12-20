# -*- coding: utf-8 -*-

"""
DEM Mosaic as a Processing algorithm - see terrain/dem_mosaic.py for
what it is for and why it is deliberately thin.

Military Cartography Tools
"""

import pathlib

from qgis.core import (
    QgsProcessing,
    QgsProcessingAlgorithm,
    QgsProcessingException,
    QgsProcessingParameterMultipleLayers,
    QgsProcessingParameterRasterDestination,
    QgsProcessingParameters,
    QgsProcessingUtils,
)

from ..terrain.dem_mosaic import (
    build_dem_mosaic,
    distinct_tiles,
    GAP_WARNING_FRACTION,
    OUTPUT_LAYER_NAME,
    resolutions_differ,
    uncovered_fraction,
)


class VrtDestination(QgsProcessingParameterRasterDestination):

    """
    A raster destination that only ever offers and accepts a .vrt.

    A mosaic is a virtual raster or it is nothing: written under any
    other extension the file would hold VRT XML inside a name
    promising GeoTIFF. The plain raster destination defaults to
    whatever the user's Processing settings say - normally .tif - so
    it cannot be used as it stands.

    Modelled on the class QGIS's own gdal:buildvirtualraster defines
    for the same reason (processing/algs/gdal/buildvrt.py), which is
    private to that algorithm and so cannot simply be imported.
    """

    def clone(self):
        return VrtDestination(self.name(), self.description())

    def defaultFileExtension(self):
        return "vrt"

    def createFileFilter(self):
        return "VRT files (*.vrt *.VRT)"

    def supportedOutputRasterLayerExtensions(self):
        return ["vrt"]

    def parameterAsOutputLayer(self, definition, value, context):
        return super(
            QgsProcessingParameterRasterDestination, self
        ).parameterAsOutputLayer(definition, value, context)

    def isSupportedOutputValue(self, value, context):

        output_path = QgsProcessingParameters.parameterAsOutputLayer(
            self, value, context, testOnly=True
        )

        if pathlib.Path(output_path).suffix.lower() != ".vrt":
            return False, "A mosaic is saved as a .vrt file."

        return True, ""


class DemMosaicAlgorithm(QgsProcessingAlgorithm):

    INPUT = "INPUT"
    OUTPUT = "OUTPUT"

    def name(self):
        return "demmosaic"

    def displayName(self):
        return "DEM Mosaic"

    def group(self):
        return "Terrain"

    def groupId(self):
        return "terrain"

    def createInstance(self):
        return DemMosaicAlgorithm()

    def shortHelpString(self):
        return (
            "Joins neighbouring DEM tiles into one layer, so the "
            "terrain tools can work across the boundaries between "
            "them.\n\n"
            "Every terrain tool reads a single DEM. Run one near the "
            "edge of a tile and the result stops at that edge, even "
            "when the next tile is loaded right beside it. Join the "
            "tiles here first, then choose the mosaic as the DEM.\n\n"
            "Nothing is copied. The mosaic is a small index file "
            "that points at the tiles, so it is quick to make "
            "however large they are - and it stops working if the "
            "tiles are moved or deleted. Keep them where they are.\n\n"
            "The tiles must share one coordinate system and be the "
            "same kind of file - a GeoTIFF will not join to the same "
            "heights held in a GeoPackage or a DTED file. If they "
            "differ, the tool says which tiles and how, rather than "
            "leaving the odd ones out as QGIS's own Build Virtual "
            "Raster does. Saving the odd ones as GeoTIFF cures it.\n\n"
            "Save the result as a .vrt file if you want to keep it. "
            "Left as a temporary layer, it is gone when QGIS closes."
        )

    def initAlgorithm(self, config=None):

        self.addParameter(
            QgsProcessingParameterMultipleLayers(
                self.INPUT,
                "DEM tiles to join",
                QgsProcessing.SourceType.TypeRaster,
            )
        )

        self.addParameter(
            VrtDestination(
                self.OUTPUT,
                OUTPUT_LAYER_NAME,
            )
        )

    def processAlgorithm(self, parameters, context, feedback):

        tiles = distinct_tiles(
            self.parameterAsLayerList(parameters, self.INPUT, context)
        )

        destination = self.parameterAsOutputLayer(
            parameters, self.OUTPUT, context
        )

        feedback.pushInfo(f"Joining {len(tiles)} DEM tiles.")

        # The raise is OUTSIDE the except block on purpose - see
        # algorithms/_terrain_base.py's generate() for the QGIS 3.44
        # segfault that raising from inside it produced.
        try:
            written = build_dem_mosaic(
                tiles,
                destination,
                feedback=feedback,
                context=context
            )
            refusal = None

        except ValueError as raised:
            refusal = str(raised)

        if refusal is not None:
            raise QgsProcessingException(refusal)

        if resolutions_differ(tiles):

            feedback.pushInfo(
                "The tiles are not all at the same resolution. The "
                "mosaic uses the finest; coarser tiles are resampled "
                "to match and gain no detail by it."
            )

        empty = uncovered_fraction(tiles)

        if empty > GAP_WARNING_FRACTION:

            feedback.pushWarning(
                f"These tiles leave {empty:.0%} of the mosaic empty - "
                "a mosaic is always a rectangle, and the tiles do "
                "not fill it. The terrain tools read empty ground as "
                "sea level, so a viewshed or sensor coverage that "
                "reaches into the gap will be wrong there. Add the "
                "missing tiles if you have them."
            )

        if written.startswith(QgsProcessingUtils.tempFolder()):

            feedback.pushWarning(
                "This mosaic is a temporary file and will not "
                "survive closing QGIS. To keep it, run again and "
                "choose a .vrt file to save it to."
            )

        return {self.OUTPUT: written}
