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

    `fallback` is where it goes when there are none: TOP or BOTTOM,
    each tool passing what it used before this existed, so a project
    with one terrain layer in it behaves exactly as it always did.

    The rule, walking the tree from the top: go directly ABOVE the
    first terrain layer that does not outrank this one. Failing that -
    every terrain layer in the project belongs above this one - go
    directly below the last of them.

    Two consequences worth stating, because the first draft of this
    got the second one wrong and a test caught it.

    Equal ranks count as "does not outrank", so a new layer goes on
    top of its own peers rather than under them: generate a Viewshed
    over an existing Line of Sight and the Viewshed is the one you
    see. That is what all three analysis layers did before the stack
    existed, and it is worth keeping - a freshly generated layer
    hiding beneath an older one is the same surprise this module was
    written to remove.

    Walking the tree rather than comparing ranks also means a layer
    is placed beside a real neighbour, wherever the user has dragged
    it, including into a group.
    """

    root = project.layerTreeRoot()

    my_rank = rank_of(layer.name())

    if my_rank is None:
        _insert_at_edge(root, layer, fallback)
        return

    known = []

    for node in root.findLayers():

        other = node.layer()

        # A layer tree node can outlive its layer, and the layer
        # being placed is not in the tree yet but may share a name
        # with one on its way out.
        if other is None or other.id() == layer.id():
            continue

        other_rank = rank_of(other.name())

        if other_rank is None:
            continue

        known.append((node, other_rank))

    for node, other_rank in known:

        if other_rank >= my_rank:
            _insert_beside(node, layer, above=True)
            return

    if known:
        _insert_beside(known[-1][0], layer, above=False)
        return

    _insert_at_edge(root, layer, fallback)
