# Military Cartography Tools — Developer Guide

Internal notes for anyone (including future-session Claude) working on this
plugin's code: how to run the test suite, and a collection of PyQGIS/QGIS 4.x
API traps found the hard way during development, so they aren't silently
rediscovered.

---

## Running the tests

`tests/` is a headless `unittest` suite. It needs **QGIS's own bundled
Python** — the `qgis` package isn't published to PyPI, so a normal
`pip install`-based Python environment (or `pytest` from one) can't import
it. Run it via the wrapper script instead:

```bash
./run_tests.sh
```

That script:

- Points `PYTHONHOME`/`PYTHONPATH`/`DYLD_FRAMEWORK_PATH`/`DYLD_LIBRARY_PATH`
  at a QGIS.app bundle's `Contents/Frameworks` (defaults to
  `/Applications/QGIS-final-4_2_2.app/Contents` — override with `QGIS_APP` if
  yours lives elsewhere).
- Sets `QT_QPA_PLATFORM=offscreen` so Qt widgets (labels, dialogs, print
  layouts, map canvases) can be created and exercised without an actual
  display — this is what makes it possible to test real `QgsLayoutItemLabel`,
  `QgsMapCanvas`, `QDialog`, etc. objects in CI or over SSH.
- Runs `unittest discover`, scoped to `tests/` specifically (see the comment
  in `run_tests.sh` for why it can't just discover from the repo root: doing
  so makes `unittest` try to import sibling packages like `grid/` and
  `layout/` as bare top-level modules while probing them for test files,
  which breaks their own `from ..core import ...`-style relative imports).

To run a single module, class, or test:

```bash
./run_tests.sh MilitaryCartographyTools.tests.test_layout
./run_tests.sh MilitaryCartographyTools.tests.test_layout.TestCreateAndUpdateLayout
./run_tests.sh MilitaryCartographyTools.tests.test_layout.TestCreateAndUpdateLayout.test_create_layout_has_a_map_item
```

### Test suite layout

- `tests/qgis_test_case.py` — shared scaffolding: `start_app()` (starts the
  one `QgsApplication` the whole process shares — only one can exist per
  process, so it's started once, at `tests/__init__.py` import time, rather
  than per test case), `QgisTestCase` (base class, clears the project between
  tests), and a canonical `FakeIface`/`FakeMessageBar`/`make_canvas()` so
  individual test files don't each hand-roll a partial fake `iface` (see the
  "Fake `iface` gotchas" section below for why that's worth avoiding).
- `tests/test_mgrs_conversion.py` — `core.MGRSConverter` round-trips at every
  precision level, component extraction, the UPS-validation bug-fix
  regression, grid convergence, magnetic declination.
- `tests/test_grid_generation.py` — the three grid generator classes produce
  features for a known extent; the shared `WGS84`/UTM-EPSG and
  font/text-format helpers behave correctly.
- `tests/test_layout.py` — `create_layout()`/`update_layout()`/
  `get_layout_values()`, the geometry computation, idempotency of every
  marginalia item (repeated `update_layout()` calls never duplicate an
  item — this is the regression test for the whole "Apply" panel workflow),
  the print-layout grid frame add/remove.
- `tests/test_plugin.py` — the full `initGui()`/`unload()` cycle (including
  simulating a Plugin Reloader-style reload-without-restart), toolbar action
  set/order, the coordinate probe tool and its log dialog, and the
  per-Layout-Designer toolbar/dock panel wiring.

### Writing a new test

Prefer testing at the lowest level that actually exercises the thing you
changed:

- Pure conversion/geometry logic (`core/`, `_compute_geometry()`) needs no
  fakes at all beyond `QgisTestCase`.
- Anything that builds real `QgsLayoutItem`s or grid layers needs a
  `QgsProject`/`QgsPrintLayout` — `QgisTestCase.setUp()` already clears the
  project between tests, so just build what you need directly.
- Anything that touches `iface` (map tools, plugin wiring, layout designer
  callbacks) should use the shared `FakeIface` from `qgis_test_case.py`
  rather than writing a new one — see below for why.

### Fake `iface` gotchas

