# -*- coding: utf-8 -*-

"""
Where a brand new terrain layer goes in the Layers panel.

Until 2026-11-04 each terrain tool placed its own output at the top
or the bottom of the tree by role: full-coverage rasters sank so they
could not bury the grids and the symbology, analysis results rose.
That reasoning is sound and is kept. What it could not do is order
the terrain layers against EACH OTHER, because "bottom" means a
different place depending on what is already there.

Contours and Hypsometric Tint both went to the bottom, so whichever
was generated second landed underneath the first. Generate the tint
and then the contours and the contour lines sit beneath an opaque
full-coverage raster: nothing drawn, no error, nothing to see.
Reported 2026-11-04, by a maintainer who had noticed the tint
arriving at the bottom and asked what the order was supposed to be.

So placement is now relative to the other terrain layers already in
the project, in one fixed stack:

    Sensor Points           (markers, so they stay clickable)
    Line of Sight
    Viewshed
    Sensor Coverage         (analysis results)
    Tanaka Contours
    Contours                (line work)
    Combined Hillshade
    Hypsometric Tint        (full-coverage rasters)

which is the ordinary cartographic order - line work over shaded
relief over tint - and no longer depends on the order the layers
were generated in.

A layer is placed beside a real neighbour in that stack, wherever
the user has put that neighbour, including inside a group.
That is how Combined Hillshade keeps landing directly above a
Hypsometric Tint, which its Overlay blend mode needs to combine with;
that behaviour used to be special-cased in
hillshade_combination.py and now falls out of the stack.

With no other terrain layer in the project there is no neighbour to
place against, and each tool falls back to the top or the bottom
exactly as it did before.

This file does not touch the grids, the symbology layers or anything
else in the project; those have their own placement.

Military Cartography Tools
"""


# Rank 0 is the top of the stack. Layers sharing a rank do not place
# each other - three analysis results are peers, and the newest of
# them simply goes on top, which is what they did before this existed.
_RANKS = {
    "Line of Sight": 1,
    "Viewshed": 1,
    "Tanaka Contours": 2,
    "Contours": 3,
    "Combined Hillshade": 4,
    "Hypsometric Tint": 5,
}

# Sensor Coverage names its layers per level - "Sensor Points - Low",
# "Sensor Coverage - Low" and so on - so these match on the prefix.
# See terrain/sensor_coverage.py's own NAME_TEMPLATEs.
_PREFIX_RANKS = (
    ("Sensor Points - ", 0),
    ("Sensor Coverage - ", 1),
)

TOP = "top"
BOTTOM = "bottom"


def rank_of(name):

    """
    Where a layer of this name belongs in the stack, or None when the
    name is not one of the terrain layers - any other layer in the
    project is left out of this entirely.

    Matched exactly before any prefix, because "Tanaka Contours" ends
    with "Contours" and the two are different layers in different
    places.
    """

    if name in _RANKS:
        return _RANKS[name]

    for prefix, rank in _PREFIX_RANKS:
        if name.startswith(prefix):
            return rank

    return None


def _insert_at_edge(root, layer, fallback):

    if fallback == BOTTOM:
        root.insertLayer(len(root.children()), layer)

    else:
        root.insertLayer(0, layer)


def _insert_beside(node, layer, above):

    parent = node.parent()
    index = parent.children().index(node)

    parent.insertLayer(
        index if above else index + 1,
        layer
    )


def insert_in_stack(project, layer, fallback=TOP):

    """
    Put `layer` in its place in the terrain stack, relative to
    whichever terrain layers are already in the project.

    `fallback` is the layer's ROLE as well as its fallback: TOP for an
    overlay, BOTTOM for a base. Each tool passes what it used before
    this module existed, so a project with one terrain layer in it
    behaves exactly as it always did.

    The stack only fixes the order of terrain layers against each
    other. Between two of them there is usually room - the user's
    grids, symbology and basemap sit there - and the layer takes the
    valid position nearest its own role's edge of the panel:

    - A base (BOTTOM) goes directly above the topmost terrain layer
      that does not outrank it, or to the bottom of the tree if there
      is none. So a tint stays under the grids, and contours go on
      top of the tint they are read against.
    - An overlay (TOP) goes directly below the bottommost terrain
      layer that outranks it, or to the top of the tree if there is
      none. So Tanaka Contours stays over the grids, under a Viewshed.

    Equal ranks count as "does not outrank", so a new layer goes on
    top of its peers rather than under them: generate a Viewshed over
    an existing Line of Sight and the Viewshed is the one you see,
    which is what all three analysis layers did before this existed.

    Placing beside a real node means a layer follows its neighbour
    wherever the user has dragged it, including into a group.

    The first version of this, 2026-11-13, used one rule for both
    roles - above the first terrain layer that did not outrank it,
    else below the last that did - and it put a tint generated after
    a Viewshed directly under the Viewshed at the head of the panel,
    burying the grids and symbology the role placement existed to
    protect. With a grid in the tree it was not even order-
    independent. Found in review 2026-12-20; see
    tests/test_layer_order.py's TestRolesStillHoldAgainstTheRestOfTheProject.
    """

    root = project.layerTreeRoot()

    my_rank = rank_of(layer.name())

    if my_rank is None:
        _insert_at_edge(root, layer, fallback)
        return

    # Every terrain layer already in the tree, top to bottom.
    known = []

    for node in root.findLayers():

        other = node.layer()

        # A layer tree node can outlive its layer, and the layer
        # being placed is not in the tree yet but may share a name
        # with one on its way out.
        if other is None or other.id() == layer.id():
            continue

        other_rank = rank_of(other.name())

        if other_rank is not None:
            known.append((node, other_rank))

    if fallback == BOTTOM:

        for node, other_rank in known:

            if other_rank >= my_rank:
                _insert_beside(node, layer, above=True)
                return

    else:

        for node, other_rank in reversed(known):

            if other_rank < my_rank:
                _insert_beside(node, layer, above=False)
                return

    _insert_at_edge(root, layer, fallback)
