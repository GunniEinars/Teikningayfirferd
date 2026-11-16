"""Shared vocabulary (EV-15B). Add a term here before using the word in a template.

Reuses the product glossary of ``desktop/src/presentation_en.json`` where a
term is shared with the interface (for example "possible inconsistency",
"requires review"). A term is a message with no placeholders.
"""
from __future__ import annotations

from .core import Msg, define

# Dimension property labels (printed-mark comparison vocabulary)
PROP_WIDTH = define("gl.prop.width", is_="breidd", en="width")
PROP_DEPTH = define("gl.prop.depth", is_="dýpt", en="depth")
PROP_AREA = define("gl.prop.area", is_="flatarmál", en="area")
PROP_TRANSVERSE = define(
    "gl.prop.transverse_extent",
    is_="þverbreidd við prentað prófílsmerki",
    en="transverse extent at the printed profile mark",
)
PROP_MARKED_EXTENT = define(
    "gl.prop.marked_extent",
    is_="málsett lengd við prentað merki",
    en="dimensioned length at the printed mark",
)
PROP_LAYOUT_EXTENT = define(
    "gl.prop.layout_extent",
    is_="málsetning á sama rúmfræðilega stað",
    en="dimension at the same geometric location",
)
# ``skill_dimension`` labels a transverse profile dimension with the word
# "málsett" (dimensioned); this is a distinct label from the one above.
PROP_MARKED_TRANSVERSE = define(
    "gl.prop.marked_transverse_extent",
    is_="málsett þverbreidd við prentað prófílsmerki",
    en="dimensioned transverse extent at the printed profile mark",
)
PROP_HEIGHT = define("gl.prop.height", is_="hæð", en="height")
# Properties compared by the project-scoped and opening consistency passes.
PROP_LEVEL_ELEVATION = define(
    "gl.prop.level_elevation", is_="hæðarkóti", en="level elevation"
)
PROP_CONCRETE_COVER = define(
    "gl.prop.concrete_cover", is_="steypuhula", en="concrete cover"
)
PROPERTY_GENERIC = define("gl.property.generic", is_="eiginleiki", en="property")

# Measurement bases of an opening (a fabrication size vs the rough hole size).
BASIS_FABRICATION = define(
    "gl.basis.fabrication", is_="smíðamál", en="fabrication dimension"
)
BASIS_HOLE = define("gl.basis.hole", is_="gatmál", en="hole dimension")

# A member of a dimension chain (R-J1/R-J7). The English term is the one the
# finding catalogues render for "hlutmál" (EV-15B-2b fixed the coverage sentence
# that still said "partial dimension").
SEGMENT_DIMENSION = define(
    "gl.segment_dimension", is_="hlutmál", en="segment dimension"
)

# Generic nouns
DIMENSION_NOM = define("gl.dimension.nom", is_="málsetning", en="dimension")
DIMENSION_DAT = define("gl.dimension.dat", is_="málsetningu", en="dimension")
SPECIFIED_TYPE = define("gl.specified_type", is_="tilgreind gerð", en="the specified type")
VIEW_1 = define("gl.view1", is_="sjónarhorn 1", en="view 1")
VIEW_2 = define("gl.view2", is_="sjónarhorn 2", en="view 2")
UNKNOWN_FILE = define("gl.unknown_file", is_="óþekkt skrá", en="unknown file")
PAGE_UNKNOWN = define("gl.page_unknown", is_="blaðsíða óþekkt", en="page unknown")
PAGE_N = define("gl.page_n", is_="blaðsíða {n}", en="page {n}")
# A missing printed identifier or scope (the Icelandic word "óþekkt" / "unknown")
UNKNOWN = define("gl.unknown", is_="óþekkt", en="unknown")

# Language-aware list conjunction: ``list_and([...])`` gives "a, b og c" in
# Icelandic and "a, b and c" in English (the former ``findings.join_is``).
LIST_AND = define("gl.list.and", is_="{head} og {last}", en="{head} and {last}")


def list_and(items) -> "str | Msg":
    """Join identifiers/values like ``join_is`` but in the rendered language."""
    values = [str(item) for item in items if item]
    if not values:
        return ""
    if len(values) == 1:
        return values[0]
    return LIST_AND(head=", ".join(values[:-1]), last=values[-1])


PROPERTY_LABELS = {
    "cross_section_width": PROP_WIDTH,
    "cross_section_depth": PROP_DEPTH,
    "cross_section_area": PROP_AREA,
    "member_transverse_extent": PROP_TRANSVERSE,
    "marked_element_extent": PROP_MARKED_EXTENT,
    "layout_corresponding_extent": PROP_LAYOUT_EXTENT,
}
