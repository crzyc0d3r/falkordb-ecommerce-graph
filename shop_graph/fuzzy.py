"""Fuzzy search over node names – three ways.

A user types ``"Alcie"`` and expects to find ``Alice``. OpenCypher has no fuzzy
operator, so there are three options, from most to least work:

1. **Pull everything to the client and match in Python** –
   :func:`fuzzy_search_python`. Simple, but ships every candidate name over the
   wire; fine for a demo, wrong for a million-product catalogue.
2. **Write your own JavaScript UDF** (``udf/shop_fuzzy.js``) and call it inside
   the query – :func:`load_custom_udf` + :func:`fuzzy_search_udf` with
   ``library="shop"``. The matching now runs inside the database.
3. **Load FLEX** and call ``flex.text.levenshtein`` / ``flex.text.jaroWinkler``
   – no custom code at all. Same :func:`fuzzy_search_udf` with the default
   ``library="flex"``. See ``flex.py`` for loading it.
"""

from __future__ import annotations

from pathlib import Path
import re

CUSTOM_UDF_PATH = Path(__file__).resolve().parent.parent / "udf" / "shop_fuzzy.js"
CUSTOM_UDF_LIBRARY = "shop"


def levenshtein(a: str, b: str) -> int:
    """Edit distance between two strings (case-insensitive). Pure Python."""
    a, b = a.lower(), b.lower()
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


# --- option 1: client-side matching -----------------------------------------

ALL_NAMES = "MATCH (n:{label}) RETURN n.name AS name"
_LABEL = re.compile(r"[A-Za-z_][A-Za-z0-9_]*", re.ASCII)


def _validated_label(label: str) -> str:
    if not isinstance(label, str) or _LABEL.fullmatch(label) is None:
        raise ValueError("label must be an ASCII identifier: letters or underscore, then letters, digits or underscore")
    return label


def fuzzy_search_python(graph, label: str, term: str, max_distance: int = 2) -> list[tuple[str, int]]:
    """Fetch every ``label`` node's name and rank them by edit distance to ``term``."""
    res = graph.query(ALL_NAMES.format(label=_validated_label(label)))
    scored = [(row[0], levenshtein(row[0], term)) for row in res.result_set]
    hits = [(name, d) for name, d in scored if d <= max_distance]
    return sorted(hits, key=lambda t: (t[1], t[0]))


# --- option 2 & 3: matching inside the database via UDFs ---------------------

# Cypher template for a Levenshtein-style search. The function name differs by
# library: our own library exposes ``shop.editDistance``; FLEX exposes
# ``flex.text.levenshtein``.
_UDF_FUNCTIONS = {
    "shop": "shop.editDistance",
    "flex": "flex.text.levenshtein",
}

FUZZY_UDF_QUERY = """
MATCH (n:{label})
WITH n, {fn}(n.name, $term) AS distance
WHERE distance <= $max_distance
RETURN n.name AS name, distance
ORDER BY distance ASC, name ASC
"""


def fuzzy_query(label: str, library: str = "flex") -> str:
    """Return the Cypher text used by :func:`fuzzy_search_udf` (useful for display/tests)."""
    try:
        fn = _UDF_FUNCTIONS[library]
    except KeyError as exc:
        raise ValueError(f"unknown UDF library {library!r}; expected one of {sorted(_UDF_FUNCTIONS)}") from exc
    return FUZZY_UDF_QUERY.format(label=_validated_label(label), fn=fn)


def fuzzy_search_udf(graph, label: str, term: str, max_distance: int = 2, library: str = "flex") -> list[tuple[str, int]]:
    """Fuzzy-search ``label`` nodes by name *inside* FalkorDB using a UDF."""
    res = graph.query(fuzzy_query(label, library), {"term": term, "max_distance": max_distance})
    return [(row[0], int(row[1])) for row in res.result_set]


def load_custom_udf(db, path: Path = CUSTOM_UDF_PATH, library: str = CUSTOM_UDF_LIBRARY) -> str:
    """Load ``udf/shop_fuzzy.js`` into the server as library ``shop`` (replacing any old copy)."""
    script = Path(path).read_text(encoding="utf-8")
    db.udf_load(library, script, replace=True)
    return library
