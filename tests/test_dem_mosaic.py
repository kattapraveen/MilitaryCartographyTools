# -*- coding: utf-8 -*-

"""
Tests for terrain/dem_mosaic.py and algorithms/dem_mosaic.py - DEM
tiles joined into one layer, so the terrain tools can work across the
boundaries between them.

The test that matters is the last one. Every terrain tool reads one
raster layer, so a viewshed near the edge of its tile stops at that
edge even with the neighbouring tile loaded beside it. Run against
the mosaic, it must not.

Military Cartography Tools
"""

import os
import tempfile

from unittest.mock import patch

from qgis.core import (
    QgsApplication,
    QgsProcessingFeedback,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsPointXY,
    QgsProcessing,
    QgsProcessingContext,
    QgsProcessingException,
    QgsProject,
    QgsRasterLayer,
)

from .qgis_test_case import build_synthetic_ridge_dem, QgisTestCase

from MilitaryCartographyTools.algorithms import (
    DemMosaicAlgorithm,
    MilitaryCartographyProvider,
    PROVIDER_ID,
)
from MilitaryCartographyTools.algorithms.dem_mosaic import VrtDestination
from MilitaryCartographyTools.terrain import dem_mosaic
from MilitaryCartographyTools.terrain.dem_mosaic import (
    build_dem_mosaic,
    check_tiles,
    distinct_tiles,
    OUTPUT_LAYER_NAME,
    resolutions_differ,
    tiles_left_out,
    uncovered_fraction,
)
from MilitaryCartographyTools.terrain.viewshed import (
    dem_edge_shortfall,
    generate_viewshed,
)


ALGORITHM = f"{PROVIDER_ID}:demmosaic"

WGS84 = QgsCoordinateReferenceSystem("EPSG:4326")

SIZE = 200
PIXEL = 0.0001
ORIGIN_LON = 37.34
ORIGIN_LAT = -3.09

# One tile's width and height in degrees.
SPAN = SIZE * PIXEL


class _TilesTestCase(QgisTestCase):

    """
    Flat tiles on a grid: tile(0, 0) is the north-west one, column
    counting east and row counting south, each exactly abutting its
    neighbours.
    """

    def setUp(self):

        super().setUp()

        self._paths = []

        # Held on self: the Processing registry does NOT keep a
        # Python provider alive, and a collected one fails later with
        # "Error creating algorithm from createInstance()".
        self.provider = MilitaryCartographyProvider()

        QgsApplication.processingRegistry().addProvider(self.provider)


    def tearDown(self):

        QgsApplication.processingRegistry().removeProvider(self.provider)

        for path in self._paths:

            try:
                os.remove(path)
            except OSError:
                pass

        super().tearDown()


    def tile_path(self, column, row, pixel_size=PIXEL, **kwargs):

        size = int(round(SPAN / pixel_size))

        path = build_synthetic_ridge_dem(
            width=size,
            height=size,
            pixel_size=pixel_size,
            origin_lon=ORIGIN_LON + column * SPAN,
            origin_lat=ORIGIN_LAT - row * SPAN,
            ridge_height=0.0,
            **kwargs
        )

        self._paths.append(path)

        return path


    def tile(self, column, row, name=None, pixel_size=PIXEL, **kwargs):

        return QgsRasterLayer(
            self.tile_path(column, row, pixel_size=pixel_size, **kwargs),
            name or f"tile {column},{row}"
        )


    def utm_path(self, source_path):

        from osgeo import gdal

        path = tempfile.mktemp(suffix=".tif")

        warped = gdal.Warp(path, source_path, dstSRS="EPSG:32737")
        del warped  # closes it

        self._paths.append(path)

        return path


    def in_utm(self, layer, name):

        return QgsRasterLayer(self.utm_path(layer.source()), name)


    def in_geopackage(self, layer, name, table="tile", gpkg=None):

        """
        The same heights as `layer`, stored as a raster table inside
        a GeoPackage - a new one, or `gpkg` to add a second table to
        one that exists. Addressed the way QGIS addresses it:
        GPKG:<file>:<table>.
        """

        from osgeo import gdal

        options = [f"RASTER_TABLE={table}"]

        if gpkg is None:
            gpkg = tempfile.mktemp(suffix=".gpkg")
            self._paths.append(gpkg)

        else:
            options.append("APPEND_SUBDATASET=YES")

        written = gdal.Translate(
            gpkg, layer.source(), format="GPKG", creationOptions=options
        )
        del written  # closes it

        return QgsRasterLayer(f"GPKG:{gpkg}:{table}", name, "gdal"), gpkg


    def in_zip(self, paths):

        """
        The given tiles stored side by side in one zip, as the
        /vsizip/ sources QGIS opens them by.
        """

        import zipfile

        archive = tempfile.mktemp(suffix=".zip")
        self._paths.append(archive)

        members = []

        with zipfile.ZipFile(archive, "w") as zipped:

            for index, path in enumerate(paths):

                member = f"tile{index}.tif"
                zipped.write(path, member)
                members.append(f"/vsizip/{archive}/{member}")

        return members


    def as_int16(self, layer, name):

        from osgeo import gdal

        path = tempfile.mktemp(suffix=".tif")

        written = gdal.Translate(
            path, layer.source(), outputType=gdal.GDT_Int16
        )
        del written  # closes it

        self._paths.append(path)

        return QgsRasterLayer(path, name)


    def run_mosaic(self, tiles, output=QgsProcessing.TEMPORARY_OUTPUT):

        """
        The tiles reach Processing by PATH, never as layer objects -
        and a test that expects a REFUSAL must not have a
        QgsRasterLayer of its own alive anywhere in the calling
        frames either, so those tests pass paths in and never build
        one (see the two refusal tests).

        A refusal's traceback keeps the frames it passed through
        alive, and a Python-owned QgsRasterLayer still reachable
        when QGIS shuts its GDAL providers down segfaults in
        GDALClose on QGIS 3.44, well after the suite has reported
        OK. The same rule, for the same reason, as
        tests/test_terrain_algorithms.py. Relearned here on
        2026-11-13 by breaking it twice: handing over paths while
        still holding the layers they came from was not enough.
        """

        import processing

        written = processing.run(
            ALGORITHM,
            {
                "INPUT": [
                    tile if isinstance(tile, str) else tile.source()
                    for tile in tiles
                ],
                "OUTPUT": output,
            }
        )["OUTPUT"]

        self._paths.append(written)

        return written


