"""Load FLEX – FalkorDB's standard library of user-defined functions.

FLEX (https://github.com/FalkorDB/FLEX) is a single JavaScript bundle
(``flex.js``) with 40+ functions for string matching (Levenshtein,
Jaro-Winkler, regex), data cleaning (case conversion, padding), collections,
maps, JSON and dates. Loading it is one command::

    GRAPH.UDF LOAD flex "<contents of flex.js>"

which is what :func:`load_flex` does through the Python client. Afterwards
every query can call e.g. ``flex.text.levenshtein(a, b)``.

The bundle is **not** vendored here (it is MIT-licensed upstream code that
changes often). Download the latest release::

    curl -L -o udf/flex.js https://github.com/FalkorDB/flex/releases/latest/download/flex.js

or point ``FLEX_JS_PATH`` at an existing copy.
"""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_FLEX_PATH = Path(__file__).resolve().parent.parent / "udf" / "flex.js"
FLEX_LIBRARY = "flex"


def flex_path() -> Path:
    """Where to look for ``flex.js`` (``FLEX_JS_PATH`` env var or ``udf/flex.js``)."""
    return Path(os.environ.get("FLEX_JS_PATH", DEFAULT_FLEX_PATH))


def flex_loaded(db) -> bool:
    """True if a library called ``flex`` is already registered on the server."""
    try:
        libs = db.udf_list()
    except Exception:  # noqa: BLE001 - older servers without GRAPH.UDF
        return False
    # udf_list returns a list of per-library records; the library name is the
    # first field or a 'name' key depending on client version.
    for lib in libs or []:
        if isinstance(lib, dict) and lib.get("name") == FLEX_LIBRARY:
            return True
        if isinstance(lib, (list, tuple)) and FLEX_LIBRARY in lib:
            return True
        if lib == FLEX_LIBRARY:
            return True
    return False


def load_flex(db, path: Path | None = None, *, replace: bool = True) -> bool:
    """Load ``flex.js`` into ``db``. Returns False (without raising) if the file is missing."""
    path = Path(path) if path else flex_path()
    if not path.exists():
        return False
    db.udf_load(FLEX_LIBRARY, path.read_text(encoding="utf-8"), replace=replace)
    return True


def ensure_flex(db) -> bool:
    """Load FLEX if it isn't loaded yet. Returns True when FLEX is available."""
    if flex_loaded(db):
        return True
    return load_flex(db)