Two real bugs turned up in this session's own *test* code (not the plugin)
while building ad hoc verification scripts, both now designed around in the
shared `FakeIface`:

1. **Missing methods surface late.** A fake `iface` that's missing a method
   the plugin actually calls (e.g. `removePluginMenu`) won't fail until
   `unload()` runs, which can be well after the interesting part of a test.
   The shared `FakeIface` covers every `iface.*` call this plugin makes, so
   this class of gap shouldn't recur — but if you add a new `iface.something()`
   call to the plugin, add it there too.
2. **A locally-scoped signal-owning `QObject` can crash the process, not
   raise an exception.** An earlier version of the ad hoc test script did
   this inside a fake `iface`'s `__init__`:

   ```python
   signal_host = SignalHost()  # local variable
   self.layoutDesignerOpened = signal_host.layoutDesignerOpened  # bound signal only
   ```

   Once `__init__` returned, `signal_host` (the only Python reference to that
   `QObject`) went out of scope. PyQt bound signals don't reliably keep their
   owning `QObject` alive on their own, so the object could be garbage
   collected — and using the signal afterward didn't raise a Python
   exception, it **segfaulted the interpreter** (exit code 139), at a
   call site that looked completely unrelated to the real cause. The fix:
   `FakeIface` subclasses `QObject` directly and declares the signals as
   class attributes, so there's no separate signal-owning object whose
   lifetime needs managing. If you ever see an unexplained segfault in a
   PyQGIS test involving signals, suspect this pattern first.

---

## Smoke-test checklists

Some things only a human in front of real QGIS with real terrain can
judge — whether a label sits where it should, whether two shades are
distinguishable at working scale, whether a wait is tolerable. Those
checklists are kept outside the repo and shared with the maintainer
directly, rather than versioned here: they churn far faster than the
code, being rewritten after every round to drop what has been cleared
and add what has changed, and a checklist that has served its round is
of no use to anyone reading the history.

## PyQGIS / QGIS 4.x gotchas

- `QgsPalLayerSettings.yOffset` is positive-**down** on screen, not
  positive-up - confirmed by rendering a single offset label via
  `QgsMapRendererParallelJob` and inspecting the actual pixels. Easy to
  get backwards if you reason about it as a map/mathematical offset
  rather than a screen-space one; `xOffset` is positive-right as expected.
  A real bug shipped from exactly this assumption - see
  `grid/grid_labels.py`'s `CORNERS` list and its 2026-08-03 fix note.
- `@map_scale` (and other map-settings expression variables) are **not**
  populated in a bare `QgsMapSettings` used with `QgsMapRendererParallelJob`
  - unlike a real running `QgsMapCanvas`, which populates them
  automatically. A scale-filtered rule-based labeling/renderer rule will
  silently fail to match anything (rendering nothing, no error) unless you
  explicitly attach an expression context built with
  `QgsExpressionContextUtils.mapSettingsScope(map_settings)` (plus the
  global/project scopes) via `map_settings.setExpressionContext(...)`,
  built *after* the extent/output size/CRS are already set so the
  computed scale is correct.
- `QgsLabelLineSettings` / `QgsPalLayerSettings.layerType` plain attribute
  assignment silently no-ops; the real setter methods must be used instead.
- `QgsMapLayerStyleOverride` doesn't affect labeling in a layout map item's
  render, despite serializing correctly.
- `layer.clone()` on a memory-provider `QgsVectorLayer` doesn't reliably copy
  feature data — check `dataProvider().featureCount()` after cloning and
  re-add features manually if it came back empty.
- `QgsLayoutItemMap.refresh()` doesn't force a redraw — use
  `invalidateCache()`.
- `QgsLayoutItemMapGrid` mis-assigns a tick's annotation to the wrong
  (perpendicular) side when it lands exactly on the map frame's corner —
  worked around with a small `setOffsetX`/`setOffsetY` nudge (`GRID_OFFSET`
  in `grid/layout_grid_frame.py`).
- PAL's "Horizontal + line anchor" placement can silently center a label on
  its line, in a layout's static render, when the requested anchor position
  doesn't leave room for the label at its current font size — reducing label
  size resolved it in practice. Accepted as a known constraint for the
  on-map sub-grid tick labels in print layouts; the print-layout grid frame
  (`grid/layout_grid_frame.py`) sidesteps the whole issue for anyone who
  needs exact printed border labels, by using QGIS's own native map-grid
  frame annotations instead of PAL line-anchor labeling.