class TestDistinctTiles(_TilesTestCase):

    def test_the_same_tile_picked_twice_counts_once(self):

        west = self.tile(0, 0)
        east = self.tile(1, 0)

        again = QgsRasterLayer(west.source(), "the west tile again")

        self.assertEqual(
            distinct_tiles([west, east, again]),
            [west, east]
        )


class TestCheckTiles(_TilesTestCase):

    def test_two_neighbours_in_one_crs_pass(self):

        check_tiles([self.tile(0, 0), self.tile(1, 0)])


    def test_one_tile_is_refused_and_told_why(self):

        with self.assertRaises(ValueError) as raised:
            check_tiles([self.tile(0, 0)])

        self.assertIn("at least two", str(raised.exception))


    def test_mixed_coordinate_systems_name_which_tile_is_in_which(self):

        """
        The refusal that earns the tool its place. gdalbuildvrt skips
        a tile in another CRS with a line in a log, and hands back a
        mosaic with a hole where it belongs.
        """

        west = self.tile(0, 0, name="west")
        east = self.in_utm(self.tile(1, 0), "east")

        with self.assertRaises(ValueError) as raised:
            check_tiles([west, east])

        message = str(raised.exception)

        self.assertIn("'west' in EPSG:4326", message)
        self.assertIn("'east' in EPSG:32737", message)
        # A way out, not just a complaint.
        self.assertIn("Warp", message)


    def test_an_unreadable_tile_is_named(self):

        broken = QgsRasterLayer("/nowhere/at/all.tif", "missing")

        with self.assertRaises(ValueError) as raised:
            check_tiles([self.tile(0, 0), broken])

        self.assertIn("'missing'", str(raised.exception))


