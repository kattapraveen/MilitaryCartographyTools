# Military Cartography Tools — User Guide

A QGIS plugin for military mapping and MGRS work: coordinate conversion,
military grid generation, and automated print-layout production.

---

## Contents

- [Installation](#installation)
- [The toolbar, at a glance](#the-toolbar-at-a-glance)
- [Coordinate Probe](#coordinate-probe)
- [Bearing / Range](#bearing--range)
- [Range Rings](#range-rings)
- [Military grids](#military-grids)
- [New Military Layout](#new-military-layout)
- [Military Layout Settings panel](#military-layout-settings-panel)
- [Print-layout toolbar](#print-layout-toolbar)
- [The four terrain tools open Processing dialogs](#the-four-terrain-tools-open-processing-dialogs)
- [DEM Mosaic](#dem-mosaic)
- [Contours](#contours)
- [Tanaka Contours](#tanaka-contours)
- [Hypsometric Tint](#hypsometric-tint)
- [Line of Sight](#line-of-sight)
- [Hillshade Combinations](#hillshade-combinations)
- [Viewshed](#viewshed)
- [Sensor Coverage](#sensor-coverage)
- [Waypoint Import/Export (GPX/KML)](#waypoint-importexport-gpxkml)
- [Map Sheet Series](#map-sheet-series)
- [Tactical Graphics - point symbol layers](#tactical-graphics---point-symbol-layers)
- [Tactical Graphics - Control Measures](#tactical-graphics---control-measures)
- [Non-NATO symbols](#non-nato-symbols)
- [Expression functions](#expression-functions)

---

## Installation

Requires QGIS 3.44 or later. Install from the [official QGIS Plugin
Repository](https://plugins.qgis.org) via **Plugins → Manage and Install
Plugins**, search for "Military Cartography Tools" — or manually:

1. Copy the `MilitaryCartographyTools` folder into your QGIS plugins
   directory (`Settings → User Profiles → Open Active Profile Folder →
   python/plugins`).
2. In QGIS, open **Plugins → Manage and Install Plugins → Installed**, and
   tick **Military Cartography Tools**.
3. A new toolbar appears with the plugin's tools.

To open the HTML user guide from inside QGIS, click **User Guide** on the
toolbar (QGIS's standard help icon, a blue book with a question mark) or
use **Help → Plugins → User Guide**. It is a file shipped inside the
plugin (`docs/user-guide-offline.html`) and opens in your web browser, so
it needs no network.

---

## The toolbar, at a glance

The toolbar has three standalone buttons (About, User Guide and
Symbology Edition) plus seven grouped dropdown buttons — click a button to open its menu, then pick
the specific tool. The same seven groups are mirrored as submenus under
**Plugins → Military Cartography Tools**, so every tool is reachable
from either place.

Left to right:

| Icon | Button | Opens |
|---|---|---|
| Grid with a highlighted square + crosshair | *(standalone)* | About / plugin info |
| Blue book with a question mark | *(standalone)* | **User Guide** — opens the HTML user guide in your web browser |
| Toggle switch | *(standalone)* | **Symbology Edition** — MIL-STD-2525D/APP-6D or MIL-STD-2525E/APP-6E; picks which standard newly added symbology layers use, see [below](#tactical-graphics---point-symbol-layers) |
| 3×3 grid | **Grid** | UTM Grid, MGRS 100km Grid, Sub Grid (10km/5km/1km spacing, itself a nested flyout), Clear Grid |
| Compass rose | **Navigation** | Coordinate Probe, Bearing / Range, Range Rings |
| Layered peaks with a contour line | **Terrain Analysis** | DEM Mosaic, Contours, Tanaka Contours, Hypsometric Tint, Hillshade Combinations, Line of Sight, Viewshed, Sensor Coverage, Regenerate Sensor Coverage |
| Location pin | **Waypoints** | Import Waypoints, Export Waypoints |
| Hexagonal frame with a centre dot | **NATO Symbols** | Every MIL-STD-2525D/E and APP-6D/E point symbol layer (Space, Air, Land, Sea Surface, Subsurface, Activities, SIGINT, Cyberspace) plus Control Measures |
| Rectangular frame with a separate dot | **Non-NATO Symbols** | The nine layers of the separate non-NATO scheme — Land Units, Land Equipment, Control Measure Points, Mines and Obstacles, Mines and Obstacles (Lines), Aviation, Ammunition and FOL, Areas, Echelons; see [Non-NATO symbols](#non-nato-symbols) |
| Printed sheet with a folded corner | **Print Production** | New Military Layout, Map Sheet Series |

Each individual tool keeps its own icon and behaviour exactly as
described in its own section below (checkable tools still show as
checked/unchecked inside the dropdown, same as they did as standalone
toolbar buttons) — grouping only changes *where* you click to reach it.

Each Layout Designer window (opened from a print layout) additionally gets
its own small toolbar with **Add/Remove Grid Frame**, **Insert Symbol**, and
a **Military Layout Settings** toggle — see their own sections below.

---

## Coordinate Probe

Click the crosshair icon to activate, then click anywhere on the map
canvas. Each click:

- Opens (or reuses) a **Coordinate Probe** window listing every click,
  newest at the top, with latitude/longitude and full-precision (1m) MGRS.
- Copies that click's MGRS coordinate to the clipboard.

The window stays open and keeps accumulating across clicks — closing it just
hides it; the next click reopens it with its history intact. **Double-click
any row** to re-copy that row's MGRS to the clipboard (handy if a later
click already overwrote it).

The tool stays active across repeated clicks, like QGIS's own
Identify/Measure tools, until you select a different tool.

---

## Bearing / Range

Click the icon to activate, then click two points on the map canvas: the
first sets the **from** point (blue cross marker), the second sets the
**to** point (red X marker) and immediately logs a reading. A third click
starts a fresh pair rather than adding to the previous one. Once both points
are set, a line with an arrowhead is drawn from the from-point to the
to-point, so the direction is visible on the map itself, not just as a
number in the log.

Each logged reading shows:

| Column | Notes |
|---|---|
| From / To | Latitude/longitude and full-precision (1m) MGRS for each point, on separate lines |
| True Az | True (geographic) azimuth from the from-point to the to-point |
| Grid Az | Azimuth relative to UTM grid north at the from-point |
| Mag Az | Azimuth relative to magnetic north at the from-point (WMM2025, current date) |
| Distance | Geodesic distance between the two points, in metres |

Grid and magnetic azimuth are both computed at the **from** point, the same
convention a paper grid-magnetic-angle diagram uses. All three azimuths and
the distance are geodesic (ellipsoid-surface) values, not flat-plane
approximations.

The **Bearing / Range** window stays open and keeps accumulating readings,
newest at the top, the same persistent-log pattern Coordinate Probe uses —
handy for logging several readings in one session rather than only ever
seeing the most recent one. Use **Clear** to empty the log. The tool stays
active across repeated pairs, like Coordinate Probe and Line of Sight, until
you select a different tool.

---

## Range Rings

Click the dashed-rings icon in the **Navigation** group for **range
rings** — geodesic circles around points, for marking an aircraft's
radius of action.

Like the four terrain tools, this one opens a **Processing dialog**
rather than a plain one. That is deliberate: it brings a progress bar
and a working **Cancel**, and a **Run as Batch** button for several
sets of points at once. It also appears in the Processing Toolbox
under *Military Cartography Tools → Planning*.

| Setting | What it does |
|---|---|
| **Points** | Any point layer. Tick **Selected features only** to ring just the bases you have selected. |
| **Radii in km** | One or more, comma separated — `600, 1200`. Each radius is a ring **type**. |
| **Ring names** | Optional, positional. Leave blank and a ring is named after its distance, e.g. "600 km". |
| **Line colour** | The four NATO standard identities — Friend blue, Hostile red, Neutral green, Unknown yellow — plus black, or **Custom…** to pick any colour. These are the same values the plugin already draws NATO control measures in. |
| **Custom colour** | Used only when Line colour is set to Custom… |
| **Line type / width** | All five QGIS pen styles — solid, dash, dot, dash dot, dash dot dot — and a width in mm. |
| **Merge overlapping rings of the same type** | On by default — see below. |
| **Label the rings** | Puts the ring's name outside the outline. |

**Merging is keyed on the ring's name**, and that is the whole point.
Rings of the *same* type union where they overlap, so three bases
sharing a 600 km combat radius give one continuous envelope — the
thing a planner actually wants to see. Rings of *different* types
never merge with each other, so a 600 km combat radius and a 1,200 km
ferry range stay as two readable outlines instead of one blob.

**The radius is a true ground distance.** Each circle is built in an
azimuthal equidistant projection centred on its own point, so a
600 km ring is 600 km everywhere, at any latitude. Buffering in
degrees — the obvious shortcut — would give an ellipse that is only
correct at the equator.

**None of Sensor Coverage's limits apply here**, despite the shared
word "range". A radius of action is pure geometry: how far an
aircraft can fly and return. There is no DEM, no line of sight and no
horizon, so a 900 km ring is perfectly ordinary and needs no
elevation data at all.

## Military grids

- **UTM Grid** — Grid Zone Designator (GZD) polygons for the current map
  extent (e.g. `37M`). Cells are 6° × 8° everywhere except the two places
  the standard itself makes an exception, both of which are drawn correctly:
  over south-west Norway (band V, 56–64°N) `31V` narrows to 3° and `32V`
  widens to 9°, and over Svalbard (band X, 72–84°N) `32X`, `34X` and `36X`
  do not exist at all, with `31X`, `33X`, `35X` and `37X` widened to cover
  that ground.
- **MGRS 100km Grid** — the 100km square grid, built from the UTM grid
  (turning this on brings the UTM grid up automatically if it isn't already
  visible).
- **Sub Grid** — 10km / 5km / 1km tactical grid lines, with on-map tick
  labels. Picking a spacing brings the UTM grid up too, since sub-grid lines
  are generated per Grid Zone Designator.
- **Clear Grid** — removes every grid layer (all sub-grid spacings
  included) and resets every toggle — a clean slate before regenerating for
  a new area.

Each grid is generated once per area and then just shown/hidden by its
toggle; panning to a new area and re-toggling regenerates it there.

---

## New Military Layout

Click the page icon to open the **New Military Layout** dialog, which
creates a fully-configured print layout in one step — QGIS's own "New
Layout" only asks for a name and starts blank.

| Field | Notes |
|---|---|
| Name | Duplicates get auto-suffixed (`My Layout (2)`, etc.) |
| Page size | `Custom`, `A0`, `A3`, `A4`, `Arch E` |
| Orientation | Landscape / Portrait |
| Width / Height | Only editable when Page size is `Custom` |
| Scale | Common scales offered, or type your own (`1:50000`, `50000`, etc.) |
| Heading line 1 / 2 | Optional. Always rendered in upper case regardless of how you type it. Leave both blank for no heading. |
| Classification | `None`, `UNCLASSIFIED`, `RESTRICTED`, `CONFIDENTIAL`, `SECRET`, `TOP SECRET` — shown as a bold banner top and bottom |

The layout it creates automatically includes:

- **North arrow** — rotates to true north automatically as the map's
  rotation/CRS/grid convergence change; no manual adjustment needed.
- **Scale bar** — "Line Ticks Up" style, auto-sized to a sensible width for
  the map's current scale.
- **Metadata block** (bottom-left) — geodetic datum, projection/GZD,
  coordinate units, map scale, project file name, page size.
- **Center of Map** label (bottom-right) — the map's centre coordinate in
  MGRS.
- **Neatline** — a thin border tracking the map frame exactly.
- **Geographic graticule** — a light-brown lat/lon overlay, auto-spaced
  15′/30′/1° depending on the map's extent, distinct from the plugin's own
  UTM/MGRS grid.
- **Grid position diagram** (bottom-left) — a small inset showing where
  this map sits in the plugin's own grid hierarchy (UTM Grid Zone
  Designator down to MGRS 100km squares), with the map's own footprint
  outlined on it — see [Map Sheet Series](#map-sheet-series) below for the
  full explanation, since every layout gets one, not just a generated
  series.
- **Classification banners**, if selected.

Every element auto-sizes the map's margins to fit whatever combination of
heading/classification you chose, so the map always fills the remaining
space rather than leaving dead margin.

---

## Military Layout Settings panel

Every Layout Designer window gets a **Military Layout Settings** dock panel
(and a matching toggle button on its toolbar, in case you close the panel
and want it back) with the same fields as the creation dialog. Change any of
them and click **Apply** to update the *existing* layout in place — page
size, scale, heading, and classification — instead of creating a new layout
for every iteration. The map's current pan position is preserved across a
resize.

---

## Print-layout toolbar

Each Layout Designer window's own small toolbar has:

- **Add Grid Frame** — adds border tick marks and coordinate annotations
  around the map, spaced automatically for the layout's current print
  scale, and hides the sub-grid layer's own on-map tick labels for that
  layout specifically (the interactive canvas keeps showing them normally).
- **Remove Grid Frame** — removes it and restores the normal on-map labels
  for that layout.
- **Insert Symbol** — places a MIL-STD-2525/APP-6 symbol directly onto the
  layout page (for a legend key, a callout, or a cover sheet, rather than a
  georeferenced feature on the map). Pick an **Affiliation**, **Symbol
  Set** and **Entity** and click **Insert**; the symbol appears near the
  top-left corner of the page as a normal, draggable/resizable picture
  item, using whichever standard the toolbar's own Symbology Edition
  setting is currently on. Deliberately minimal: no echelon, status,
  headquarters or sector modifiers — it is a static picture, not a live
  feature, so there is nothing to edit afterwards; build the symbol on a
  map layer instead if you need the fuller set of amplifiers.

This is the standard topographic/military-map convention: ticks and numbers
on the neatline rather than labels drawn over the map content.

---

## The four terrain tools open Processing dialogs

**Contours**, **Tanaka Contours**, **Hypsometric Tint** and **Hillshade
Combinations** each still have their own toolbar button, but the button
opens a **Processing dialog** rather than a plain one. That is
deliberate, and it is what these tools were missing:

- a **progress bar**, and a **Cancel** that works. These tools can run
  for minutes, and before this there was no way to tell a slow run from
  a hung one. The bar fills and starts again once for each heavy step
  of the run — the clip, then the contouring, and so on — so a bar that
  returns to the left has not restarted the run. Cancel stops it within
  a second or two at any point, not only between steps.
- **Draw on Canvas** on the extent. A plain dialog blocks the main
  window while it is open, so drawing on the map was impossible; a
  Processing dialog does not, so it works.
- **Run as Batch**, and use inside a model.
- a **destination** for the result, so you can write it straight to a
  file instead of a temporary layer.

Each also appears in the Processing Toolbox under *Military Cartography
Tools → Terrain*.

Two habits carry over from the old dialogs, unchanged. Re-running
**replaces** the existing layer rather than leaving a pile of stale
copies — switch **Replace any existing … layer** off to keep the old one
— and a layer you have dragged somewhere in the Layers panel comes back
where you left it, not at the top.

**A new terrain layer finds its own place in the stack.** It is put
where it belongs relative to the terrain layers already in the project,
which from top to bottom is: Line of Sight, Viewshed and Sensor
Coverage, then Tanaka Contours, then Contours, then Combined Hillshade,
then Hypsometric Tint. That is the ordinary order for a topographic
sheet — line work over shaded relief over the tint — and it means the
result no longer depends on which tool you happened to run first.
Generate the tint and then the contours, or the other way round, and
the panel ends up the same either way. Only the terrain layers are
placed like this; your grids and symbology are left exactly where they
are, and so is any terrain layer you have moved yourself. Between the
terrain layers there is room for your own: an overlay such as a
Viewshed or Tanaka Contours stays above your grids and symbology, and
a tint or hillshade stays below them.

---

## DEM Mosaic

Joins neighbouring DEM tiles into one layer, so the terrain tools can
work across the boundaries between them.

Every terrain tool reads **one** DEM layer. That is fine until the
ground you care about crosses from one tile into the next. Put an
observer near the edge of its tile and the viewshed stops in a straight
line along that edge — even with the neighbouring tile loaded right
beside it, because the tool never looks at a layer you did not pick.
Join the tiles first, pick the mosaic as the DEM, and the tile
boundaries stop existing. Only the true outer edge of your data is
left.

Click the tiles-and-contours icon, first in the Terrain Analysis
dropdown. Like the four tools after it, it opens a Processing dialog.

| Setting | What it does |
|---|---|
| DEM tiles to join | Tick every tile you want in the mosaic — two or more |
| DEM Mosaic | Where to save it. Leave it as a temporary layer to try it out; choose a `.vrt` file to keep it |

**Nothing is copied.** The mosaic is a small index file that points at
your tiles, so it takes a moment to make however large they are, and it
adds almost nothing to the disk. The other side of that is that it
**stops working if the tiles are moved, renamed or deleted** — keep them
where they are.

**Save it as a `.vrt` file if you want it tomorrow.** A temporary mosaic
is gone when QGIS closes, and the tool says so when you make one.

**A mosaic does not make a run slower.** A terrain tool clips the DEM to
the ground it needs before doing anything else, so it only ever reads
the tiles that ground touches. A mosaic of a whole country costs a
map-sheet run what a map-sheet DEM would. This is also why there is no
tool here for *splitting* a DEM that is too large: narrow the **Extent**
instead, and leave the data in one piece.

The tool checks several things, because each produces a mosaic that
looks right and is not. QGIS's own Build Virtual Raster quietly leaves
out any tile it will not join and reports success, which gives you a
mosaic with a hole in it; this tool refuses instead, and names the
tiles.

- **The tiles must share one coordinate system.** If they do not, the
  tool tells you which tile is in which. Reproject the odd ones with
  **Raster → Projections → Warp (Reproject)**, then join the results.
- **The tiles should all be the same kind of file.** A GeoTIFF and the
  same heights stored in a GeoPackage, a DTED file or an `.hgt` file
  describe themselves differently on the inside, and GDAL will not join
  the two — even though the heights are identical. The tool tells you
  which tiles differ. Save every tile that is not already a GeoTIFF as
  one (right-click the layer → **Export → Save As**, format GeoTIFF)
  and join those. Tiles that are *all* in the same other format are
  fine as they are.
- **The tiles must store their heights the same way.** SRTM keeps
  whole metres and Copernicus keeps decimals, and GDAL will not join
  the two even when both are GeoTIFFs — so saving them as GeoTIFF
  again changes nothing. Convert every tile to decimals instead, with
  **Raster → Conversion → Translate (Convert Format)** and **Float32**
  as the output data type, and join those. Nothing is lost going that
  way round.
- **Tiles still inside a zip must be extracted first.** QGIS can show a
  tile straight from a zip, but the tool that builds the mosaic is
  handed the zip rather than the tile inside it, and cannot open that.
- **Two rasters kept in the same GeoPackage cannot be joined from
  there.** Export each as its own GeoTIFF first.
- **Every tile you ticked is in the result, or there is no result.**
  After building the mosaic the tool reads it back and checks. If GDAL
  left a tile out for any other reason, the run fails, names the tile,
  and removes the incomplete mosaic rather than leaving it where you
  would mistake it for a whole one.
- **Tiles that do not fill a rectangle leave a gap.** A mosaic is always
  a rectangle. Three tiles in an L leave the fourth corner empty, and
  the terrain tools read empty ground as **sea level** — so a viewshed
  or sensor coverage reaching into the gap will be wrong there. The tool
  warns you and says how much is empty. Add the missing tile if you have
  it; otherwise keep your analysis clear of the gap.
- **Tiles at different resolutions are allowed.** The mosaic takes the
  finest. The coarser tiles are resampled to match and gain no detail
  by it.

---

## Contours

Click the contour-rings icon for **plain contours** — ordinary contour
lines styled the way a topographic sheet draws them. Every fifth line
is an **index contour**, drawn heavier and labelled with its height,
set into a real gap cut in the line rather than printed over it. The
lines in between are hairlines, unlabelled. Both are brown by default,
the usual convention, and you can change that.

**This is not Tanaka Contours, and the difference matters.** Tanaka
varies each line's *width* by terrain illumination, which means cutting
every contour into short segments and sampling the DEM twice for each
one. That is what makes it a map-sheet technique and nothing larger.
Plain contours do neither — one feature per line, styling by renderer —
so a whole country at a sensible interval is an ordinary run. Use
Tanaka for a 1:50,000 sheet where the relief shading earns its cost,
and this for anything smaller, where that shading would be invisible
anyway.

| Setting | What it does |
|---|---|
| **DEM layer** | Any elevation raster in your project. |
| **Extent** | The ground the contours cover. Leave it empty for the whole DEM. Narrow it to the canvas, by drawing on the map, or by typing coordinates. |
| **Contour interval** | Height between one line and the next. Opened from the toolbar, it arrives already set to whatever a sheet at the map's current scale would normally use. |
| **Index contour every N lines** | How often a line is drawn heavy and labelled. Every 5th by default; 4 and 10 both appear on real sheets. |
| **Line colour** | Brown by default. Change it to match a sheet, or for a monochrome print. |
| **Replace any existing "Contours" layer** | On by default, so re-running corrects the existing Contours layer instead of piling up copies. |
| **Contours** | Where to write the result. Leave it alone for a temporary layer, or give it a file to keep. |

**The interval suggestion follows what sheets actually use** — 20 m at
1:50,000, 50 m at 1:250,000, 200 m at 1:1,000,000 — not the bare limit
of what the eye can separate. That limit is far finer, around 1 m at
1:50,000, but a sheet drawn at it is an unreadable thicket. It is also
finer than the data supports: SRTM is accurate to roughly ±10 m
vertically, so anything below about 20 m contours the error rather than
the ground.

It is only a suggestion. Type whatever you need.

**The contours come back in your DEM's own coordinate system.** The
contouring itself has to happen in metres, so the plugin projects the
DEM into its local UTM zone first, draws the lines there, and then
brings them back. The layer you get sits in the same coordinate system
as the DEM you pointed at, so QGIS never has to convert it in order to
draw it.

That matters on a wide area. A UTM zone is six degrees of longitude
wide, and a DEM spanning more than that has no single zone that suits
all of it. A layer left in one of those zones has to be converted on
every redraw, and if that conversion goes wrong the lines can land in
the wrong place — or not appear at all — while the layer still reports
the right number of features. Coming back in the DEM's own system
avoids the conversion entirely.

## Tanaka Contours

Click the illuminated-rings icon to generate **Tanaka contours** — contour
lines whose *width* always varies by local terrain illumination: thick where
a segment faces directly toward or directly away from the light (extreme
illumination or extreme shadow), thin only where it's perpendicular/grazing
to it. This gives a sense of relief without needing a hillshade raster
underneath. *Style* (color) is one of three modes:

- **Elevation colour** (default) — the standard hypsometric ("layer tint")
  convention topographic/military maps use: shades of blue below sea level,
  then green → yellow → brown → red → white with increasing elevation above
  it. The colour range is stretched across whichever elevations are actually
  present in the area you generate — so the lowest point on screen is always
  green and the highest is always white, regardless of whether that area
  sits at 50m or 5,000m — rather than a fixed global scale, which would
  leave a single small-extent generation looking almost one flat colour.
- **Monochrome** — the classic grayscale Tanaka look, where color (dark
  where shadowed, light where lit) comes from the same illumination value
  as the line width, instead of elevation.
- **Illuminated overlay** — the conventional technique for combining
  illumination with elevation colour: the line itself is pure black/white by
  illumination, and the layer's blend mode is set to **Soft Light**, so its
  displayed colour comes from compositing against whatever's underneath at
  render time. Soft Light rather than Overlay — Overlay's stronger swing
  darkened shadowed contour rings on steep terrain into a muddy dark red
  instead of clean highlights; Soft Light gives a gentler version of the
  same effect that keeps the tint's own hue recognisable. **Use this
  together with a Hypsometric Tint layer** — without
  one, lit segments will look nearly invisible against a blank canvas (a
  warning appears in the log if no Hypsometric Tint layer exists in the
  project when you pick this mode, but the layer is still generated
  either way).

Requires a DEM (elevation raster) layer already loaded in your project;
this plugin doesn't fetch or download one for you (see "Getting a DEM"
below).

The dialog asks for:

| Field | Notes |
|---|---|
| DEM layer | Any loaded raster layer |
| Extent | The ground the contours cover. Leave it empty for the whole DEM |
| Contour interval | Vertical spacing between contour lines, in metres |
| Segment length | How finely each contour is subdivided for illumination to vary smoothly along it, in metres — smaller values give a smoother gradient at the cost of more features |
| Light azimuth | Direction the virtual light comes from, in degrees (0 = north). Defaults to 315° (north-west), matching QGIS's own hillshade default |
| Min line width (perpendicular to light) / Max line width (facing toward/away from light) | Line width at the grazing case and at either illumination extreme, in mm |
| Style | Elevation colour (default) / Monochrome / Illuminated overlay — see above |
| Replace any existing "Tanaka Contours" layer | On by default — re-running corrects the existing layer in place. Switch it off to keep the previous layer and add a new one alongside it, e.g. to compare two parameter sets |

Leave **Extent** empty and the contours cover the **DEM layer's own full
extent**, clipped and reprojected to the appropriate local UTM zone
automatically — the current map canvas view has no effect unless you ask
for it, so regenerating after tweaking a parameter produces the same
output regardless of where you've since panned or zoomed.

The tool carries a standing **caution** about generation time, and it's
a real one: a large DEM and a fine contour interval multiply together into
a lot of work. The progress bar will tell you it is alive, and **Cancel**
will stop it, but it is still the slowest tool in the plugin by a wide
margin. The two settings that cost the most are **contour
interval** (smaller means far more lines) and **segment length** (smaller
means every line is cut into more pieces, each needing its own elevation
sample). If a run is taking longer than you want to wait, crop the DEM
itself first, or start with a coarser interval and refine from there.

**Extent** sets the ground the contours cover. Leave it empty and it
covers the whole DEM. Narrow it — to the canvas, by drawing on the map,
or by typing coordinates — when the DEM covers far more ground than the
sheet you are making. This is the setting to reach for when a run is
refused as too large, and it is usually better than coarsening the
interval. Make sure an extent you typed or drew actually overlaps the
DEM you picked: one left over from a different DEM will quietly produce
nothing.

**A run that could not finish is refused with the numbers, not left to
hang.** The tool stops and tells you what you asked for: either "this
DEM is too large to contour" with the pixel count, or "this would
produce at least N segments" along with a contour interval that would
bring it back into range. Every segment is sampled against the DEM
twice, which is why the segment count — not the area — is what decides
whether a run is feasible. Clipping the DEM is usually the better
answer than coarsening the interval, since Tanaka contours are a
map-sheet technique and the illumination they encode is invisible at
national scale.

**The pixel refusal appears straight away. The segment refusal cannot.**
Too many pixels is arithmetic on the DEM's own header, so that message
comes back at once, before any of the DEM is read. The number of
segments is not knowable until the contour lines exist, so that refusal
has to wait for the contouring and takes as long as that step does. A
DEM that only becomes too large once it has been clipped — reprojecting
a raster can grow it — is refused at that point rather than at the
start.

**If a run fails for some other reason, the error names the step that
failed and the layer it failed on.** "Could not clip and reproject the DEM *name*" means the DEM
could not be read or warped — check it opens on its own, and note that a
raster stored inside a GeoPackage cannot be clipped by QGIS's own GDAL
tools. "Could not read the contours" means the contour step ran but left
nothing openable. The named step is where to look, not whatever appears
on the traceback's last line — before these checks existed, a failure in
either step surfaced two calls later as "Could not create memory layer",
which named neither.

### Getting a DEM

This plugin doesn't include a DEM downloader — that's a generic GIS task
already well covered elsewhere. If you don't already have elevation data
for your area, options include QGIS's own **Data Source Manager** (WCS
connections), or a dedicated plugin such as **SRTM Downloader** (via
**Plugins → Manage and Install Plugins**).

**For bathymetry — depth below sea level — SRTM won't help**, since it
carries land elevation only and leaves water flat. The usual free source
is **GMRT** (the Global Multi-Resolution Topography synthesis), which
serves grids over your own bounding box from its **GridServer** web
service at `https://www.gmrt.org/services/gridserverinfo.php`. There is
no dedicated QGIS downloader plugin for it, so the practical routes are
GMRT's own **GMRT MapTool** website (draw an area, download a GeoTIFF,
then add it as a raster layer), or QGIS's built-in **Download file**
Processing algorithm with a GridServer URL built by hand.

Two things worth knowing once you have bathymetry loaded. Depths arrive
as **negative** elevations, and both Line of Sight and Viewshed
deliberately clamp anything below zero up to sea level — an observer on
water sits on the surface, not the seabed. And the Hypsometric Tint's
colour ramp already has its own below-sea-level band, so a bathymetric
DEM tints correctly without any extra setup.

---

## Hypsometric Tint

Tanaka Contours colors *lines*, but the space between them is left blank.
Click the filled-colour-bands icon to generate a **Hypsometric Tint**
layer instead — a filled, full-coverage raster using the same elevation
color convention (blue below sea level, green → yellow → brown → red →
white with increasing elevation above it, stretched across whichever
elevations are actually present in the area you generate). It's a
separate layer from Tanaka Contours, meant to sit underneath it: generate
both over the same area, and the tint fills the gaps between the
contour lines rather than leaving them blank.

Requires a DEM layer already loaded in your project (see "Getting a DEM"
above). The dialog asks for:

| Field | Notes |
|---|---|
| DEM layer | Any loaded raster layer |
| Extent | The ground the tint covers. Leave it empty for the whole DEM |
| Opacity | 0–100%, default 100 |
| Hard-edged bands instead of a smooth gradient | Off by default (a smooth gradient). Switch it on for discrete colour bands instead, matching the classic banded "layer tint" look used by most published hypsometric references |
| Replace any existing "Hypsometric Tint" layer | On by default — re-running corrects the existing layer in place. Switch it off to keep the previous layer and add a new one alongside it |

Leave **Extent** empty and it covers the **DEM layer's own full
extent**, clipped and reprojected automatically — the current map canvas
view has no effect unless you ask for it. New layers are placed at the
**bottom** of the layer panel, so they won't cover any grid or contour
layers already in your project; a layer you have since dragged elsewhere
comes back where you left it.

**Tip:** for a fuller, textured relief look (closer to a shaded physical
relief map), generate a **Hillshade Combinations** layer (see below) over
the same area — it automatically sits above this one with an Overlay
blend already applied.

---

## Line of Sight

Click the two-dots-and-a-line icon to activate, then click two points on the
map canvas: the first sets the **observer**, the second sets the **target**.
Each click drops a marker on the map so it's obvious it registered — a blue
cross for the observer, a red X for the target. A small **Line of Sight**
window opens on the first click, showing each point's coordinates (both
latitude/longitude and full-precision MGRS) as you set them, and the check
runs automatically as soon as both are set.

The result is drawn as a line between the two points — **green** where the
target is visible from the observer, **red** where it's blocked — with the
total observer-to-target distance, and (if blocked) roughly how far along
the path the first obstruction is, shown in the window's own **Result**
line. Visibility accounts for both real terrain (sampled from your DEM
along the path) and earth curvature/atmospheric refraction, so even a low
target far enough away over open ground can be correctly reported as not
visible. Any elevation below sea level (open water on a bathymetric DEM)
is treated as sea level (0m) rather than the seabed's own depth — an
observer or target over water sits on the surface, not the seafloor.

Requires a DEM layer already loaded in your project (see "Getting a DEM"
above). The window also lets you set:

| Field | Notes |
|---|---|
| DEM layer | Any loaded raster layer |
| Observer height | Height above ground at the observer point, in metres (default 1.7 — average eye height) |
| Target height | Height above ground at the target point, in metres (default 0 — ground level) |
| Add as new layer | Off by default — re-running the check corrects the existing "Line of Sight" layer in place. Check this to keep the previous result and add a new one alongside it instead |
| Result | Read-only — total distance, and visible/blocked (with the blocking distance, if any) |

Adjust a height and press **Generate** to re-run the check without
re-clicking either point. Clicking a third point starts a fresh
observer/target pair rather than adding to the previous one — the observer
marker jumps to the new point and the old target marker disappears.

Unlike Tanaka Contours and Hypsometric Tint, this isn't tied to the current
map canvas extent — the DEM is clipped to a box around wherever the observer
and target actually are, so you can freely pan or zoom between clicking the
first point and the second without losing it. The tool stays active across
repeated pairs, like Coordinate Probe, until you select a different tool.

**Both points have to be on the DEM you picked.** Line of Sight reads one
DEM layer, and if either point falls outside it the tool says so and
draws nothing — it will not guess at ground it has no heights for. When
the observer is on one tile and the target on the next, join the tiles
with [DEM Mosaic](#dem-mosaic) and check against the mosaic.

---

## Hillshade Combinations

QGIS/GDAL's own hillshade tools (**Raster → Analysis → Hillshade**, or the
`gdal:hillshade` Processing algorithm) only light the terrain from a single
direction, which can hide relief that happens to run parallel to that
light. Click the hill-with-two-arrows icon to generate a **Combined
Hillshade** layer instead — it runs the hillshade calculation once per
light direction and averages the results into one blended relief layer.

Requires a DEM layer already loaded in your project (see "Getting a DEM"
above). The dialog asks for:

| Field | Notes |
|---|---|
| DEM layer | Any loaded raster layer |
| Extent | The ground the shading covers. Leave it empty for the whole DEM |
| Light directions | Two-direction (NW + NE) or Three-direction (NW + NE + S) — default Three-direction |
| Light altitude | Height of the virtual sun above the horizon, in degrees. 45° by default |
| Vertical exaggeration | Multiplies the relief. 1 is true scale; raise it to bring out gentle ground |
| Opacity | How strongly the relief shading shows through (default 100%) |
| Replace any existing "Combined Hillshade" layer | On by default — re-running corrects the existing layer in place. Switch it off to keep the previous layer and add a new one alongside it |

Leave **Extent** empty and it covers the **DEM layer's own full
extent**, clipped and reprojected automatically — the current map canvas
view has no effect unless you ask for it. The layer is
rendered in grayscale with an **Overlay** blending mode already applied
(darkens shadowed slopes and lightens sunlit ones, while keeping the
underlying colour's own hue — a plain Multiply blend was tried first but
dragged colours toward a muddy brown-purple instead), so if a Hypsometric
Tint layer already exists in your project, the new layer is placed
directly above it — the two combine automatically into a coloured,
textured relief look. If there's no Hypsometric Tint layer yet, it's
placed at the bottom of the layer panel instead, same as Hypsometric Tint
itself, so it won't cover any grid or contour layers.

---

## Viewshed

Click the radiating-arcs icon to activate, then click a point on the map:
that's the **observer**, marked with a blue cross. A small **Viewshed**
window opens showing the observer's coordinates (both latitude/longitude
and full-precision MGRS), and generates a coverage layer automatically.

Unlike Line of Sight, which checks visibility to one target point, Viewshed
sweeps every direction out to a chosen range and draws a polygon covering
just the area actually visible from the observer — green by default, in
whatever colour you pick. Ground that's out of range, or hidden behind
terrain, is left blank rather than filled in — a full coloured circle
covering the whole swept area reads as "the whole circle matters," which
was more confusing than useful in practice. Like Line of Sight, this
accounts for both real terrain and earth curvature/atmospheric
refraction, and treats any elevation below sea
level (open water on a bathymetric DEM) as sea level (0m) rather than the
seabed's own depth — an observer or target over water sits on the surface,
not the seafloor.

Requires a DEM layer already loaded in your project (see "Getting a DEM"
above). The window also lets you set:

| Field | Notes |
|---|---|
| DEM layer | Any loaded raster layer |
| Observer height | Height above ground (or water surface) at the observer point, in metres (default 1.7 — average eye height) |
| Target height | Height above ground being checked for visibility, in metres (default 0 — ground level) |
| Max distance | How far out to sweep, in metres (default 5000) |
| Opacity | How solid the visible area appears, so terrain underneath still shows through (default 65%) |
| Colour | The colour the visible area is drawn in (default green, the same green Line of Sight uses for a visible line). Useful for telling several observers' coverage apart, or for staying legible over a base map the default green disappears into |
| Outline only (no fill) | Off by default. Check it to draw just the boundary of the visible area instead of filling it, leaving whatever's underneath fully readable — worth knowing that a real viewshed breaks into many small fragments, so an outline-only result shows scatter that a solid fill visually merges together |
| Add as new layer | Off by default — clicking again corrects the existing "Viewshed" layer in place. Check this to keep the previous result and add a new one alongside it instead |

Adjust a field — including colour and outline-only — and press
**Generate** to re-run without re-clicking, or just click a different
point on the map — every click is a complete,
standalone analysis on its own, so there's no observer/target pair to keep
track of. Like Line of Sight, the DEM is clipped to a box around wherever
the observer actually is (sized from the max distance you've set), not
tied to the current map canvas extent, and the tool stays active across
repeated clicks until you select a different tool.

**If the range runs past the edge of your DEM, the tool tells you.**
Nothing beyond the DEM is analysed — the plugin will not invent
visibility over ground it has no heights for — so the viewshed stops
there, in a straight line. A message names the side and the distance:
"the 5 km range runs past the edge of the DEM to the east by 1.8 km".
That straight edge is the **edge of the data, not the edge of what can
be seen**. If you hold the neighbouring tile, join the two with
[DEM Mosaic](#dem-mosaic) and run against that; the edge goes away.

---

## Sensor Coverage

Where Viewshed answers "what can this one observer see", Sensor Coverage
answers "what does this whole sensor laydown cover" — several sensors
plotted together, with their coverage merged into one picture.

Click the two-overlapping-circles icon to open the setup dialog. Pick
your **DEM layer** and tick which of the three levels you need; the
plugin creates a **Sensor Points** layer for each. That's all the dialog
does — everything after this happens on the layers themselves.

Colour follows MIL-STD-2525 affiliation rather than being a free choice,
so a sensor laydown reads the same way as every other symbol in the
plugin: **friend blue, hostile red, neutral green, unknown yellow**. Each
band is drawn as a progressively lighter tint of that colour, so the
three levels stay tellable apart when stacked.

Affiliation is set **per sensor**, in the attribute form, so friendly and
enemy sets live happily on the same layer. **Coverage merges only between
sensors on the same side** — two friendly radars fuse into one perimeter,
but a friendly and a hostile one covering the same ground stay two
separate overlapping shapes, since one merged blob would claim a single
side holds ground the other actually covers.

### The three levels

Sensors are split by how high above themselves they can detect, each
level with its own points layer and its own coverage layer:

| Level | Detection height above the sensor |
|---|---|
| **Low Level** | Up to 3,300 m (10,000 ft) |
| **Medium Level** | 3,300 m to 7,000 m (10,000–25,000 ft) |
| **High Level** | Above 7,000 m (above 25,000 ft) |

**These bands are measured from the antenna, not from sea level**, and
that distinction matters as soon as you site anything on high ground.
A radar with a 5 m mast on a boat sits at 5 m AMSL, so a 3,300 m
capability reaches up to 3,305 m — an aircraft at 3,500 m is above it
and out of reach. Put the identical radar on a 2,000 m plateau and it
sits at 2,005 m, so the same capability now reaches 5,305 m and that
same aircraft is comfortably inside the low-level picture. Siting a
sensor higher lifts its whole band with it.

Each level draws in its own colour — green, amber and blue respectively —
so all three can be read together over the same ground. A whole band can
be shown or hidden with its own checkbox in the Layers panel. Each band
is drawn at its own **top**, so for identically sited sensors the three
nest: whatever the low-level layer covers, the medium and high layers
cover too.

### Plotting sensors

Select the **Sensor Points** layer for the level you want, toggle
editing on, and place sensors with QGIS's ordinary **Add Point** tool.
Each sensor carries its own characteristics:

| Field | Notes |
|---|---|
| Affiliation | Friend, Hostile, Neutral or Unknown (default Friend). Sets this sensor's colour, and decides which other sensors its coverage will merge with |
| Sensor height | Height of the antenna above the ground it stands on, in metres (default 5). The DEM supplies the ground elevation underneath it |
| Max detection height above sensor | How far above itself this sensor can detect, in metres — limited to that layer's own band, so a point on the Low Level layer can't be given a high-level capability by accident. Defaults to the band's ceiling |
| Maximum range | That individual sensor's own detection range, in metres (default 30,000) |
| Unique designation | Optional free text naming this sensor. Leave it blank and the sensor simply isn't labelled |
| Latitude / Longitude | Decimal degrees, filled in for you and updated whenever the sensor moves. Read-only — move the sensor to change them |
| MGRS | The same position as a full-precision MGRS reference, also updated automatically |

Range and sensor height are deliberately **not** tied to the level.
Sensors in the same band routinely differ by an order of magnitude — a
man-portable set at 5–6 m and 30 km, a vehicle-mounted one at 10–12 m
and 150 km, and a ground-based one at 10–15 m and 180 km can all be
low-level sensors — so each point carries its own figures. Only the DEM
is shared across the whole laydown.

### The coverage layer

> **Coverage is drawn when you save the layer.** Placing or moving a
> sensor does *nothing* visible until you save (**Layer ▸ Save Layer
> Edits**, or toggle the pencil off). If you've placed sensors and see
> no coverage, this is almost certainly why — the plugin reminds you in
> the message bar whenever you start editing a sensor points layer.
>
> Saving is the trigger because each sensor is a full viewshed run, and
> recomputing continuously while you drag one would make dragging
> unusable. When you need coverage redrawn without editing anything —
> after reopening a project, say, or after pointing the laydown at a
> different DEM — use **Regenerate Sensor Coverage**, next to Sensor
> Coverage on the Terrain Analysis toolbar.

Save your edits and a **Sensor Coverage** layer appears for that level,
covering everything visible from any sensor on it. Where two sensors'
coverage overlaps, the two are **merged into a single perimeter** rather
than drawn on top of each other; sensors too far apart to overlap simply
keep their own separate outlines.

Coverage is a **perimeter, not a filled shape** — the layer is a line
layer, so there is no fill to turn on. A sensor laydown is several large
overlapping areas stacked over the very terrain you're judging them
against (contours, hillshade, unit symbology), and a fill washes all of
that out even when translucent. The perimeter is the information; the
interior isn't. If you do want a filled product for a single sensor, use
the **Viewshed** tool instead.

Every level draws in its affiliation's own colour — a hostile perimeter
is the same red whichever band it belongs to — and the bands are told
apart by their line instead:

| Level | Line |
|---|---|
| **Low** | 0.3 mm, short dash |
| **Medium** | 0.5 mm, long dash |
| **High** | 0.6 mm, solid |

So each level needs just **two layers** — its sensor points and its
coverage. Designations ride on the coverage layer itself.

Each sensor's own footprint accounts for terrain, earth curvature and
atmospheric refraction, and treats water as sea level rather than seabed
depth. Unlike Viewshed, the target is modelled as **flying level at a
fixed altitude** rather than at a fixed height above whatever ground is
underneath it — so a mountain taller than the target's altitude hides
what is behind it, and the mountain itself isn't covered either. An
aircraft at 3,305 m cannot be over a 4,000 m peak.

Refraction uses the **4/3-earth model** standard for radar (k = 0.25),
rather than the optical coefficient Line of Sight and Viewshed use. That
pushes the horizon out roughly 15% further than an optical sightline —
on a long-range set, tens of kilometres.

Coverage updates itself: move a sensor with the vertex tool, correct a
range in the attribute form, add or delete a point, and that level's
coverage redraws when you **save your edits**. Only the level you edited
is recomputed — the other two bands are left alone. Regeneration is
deliberately tied to saving rather than to every intermediate drag
position, because each sensor on the layer means a full viewshed
computation and re-running that continuously through a drag would make
the drag itself unusable.

Deleting the last sensor on a level removes that level's coverage layer,
rather than leaving a shape behind claiming ground nothing covers any
more.

### Naming sensors on the perimeter

Give a sensor a **Unique designation** and its name is drawn just
outside the perimeter, in that sensor's own affiliation colour. No extra
layer is involved — the coverage layer holds one feature per sensor,
each being that sensor's own stretch of the outline, so each carries its
own name.

Each sensor labels *its own stretch* of the perimeter. Where two
same-side coverages overlap, the swallowed arc is no longer part of any
boundary, so each name sits on the piece of the outline that its own
sensor actually contributes — two merged radars produce one perimeter
with two names on their respective halves of it, not one name for the
pair. A sensor whose footprint falls entirely inside a larger *same-side*
one contributes no perimeter and so is not labelled.

An opposing sensor's footprint doesn't take a perimeter away, though.
A hostile coverage lying over a friendly one leaves the friendly
boundary drawn exactly as it was — the two are separate overlays — so
both keep their names.

An unnamed sensor still draws its stretch of the perimeter; it simply
isn't labelled. Labels are set to display even where they collide, so
none is silently dropped, and each sits just outside the coverage rather
than inside it.

### When the DEM runs out before the range does

Analysis is bounded by your DEM. Give a sensor a range larger than the
terrain you have loaded and its coverage stops at the DEM's edge — often
tracing the DEM's own rectangle, straight edges and corners included.

That straight edge is the tool telling you it **ran out of terrain**, not
a coverage limit it worked out.

**The tool says so, once.** When a save leaves sensors reaching past the
edge of the DEM, a message names them — up to four by designation, the
rest counted. It appears when *which* sensors are cut off, or on which
sides, has changed since it last told you, and not on every save:
coverage regenerates each time you save, and a warning repeated each
time would be noise you learned to ignore. So if you saw the message
once and have only been nudging the same sensors since, its silence
does not mean the edge has gone away.

If you hold the neighbouring DEM tiles, join them with
[DEM Mosaic](#dem-mosaic), then reopen Sensor Coverage and choose the
mosaic as the DEM. Otherwise, if a perimeter looks suspiciously
rectangular, check your range against your DEM's extent before reading
anything into it.

**A sensor placed off the DEM altogether draws nothing, and the tool
names it.** The rest of the laydown is still drawn — one misplaced
sensor does not stop the others — and a message tells you which sensors
were left out, once, on the same rule as above. Move the sensor onto
the DEM, or join in the tile it stands on.

### Sensor points are temporary until you make them permanent

The sensor points layers are **scratch layers**, like every layer this
plugin creates. Saving the project keeps the layer, its fields, its
styling and its DEM — but **not the sensors you placed**. Reopen the
project and you'll find the layer there and empty.

To keep a laydown, right-click each Sensor Points layer ▸ **Make
Permanent**, save it to GeoPackage, and then save the project. The layer
keeps working exactly as before — coverage is matched by layer *name*,
not by how it stores its data — so long as you don't rename it.

The coverage layers need nothing: they're derived output and are rebuilt
from the points whenever you save an edit, or on demand with
**Regenerate Sensor Coverage**.

### On maximum ranges

The maximum range field is that sensor's own detection range — the
plugin doesn't compute one for you, because the real limit is the
sensor's own capability far more often than it is the horizon. For
reference, though, curvature alone puts a hard ceiling on any sightline.
Using the radar 4/3-earth model, the horizon distance for something at
height *h* metres is roughly `4.12 × √h` km, and the maximum range
between sensor and target is the sum of both horizons. For a 5 m mast at
sea level:

| Detection height above the sensor | Curvature ceiling |
|---|---|
| Ground level (0 m) | ~9 km |
| 3,300 m (10,000 ft) | ~246 km |
| 7,000 m (25,000 ft) | ~354 km |
| 30,000 m | ~723 km |

**Coverage stops at the edge of your DEM.** Analysis needs terrain
data, so a sensor whose range reaches past the DEM is bounded by the
DEM rather than by its range — the plugin will not compute visibility
over ground it has no elevation for. If a coverage outline looks
suspiciously like the rectangle of your DEM, that's what has happened,
and you need a wider DEM to see the sensor's full reach.

Those are unobstructed-atmosphere ceilings, not suggested values —
terrain cuts real coverage well below them anywhere that isn't open flat
ground, and at medium and high level a sensor's own range binds long
before curvature does. Note that these grow when the sensor is sited
higher, since both the sensor's own horizon and the target's altitude
rise together.

### What is deliberately not modelled

Antenna tilt limits, beam width, and RF path loss are all left out. Path
loss in particular (Longley-Rice, ITU-R P.1812 and similar) needs
frequency, transmit power, antenna gain, receiver sensitivity and ground
constants — supply guesses for those and you get a confident-looking
signal contour built on invented numbers. This tool models geometry
only: terrain, curvature, and the range you state. It claims what it
knows and nothing more.

Requires a DEM layer already loaded in your project (see "Getting a DEM"
above). Reopen the dialog at any time to add a level you skipped, or to
point an existing laydown at a different DEM.

---

## Waypoint Import/Export (GPX/KML)

Two separate actions — **Import Waypoints** reads waypoints from a GPX or
KML file; **Export Waypoints** writes a point layer out to one. Both attach
an MGRS grid reference, since neither format has any native concept of it.

**Import Waypoints:**

1. Click the icon, then **Browse...** to pick a `.gpx` or `.kml` file.
2. Click **Import**. A new point layer is added (named after the file),
   with every field the source file already had, plus a new **mgrs**
   field computed from each waypoint's own position — the original
   name/label field is left untouched alongside it.

**Export Waypoints:**

1. Click the icon, choose a point layer already in your project, and pick
   a format (**GPX** or **KML**).
2. **Browse...** to pick a destination file, then click **Export**.
3. Each waypoint's **name** (the field a GPS unit or ATAK actually
   displays) is set to its MGRS grid reference. If the source layer has
   its own name/label field, it's preserved as a separate description
   field alongside it.

Both `.gpx` and `.kml` are supported; `.kmz` (zipped KML) isn't. A GPX
file's **routes**/**tracks** aren't imported — only standalone waypoints.

---

## Map Sheet Series

Click the icon to batch-generate a numbered series of print sheets tiling
the **current map extent** — for producing a full set of standard-size
map sheets over a large area of operations, rather than one layout at a
time.

The dialog asks for the same page size/orientation/scale/heading/
classification fields as New Military Layout — every sheet in the series
shares them. Click **OK** and a grid of sheets is generated to cover the
current extent edge-to-edge (no gaps or overlap), each registered as its
own print layout (see **Project → Layouts Manager** to open one) — they
aren't opened individually, since a large series could mean dozens of
Designer windows at once.

**Sheet naming**: each sheet is named after the real MGRS grid square its
own centre falls in — `{GZD} {100km square} #{N}`, e.g. `37M EN #1`. No
invented numbering scheme: `37M` is the UTM Grid Zone Designator and `EN`
the MGRS 100km square, the same grids the UTM Grid and MGRS 100km Grid
tools already generate. The `#N` at the end disambiguates sheets that
share the same square — normal at any practical print scale, since one
100km square is much larger than a typical sheet — and restarts at 1 for
each distinct square rather than counting the whole series, so it never
implies an ordering across the series.

**Grid position diagram**: every layout this plugin creates — a single
New Military Layout as much as one sheet in a series — gets a small inset
in the map's bottom-left corner showing exactly where it sits in that same
grid hierarchy, picked automatically from how much of it the map's own
extent actually spans:

- A small-scale map spanning more than one UTM Grid Zone Designator shows
  a mosaic of the relevant GZDs (e.g. `37M`, `38M`).
- A map that fits within one GZD but spans more than one MGRS 100km
  square shows a mosaic of those squares instead (e.g. `EN`, `FN`).
- A large-scale map (1:50,000 or finer) that fits entirely inside a single
  100km square just shows that one square.

In every case, the map's own footprint is outlined on the diagram at its
actual position and proportions — not just "which cell is closest" — so a
sheet that doesn't align to a grid boundary still shows exactly where
within the shown square(s) it sits.

A page size/scale combination that would produce more than 200 sheets is
rejected with a warning instead of silently generating an impractically
large, slow-to-build series — zoom in to a smaller extent or choose a
larger scale denominator instead.

---

## Tactical Graphics - point symbol layers

Eight actions inside the toolbar's **NATO Symbols** dropdown (see [The
toolbar, at a glance](#the-toolbar-at-a-glance)), each adding one or
more point layers where every feature automatically renders as the
correct military symbol under whichever edition the layer was built
against (MIL-STD-2525D/APP-6D by default, or MIL-STD-2525E/APP-6E - see
[Symbology edition](#tactical-graphics---point-symbol-layers) below),
drawn from its own attributes. There's no dialog and no separate symbol
picker: each layer is created empty and ready to use immediately.

**Placing a symbol**: use QGIS's own native point editing tools (toggle
editing, **Add Point Feature**) to click a location — the same tools
you'd use for any other point layer, with full undo/snapping/
vertex-editing. Filling in the attribute form that appears (or opening
it later from the attribute table) sets the symbol. Every layer shares
the same core fields:

| Field | Notes |
|---|---|
| Affiliation | Friend / Hostile / Neutral / Unknown |
| Entity | The full entity vocabulary for that layer's own domain — open the dropdown to see every option; see the table below for scope/size per layer |
| Status | Present / Planned (planned symbols render with a dashed outline) |
| Unique designation | Free-text label (e.g. "1-501 IN") |
| Rotation | Degrees, clockwise from north — default 0. Turns the whole symbol, amplifiers included (echelon ticks, unique designation text), as one picture rather than just the base icon. |
| Scale | Percent of the symbol's own default size — default 100. |

Some layers add further fields, since MIL-STD-2525D's own amplifier
tables don't apply the same fields to every domain (a battalion has an
Echelon; a single ship or aircraft doesn't):

| Layer(s) | Echelon | Headquarters | Sector 1 / 2 Modifier | Dimension |
|---|---|---|---|---|
| Land Unit | ✅ | ✅ | ✅ / ✅ | — |
| Land Civilian / Installation | — | ✅ | ✅ / ✅ | — |
| Land Equipment | — | ✅ | ✅ / — (no sector 2 in this appendix) | — |
| Space, Air, Sea Surface, Subsurface | — | — | ✅ / ✅ | — |
| Activities | — | — | ✅ / — (no sector 2 in this appendix) | — |
| Mine Warfare | — | — | — | — |
| SIGINT | — | — | ✅ / — (no sector 2 in this appendix) | ✅ |
| Cyberspace | — | — | — (no modifiers at all in this appendix) | — |

**Echelon** (where present): Unspecified, Team/Crew, Squad, Section,
Platoon, Company, Battalion, Regiment, Brigade, Division, Corps, Army,
Army Group, Theater, or Command (Table D-III of the Land appendix — the
three highest levels were added 2026-08-09; every layer above with an
Echelon column already has them, nothing further to enable).
**Headquarters** (where present): a checkbox marking the symbol as
a headquarters element. **Sector 1/2 Modifier** (where present): a
second small icon shown beside the main one — e.g. a ship's warfare
role, a submarine's propulsion type, or (Activities/SIGINT) a crime/
IED/incident qualifier or a radar/jammer category — each with an
explicit **"(None)"** option. **Dimension** (SIGINT only): Space / Air /
Land / Sea Surface / Subsurface — SIGINT's four entities (Signal
Intercept, Communications, Jammer, Radar) mean the same thing in every
dimension, so this field picks which of the five underlying symbol sets
the point actually belongs to, instead of a separate layer per
dimension.

**The eight actions / nine layers**:

**Layer names dropped their "Tactical Graphics - " prefix 2026-08-09**
(at the maintainer's request) — the QGIS Layers panel sidebar is narrow,
and with nine of these layers active at once the prefix pushed the part
that actually distinguishes them off the visible edge. The toolbar
dropdown/menu action labels dropped the same prefix, for consistency.

| Toolbar action | Layer(s) added | MIL-STD-2525D | Coverage |
|---|---|---|---|
| Space | "Space" | Appendix B (symbol sets 05, 06 merged) | Full vocabulary — every space platform/equipment entity, plus Space Missile folded in |
| Air | "Air" | Appendix C (symbol sets 01, 02 merged) | Full vocabulary — every air platform entity, plus Air Missile folded in |
| Land | "Land Unit", "Land Civilian", "Land Equipment", "Land Installation" (four layers, one click) | Appendix D (symbol sets 10, 11, 15, 20) | Land Civilian: full vocabulary. Land Equipment and Land Installation: essentially the full standard, including complete law-enforcement families. Land Unit: still a curated common-vocabulary subset organised by functional area (maneuver, fires, air defense, combat support, intelligence, combat service support) — every other layer above it was widened first. Not the full spec on Land Unit yet — the rendering engine already supports the complete standard, so widening it further is a vocabulary-only change |
| Sea Surface | "Sea Surface" | Appendix E (symbol set 30) | Full vocabulary — every surface vessel entity, including "Own Ship" and "Fused Track" |
| Subsurface | "Subsurface", "Mine Warfare" (two layers, one click) | Appendix F (symbol sets 35, 36) | Full vocabulary for both, including Mine Warfare's confidence-level (1-5) sub-variants for each mine position |
| Activities | "Activities" | Appendix G (symbol set 40) | Full vocabulary — incidents, civil disturbance, operations, fire/hazmat events, transportation incidents, natural events, and personalities |
| SIGINT | "SIGINT" | Appendix J (symbol sets 50-54, one per Dimension) | Full vocabulary — 4 entities (Signal Intercept, Communications, Jammer, Radar) × the full 64-entry sector 1 modifier list (radar/jammer/comms categories) |
| Cyberspace | "Cyberspace" | Appendix L (symbol set 60) | Full vocabulary — 50 entities (botnets, infections, network health/status, device types and domains, cyber effects) |

The symbol updates immediately as soon as the attributes are saved — no
regenerate step. These are a genuinely different kind of layer from
every other tool in this plugin: their content is hand-placed
operational data, not something derived from a DEM or grid, so running
a toolbar action again never touches an existing layer of the same name
(it warns instead of risking any data loss) — rename an existing layer
first if you deliberately want a second one.

**Symbol rendering**: powered by the open-source
[milsymbol](https://github.com/spatialillusions/milsymbol) library
(MIT license, see `THIRD_PARTY_NOTICES.md`), running entirely offline
in-process — no network access, no external services. These are only
the point-symbol layers; control measures (phase lines, boundaries,
objectives, NAIs) are a separate feature — see below.

**Not covered**: MIL-STD-2525D Appendix I (Meteorological and
Oceanographic — METOC) symbology isn't built. Unlike every layer above,
milsymbol has no support for it at all, so its roughly 400 symbols
(pressure systems, fronts, sea ice, wave heights, and similar) would all
be custom hand-drawn graphics rather than a lookup into an existing
renderer — a scope decided not worth building without a concrete need.
If you need METOC symbology, open an issue or a pull request and we can
scope it together.

**Symbology edition (MIL-STD-2525D/E, APP-6D/E)**: a **Symbology
Edition** menu on the toolbar picks which standard NEWLY ADDED point
symbol layers (and Control Measures layers, below) are built against —
either "MIL-STD-2525D / APP-6D" (the default) or "MIL-STD-2525E /
APP-6E". It's a plugin-wide setting, remembered between sessions, not a
per-feature choice — an individual symbol can't mix editions, because
the standard itself defines the Entity and Sector 1/2 Modifier
vocabularies differently per edition.

Switching the setting **never changes a layer already in your
project** — each layer's own symbol rendering is fixed at the moment
it's created, and a layer added before this setting existed keeps
working exactly as it always has (read as MIL-STD-2525D). Both editions
of the same layer type can exist side by side in one project: adding
"Air" once under each edition gives you two distinct layers, named "Air
(2525D/6D)" and "Air (2525E/6E)" so they're never confused with each
other in the Layers panel — adding the identical layer a third time
under an edition you've already used is still refused, same
data-safety guard as every other layer here.

MIL-STD-2525E's own vocabulary is substantially larger than 2525D's for
some domains (Land Unit in particular) and drops a handful of 2525D
codes it retired outright. APP-6E is not built as a fully separate
vocabulary — it shares MIL-STD-2525E's symbology closely enough that
the "2525E/6E" edition serves both; if you specifically need APP-6E's
own wording or modifier tables and hit a gap, open an issue.

---

## Tactical Graphics - Control Measures

Click the icon for a dropdown with one entry per Appendix H logical
group (2026-08-09 - previously a single click that added every control
measure layer at once, split up at the project maintainer's own request
so this doesn't keep growing into one unwieldy pile as more of Appendix
H gets built):

- **C2 Measures** — adds a "Lines" layer, an "Areas" layer, and a
  "Points" layer (H.5.5/H.5.9/H.5.10, described below).
- **Sustainment Points**, **Supply Control Measures**, **Mission
  Tasks** — one menu entry per table (H.5.24/H.5.25/H.5.26, described
  further down this section). Sustainment Points adds only its own
  point layer; Supply Control Measures adds a "Supply Points" layer
  plus a lines layer and an areas layer (named for what it adds, not
  "Supply Points", since that name would promise only the one); Mission
  Tasks also adds a lines layer alongside its own points.

Each layer is created empty and ready to use immediately; there's no
dialog, and clicking an entry again never replaces a layer that already
exists (each is checked independently, so it only adds back whichever
ones are still missing).

**Every Points layer under Control Measures also has a Rotation
field** (degrees, clockwise from north — default 0) **and a Scale
field** (percent of the symbol's own default size — default 100),
alongside its own Affiliation/Entity/Status/Unique designation fields
— the same two fields every point-symbol layer described in
[Tactical Graphics - point symbol layers](#tactical-graphics---point-symbol-layers)
has. Rotating or scaling a symbol carries its own amplifiers along
with it as one picture. Lines and Areas layers don't have these
fields — only Points.

**Appendix H is complete** — every one of its logical groups was rebuilt
and verified one section at a time, finishing 2026-08-16. C2
Measures' Lines layer offers **Boundary** and **Light Line**;
its Areas layer offers **Area of Operations**, **Named Area of
Interest**, **Target Area of Interest**, and **Airfield Zone** (H.5.5/
Table H-IV and H.5.9/Table H-V, verified against the real MIL-STD-2525D
template pictures 2026-08-09); its Points layer offers all 22 of Table H-VI's own
command-and-control point types (Checkpoint, Contact/Coordination/
Decision Point, Fly-To Point, Rally Point, and similar - added
2026-08-10, moved out of the shared Control Measure Points layer that
used to sit alongside these and has since been retired; two entries this layer briefly
carried, Target Handover and Key Terrain, were removed again the same
day once cross-checked against the real standard text and found not to
exist in Table H-VI, or anywhere in MIL-STD-2525D at all) - every other
line/area measure type from an earlier,
less rigorous build pass was removed rather than left half-verified
alongside these, so what's in each dropdown is always exactly what's
actually been checked. Every other Appendix H logical group (Maneuver,
Defensive, Offensive, Airspace, Maritime, Obstacles, CBRN, Sustainment,
Supply, Mission Tasks, Intelligence, and the rest) has its own dropdown
entry and its own layer(s), built and verified the same way - see
docs/roadmap.md's own "Appendix H — complete" section for the ledger.
Every H.5.x group now has its own point layer: the shared
Control Measure Points layer that used to hold whatever hadn't been
split out yet was emptied and retired on 2026-08-14, when
Sustainment/Supply/Mission Task Points took its last 21 entries. It
had previously handed off Table
H-VI (now on C2 Measures), Table H-IX (now on Defensive Control
Measures), Table H-XI's Point of Departure (now on Offensive Control
Measures), Table H-XIII (now on Airspace Control Measures), Table
H-XIV (now on Maritime Control Measures) and Table H-XVII (now on
Target Control Measures).

**Drawing a Boundary**: use QGIS's own native line editing tools (toggle
editing, **Add Line Feature**) to digitize the line between two units,
then fill in its attribute form. A Boundary is the two-unit shape
MIL-STD-2525D Table H-III describes:

- **Unique designation** / **Far designation** — the near and far unit's
  own designation (e.g. "2ID (USA)" / "52ID (GBR)"), shown stacked above
  and below the echelon amplifier. Always rendered in upper case
  regardless of what you type, per MIL-STD-2525D's own Labeling rule
  (Appendix H, H.5.4: "All text labeling shall be in upper case
  letters").
- **Status** — Present (solid line) or Planned / Anticipated / On Order
  (dashed line), per Table H-I.
- **Echelon** — Team/Crew through Theater, plus Command (Table D-III of
  the Land appendix) - draws the matching amplifier (Ø, •, ••, •••, I,
  II, III, X, XX, XXX, XXXX, XXXXX, XXXXXX, or ++) between the near/far
  designation lines, with the line itself genuinely cut away behind all
  three (QGIS's own label masking, not a painted box) so the background
  underneath always shows through cleanly.

This whole label - near designation, echelon amplifier, far designation -
repeats periodically along a long or multi-vertex boundary (roughly every
80mm on screen), approximating Table H-III's own "each segment repeats
the same information" rule.

Status and Echelon exist on the Lines layer's schema for every line
measure type, not just Boundary; a Status field exists on the Areas layer
too (H.5.1.1.3's own present/planned rule explicitly covers area control
measures as well as linear ones) - they're reused as later Appendix H
sections add their own measure types back in.

**Drawing a Light Line**: a plain status-driven solid/dashed line marked
"LL" above each end (Table H-IV) - optionally give it its own name (e.g.
"CRAB") in **Unique designation**, which repeats along the line the same
masked, gap-cutting way Boundary's own label does.

**Drawing an Area of Operations / Named Area of Interest / Target Area
of Interest**: use **Add Polygon Feature** to digitize the area (at
least 3 points), then set **Unique designation** for an optional name.
The label always shows the type's own fixed abbreviation - "AO", "NAI",
or "TAI" - followed by the name if you gave one (e.g. "AO BUFFALO",
matching MIL-STD-2525D's own examples). The standard's own template
pictures draw NAI/TAI as a hexagon, but the draw rules underneath say the
shape is "determined by the anchor points" the same as every other area
here - so these render whatever shape you actually digitize, not a forced
hexagon.

**Drawing an Airfield Zone**: same polygon digitizing, but with a
crossed-runway-style icon (two lines crossing at an uneven angle, a
stand-in for the standard's own specific glyph - not a plain symmetric
"X") at the area's centre instead of a type-abbreviation label -
Airfield Zone's own template has no Field A abbreviation. **Unique
designation** here represents the runway length (Field H, e.g. "750M",
matching the standard's own example) and renders just outside the
boundary rather than inside it, since that's where the standard's own
picture places it.

**Auto-populated measurements**: the Lines layer has a **Length (km)**
field, and the Areas layer has **Area (km²)** and **Perimeter (km)**
fields — all computed automatically the moment you finish digitizing
(via `mct_length_km`/`mct_area_km2`/`mct_perimeter_km`, below), and kept
up to date if you later reshape the feature. Nothing to fill in by hand.

**Affiliation and colour**: both layers also have an **Affiliation**
field (Friend / Hostile / Neutral / Unknown / Unspecified (black),
defaulting to Unspecified) that drives the control measure's colour —
friendly in blue, hostile in red, neutral in green, unknown in yellow,
unspecified in black — per MIL-STD-2525D's own Standard identity (color
rules) (Appendix H, section H.5.1.1.1: "black, blue (friendly), red
(hostile), green (neutral or obstacles), or yellow (unknown ...)").
"Unspecified" is control measures' own 5th colour choice, alongside the
four affiliations point symbols elsewhere in this plugin already use —
there's no equivalent "unspecified, draws black" option for a unit/
equipment/installation symbol, only for a control measure. The shape
itself is unaffected by affiliation; only colour changes.

**A note on accuracy**: unlike the unit symbols above (verified exactly
against the MIL-STD-2525/APP-6 SIDC specification via the milsymbol
library), there's no equivalent verified rendering engine for tactical
graphics lines and areas — Boundary's own construction is checked
directly against the standard's real template pictures (not just its
text), but it's still a hand-built QGIS rendition, not a spec-exact one -
see this section's own notes above for what's approximated and why.

**C2 Measures' own Points layer** (Table H-VI, H.5.10) works the same
way as every other point layer in this section - pick an **Entity**
from the dropdown (Unspecified Control Point,
Amnesty Point, Checkpoint, Center of Main Effort, Contact/Coordination/
Decision Point, Distress Call, Entry Control Point, Fly-To Point
(Sonobuoy/Weapon/Normal), Linkup/Passage Point, Point of Interest (and
its own Launch Event variant), Rally/Release/Start/Special Point,
Waypoint), then set **Affiliation** and **Status**; the symbol
is rendered through the same milsymbol library as the unit layers above,
not hand-built QGIS symbology like the Lines/Areas layers on this same
page. Give it a **Unique designation** too and it appears wherever that
specific icon's own layout puts it - below the main text for most of
these, but centred in the box for some (Contact Point) and to the right
of the icon's own line for others (Waypoint) - milsymbol
handles the placement per icon, not a fixed rule this plugin applies
uniformly.

### Maneuver Control Measures

The **Maneuver Control Measures** entry in the same Control Measures
dropdown adds its own "Lines" and "Areas" layers (MIL-STD-2525D Appendix
H.5.11, Table H-VII) - a separate pair from C2 Measures' own, since each
Appendix H logical group gets its own layers (see the intro to this
section).

**Lines** offers **Forward Line of Troops (FLOT)** (one continuous
touching chain of open semicircular arcs, colour driven by Affiliation
like every other measure here - solid when Present, dotted when Planned/
Suspected), **Line of Contact (LOC)** (two offset arc chains with a
4.5mm gap between them, bulging toward the opposite side - friendly
convex toward the enemy, enemy convex toward friendly, a ")(" shape -
one chain always black, the other always red, since both sides are shown
at once and affiliation doesn't apply), **Phase Line** (a plain line with
"PL" + your own name at each end, no tick), **FEBA** ("FEBA" at each
end, no tick), and **Principal Direction of Fire** (draw it as a 3-point
line - the far point, the vertex, then the other far point - for a
two-armed arrow with both arrowheads pointing away from the vertex).

**Areas** offers a plain **Area** (no label), **Assembly Area (AA)**,
**Joint/Submarine/Submarine-Generated Action Area** (JTAA/SAA/SGSA -
labelled "JTAA-02" style, with optional start/end date-time-group
fields shown as a second line, e.g. "051030-051600Z"), **Drop/
Extraction/Landing/Pickup Zone** (DZ/EZ/LZ/PZ), **Fortified Area** (a
genuinely castellated/toothed outline, computed geometry rather than a
styling approximation - see docs/roadmap.md's own Mini-Phase H3
correction-pass entry for how), and **Limited Access Area (LAA)** (a
hatched-fill freeform area, the same technique Airspace Control
Measures' own Weapons Free Zone uses).

Only **Occupied Assembly Area with Offset Unit(s)** is deliberately not
built here - it needs a second, separately-connected point/leader-line
this plugin's control-measure layers don't support yet.

### Defensive Control Measures

The **Defensive Control Measures** entry adds an "Areas" layer and a
"Lines" layer (both MIL-STD-2525D Appendix H.5.12.1, Table H-VIII) and
a "Points" layer (H.5.12.2, Table H-IX).

**Battle Position** and **Strong Point** both carry an optional
**Echelon** field (the same Table D-III amplifier Boundary uses under
C2 Measures - Ø, •, ••, •••, I, II, III, X, XX, ...) - drawn IN the
perimeter line itself, halfway along the first segment you digitized
(between your first and second clicks), with a real gap cut in the line
around it (the same masked-gap technique Boundary uses), not as a
floating label. It sat on the first click itself until 2026-10-01,
which put the glyph on a corner and cut the gap out of two edges at
once. Battle Position also
has a **Prepared** field - set it to add a "(P) " prefix to the name for
a battle position that's dug in and ready but not yet occupied (e.g.
"(P) MARS"); setting Prepared always draws the outline dashed, even if
Status is still left at Present, since "Prepared but not occupied" is
its own dashed variant in the standard regardless of the separate Status
field. Strong Point additionally draws a spiked/toothed border around
the whole outline, pointing outward only regardless of which direction
you digitized the polygon. **Engagement Area (EA)** is a plain outline
with an "EA" + optional name label, the same pattern as C2 Measures' own
AO/NAI/TAI.

**Contain** and **Retain** are on the **Lines** layer, not Areas -
neither is a boundary you digitize, so neither fits the
polygon-per-symbol model every area here uses.

- **Contain** takes **three** clicks. Points 1 and 2 are the two ends
  of the semicircle's opening (so the line between them is its
  diameter), and point 3 sets how long the arrow is and which side the
  opening faces. The arc always bulges away from point 3, ticks point
  inward, and a red arrow runs down the perpendicular through the
  arc's centre with a red "ENY" set into its shaft.
- **Retain** takes **two**. Point 1 is the centre; point 2 is both the
  radius and where the arc starts. It sweeps 300° clockwise from
  there, leaving a 60° opening, with an arrowhead at the far end,
  ticks pointing outward, and an "R" half way round.

Both scale entirely with the radius - tick length is a third of it for
Contain and a fifth for Retain - so the symbol keeps its proportions
whatever size you draw it. The "C" and "R" sit in a real gap in the
perimeter, and the tick behind each is shortened rather than removed,
matching the standard's own templates.

**Defensive Control Measures' own Points layer** (Table H-IX) offers
**Observation Post/Outpost** and its own Reconnaissance/Forward
Observer/CBRN/Sensor-Listening/Combat Outpost variants, plus **Target
Reference Point** - pick an **Entity** from the dropdown, then set
**Affiliation** and **Status**, the same way as C2 Measures' own Points
layer above. Moved here from the shared Control Measure Points layer on
2026-08-10 (that layer has since been retired), since a flat ~90-entry
dropdown made these 7 hard to find.

### Offensive Control Measures

The **Offensive Control Measures** entry adds its own "Lines" and
"Areas" layers (MIL-STD-2525D Appendix H.5.13, Tables H-X/H-XI).

**Lines** offers two visually different arrow families, plus a handful
of simple end-labelled lines:

- **Axis of Advance** (Friendly Airborne/Aviation, Attack Helicopter,
  Main Attack, Supporting Attack, for a Feint, Enemy) - drawn as a
  thick line with a solid arrowhead at the end. The standard's own
  construction is a variable-width tapered ribbon computed from up to
  50 anchor points; this plugin approximates it as a single-width line
  along whatever path you digitize, so the exact taper and the small
  per-type decorations (a crossed "X" for Attack Helicopter, a doubled
  outline for Main Attack, ...) aren't reproduced - only the arrow
  shape and colour are.
- **Direction of Attack** (the same six sub-types) - drawn for real,
  not approximated: a thin line with a small open (unfilled) chevron
  arrowhead at the end.
- **Final Coordination Line (FCL)**, **Limit of Advance (LOA)**, **Line
  of Departure (LD)**, **Line of Departure/Line of Contact (LD/LC)** -
  a plain line with the fixed abbreviation at each end, the same
  pattern as C2 Measures' own Light Line.
- **Probable Line of Deployment (PLD)** - same "PLD" end-label
  construction, but always dashed regardless of the Status field - the
  standard's own note says this one is dashed in both Present and
  Planned status.

**Areas** offers **Assault Position (ASLT)**, **Attack Position
(ATK)**, and **Objective Area (OBJ)** - all the familiar "prefix +
optional name" pattern.

**Infiltration Lane** is here too — two parallel lines with a plain
designation centred between them, approximated the same way Main
Attack's doubled outline is rather than with genuine variable-width
geometry. **Point of Departure** is a point symbol, so it lives on this
group's own Points layer.

### Maneuver Control Measures II

The standard's own Appendix H.5.14 section is titled "Maneuver control
measure symbols" - the identical title H.5.11 already uses - so this
entry (Table H-XII) got a "II" suffix to tell it apart from the earlier
**Maneuver Control Measures** entry, not because it's a lesser or
optional set.

**Lines** offers **Support by Fire Position** and **Search Area/
Reconnaissance Area** (both arrow-based, an arrowhead at each end or at
a shared vertex plus a boxed "A"), plus four simple end-labelled lines:
**Airhead Line** (a fixed, centred "AIRHEAD LINE" label rather than one
at each end), **Bridgehead Line (BL)**, **Holding Line (HL)**, and
**Release Line (RL)**.

**Areas** offers **Encirclement** (a spiked/toothed border, the same
technique as Defensive Control Measures' own Strong Point) and
**Penetration Box** (a plain outline, no label).

**Attack By Fire Position** is on the Maneuver Control Measures layer
rather than here. It needed a shaft whose tail meets not a point you
digitize but the *computed midpoint* between two others, so both halves
of the symbol are generated from the clicked path instead of the path
being drawn directly — the same technique Support by Fire Position was
rebuilt onto.

**Ambush** is on that same layer, for the same reason and built with
the same technique.

### Airspace Control Measures

MIL-STD-2525D Appendix H.5.15 (Table H-XIII) splits airspace control
means into points, corridors/routes, and zones. All three are here, on
their own **Lines**, **Areas** and **Points** layers.

**Lines** offers the corridor/route family — **Air Corridor (AC)**,
**Low-Level Transit Route (LLTR)**, **Minimum-Risk Route (MRR)**, **Safe
Lane (SL)**, **SAAFR**, **Transit Corridor (TC)**, **Unmanned Aircraft
(UA) Route** — each drawn as a moderately-thick status-driven line with
a centred "PREFIX NAME" label. The standard's own template draws these
as a variable-width ribbon with rounded Air Control Point/Communications
Checkpoint circles at each end and up to 5 extra fields (width, min/max
altitude, DTG start/end); this plugin keeps only what's SIDC-relevant
(the measure type, colour, and name) and drops the taper, endpoint
circles, and extra fields — place separate Air Control Point/
Communications Checkpoint features from the Points layer below at the
ends if you want them shown. Also on this layer: **Identification,
Friend-or-Foe (IFF) Off/On Line**, simple lines with a fixed "IFF OFF"/
"IFF ON" label at each end.

**Areas** offers 12 zone types, all a plain status-driven outline with a
centred "PREFIX\nNAME" label: **High-Density Airspace Control Zone
(HIDACZ)**, **Restricted Operations Zone (ROZ)**, **Air-to-Air ROZ
(AARROZ)**, **Unmanned Aircraft ROZ (UA-ROZ)**, and the Weapon Engagement
Zone family — **WEZ**, **FEZ**, **JEZ**, **MEZ**, **LOMEZ**, **HIMEZ**,
**SHORADEZ** (the standard's own note says WEZ "includes" the other five
as its own sub-types, but the table lists each as its own separate SIDC
code too, so all six are separate dropdown entries here). **Weapons Free
Zone (WFZ)** is the one exception — the standard's own template requires
a genuine hatched fill ("upward diagonal lines are part of the fill"),
the first area in this plugin's whole Appendix H pass with a real fill
rather than a plain outline.

**Base Defense Zone (BDZ)** is on the **Lines** layer, and is drawn by
clicking **two** points — the first is the zone's centre, the second sets
its radius. The standard itself specifies a single anchor point and a
fixed ("Static") size; this plugin deliberately departs from that so the
zone can be sized to the ground it actually covers. It sits on the Lines
layer rather than Areas because a centre-plus-radius pair is a 2-point
line, not a polygon.

**Points** offers all 26 of the table's own point symbols — **Airspace
Control Points** (the generic parent), **Air Control Point (ACP)**,
**Communications Checkpoint (CCP)**, **Downed Aircrew Pick-Up Point**,
**Pop-Up Point (PUP)**, **Air Control Rendezvous**, **TACAN**, **CAP**,
**AEW**, **ASW (Helo and F/W)**, **Strike Initial Point**,
**Replenishment Station**, **Tanking**, **Antisubmarine Warfare, Rotary
Wing**, **SUCAP** and **MIW** (each fixed- and rotary-wing),
**Tomcat**, **Rescue**, **Unmanned Aerial System (UAS/UA)**, **VTUA**,
and **Orbit** with its **Figure Eight**, **Race Track** and **Random
Closed** variants. These are drawn by milsymbol, the same way unit
symbols are, so they take the usual affiliation/status fields rather
than this appendix's hand-built line and area styling.

Only three of them show a **unique designation**: ACP and CCP print it
inside the circle beneath their own text, and TACAN prints it outside at
top right. The standard shows a designation box on exactly those three
and no others, so typing one against any other entry has no visible
effect. Note also that every one of these is centred on the point you
click except **Downed Aircrew Pick-Up Point**, whose point marks the
*tip of the inverted cone* — so it draws entirely above where you click.

### Maritime Control Measures

MIL-STD-2525D Appendix H.5.16 (Table H-XIV) turned out to be
overwhelmingly Navy-AEGIS-combat-system-specific or anti-submarine-
warfare/sonar-specific, not general-purpose maritime control measures —
this section is heavily curated as a result, and (unlike every other
Appendix H section built so far) has no Areas layer at all, since the
table's own content never reaches an "Areas" heading.

**Lines** offers **Navigational** plus the **Bearing Line** family.

**Navigational** is the hazard-marker Z: click the two corner points and
it draws the run between them, then a fixed **6 mm** flank at each
corner — 40° off the direction of travel at the first, 220° at the
second. Those two are 180° apart, so the symbol reads the same whichever
way round you click. The flanks stay 6 mm on the page at any zoom, which
is the standard's own rule that the symbol "varies only in length"; only
the middle run grows.

The **Bearing Line** family is a simple 2-point line
with a fixed abbreviation centred along it: **Bearing Line (B)**,
**Electronic (E)**, **Electronic Warfare (EW)**, **Acoustic (A)**,
**Acoustic (Ambiguous)** (a separate, always-dashed SIDC code, not a
status variant), **Torpedo (T)**, **Electro-Optical Intercept (O)**,
**Jammer (J)**, **Radio Detention Finder (RDF)**.

That abbreviation stays **upright whichever way you draw the line** —
draw a bearing right-to-left or steeply downhill and the letter still
reads level rather than upside-down — and it **masks the line**, so the
line breaks cleanly around it instead of striking through the glyph.

Each line also takes an optional **unique designation**, drawn at the
line's **end**, below and to the right of the last vertex, also upright.
This is the identifier the standard's own template shows in a small box
near the PT.2 end (its examples include "MSL"/"MCU"/"TENT" for Electronic
Warfare, "L3-ACT" for Acoustic, "PAT-1" for Jammer). It's free text
rather than a fixed per-type list, so type whatever your own unit uses;
leave it blank and nothing is drawn. Note the standard puts this box
just *above* the end point — below-right is a deliberate choice here.

**Points** carries the table's whole point vocabulary — all 105 usable
symbols from printed pages 474–501. That is far too many for one flat
list, so the form asks for them in two steps: **pick a Group first, and
the Entity dropdown offers only that group's own symbols.** The groups
are the standard's own sub-headings — **General**, **Sub-Surface
Warfare**, **Search**, **Sonobuoys**, **Reference Points**, **Subsurface
Stations**, **Surface Stations**, **Routes**, **Emergency**, **Hazard**,
and **Sea Subsurface Returns** — which brings the longest list you ever
face down to 17 entries, and most of them to under 10.

Change the Group after choosing an Entity and the Entity list re-filters,
but your old choice stays in the field. That combination is rejected on
save, with the message *"The entity must be one of the chosen group's own
entries"* — pick an entity from the new group's list and it clears.

The Group field is also a real attribute, so you can filter, select and
style by group in the attribute table.

**Five codes on pages 474–501 are deliberately not offered**: the
table's own "Maritime Control Points" parent row (its template column
reads "N/A" — there is no symbol); **Launched Torpedo**, **Acoustic
Countermeasure (Decoy)** and **ECM Decoy**, each marked "(AEGIS only)";
**Position and Intended Movement (PIM) Route**, because the underlying
symbol library maps it to the wrong picture (it draws Point R Route) and
a wrong symbol is worse than none; and **Navigational** (218400), which
is not a point at all but a two-click hooked line — it belongs on a
Lines layer and isn't built yet.

**Deliberately not built**: the whole "(AEGIS only)" family of fixed-
graphic overlay constructs on pages 467–473 (Launch Area, Defended Area,
No Attack Zone, Ship Area of Interest, Active Maneuver Area, Cued
Acquisition Doctrine, Radar Search Doctrine — AEGIS naval combat system
display overlays with specific fixed colours/fills, a genuinely different
display category this plugin doesn't otherwise build toward).

### Deception Control Measures

The smallest section in this whole Appendix H pass — MIL-STD-2525D
Appendix H.5.17 (Table H-XV) has exactly one symbol worth building.

**Lines** offers **Decoy/Dummy**: a 3-point line (drag out two arms from
a shared vertex) drawn as a dashed "tent"/chevron shape, always dashed
regardless of any present/planned distinction — a decoy is inherently a
simulated, not-actually-occupied construct.

Everything else in the table is either already covered elsewhere or
deferred: **Decoy/Dummy and Feint** modifies another, separately-drawn
control measure rather than standing alone, so it isn't built; **Axis
of Advance for a Feint** and **Direction of Attack for a Feint** are the
standard's own cross-references to symbols already on the **Offensive
Control Measures** layer (`axis_of_advance_feint`/
`direction_of_attack_feint`); **Decoy Mined Area** and **Dummy
Minefield** are the standard's own forward-references to the
**Obstacles** layer, where both are built.

### Fire Support Coordination Measures

MIL-STD-2525D Appendix H.5.18 (Table H-XVI) sets a general labelling
rule for every entry here: abbreviation + controlling headquarters +
effective times. This plugin keeps the abbreviation and drops the
controlling-headquarters/effective-times info boxes, the same tolerance
already used for other appendices' own WIDTH/altitude/DTG fields.

**Areas** offers 5 types, each folding the standard's own separate
Irregular/Rectangle/Circular SIDC codes into one dropdown entry (draw
whichever boundary shape you like — the standard's own 3 shape variants
render identically once only the boundary differs): **Airspace
Coordination Area (ACA)**, **Free Fire Area (FFA)**, **No Fire Area
(NFA)** — the one area here with a genuine hatched fill, matching
Airspace Control Measures' own Weapons Free Zone — **Restricted Fire
Area (RFA)**, **Position Area For Artillery (PAA)** (Rectangle/Circle
only, no Irregular variant in the standard's own table).

**No Fire Area's label masks the hatch**, so the text stays readable
against the diagonal fill instead of competing with it.

**Position Area For Artillery labels all four sides.** Rather than one
label in the middle, "PAA" is drawn at the top, bottom, left and right
of the area's perimeter, sitting on the outline with the line breaking
around it — exactly as the standard's own template draws it. This works
for both shapes the standard allows here (rectangle and circle); the
anchors are the midpoints of each side, so a rotated or stretched shape
still gets its four labels on the right axes.

**Lines** offers 6 types. Four repeat their label at both ends —
**Fire Support Coordination Line (FSCL)**, **No Fire Line (NFL)**,
**Battlefield Coordination Line (BCL)**, **Restrictive Fire Line
(RFL)**. Two show a single label instead — **Coordinated Fire Line
(CFL)**, above the centre of its line, and **Munition Flight Path
(MFP)**, on the line at its centre (its own note: "'MFP' shall be
displayed once at the approximate center").

Every one of those labels takes the feature's optional **unique
designation**, and where it goes relative to the abbreviation follows
the standard per type: FSCL puts it **first** ("MND(S) FSCL"), while
NFL, BCL, RFL and CFL put it **last** ("NFL II CORPS", "BCL III MEF",
"CFL 52ID (M)"). MFP has no designation box in the standard and ignores
the field. Leave the field blank and you get the bare abbreviation.

All of these labels **mask the line**, so it breaks cleanly around the
text rather than striking through it, and the both-ends labels sit
above the line and inboard from each end rather than overhanging it.

**CFL is also always drawn dashed**, a fixed property of the code
itself (not a present/planned distinction) — its own template and
example both show it dashed with no solid variant.

### Target Control Measures

MIL-STD-2525D Appendix H.5.19 (Table H-XVII).

**Points** offers this table's own nine entries — **Point/Single
Target**, **Nuclear Target**, **Fire Support Station (FSS)**, and the Fires Points family (**Firing**,
**Hide**, **Launch**, **Reload** and **Survey Control Point**). These
were previously on the shared Control Measure Points layer, since
retired.

Note that the five Fires Points draw *above* where you click — their
anchor is the tip of the cone at the bottom, not the centre.

**Lines** offers 3 types, each with a perpendicular tick at both ends:
**Linear Target**, **Linear Smoke Target** (a fixed "SMOKE" below the
line) and **Final Protective Fire (FPF)** (a fixed "FPF" below the
line). All three take an optional **unique designation**: Linear Target
draws it above the line, and the other two draw it above the line with
their fixed word below, so the pair straddles it. Leave the designation
blank and the fixed word still sits below the line rather than on it.

**Areas** offers 5 types: **Area Target** and **Series or Group of
Targets** (both a bare name with no fixed prefix — for Series or Group
of Targets, place the individual target features it groups as their
own separate point/line/area features; only the boundary + name is
drawn here, and that name sits **on the top of the boundary** with the
line masked around it, as the standard draws it), **Smoke** (a fixed
"SMOKE" label plus an optional name —
present/planned folds onto the usual Status field here, unlike this
appendix's other fixed-dash constructions), **Bomb Area** (a fixed
"BOMB" label, no name), **Fire Support Area (FSA)** (prefix + optional
name).

**Rectangular Target - Single Target (AEGIS Only)** is not built — a
fixed compound diamond+cross icon anchored to one point with a
permanently-upright orientation, the same AEGIS-combat-system-specific
category already excluded throughout Maritime Control Measures.

**No AEGIS-only symbols anywhere.** Throughout Appendix H the standard
marks a handful of entries "(AEGIS only)" — naval combat-system display
constructs rather than general-purpose military symbology. None of them
are offered by this plugin. Two had slipped in and were removed
2026-08-12: **Airfield** (Table H-VI's point, not the Airfield *Zone*
area, which stays) and **Target-Recorded** (Table H-XVII). If you had
already placed either, the feature keeps its attribute value but no
longer appears in the dropdown.

### Obstacle Control Measures

MIL-STD-2525D Appendix H.5.21 (Table H-XIX) — the largest table in the
standard's control-measure appendix, and now complete. It spans **four
layers**: Points, Areas, Minefields and Lines.

**Obstacles draw green**, not in the affiliation colour every other
control measure uses. Each feature has its own **Colour** field so you
can switch any single obstacle to black — a few types are black by
convention in the standard, and the field lets you follow that or your
own unit's practice. The green marks an obstacle specifically, so the
**water crossing sites default to black**: a crossing is the opposite
of an obstacle.

**Points** offers 15 entries: **Antipersonnel Mine** and its
**Directional Effects** variant, **Antitank Mine** and its
**Anti-handling Device** variant, **Wide Area Antitank Mine**,
**Unspecified Mine**, **Booby Trap**, **Engineer Regulating Point**,
the Tetrahedrons/Dragons Teeth family (**Fixed and Prefabricated**,
**Movable**, **Movable and Prefabricated**), **Tower, Low** /
**Tower, High**, and **Trip Wire** / **Abatis** (moved here from
**Lines**, 2026-08-19 — both draw as a fixed page size regardless of
zoom, oriented by the feature's own **Rotation** field, rather than
growing with however long a line got digitized).

Both Towers take a **unique designation** drawn beside the icon.
Engineer Regulating Point takes one too, drawn inside its own symbol.

Every feature on this layer has a **Rotation** (degrees, clockwise from
north) and a **Scale** (%) field, and every one of the 15 entries uses
them — set a heading and size after placing one, same as typing into
any other field on the form.

**Areas** covers the four serrated obstacle zones (**Belt**, **Zone**,
**Free Zone**, **Restricted Zone**), the mined-area family (**Mined
Area**, **Decoy Mined Area** and its **Fenced** variant), **UXO Area**,
and the two freeform dynamic minefields.

**Minefields** holds the box-and-mine-glyph family — **Completed /
Planned**, **Known Enemy**, **Suspected or Templated Enemy** and
**Dummy** — each offering a mine type (antipersonnel, antitank,
unknown, or a combined field that alternates both).

**Lines** is the largest of the four and carries everything else: the
nine wire obstacles, both antitank ditches, the antitank wall, Obstacle
Line and Mine Cluster; the four obstacle effects
(**Block**, **Disrupt**, **Fix**, **Turn**); the three **Obstacle
Bypass** variants, **Bridge or Gap** and the four **Roadblock** states;
and the water crossing sites — **Bridge / Assault Crossing**, **Ford
Easy**, **Ford Difficult**, **Lane / Raft Site**, **Ferry** and
**Overhead Wire**.

Two entries in that list are deliberately one dropdown item covering
two SIDCs, because the standard draws them identically: **Bridge /
Assault Crossing** and **Lane / Raft Site**.

**Overhead Wire** is the one line here that accepts more than two
clicks — it draws a pylon at *every* vertex, so a multi-segment run
gets a tower at each bend.

### Field Fortification Control Measures

MIL-STD-2525D Appendix H.5.22 (Table H-XX) — six entries in two
layers. Affiliation-coloured like most control measures; the green used
for obstacles is that table's own exception and does not apply here.

**Points** offers the four static icons, each centred on a single
click: **Shelter**, **Shelter, Above Ground**, **Shelter, Below
Ground** and **Fort**. These moved here out of the general Control
Measure Points layer, so they are no longer in that dropdown.

**Lines** offers two:

- **Fortified Line** — a crenellated rampart profile. Click as many
  points as you like; the ramparts follow every bend.
- **Fortified Position** — your two clicks are the two *front corners*,
  and a leg of fixed depth trails back from each. Only the distance
  between your two points changes the symbol; its depth never does.

Both lines put their **front on the left of the direction you
digitize** — so click left-to-right along the front with the enemy
above the line. The standard only says the front "typically faces
enemy forces", which two points cannot express on their own, so this
plugin fixes a consistent convention instead.

### CBRN Defense Control Measures

MIL-STD-2525D Appendix H.5.23 (Table H-XXI) — four layers, all 27 rows.

**Points** offers 18: the **Chemical**, **Biological**, **Nuclear** and
**Radiological** event markers, a **Toxic Industrial Material** variant
of the chemical, biological and radiological ones, a **Nuclear Fallout
Producing Event**, and ten decontamination point/site types (general,
alternate, equipment, troops, equipment and troops, operational,
thorough, main equipment, forward troop, and wounded personnel).

On the ten decontamination points the **unique designation** draws in
**Field T1**, inside the lower part of the box, which is where their
templates put it ("1/2COY", "4CBRN" in the standard's own examples).
The eight event markers are a different shape and have only one text
position, beside the triangle.

The four CBRN event markers moved here out of the general Control
Measure Points layer, so they are no longer in that dropdown.

Note that **Nuclear Event** and **Nuclear Fallout Producing Event**
draw the same icon. That is the standard's own doing — it gives them
separate names and codes but no separate symbol.

**Contaminated Areas** offers seven, one for each of **Biological**,
**Chemical**, **Nuclear** and **Radiological**, plus a **Toxic
Industrial Material** variant of all but Nuclear. Digitize the area
with at least three points; QGIS's own polygon tools do the rest.

Each one draws with a **yellow hatched fill** — the standard's own
colour for contamination, not an affiliation colour — an outline in the
usual affiliation colour, solid for present and dashed for planned, and
the matching **B / C / N / R triangle centred inside it**, with a **T**
beneath the letter on the Toxic Industrial Material variants. The
hatching is cut away behind the triangle so the glyph stays readable.

**The triangle sizes itself to the area.** In any area with room for
it, it draws at a steady 12 mm — about the size of a point symbol, so
an area and a point read at the same weight. Only an area too small to
hold that shrinks it, and then only as far as needed to keep 1 mm of
clear space between the glyph and the outline at any zoom.

A long thin or crescent-shaped area will shrink its glyph sooner than
its size suggests: the fit is measured against the largest circle that
fits inside the shape, which is what lets the clearance hold for any
shape you draw.

**Minimum Safe Distance Zones** takes one click for the centre and up
to five **ranges in metres** — nothing else. Each range draws a circle
around the centre at that true ground distance, and writes the range
itself into a break in the circle, level with the centre and to its
right, exactly where the standard puts its own ring numbers. The break
is sized to the text, so "500m" and "12500m" each get the gap they
need. A sixth ring means a second zone placed at the same point.

**Radiation Dose Rate Contours** is a plain polygon per contour. Draw
each contour separately — three dose rates are three features — and put
the number in **Unique designation** (just "300", not "300cGy" — the
"cGy" unit is added automatically); it draws at the top of the shape,
breaking the outline it sits on. This is the one field in the whole
appendix that is *not* forced to upper case, because the standard's own
example writes "30cGy" and the case of "cGy" carries meaning.

### Target Acquisition Control Measures

MIL-STD-2525D Appendix H.5.20 (Table H-XVIII) — 12 area types, all the
same "freeform outline + prefix + optional name" construction: **Artillery
Target Intelligence Zone (ATI)**, **Call For Fire Zone (CFF ZONE)**,
**Censor Zone**, **Critical Friendly Zone (CF ZONE)**, **Dead Space Area
(DA)**, **Sensor Zone**, **Target Build-up Area (TBA)**, **Target Value
Area (TVAR)**, **Zone of Responsibility (ZOR)**, **Terminally Guided
Munition Footprint (TGMF)**, **Blue Kill Box (BKB)**, **Purple Kill Box
(PKB)**. The prefix text matches each one's own
template exactly — the standard itself isn't consistent about spelling
"ZONE" out, so this plugin doesn't force one either.

**Weapon/Sensor Range Fans** comes with the same menu entry, and covers
both of the table's range-fan codes with one symbol — Circular (242100)
is simply Sector (242200) left at its default angles.

Click **one point** for the centre, then fill in up to **five rings**.
Each ring takes a **max left angle**, a **max right angle**, a **range**
and an **Alt**:

- Angles are **compass bearings** — degrees clockwise from north — and
  a ring left at the **0/360** default draws a **full circle**.
- Any other pair draws a **sector** from left to right, with straight
  sides back to the centre. A sector may cross north (300 → 60 is a
  120° sector straddling it).
- **Range is in metres of real ground distance**, so the fan grows and
  shrinks with the map rather than staying a fixed size on the page.
- Each ring's **straight sides span only its own band** — from the
  previous ring's range out to its own — so an outer ring never draws
  through the inner ones. Only the first ring's sides reach the centre.
- A **north axis with a filled arrowhead** runs from the centre through
  every ring and 250 m past the outermost one.
- Each ring is labelled `RG <range>` over `ALT <alt>` on its own
  centreline, between its radius and the ring inside it. Leave Alt blank
  and only the range line is drawn.

Rings you leave blank draw nothing. **Five is the limit** — if you need
more, place a second range fan at the same point.

### Sustainment, Supply and Mission Task Points

Three separate layers, one per table, added 2026-08-14 — the last of
Appendix H's own point vocabularies to get their own homes. They
replace the old flat "Control Measure Points" layer, which was a
holding pen for whichever point types had no table module yet and was
emptied by these three.

- **Sustainment Points** — Table H-XXII's own sixteen: Ambulance
  Exchange Point, Ammunition Supply Point, Ammunition Transfer and
  Holding Point, Cannibalization Point, Casualty Collection Point,
  Civilian Collection Point, Detainee Collection Point, Enemy Prisoner
  of War Collection Point, Logistics Release Point, Maintenance
  Collection Point, MEDEVAC Pick-Up Point, Rearm/Refuel/Resupply Point,
  Refuel on the Move Point, Traffic Control Post, Trailer Transfer
  Point, Unit Maintenance Collection Point.
- **Supply Points** — Table H-XXIII's own eighteen: General Supply
  Point, Medical Supply Point, and the supply classes. Note that the
  classes are **two separate vocabularies** — NATO Class I to V plus
  Multiple Supply Class (each defined by STANAG 2961), and US Class I
  to X. They share roman numerals and mean different things, so every
  entry says which standard it belongs to.
- **Mission Task Points** — Destroy, Interdict and Neutralize. These
  are the only three of Table H-XXIV's 29 rows drawn as a single
  centred glyph on one anchor point. Twenty-four more are arrows,
  brackets and outlined regions built from two to fifty anchor points,
  all of them on the **Mission Task Lines** layer described below. The
  last two rows are group headings the standard draws nothing for.

All three render through the same verified milsymbol library as the
Units layer, not hand-built QGIS symbology, so they are spec-exact
rather than an approximation.

Place points with QGIS's own native **Add Point Feature** tool, then
fill in the attribute form:

- **Affiliation** — Friend/Hostile/Neutral/Unknown. Colour follows
  MIL-STD-2525D's own H.5.3 rule for control measures specifically:
  friendly/neutral/unknown draw in black, hostile draws in red.
- **Entity** — which point control measure this is.
- **Status** — Present or Planned.
- **Unique designation** — drawn in **Field T1**, inside the lower part
  of the box, which is where every template in these two tables puts it
  ("1AD", "3SUST", "MNSE" in the standard's own examples). The ten US
  supply classes are the exception: their icons have no T1 position at
  all, so theirs draws in Field T, outside the box to its upper right.
- **Supply class** — Supply Points only, and drawn only on **NATO
  Multiple Supply Class Point**, whose box otherwise carries no icon of
  its own. Pick one to three classes, or ALL. The list stops at three
  because the template's own A field is three sub-fields wide (A/A1/A2)
  and there is nowhere to put a fourth; a long combination is shrunk to
  fit the box.

There's no "Symbol Set" field on any of them the way the Units layer
has one — these only ever draw from Appendix H's control-measure set,
so there's nothing to choose between.

**Supply Routes (Lines)** comes with the same menu entry — Table
H-XXIII's eight route codes, which are really one construction: **Main**
or **Alternate** Supply Route, each plain or carrying **one-way**,
**two-way** or **alternating** traffic arrows. Digitize along the road
with as many points as you like; the label (`MSR CAMEL`, `ASR 3`) and
the arrows are drawn **once, centred**, and stay upright whichever way
you draw the line.

The standard's own draw rules say that information repeats on *every*
segment between anchor points. That's deliberately not done here — a
route traced along a real road has dozens of short segments, and an
arrow and label on each is unreadable. Same simplification already made
for Boundary and the Fire Support lines.

**Sustainment Areas** comes with the same menu entry — the table's seven
holding and support areas, drawn as a freeform outline with at least
three points and captioned inside.

How each is lettered is the standard's own, and it isn't uniform: the
three support areas use an abbreviation (**RSA**, **BSA**, **DSA**) and
carry no designation at all, while **Detainee Holding Area**, **EPW
Holding Area**, **Refugee Holding Area** and **FARP** spell their name
out and take a **unique designation** on a line beneath it. There is no
"DHA" or "RHA" — those forms appear nowhere in the standard.

**Two things to know.** NATO Multiple Supply Class Point draws the same
plain box as General Supply Point, with no icon of its own — that is the
standard's doing, and the Supply class field above is what tells the two
apart on the map. And **Convoy** — moving or halted — is on the Supply
Routes layer rather than a layer of its own: it is a route with a head
at PT1 and a bar at the far end, so it belongs where the routes are.

**Mission Task Lines** comes with the Mission Tasks menu entry — all
twenty-four of Table H-XXIV's multi-anchor tasks, drawn with QGIS's own **Add Line
Feature** tool. Each carries its own letter, set into a real gap cut in
the shaft or arc it sits on rather than painted over it.

Three of them are clicked exactly like the obstacle effects of the same
name on the Obstacles layer, because they *are* the same construction —
three points, PT1 and PT2 setting the base line and PT3 the depth:

- **Block** — the "T", letter **B** on the crossbar.
- **Disrupt** — three arrows, letter **D** on the middle one. Click PT1
  and PT2 the way round you want the long arrow to fall.
- **Fix** — the wavy shaft, letter **F** on its first straight segment,
  arrowhead at PT1.
- **Penetrate** — Block's shape again, letter **P**, and the arrowhead
  where the stem meets the base rather than at its tip.
- **Clear** — Penetrate with two more arrows, one either side of the
  middle one and the same length, letter **C**. All three heads sit on
  the base line pointing into it, and all three stay square to that
  line however you rotate the symbol.
- **Bypass** — the Obstacles layer's own **Obstacle Bypass Easy**: PT1
  and PT2 are the two arrow *tips*, PT3 sets how deep the symbol runs,
  and letter **B** sits in the middle of the line joining the two
  arrows. Its arrowheads shrink with a small symbol, as that one's do.
- **Breach** and **Canalize** — Bypass with the arrowheads replaced by
  a slanting line across each tip, and letters **B** and **C**.
  Breach's pair closes as it runs outward; Canalize's opens. Which way
  they lean comes from the geometry, so clicking PT1 and PT2 in either
  order draws the same symbol.

**These are not the obstacle effects.** Block, Disrupt and Fix each
appear twice in the standard under different codes and different
drawn forms; the Obstacles layer's versions draw green per H.5.21.1,
these draw black.

Three more are built on a circle — **PT1 the centre, PT2 both the start
point and the radius**, sweeping 330 degrees clockwise and leaving the
standard's own 30-degree opening. They are the same construction as
**Retain** on the Defensive Control Measures layer:

- **Secure** — plain arc, arrowhead where it ends, letter **S** on the
  perimeter half way round.
- **Occupy** — the same, letter **O**, and `><` in place of the
  arrowhead. The cross is a fifth of the radius, capped so it never
  swamps a small symbol.
- **Isolate** — the same again, letter **I**, plus seven triangles
  facing inward off the perimeter. Their base is not drawn — the arc
  itself is the base. They stand 45 degrees apart, starting 30 degrees
  from PT2 and stopping 30 degrees short of the arrowhead, each a third
  of the radius deep.
**Delay**, **Retire**, **Withdraw** and **Withdraw Under Pressure**
are one shape with four letters — **D**, **R**, **W** and **WP** — and
the standard's draw rules for the four are word for word each other's.
Three points: arrowhead at PT1, a straight shaft from PT1 to PT2 with
the letter set into it, then a semicircle carrying on from PT2 round to
PT3.

**The arc always leaves PT2 square to the shaft**, which is the
standard's own rule. So PT3 sets how big the arc is and which side of
the shaft it falls on, but not which way it points — click PT3 at an
angle and only its distance across the shaft counts. The semicircle
always bulges away from PT1. Click PT3 on the shaft's own line and no
arc is drawn at all, since there is no side for it to be on.

**Relief in Place** is that same shape with no letter, so its line
runs unbroken, plus a second arrow parallel to the first and pointing
back the other way — two units passing each other. Its head meets the
far end of the curve, and **RIP** is written in the middle of the
shape. That text grows with the symbol so it fills the shape at any
size, stopping at 24pt.

**Cover**, **Guard** and **Screen** are one shape with three letters —
**C**, **G** and **S**. Click three points: one end, then the **centre**,
then the other end. The centre keeps a gap wide enough for a unit
symbol, which you place yourself if you want one; the letter sits
either side of that gap; and from there a lightning bolt runs out to
each end point, finishing in an arrowhead. The two bolts mirror each
other.

**Security** itself (342200) draws nothing — the standard gives it no
template — so there is no entry for it.

**Follow and Assume** and **Follow and Support** are one shape with
three differences. Two clicks: **PT1 is the tip**, PT2 the rear. Both
draw a tag at the rear, a line, and a head at the tip — Assume's tag is
plain, its line dashed and its head an outlined double chevron;
Support's tag is notched, its line solid and its head a filled
triangle.

Their tag and head are a **fixed size on the page** and only the line
between them stretches, which is the standard's own rule for these two.
Assume's line stays dashed whether the feature is present or planned —
also the standard's rule, and the one place on this layer where a dash
does not mean "planned".

**Counterattack** and **Counterattack by Fire** are the Supply Routes
layer's own **Moving Convoy** arrow, dashed throughout: click three
points, and the arrow runs from PT3 back to an arrowhead at **PT1**,
with **CATK** written along it. By Fire adds a bracket just beyond the
tip with a small solid arrow through it. The dashes stay dashed whether
the feature is present or planned — the standard's own rule, as with
Follow and Assume — and CATK sits just behind the arrowhead, following
the arrow's own direction while staying the right way up however you
draw it.

**Seize** is the odd one out — three points, PT1 carrying a circle, a
curve running PT1-PT2-PT3 that starts on that circle's perimeter rather
than at its centre, an arrowhead at PT3 and letter **S** on the curve.
It is **Turn**'s own curve from the Obstacles layer with the circle
added.

**Table H-XXIV is complete**, and with it the whole of Appendix H. The
two rows the module still lists are the table's own section parent and
its Security group parent, neither of which the standard gives a
template for.

### Intelligence Control Measures

One layer, one symbol: the **Intelligence Coordination Line (ICL)**,
Table H-XXV, the whole of Appendix H.5.27. The table's only other row
names the group and draws nothing.

Draw it with QGIS's own **Add Line Feature** tool — two clicks for a
straight line, or as many as you like to bend it. The line carries
`ICL` plus its own unique designation at **both ends**, above the line
and pushed inward from each end vertex, and the label cuts a real gap
in the line so the text stays readable wherever it lands. The
standard's own example reads "ICL EUSTIS": abbreviation first,
designation last.

It is deliberately the same construction as the **Battlefield
Coordination Line** and **Restrictive Fire Line** on the Fire Support
Coordination Measures layer — same both-ends label, same mask, same
status-driven solid/dashed line, same affiliation colouring. Only the
abbreviation differs.

The effective-times boxes the template draws below the line (Field
W/W1) are not modelled, the same as everywhere else in this appendix.


---

## Non-NATO symbols

Nine actions inside the toolbar's **Non-NATO Symbols** dropdown, each
adding one layer. This is a separate symbology scheme with its own
affiliation colours, its own entity names and its own hand-built
icons. It is **not** MIL-STD-2525D/E or APP-6D/E, and nothing in it
changes the NATO layers described above - the two sets sit side by side
in the same project and never share a layer.

Because this scheme is not published in any standard, this guide is the
only place the whole set is written down. The tables below list every
entity each layer offers, and the HTML guide draws each one.

| Menu entry | Layer added | Geometry | Entities |
|---|---|---|---|
| Land Units | Land Unit (Non-NATO) | Point | 39 |
| Land Equipment | Land Equipment (Non-NATO) | Point | 57 |
| Control Measure Points | Control Measure Points (Non-NATO) | Point | 27 |
| Mines and Obstacles | Mines and Obstacles (Non-NATO) | Point | 16 |
| Mines and Obstacles (Lines) | Mines and Obstacles Lines (Non-NATO) | Line | 2 |
| Aviation | Aviation (Non-NATO) | Point | 8 |
| Ammunition and FOL | Ammunition and FOL (Non-NATO) | Point | 10 |
| Areas | Areas (Non-NATO) | Area | 4 |
| Echelons | Echelons (Non-NATO) | Point | 10 |

**Placing a symbol** works exactly as it does on the NATO layers: switch
editing on, use QGIS's own **Add Point Feature** (or **Add Line
Feature** / **Add Polygon Feature**), and fill in the attribute form
that appears. There is no symbol picker. The plugin draws the symbol
from the attributes, and redraws it the moment you change one.

### The fields, layer by layer

Not every layer carries every field, because not every symbol has
anywhere to put it.

| Layer | Affiliation | Entity | Echelon | Status | HQ | Combined Arms | Designation | Mobility | Mine type | Rotation | Scale |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Land Unit | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | left + right | — | — | ✅ | ✅ |
| Aviation | ✅ | ✅ | ✅ | ✅ | ✅ | — | left + right | — | — | ✅ | ✅ |
| Ammunition and FOL | ✅ | ✅ | — | ✅ | — | — | left + right | — | — | ✅ | ✅ |
| Land Equipment | ✅ | ✅ | — | — | — | — | one | ✅ | — | ✅ | ✅ |
| Control Measure Points | ✅ | ✅ | — | ✅ | — | — | one | — | — | ✅ | ✅ |
| Mines and Obstacles | ✅ | ✅ | — | — | — | — | one | — | ✅ | ✅ | ✅ |
| Mines and Obstacles (Lines) | ✅ | ✅ | — | — | — | — | — | — | ✅ | — | — |
| Areas | — | ✅ | — | — | — | — | — | — | — | — | — |
| Echelons | ✅ | ✅ | — | — | — | — | — | — | — | — | ✅ |

Aviation and Ammunition and FOL are built from the Land Unit layer's own
definition, but each drops the fields its own entities never draw -
Aviation drops Combined Arms, Ammunition and FOL drops Echelon,
Headquarters and Combined Arms. Of what remains, whether a given
**entity** actually uses it is a further question - see *Which entities
use which marks* below.

### Affiliation

Affiliation is who the symbol belongs to, and here it is carried by
**colour alone**. The frame shape does not change, which is the main
visible difference from the NATO layers, where hostile is a diamond and
neutral a square.

| Affiliation | Colour |
|---|---|
| Friendly | `#3060c0` blue |
| Friendly Paramilitary | `#8b5a2b` brown |
| Hostile | `#c02020` red |
| Neutral | `#20a020` green |
| Non-state Hostile | `#8020a0` purple |
| Unknown | `#c08010` amber |

Fifteen entities fix their own colour and ignore Affiliation entirely:
the eleven mine-family entities and Minefield (General) on the Lines
layer are always green - a minefield is a minefield - and the four
Enemy entities are always red.

### Status

The **Status** field offers **Solid** and **Dashed**, named after the
line itself rather than after the unit's condition, because the same
dashed frame is used for planned, anticipated and on-order alike. Only
the frame dashes; what sits inside it stays solid, so the symbol still
reads at a glance.

Status applies to the Land Unit family and to six Control Measure
Points - Air Head, Beach Head, Bridge Head, Command Post, Vital Area and
Vital Point. On the rest of the Control Measure Points it is present in
the form but changes nothing, because the symbol those entities are
built from is drawn solid either way.

### Echelon, Headquarters and Combined Arms

**Echelon** is the size of the formation, drawn above the symbol.
**Headquarters** adds the staff on the left. **Combined Arms** marks a
grouping of more than one arm. Echelon and Headquarters are fields on
the Land Unit and Aviation layers; Combined Arms is on Land Unit alone.
Aviation has no use for Combined Arms, and Ammunition and FOL has no
use for any of the three, so none of them appears on that layer at all
(both dropped 2026-09-30).

The Echelon field offers: Unspecified, Detachment, Section,
Platoon/Troop, Company/Battery/Flight/Squadron,
Battalion/Regiment/Avn Squadron, Brigade, Division, Corps, Command and
Army Group. These are this scheme's own names; the stored values are the
same ones the NATO layers use, so the two schemes agree about what a
mark *means* even where they disagree about what to call it.

#### Which entities use which marks

| Entities | Echelon | HQ | Combined Arms | Status | Designations |
|---|---|---|---|---|---|
| Land Unit, except the five below | ✅ | ✅ | ✅ | ✅ | left + right |
| Forces in Defence | ✅ | — | — | ✅ | left + right |
| The four Enemy entities | — | — | ✅ | — | left + right |
| Aviation: Air Force, Army Aviation | ✅ | ✅ | — | ✅ | left + right |
| Aviation: the other six | — | — | — | — | left + right |
| Ammunition and FOL, all ten | — | — | — | ✅ | left + right |

The fields are still in the form on every one of these layers. Setting
one an entity does not use is harmless - it simply does not appear.

### Designations

Designations are your own text - a unit's number and name, a point's
label. The Land Unit family takes one on each side; every other point
layer takes a single one.

A designation sits **outside** the symbol, so adding one never shrinks
the symbol itself. The picture grows instead, and two symbols set to the
same Scale still match each other whether or not they carry text.

Seven Control Measure Points draw no designation of their own and have
one injected beside their ink instead: Fort, Impact Point, Observation
Post, Artillery Observation Post, Pill Box, Shelter Above Ground and
Shelter Below Ground. Nothing is different from the outside - it is
recorded here only because those seven were silently dropping the text
until 2026-09-24.

### Mobility

Land Equipment can carry a mobility mark underneath it - **Self-Propelled**
or **Tracked**, or none at all - saying how the piece moves. A gun may be
towed, carried on wheels or tracked, and the symbol is the same either
way until the mark says otherwise.

### Mine type

Minefields carry the kind of mine laid in them: **Antipersonnel** (hollow
circles), **Antitank** (filled), **Both (alternating)**, or none. The
field is on the Mines and Obstacles Lines layer, where the pattern
repeats along whatever path you draw, and on two point entities -
Gap / Safe Lane and Minefield (with number of mines).

Leaving mine type unset on a Minefield (General) line is legal and draws
two bare parallel lines with nothing between them. That is the field
doing what it is told, not a rendering fault.

### Areas

The Areas layer is the only non-NATO layer that takes polygons. It draws
four terrain types, all in plain black - the layer has no affiliation to
colour them with.

| Entity | Fill |
|---|---|
| Key Terrain Feature | Slanted lines, `\` |
| Boggy Terrain | Dashes |
| Restricted Terrain | Horizontal lines |
| Severely Restricted Terrain | Horizontal and vertical lines |

### Mines and Obstacles (Lines)

Two symbols run along a path rather than sitting at a point.

**Minefield (General)** is green whoever laid it, and carries the mine
type described above. **Trench System** uses the NATO Fortified Line
symbol exactly as the NATO layers draw it - it is the same code, called
directly rather than copied, so it is coloured by Affiliation like the
NATO symbol it is. That is also why this layer has an Affiliation field
at all when Minefield (General) ignores it.

### Echelons

The Echelons layer places one echelon mark on its own, with no symbol
under it - for labelling a boundary, a box or a sketch where the unit
itself is drawn some other way. It offers the ten real marks; there is
no Unspecified, because that has no mark to draw.

All ten share one drawing box, the union of every marker's ink. A box
around each separately would draw Company's single bar as wide as the
whole Army Group row.

This layer's names are the Land Unit layer's Echelon names, derived
from them rather than copied, so the same mark can never be offered
under two names. Four of the ten had drifted until 2026-10-01.

### Rotation and Scale

**Rotation** turns the whole symbol, amplifiers included, as one picture.
**Scale** is a percentage of the symbol's own default size. Both behave
exactly as they do on the NATO point layers. The Echelons layer has
Scale but no Rotation, and the Areas and Lines layers have neither -
an area's fill and a line's pattern follow the geometry you drew.

## Expression functions

All registered under the **Military Cartography Tools** group in the
expression editor (`fx` button on any field, or the Expression Builder).
`[optional]` arguments can be omitted.

### From latitude/longitude

| Function | Returns |
|---|---|
| `mct_mgrs(lat, lon)` | Full MGRS string, e.g. `37M DQ 75135 15087` |
| `mct_mgrs_zone(lat, lon)` | Grid Zone Designator, e.g. `37M` |
| `mct_mgrs_square(lat, lon)` | 100km square id, e.g. `DQ` |
| `mct_mgrs_easting(lat, lon)` | Full-precision easting digits, e.g. `75135` |
| `mct_mgrs_northing(lat, lon)` | Full-precision northing digits, e.g. `15087` |
| `mct_grid_convergence(lat, lon)` | UTM grid convergence, decimal degrees |
| `mct_magnetic_declination(lat, lon, [date])` | Magnetic declination (WMM2025), decimal degrees. `date` is an ISO string (`'2026-07-27'`) or date value; defaults to today |

### From an MGRS string (reverse conversion)

| Function | Returns |
|---|---|
| `mct_mgrs_to_point(mgrs_string)` | Point geometry (WGS84) |
| `mct_mgrs_lat(mgrs_string)` | WGS84 latitude |
| `mct_mgrs_lon(mgrs_string)` | WGS84 longitude |

### From a print layout's map item

All take a layout name as the first argument (and most accept an optional
map item id as the last argument, for layouts with more than one map item —
omit it to use the layout's first/only map item).

| Function | Returns |
|---|---|
| `mct_map_center_mgrs(layout_name, [precision], [map_id])` | Map centre in MGRS. `precision` 2–5 (1km down to 1m); defaults to 5 |
| `mct_map_scale(layout_name, [map_id])` | Map scale as `"1:N"` |
| `mct_map_rotation(layout_name, [map_id])` | Map rotation, degrees |
| `mct_map_width(layout_name, [map_id])` | Map extent width, in the map's CRS units |
| `mct_map_height(layout_name, [map_id])` | Map extent height, in the map's CRS units |
| `mct_map_center_lat(layout_name, [map_id])` | Map centre latitude (WGS84) |
| `mct_map_center_lon(layout_name, [map_id])` | Map centre longitude (WGS84) |
| `mct_map_convergence(layout_name, [map_id])` | Grid convergence at the map's centre |
| `mct_map_magnetic_declination(layout_name, [date], [map_id])` | Magnetic declination at the map's centre. Note `date` comes *before* `map_id` here, matching `mct_map_center_mgrs`'s argument order |

These are live: reference them in a layout label's expression (e.g.
`[% mct_map_scale(@layout_name) %]`) and they update automatically as you
pan, zoom, or rescale the map in the Designer — this is what drives the
metadata block and center-of-map label in every New Military Layout.

### Military symbology

| Function | Returns |
|---|---|
| `mct_build_sidc(affiliation, entity, symbol_set, echelon, status, headquarters, [sector1_modifier], [sector2_modifier])` | A 20-character SIDC from named components — see [Tactical Graphics - point symbol layers](#tactical-graphics---point-symbol-layers) |
| `mct_sidc_svg(sidc)` | A rendered symbol as a `"base64:<...>"` path, usable directly as a `QgsSvgMarkerSymbolLayer` path |
| `mct_area_km2($geometry)` | A polygon's geodesic area in km² — for AO/NAI reporting on any polygon feature, not just the Areas control-measures layer |
| `mct_perimeter_km($geometry)` | A polygon's geodesic perimeter in km |
| `mct_length_km($geometry)` | A line's geodesic length in km — for phase lines/boundaries/axis of advance |

These three take only `$geometry` — a bare geometry carries no CRS of its
own, so they measure against the current **project's** CRS (via
`QgsProject.instance().crs()`) rather than needing a layer passed in
explicitly. An earlier version took `$geometry, @layer`, but `@layer`
turned out not to be reliably populated by every QGIS expression entry
point — notably the attribute table's own in-place field calculator
toolbar, which silently evaluated it as NULL (shown as `nan`) even though
`$geometry` itself resolved correctly. Correct for any layer this plugin
creates itself (they're always built in the project's own CRS); if you
reuse these functions on a layer whose CRS was later changed independently
of the project, reproject the layer to match first.

#### Non-NATO symbology

Eight more functions serve the non-NATO layers. They take named
components rather than a SIDC, because that scheme needs real logic - its
own affiliation colour map, its icon fixups, Combined Arms - that a SIDC
passthrough cannot express. All arguments after the first two are
optional and positional.

| Function | Returns |
|---|---|
| `mct_nonnato_unit_svg(affiliation, entity, echelon, status, designation_left, designation_right, combined_arms, headquarters)` | A Land Unit / Aviation / Ammunition and FOL symbol as `"base64:<...>"` |
| `mct_nonnato_unit_svg_width(...)` | The rendered width of exactly that symbol, for the icon-size stabiliser |
| `mct_nonnato_equipment_svg(affiliation, entity, designation, mobility, mine_type)` | A Land Equipment or Mines and Obstacles symbol |
| `mct_nonnato_equipment_svg_width(...)` | The rendered width of exactly that symbol |
| `mct_nonnato_control_measure_svg(affiliation, entity, status, designation)` | A Control Measure Points symbol |
| `mct_nonnato_control_measure_svg_width(..., default_designation)` | The rendered width of exactly that symbol |
| `mct_nonnato_booby_trap_svg()` | The Booby Trap symbol, which takes no arguments at all |
| `mct_nonnato_echelon_svg(affiliation, entity)` | One echelon mark drawn on its own |

Each `_svg` function has a `_width` companion because a symbol that grows
sideways - one carrying a designation, say - would otherwise be scaled
down by QGIS to fit its declared viewBox width. The pair lets the layer
hold the glyph's size steady while the box around it changes. You will
not normally call these yourself; the layers wire them up when they are
created.

Every function returns a short error string (e.g. `"Layout not found"`,
`"Need latitude, longitude"`) instead of failing silently if its arguments
don't resolve.

## Licences and credits

Military Cartography Tools is © 2026 Praveen Kumar, licensed under the
GNU General Public License, version 2 or later. The full text is in the
`LICENSE` file that comes with the plugin.

It builds on four pieces of other people's work, and this guide on a
fifth:

| Component | What it does here | By | Licence |
|---|---|---|---|
| MGRS conversion engine | Converts between MGRS grid references and coordinates | Alex Bruy — Boundless / Planet Federal / Planet Inc. | GPL v2 or later |
| Milsymbol 3.0.4 | Draws every military symbol | Måns Beckman — www.spatialillusions.com | MIT |
| pyGeoMag (World Magnetic Model) | Works out magnetic declination for a date | Justin Myers | MIT |
| MGRS grid generation workflow | The reference for how the grids are built | Klas Karlsson — QGIS Model Repository | CC0 |
| React and ReactDOM 18.3.1 | Draws this guide in your browser; carried inside the guide file | Meta Platforms, Inc. and affiliates | MIT |

ReactDOM also contains a short piece of Modernizr (MIT), credited inside
it. The MIT licence, which covers milsymbol, pyGeoMag and React, reads:

> Permission is hereby granted, free of charge, to any person obtaining
> a copy of this software and associated documentation files (the
> "Software"), to deal in the Software without restriction, including
> without limitation the rights to use, copy, modify, merge, publish,
> distribute, sublicense, and/or sell copies of the Software, and to
> permit persons to whom the Software is furnished to do so, subject to
> the following conditions:
>
> The above copyright notice and this permission notice shall be
> included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
> EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
> MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
> NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
> LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
> OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
> WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

Every notice in full, with each copyright line, is in
`THIRD_PARTY_NOTICES.md` in the plugin folder.