- `QgsLayoutItemMap.setExtent()` resizes the *item's own rect* to match the
  given extent's aspect ratio, not the other way around — seeding an extent
  that already matches the target rect's aspect avoids this (see
  `layout/new_layout.py`'s `create_layout()`/`update_layout()`).
- `QgsLayoutItemScaleBar.applyDefaultSettings()` doesn't actually compute a
  working segment size — it leaves `unitsPerSegment` at `0.0` (a degenerate
  bar) if units are changed afterward, and `segmentSizeMode` at `Fixed` with
  no value set. Its `FitWidth` auto-sizing mode (the same one QGIS's own
  "Add Scale Bar" GUI action uses) was also confirmed to overshoot a
  requested maximum bar width rather than respect it, whenever the
  next-smaller "nice" segment value would undershoot the minimum — ended up
  computing the segment size directly instead
  (`_pick_units_per_segment()` in `layout/scale_bar.py`).
- Explicitly calling `setMapUnitsPerScaleBarUnit()` on a
  `QgsLayoutItemScaleBar` whose units are already a named enum (e.g.
  `DistanceKilometers`) double-applies the unit conversion (values came out
  1000x too small) — leave it at its default when using a named unit.
- `@map_scale` (layout expression variable) evaluates to `NULL` in a plain,
  unlinked label's own expression context — only resolves for items actually
  linked to a map (a scale bar, a picture with `setLinkedMap()`, etc.).
  Worked around via this plugin's own `mct_map_scale(@layout_name)` function
  instead.
- `QgsLayoutItemMapGrid`'s built-in `DegreeMinute` geographic annotation
  format defaults to 3 decimal places on the minutes value, and renders the
  decimal point using the build/OS locale's own decimal separator (a comma
  in some environments) rather than always a period — reads as a completely
  different number (`38°30,000'E`). Fixed with `setAnnotationPrecision(0)`.