class TestTilesGdalWouldSilentlySkip(_TilesTestCase):

    """
    gdalbuildvrt skips a tile it will not join, prints a warning, and
    exits successfully; QGIS then reports "Process completed
    successfully". Found 2026-11-13 against a real pair cut from the
    Tanzania DEM - one GeoTIFF, one stored in a GeoPackage - where
    this tool, as first written, handed back a valid mosaic of ONE
    tile and said nothing.
    """

    def test_a_geotiff_and_a_geopackage_tile_are_refused_in_words(self):

        """
        The real case. A GeoTIFF's band is marked Gray and the same
        heights in a GeoPackage are marked Undefined, and GDAL will
        not join the two.
        """

        west = self.tile(0, 0, name="west")
        east, _gpkg = self.in_geopackage(self.tile(1, 0), "east")

        self.assertTrue(east.isValid())

        with self.assertRaises(ValueError) as raised:
            check_tiles([west, east])

        message = str(raised.exception)

        self.assertIn("colour interpretation", message)
        self.assertIn("'west' as Gray", message)
        self.assertIn("'east' as Undefined", message)
        # The way out.
        self.assertIn("GeoTIFF", message)


    def test_two_geopackage_tiles_in_separate_files_are_fine(self):

        """
        It is the MIXTURE that GDAL refuses, not the format. Refusing
        every GeoPackage raster would be the easy overcorrection.
        """

        west, _ = self.in_geopackage(self.tile(0, 0), "west")
        east, _ = self.in_geopackage(self.tile(1, 0), "east")

        check_tiles([west, east])

        path = tempfile.mktemp(suffix=".vrt")
        self._paths.append(path)

        written = build_dem_mosaic([west, east], path)

        mosaic = QgsRasterLayer(written, "mosaic")

        self.assertEqual((mosaic.width(), mosaic.height()), (SIZE * 2, SIZE))
        self.assertEqual(tiles_left_out(written, [west, east]), [])


    def test_two_rasters_in_one_geopackage_are_refused_in_words(self):

        west, gpkg = self.in_geopackage(
            self.tile(0, 0), "west table", table="west"
        )
        east, _ = self.in_geopackage(
            self.tile(1, 0), "east table", table="east", gpkg=gpkg
        )

        self.assertTrue(west.isValid() and east.isValid())

        with self.assertRaises(ValueError) as raised:
            check_tiles([west, east])

        message = str(raised.exception)

        self.assertIn("'west table' and 'east table'", message)
        self.assertIn("same file", message)


    def test_a_different_kind_of_number_is_refused_in_words(self):

        west = self.tile(0, 0, name="west")
        east = self.as_int16(self.tile(1, 0), "east")

        with self.assertRaises(ValueError) as raised:
            check_tiles([west, east])

        message = str(raised.exception)

        self.assertIn("kind of number", message)
        self.assertIn("'west' as Float32", message)
        self.assertIn("'east' as Int16", message)

        # A cure that works for two GeoTIFFs - the SRTM-and-Copernicus
        # case - not the "save it as a GeoTIFF" advice that belongs to
        # the colour interpretation clash and does nothing here.
        self.assertIn("Translate", message)
        self.assertIn("Float32", message)
        self.assertNotIn("not already a GeoTIFF", message)


class TestTheNetUnderTheChecks(_TilesTestCase):

    """
    check_tiles() refuses the reasons for a skipped tile that are
    known about. tiles_left_out() does not depend on knowing: it
    reads the finished mosaic back and compares. These tests switch
    check_tiles() off and prove the net holds on its own.
    """

    def test_a_mosaic_holding_every_tile_leaves_none_out(self):

        west = self.tile(0, 0)
        east = self.tile(1, 0)

        path = tempfile.mktemp(suffix=".vrt")
        self._paths.append(path)

        written = build_dem_mosaic([west, east], path)

        self.assertEqual(tiles_left_out(written, [west, east]), [])


    def test_a_tile_missing_from_the_mosaic_is_named(self):

        west = self.tile(0, 0, name="west")
        east = self.tile(1, 0, name="east")
        north = self.tile(0, -1, name="never joined")

        path = tempfile.mktemp(suffix=".vrt")
        self._paths.append(path)

        written = build_dem_mosaic([west, east], path)

        self.assertEqual(
            [layer.name() for layer in tiles_left_out(
                written, [west, east, north]
            )],
            ["never joined"]
        )


    def test_a_tile_gdal_skips_is_caught_and_the_mosaic_removed(self):

        """
        The 2026-11-13 failure exactly, with the up-front check
        switched off: GDAL drops the GeoPackage tile and reports
        success. The run must fail naming it, and must not leave the
        one-tile mosaic lying where a whole one was asked for - it
        opens, it looks right, and everything run against it stops
        at an edge the user believes is gone.
        """

        west = self.tile(0, 0, name="west")
        east, _gpkg = self.in_geopackage(self.tile(1, 0), "east")

        path = tempfile.mktemp(suffix=".vrt")
        self._paths.append(path)

        with patch.object(dem_mosaic, "check_tiles", lambda layers: None):

            with self.assertRaises(ValueError) as raised:
                build_dem_mosaic([west, east], path)

        message = str(raised.exception)

        self.assertIn("left 'east' out of the mosaic", message)
        self.assertIn("removed", message)
        self.assertFalse(os.path.exists(path))


