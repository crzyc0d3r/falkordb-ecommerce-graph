"""Load FLEX (udf/flex.js) into a running FalkorDB server.

    curl -L -o udf/flex.js https://github.com/FalkorDB/flex/releases/latest/download/flex.js
    python scripts/load_flex.py [--path udf/flex.js]

Afterwards any query can call flex.text.levenshtein(...), flex.text.jaroWinkler(...), etc.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from shop_graph import connect  # noqa: E402
from shop_graph.flex import flex_path, load_flex  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--path", default=None, help="path to flex.js (default: FLEX_JS_PATH or udf/flex.js)")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    args = parser.parse_args()

    path = pathlib.Path(args.path) if args.path else flex_path()
    db = connect(args.host, args.port)
    if not load_flex(db, path):
        print(f"flex.js not found at {path}. Download it with:\n"
              "  curl -L -o udf/flex.js https://github.com/FalkorDB/flex/releases/latest/download/flex.js")
        return 1
    smoke = db.select_graph("flex_smoke_test").query("RETURN flex.text.levenshtein('kitten', 'sitting') AS d").result_set
    print(f"FLEX loaded. flex.text.levenshtein('kitten','sitting') = {smoke[0][0]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