- `QgsLayoutItemLabel.setFont()` and `QgsLayoutItemScaleBar.setFont()` are
  `.. deprecated:: 3.40` (confirmed by introspecting the real docstrings in
  QGIS 4.0.3's own bundled Python) in favor of `setTextFormat(QgsTextFormat)`
  — migrated at all 7 call sites (`layout/heading.py`, `classification.py`,
  `metadata_block.py`, `center_coordinate.py`, `scale_bar.py`'s scale bar
  itself plus its two labels). `QgsLayoutItemScaleBar` has one unified
  `setTextFormat()`, no separate method for tick-number text.
  `core/text_format.py`'s `build_text_format()` gained an `underline` param
  for this (default `False`, backward-compatible with existing `grid/`
  callers). Zero `DeprecationWarning` output from the test suite as of this
  fix.
- `QgsMapTool`'s constructor requires a *real* `QgsMapCanvas` — a lightweight
  fake widget standing in for one raises `TypeError: QgsMapTool(): argument 1
  has unexpected type`. Use `tests/qgis_test_case.py`'s `make_canvas()` for
  anything that constructs a real map tool in a test.
- Layer tree stacking order: the **first**-listed layer in a
  `QgsLayerTreeGroup`'s children (index 0, top of the Layers panel) renders
  **on top** of later ones - confirmed live by rendering two overlapping
  memory layers in a known order and inspecting the resulting pixel colour.
  `QgsLayerTreeGroup.addLayer()` always appends to the *end* of the group
  (i.e. the bottom of the stack), so if layer B is generated after layer A
  and both just append, B ends up rendered *underneath* A - not on top of
  it, which is the opposite of what "added most recently" usually implies
  in other layer-stack UIs. This caused a real bug: `GridManager`'s MGRS
  100km Grid layer (generated after, and dependent on, the UTM Grid layer)
  was rendering *below* the UTM grid, so the coarser UTM grid's own fill/
  label painted over the finer 100km label. Fixed by giving
  `add_layer_to_group()` an explicit target index instead of blindly
  appending - see `grid/grid_manager.py`'s `generate_mgrs100k()`.
- `QgsRasterDataProvider.bandStatistics()` logs a `DeprecationWarning`
  (`... is deprecated: Since 3.40. Use Qgis.RasterBandStatistic instead
  of int for `stats``) whenever a `stats` argument is passed **at all** -
  including the very enum the message asks for. Re-probed 2026-08-21 on
  QGIS 4.2.1; all of these return identical, correct values:

  | Call | Warns? |
  |---|---|
  | `Min \| Max` | yes |
  | `Qgis.RasterBandStatistics(Min \| Max)` | yes |
  | `Qgis.RasterBandStatistic.All` | yes |
  | plain `int` | yes |
  | **no `stats` argument** | **no** |

  So the warning is not about the argument's *type*: passing one at all
  selects the deprecated overload, and omitting it is the only way to
  silence it. `terrain/_dem_utils.py`'s `band_min_max()` keeps the
  argument anyway, deliberately - without it QGIS computes the whole
  statistics set (mean, standard deviation) instead of just the min and
  max wanted here. Measured on a virgin 16-megapixel raster with no
  cached `.aux.xml` sidecar, both orders: **0.058 s** with `Min|Max`
  against **0.224 s** without, once per Tanaka Contours or Hypsometric
  Tint run. A line of log noise is worth less than four times the work,
  so the warning is accepted. Do not "fix" it by dropping the argument
  without re-measuring.
- **A `QgsRasterLayer` that Python still owns at interpreter exit
  segfaults the test run.** The crash lands in `GDALClose`, inside
  PyQt's own `cleanup_on_exit`, which runs *after*
  `tests/qgis_test_case.py`'s `atexit` hook has already shut QGIS's
  GDAL providers down - so the wrapper is destroyed over a dataset
  that is already gone. It happens strictly on the way out, long
  after the suite has printed `OK`, and the runner reports exit 139
  with no failing test. Seen on QGIS 3.44.12; QGIS 4.2.2 does not
  crash, so a clean run there proves nothing. Two things cause it,
  and both turn up in Processing algorithms:
  - **Re-raising from inside an `except` block.**
    `raise QgsProcessingException(str(refusal))` inside
    `except ValueError as refusal:` chains the original on as
    `__context__`, and that keeps its traceback, whose frames still
    hold whatever layers the generator had built before it refused.
    `from None` does *not* help - it only sets `__cause__`. Take the
    message, leave the handler, then raise. See
    `algorithms/_terrain_base.py`.
  - **Passing a layer object into `processing.run()`** when the run
    may raise. The refusal's traceback keeps the parameters dict
    alive, and the layer with it. Pass the file path instead, and
    Processing loads its own copy into the context, which owns and
    releases it.
  - **Holding a layer anywhere in the frames a refusal passes
    through.** Passing the path is not enough if the test still has
    its own `QgsRasterLayer` for that file in a local - the traceback
    keeps every frame it crossed, the calling ones included. Found
    2026-11-13 in `tests/test_dem_mosaic.py`: a helper took layers,
    handed `layer.source()` to `processing.run()`, and still crashed,
    because the layers were arguments in the helper's own frame. A
    test that expects a refusal should build paths and never
    construct a layer at all. It bit one refusal test and not the
    other in the same class, so a single clean test proves nothing
    either - **check the runner's exit code, not just the `OK`**.

  To find the holder: `gc.collect()`, then walk `gc.get_objects()`
  for `QgsRasterLayer` instances and print `gc.get_referrers()` for
  each. The referrer list names the frame directly. A crash report
  under `~/Library/Logs/DiagnosticReports/python3.*.ips` confirms
  the `GDALClose` signature.
- **Removing a layer's last tree node deletes the layer, one turn of
  the event loop later.** `QgsLayerTreeRegistryBridge` watches the
  layer tree and drops from the project any layer left without a
  node. It does that asynchronously. Read the project back on the
  same line and the layer is still there; let the event loop turn
  once and it is gone, and the Python wrapper with it
  (`RuntimeError: wrapped C/C++ object ... has been deleted`).
  Re-inserting a node in the same breath does **not** call it off -
  the bridge has already decided.

  So a post-processor that repositions its own output must create
  the new node *first* and drop Processing's original *after*, never
  the other way round. See `algorithms/_replace_in_place.py`.

  This is nasty specifically because a `unittest` never turns the
  event loop: the broken order passed all 25 algorithm tests and
  then lost every terrain layer in the real QGIS - the algorithm
  reported success, wrote its output, and the Layers panel did not
  change. Any test that touches the layer tree has to call
  `QCoreApplication.processEvents()` before it asserts; the two
  algorithm test modules now do this in their post-processing
  helpers. Found on QGIS 4.2.2 on 2026-11-02, by driving the real
  `AlgorithmWidget` offscreen - the plain `processing.run()` and
  `runAndLoadResults()` paths both look healthy.

- **`QgsProcessingMultiStepFeedback` segfaults if Python owns it.**
  It is the right class for the job - it maps each child
  algorithm's own 0-100 into its own slice of the parent's bar, so
  the bar moves forward once across a run instead of sweeping once
  per child - and it cannot be used from here. It holds a bare
  pointer to the parent feedback, and nothing owns the wrapper but
  the Python local it was assigned to. Collected after its parent
  has gone, it leaves Qt delivering queued events into freed memory.

  The symptom is a bare exit 139 in the test suite, at the first
  `QCoreApplication.processEvents()` the process reaches, in a test
  that has nothing to do with feedback. It needs the whole suite:
  every smaller grouping of the modules that run these algorithms
  passes, because whether a use-after-free crashes depends on what
  has since been written over the freed block. A module that passes
  in isolation is not evidence.

  The terrain generators therefore hand the parent's own `feedback`
  to every child and accept a bar that sweeps once per heavy step.
  See `terrain/_progress.py`. Found on 2026-11-03.

  **The general rule, and this is the third bug in its family here:**
  never hold a Python-owned Qt object that points at a C++ object
  Python does not own. The other two are the GDALClose crash on a
  layer kept alive by an exception traceback, and the post-processor
  Processing keeps only a weak reference to.

- **`processAlgorithm()` runs on a background thread, so
  `QgsProject.instance()` is off limits inside it.** Unless an
  algorithm sets `FlagNoThreading`, the Processing dialog runs it
  through `QgsProcessingAlgRunnerTask`. The project and its layer
  registry belong to the GUI thread, which may be adding or removing
  a layer while the worker reads it. Use `context.project()`,
  `context.transformContext()`, and pass `context=` to every nested
  `processing.run()` - without it the child calls
  `dataobjects.createContext()`, which reads `QgsProject.instance()`
  and `QgsSettings()` on the worker thread anyway.

  This is easy to introduce by *moving* working code rather than by
  writing anything new: converting the four terrain tools from modal
  dialogs to algorithms on 2026-10-26 made three previously safe
  calls unsafe without touching them. When a generator is shared with
  something still on the GUI thread - Line of Sight, Viewshed and
  Sensor Coverage share these - thread an optional `context` through
  with a project fallback rather than swapping the call. See
  `terrain/_dem_utils.py`'s `transform_context()`.

  `is_child_algorithm=True` is a separate question and is NOT set
  here: it suppresses the step that transfers layer ownership from
  the context to the caller, and these generators need the layer
  back out of `results["OUTPUT"]`.

- **A post-processor must hold a Python reference to itself, and
  nothing may escape `postProcessLayer()`.** Two separate traps in
  the same method.

  `LayerDetails.setPostProcessor()` transfers ownership of the C++
  instance to C++ (`sip.ispyowned()` goes True to False across the
  call), so `postProcessor()` keeps returning something non-None.
  What does not survive is the PYTHON subclass: once the last Python
  reference goes, what the context hands back is a bare
  `QgsProcessingLayerPostProcessorInterface` whose
  `postProcessLayer()` does nothing. A run then reports success and
  styles nothing, with no error anywhere. Keep the instance in a
  class-level registry, and prune it in `postProcessLayer()`'s own
  `finally` or the registry grows for the session.

  Separately, `handleAlgorithmResults` calls the post-processors
  between `setUpdatesEnabled(False)` and `setUpdatesEnabled(True)`
  with NO try/except around that loop. An exception escaping leaves
  the Layers panel not repainting for the rest of the session, so
  every later algorithm looks as though it did nothing. Report
  through `feedback` instead - but re-raise when there is no
  feedback, or the guard hides the next real bug.

  Both measured and fixed on 2026-11-03. The unit tests call
  `postProcessLayer()` directly and so cannot see the registry
  breaking Processing's own route to it; check that half through the
  offscreen `AlgorithmWidget` and assert the output's renderer type
  is the plugin's and not a default.

- **A layer handed back in a far-off CRS can be invisible with no
  error anywhere, and the usual checks all pass.** Reported as
  "contour lines are not displayed". The layer was valid, ticked,
  opacity 1.0, 14,623 features, a rule-based renderer with an active
  ELSE rule, a fully populated GeoPackage rtree, and it rendered
  perfectly headless. What failed was one coordinate transform inside
  the maintainer's project: `QgsCoordinateTransform(EPSG:4326,
  EPSG:32643, project).transformBoundingBox(canvas_extent)` returned
  its input UNCHANGED - degrees back rather than metres - so the
  canvas asked for features in a box a few metres across near the
  zone origin and got none. No exception, correct feature count,
  correct extent, blank canvas.

  The one diagnostic that localises this in a single step:

      rect = QgsCoordinateTransform(
          canvas.mapSettings().destinationCrs(), layer.crs(), project
      ).transformBoundingBox(canvas.extent())

      len(list(layer.getFeatures(
          QgsFeatureRequest().setFilterRect(rect))))          # 0
      len(list(layer.getFeatures(
          QgsFeatureRequest().setFilterRect(layer.extent()))))  # 14623

  One returning 0 and the other everything points at the transform
  and nothing else. Check that before the renderer, the style, the
  stacking order or the spatial index - all four were investigated
  first here, and all four were innocent.

  Why that transform degraded silently was never established. It
  worked in the OTHER direction in the same session, and the
  project's `transformContext().coordinateOperations()` was `{}`. It
  does not reproduce in a fresh project on the same QGIS 4.2.2 build.
  The lesson for the plugin is the cheaper one: **a layer returned in
  the CRS its source was already in cannot be defeated by a transform
  that is never needed.** `generate_contours()` now reprojects back
  to the DEM's CRS before styling - before, because the label mask
  names its symbol layers by LAYER ID, and styling first leaves those
  references naming a layer the caller never receives.

  Note that `clip_and_reproject_dem()` picks its UTM zone from the
  CENTRE of the extent with no regard for how WIDE that extent is.
  Fine for the map-sheet tools it was written for; not fine for
  Contours, whose stated purpose is country-sized extents. An
  8-degree DEM went entirely into zone 43N (range 72E-78E) with
  eastings out to 1,069,734. Found 2026-11-04.

---

## QGIS 3.44 compatibility (branch `qgis-3.44-compat`)

This plugin was built and tested against QGIS 4.0.3. QGIS 4.0 is primarily a
Qt5→Qt6 migration release, so the main portability risk when targeting an
older 3.x release is PyQt5-vs-PyQt6 binding differences, not the QGIS C++ API
itself. A static audit turned up nothing that needed changing in the code:

- Every Qt import goes through QGIS's own `qgis.PyQt` compatibility shim
  (`from qgis.PyQt.QtCore import ...`, etc.) — never a direct `PyQt5`/`PyQt6`
  import anywhere in the codebase.
- All Qt enums are written fully-scoped (`Qt.AlignmentFlag.AlignHCenter`),
  which PyQt6 requires and recent PyQt5 (well before 3.44) also supports —
  the old flat form (`Qt.AlignHCenter`, PyQt5-only/removed in PyQt6) isn't
  used anywhere.
- No Python 3.10+-only syntax (`match` statements, PEP 604 `X | Y` type
  hints) that might not run under an older bundled Python.
- The specific QGIS APIs used (`QgsLayoutItemPicture.NorthMode.TrueNorth`,
  `setTextFormat()` added 3.24/3.2) have all existed since well back in the
  3.x series.

`metadata.txt`'s `qgisMinimumVersion` was lowered from `4.0.0` to `3.44.0`,
since that was the one hard gate actively blocking installation on a 3.44
profile — QGIS's Plugin Manager enforces it regardless of whether the code
would run.

**Verified 2026-07-28** against a real QGIS 3.44.12 install: the full
45-test suite passes (`QGIS_APP=/Applications/QGIS.app/Contents
./run_tests.sh`), with one real finding the static audit missed —
`QgsField(name, QVariant.String)`-style construction is deprecated on 3.44
(it wasn't flagged on 4.0.3, so this warning is 3.x-specific) in favor of
`QgsField(name, QMetaType.Type.QString)`. Fixed at all 14 call sites across
`grid/utm_grid.py`, `grid/mgrs_100k.py`, `grid/mgrs_sub_grid.py` (swapped
the `QVariant` import for `QMetaType`, `QVariant.String` →
`QMetaType.Type.QString`, `QVariant.Int` → `QMetaType.Type.Int`). Re-ran on
both 3.44.12 and 4.0.3 afterward — 45/45 pass on both, zero
`DeprecationWarning` output on either. `run_tests.sh`'s bundled-Python
auto-detection (rather than hardcoding `python3.12`) also confirmed
necessary and working, since 3.44 and 4.0 lay out `Contents/MacOS`
slightly differently.

**Toolchain moved to QGIS 4.2.1, 2026-08-17.** The maintainer removed the
4.2.0 build and installed 4.2.1 in its place, which broke `run_tests.sh`'s
default `QGIS_APP` outright — it still named the deleted
`QGIS-final-4_2_0.app`, so a bare `./run_tests.sh` failed at the bundle
check. Default updated here and in the script. Nothing else needed
changing: 4.2.1 is a patch release on the same Qt6 line and bundles the
same `python3.12` as 4.2.0 did, and the QGIS 4 user profile
(`~/Library/Application Support/QGIS/QGIS4/profiles/default`) is shared
across 4.x, so the installed 1.0.3 plugin survived the swap without
reinstalling. **Verified**: the full 1326-test suite passes on 4.2.1 and,
unchanged, on 3.44.12.

**Toolchain moved to QGIS 4.2.2, 2026-09-17.** Same story as 4.2.1: the
maintainer replaced the 4.2.1 build with 4.2.2, and `run_tests.sh`'s default
`QGIS_APP` named the removed bundle. Default updated here and in the script.
4.2.2 is again a patch release with the same Qt (6.11.1) and `python3.12`;
`qgis.PyQt` still has no `QtQml` and PyQt6 is still the only importable
binding, so `symbol_engine.py`'s QJSEngine loading holds. The installed
1.4.0 plugin survived in the shared QGIS4 profile. **Verified**: 1556/1556
on 4.2.2.

---

## Vendored code

- `core/mgrs_engine.py` — MGRS conversion engine, originally by Alex Bruy
  (Boundless/Planet). One upstream bug fixed in the vendored copy: a
  UPS/polar-coordinate validation check used `letters[1] in [invalid]` (a
  one-element list containing a list, which can never be true) instead of
  `letters[1] in invalid`, silently disabling that validation. See
  `THIRD_PARTY_NOTICES.md` and the comment at the fix site.
- `core/geomag/` — World Magnetic Model calculation code, vendored from
  pyGeoMag (MIT license). WMM2025 coefficients are valid 2025.0–2030.0; the
  coefficient data (`core/geomag/wmm_2025.py`) will need updating to the next
  WMM release around 2029–2030.
- `military_symbology/vendor/milsymbol.js` — MIT license. 8 icon
  assignments swapped 2026-08-18 (Land Unit sector-1 modifier codes 01,
  47, 56, 58, 71, 72, 73, 74): milsymbol's own `_STD2525` ternary at
  these 8 codes selects an icon, under its default flag value, that
  does not match what MIL-STD-2525D's own Table D-VI prints there —
  verified against the printed standard for all 8, and confirmed each
  affected icon key is referenced nowhere else in milsymbol's source, so
  the swap cannot affect any other symbol. See `THIRD_PARTY_NOTICES.md`
  and `docs/roadmap.md`'s D-4b entry for the full evidence.

See `THIRD_PARTY_NOTICES.md` for full attribution.