class TestWhatCountsAsTheSameRaster(_TilesTestCase):

    """
    Found in review 2026-12-20: the same-file check and the
    de-duplication judged "the same raster" differently, and every
    member of a zip was treated as the zip itself.
    """

    def test_tiles_inside_a_zip_are_refused_for_the_real_reason(self):

        """
        They were refused as "two rasters kept in one GeoPackage",
        which was wrong. They cannot be joined through Processing
        all the same: QGIS's own gdal:buildvirtualraster hands GDAL
        the zip without the member name. So the refusal stays and the
        reason is put right.
        """

        west, east = self.in_zip(
            [self.tile_path(0, 0), self.tile_path(1, 0)]
        )

        layers = [
            QgsRasterLayer(west, "west in zip"),
            QgsRasterLayer(east, "east in zip"),
        ]

        self.assertTrue(all(layer.isValid() for layer in layers))

        with self.assertRaises(ValueError) as raised:
            check_tiles(layers)

        message = str(raised.exception)

        self.assertIn("'west in zip' and 'east in zip' are still inside", message)
        self.assertIn("Extract", message)
        self.assertNotIn("GeoPackage", message)


    def test_two_members_of_one_zip_are_two_tiles(self):

        """
        Not merged away by de-duplication - so that the user is told
        about both, rather than told to choose at least two.
        """

        west, east = self.in_zip(
            [self.tile_path(0, 0), self.tile_path(1, 0)]
        )

        layers = [QgsRasterLayer(west, "a"), QgsRasterLayer(east, "b")]

        self.assertEqual(distinct_tiles(layers), layers)


    def test_one_file_reached_two_ways_counts_once(self):

        path = self.tile_path(0, 0)

        link = tempfile.mktemp(suffix=".tif")
        os.symlink(path, link)
        self._paths.append(link)

        first = QgsRasterLayer(path, "by its own path")
        second = QgsRasterLayer(link, "through a link")

        self.assertEqual(distinct_tiles([first, second]), [first])


    def test_two_tables_of_one_geopackage_are_not_merged_away(self):

        """
        The opposite mistake would be worse: two different rasters
        that happen to share a file, quietly reduced to one, and a
        mosaic built with a tile missing. They must both survive
        de-duplication, for check_tiles() to refuse in words.
        """

        west, gpkg = self.in_geopackage(
            self.tile(0, 0), "west table", table="west"
        )
        east, _ = self.in_geopackage(
            self.tile(1, 0), "east table", table="east", gpkg=gpkg
        )

        self.assertEqual(distinct_tiles([west, east]), [west, east])


class _Captured(QgsProcessingFeedback):

    def __init__(self):

        super().__init__()

        self.warnings = []
        self.infos = []


    def pushWarning(self, message):

        self.warnings.append(message)


    def pushInfo(self, message):

        self.infos.append(message)


class TestWhatTheAlgorithmSays(_TilesTestCase):

    """
    The three things DemMosaicAlgorithm says after a successful run.
    None of them had a test until 2026-12-20, so any could have
    stopped appearing without anything failing.
    """

    def _said(self, tiles, output=QgsProcessing.TEMPORARY_OUTPUT):

        import processing

        feedback = _Captured()

        written = processing.run(
            ALGORITHM,
            {"INPUT": tiles, "OUTPUT": output},
            feedback=feedback
        )["OUTPUT"]

        self._paths.append(written)

        return feedback


    def test_a_temporary_mosaic_says_it_will_not_survive(self):

        """
        The check is a prefix comparison against Processing's own
        temporary folder - exactly the kind that can quietly never
        match.
        """

        said = self._said([self.tile_path(0, 0), self.tile_path(1, 0)])

        self.assertTrue(
            any("will not survive closing QGIS" in m for m in said.warnings),
            said.warnings
        )


    def test_a_saved_mosaic_does_not_say_it(self):

        path = tempfile.mktemp(suffix=".vrt")

        said = self._said(
            [self.tile_path(0, 0), self.tile_path(1, 0)], output=path
        )

        self.assertFalse(
            any("will not survive" in m for m in said.warnings),
            said.warnings
        )


    def test_tiles_in_an_l_warn_how_much_is_empty(self):

        said = self._said([
            self.tile_path(0, 0),
            self.tile_path(1, 0),
            self.tile_path(0, 1),
        ])

        self.assertTrue(
            any("leave 25% of the mosaic empty" in m for m in said.warnings),
            said.warnings
        )


    def test_tiles_that_fill_their_rectangle_do_not(self):

        said = self._said([self.tile_path(0, 0), self.tile_path(1, 0)])

        self.assertFalse(
            any("of the mosaic empty" in m for m in said.warnings),
            said.warnings
        )


    def test_a_coarser_tile_is_mentioned(self):

        said = self._said([
            self.tile_path(0, 0),
            self.tile_path(1, 0, pixel_size=PIXEL * 2),
        ])

        self.assertTrue(
            any("not all at the same resolution" in m for m in said.infos),
            said.infos
        )


class TestUncoveredFraction(_TilesTestCase):

    def test_two_neighbours_fill_their_rectangle(self):

        self.assertAlmostEqual(
            uncovered_fraction([self.tile(0, 0), self.tile(1, 0)]),
            0.0,
            places=3
        )


    def test_three_tiles_in_an_l_leave_a_quarter_empty(self):

        """
        A mosaic is always a rectangle. The empty corner is NoData,
        and the terrain tools read NoData as sea level.
        """

        self.assertAlmostEqual(
            uncovered_fraction(
                [self.tile(0, 0), self.tile(1, 0), self.tile(0, 1)]
            ),
            0.25,
            places=3
        )


    def test_two_tiles_with_one_missing_between_leave_a_third_empty(self):

        self.assertAlmostEqual(
            uncovered_fraction([self.tile(0, 0), self.tile(2, 0)]),
            1.0 / 3.0,
            places=3
        )


class TestResolutionsDiffer(_TilesTestCase):

    def test_tiles_of_one_resolution_do_not(self):

        self.assertFalse(
            resolutions_differ([self.tile(0, 0), self.tile(1, 0)])
        )


    def test_a_coarser_neighbour_does(self):

        self.assertTrue(
            resolutions_differ(
                [self.tile(0, 0), self.tile(1, 0, pixel_size=PIXEL * 2)]
            )
        )


class TestVrtDestination(QgisTestCase):

    def test_it_only_ever_offers_a_vrt(self):

        destination = VrtDestination("OUTPUT", "DEM Mosaic")

        self.assertEqual(destination.defaultFileExtension(), "vrt")
        self.assertEqual(
            destination.supportedOutputRasterLayerExtensions(),
            ["vrt"]
        )


    def test_a_clone_is_still_a_vrt_destination(self):

        """
        Processing clones every parameter. A clone that fell back to
        the plain raster destination would quietly offer .tif again.
        """

        clone = VrtDestination("OUTPUT", "DEM Mosaic").clone()

        self.assertIsInstance(clone, VrtDestination)
        self.assertEqual(clone.defaultFileExtension(), "vrt")


    def test_any_other_extension_is_refused(self):

        destination = VrtDestination("OUTPUT", "DEM Mosaic")
        context = QgsProcessingContext()

        accepted, _why = destination.isSupportedOutputValue(
            "/tmp/mosaic.vrt", context
        )
        refused, why = destination.isSupportedOutputValue(
            "/tmp/mosaic.tif", context
        )

        self.assertTrue(accepted)
        self.assertFalse(refused)
        self.assertIn(".vrt", why)


class TestTheAlgorithm(_TilesTestCase):

    def test_it_is_registered_with_the_other_terrain_tools(self):

        algorithm = QgsApplication.processingRegistry().algorithmById(
            ALGORITHM
        )

        self.assertIsNotNone(algorithm)
        self.assertIsInstance(algorithm, DemMosaicAlgorithm)
        self.assertEqual(algorithm.groupId(), "terrain")


    def test_the_output_layer_is_called_dem_mosaic(self):

        algorithm = QgsApplication.processingRegistry().algorithmById(
            ALGORITHM
        )

        self.assertEqual(
            algorithm.parameterDefinition("OUTPUT").description(),
            OUTPUT_LAYER_NAME
        )


    def test_two_tiles_become_one_layer_covering_both(self):

        west = self.tile(0, 0)
        east = self.tile(1, 0)

        written = self.run_mosaic([west, east])

        self.assertTrue(written.lower().endswith(".vrt"))

        mosaic = QgsRasterLayer(written, "mosaic")

        self.assertTrue(mosaic.isValid())
        self.assertEqual(mosaic.bandCount(), 1)
        self.assertEqual(mosaic.crs().authid(), "EPSG:4326")
        self.assertEqual((mosaic.width(), mosaic.height()), (SIZE * 2, SIZE))

        extent = mosaic.extent()

        self.assertAlmostEqual(extent.xMinimum(), west.extent().xMinimum())
        self.assertAlmostEqual(extent.xMaximum(), east.extent().xMaximum())


    def test_each_tiles_own_elevations_come_through_untouched(self):

        """
        One band holding every tile side by side - NOT the GDAL
        algorithm's own default, which stacks each input as a
        separate band and would give the first tile's values
        everywhere.
        """

        west = self.tile(0, 0, base_elevation=100.0)
        east = self.tile(1, 0, base_elevation=900.0)

        mosaic = QgsRasterLayer(self.run_mosaic([west, east]), "mosaic")

        provider = mosaic.dataProvider()

        in_west, _ = provider.sample(west.extent().center(), 1)
        in_east, _ = provider.sample(east.extent().center(), 1)

        self.assertAlmostEqual(in_west, 100.0)
        self.assertAlmostEqual(in_east, 900.0)


    def test_it_can_be_saved_where_asked(self):

        path = tempfile.mktemp(suffix=".vrt")

        written = self.run_mosaic(
            [self.tile(0, 0), self.tile(1, 0)],
            output=path
        )

        self.assertEqual(written, path)
        self.assertTrue(os.path.exists(path))
        self.assertTrue(QgsRasterLayer(path, "kept").isValid())


    def test_mixed_coordinate_systems_are_refused_through_processing(self):

        """
        As a QgsProcessingException carrying the written explanation,
        not a ValueError escaping as a stack trace - the mistake made
        once already with Tanaka Contours, on 2026-10-21.
        """

        # Paths only - see run_mosaic().
        west = self.tile_path(0, 0)
        east = self.utm_path(self.tile_path(1, 0))

        with self.assertRaises(QgsProcessingException) as raised:
            self.run_mosaic([west, east])

        self.assertIn("same coordinate system", str(raised.exception))


    def test_a_single_tile_is_refused_through_processing(self):

        # A path only - see run_mosaic().
        with self.assertRaises(QgsProcessingException) as raised:
            self.run_mosaic([self.tile_path(0, 0)])

        self.assertIn("at least two", str(raised.exception))


class TestAViewshedAcrossTheSeam(_TilesTestCase):

    """
    Why any of this exists, run through the real pipeline.
    """

    def setUp(self):

        super().setUp()

        QgsProject.instance().setCrs(WGS84)

        self.west = self.tile(0, 0)
        self.east = self.tile(1, 0)

        seam = self.west.extent().xMaximum()

        # ~110 m inside the west tile, with a 1 km range.
        self.observer = QgsPointXY(
            seam - 10 * PIXEL,
            self.west.extent().center().y()
        )

        self.seam = seam


    def _east_limit_and_area(self, dem):

        viewshed = generate_viewshed(
            dem, self.observer, 2.0, 2.0, 1000.0
        )

        extent = QgsCoordinateTransform(
            viewshed.crs(), WGS84, QgsProject.instance()
        ).transformBoundingBox(viewshed.extent())

        area = sum(
            feature.geometry().area()
            for feature in viewshed.getFeatures()
        )

        return extent.xMaximum(), area


    def test_against_one_tile_it_stops_at_the_tile_edge(self):

        east_limit, _area = self._east_limit_and_area(self.west)

        self.assertLessEqual(east_limit, self.seam + PIXEL)

        self.assertEqual(
            [side for side, _ in dem_edge_shortfall(
                self.west, self.observer, 1000.0
            )],
            ["east"]
        )


    def test_against_the_mosaic_it_carries_on_into_the_next_tile(self):

        mosaic = QgsRasterLayer(
            self.run_mosaic([self.west, self.east]),
            "mosaic"
        )

        _limit_alone, area_alone = self._east_limit_and_area(self.west)
        east_limit, area = self._east_limit_and_area(mosaic)

        # Well past the seam: most of a kilometre, which at this
        # latitude is about 0.008 degrees.
        self.assertGreater(east_limit, self.seam + 0.006)

        # Flat ground, so the whole circle is visible: pi km2, against
        # a little over half of that with the east side cut away.
        self.assertAlmostEqual(area / 1e6, 3.14, delta=0.1)
        self.assertLess(area_alone, area * 0.7)

        self.assertEqual(
            dem_edge_shortfall(mosaic, self.observer, 1000.0),
            []
        )
