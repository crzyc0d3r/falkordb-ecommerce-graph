"""End-to-end demo against a live FalkorDB server.

    docker run --rm -p 6379:6379 -p 3000:3000 falkordb/falkordb
    python scripts/demo.py

What it does, in order:

1. Loads the sample e-commerce store into the graph ``shop``.
2. Asks "what is frequently bought together with a Gaming Laptop?" (OpenCypher).
3. Asks "what did Alice's friends buy that she hasn't?" (3-hop traversal).
4. Fuzzy-searches customers for the typo "Alcie" three ways: client-side
   Python, a hand-written JavaScript UDF, and FLEX (if ``udf/flex.js`` exists).
5. Creates two isolated tenant graphs and shows that a query on one cannot see
   the other.

Use ``--host/--port`` or ``FALKORDB_HOST``/``FALKORDB_PORT`` for a remote server.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from shop_graph import (  # noqa: E402
    SAMPLE_STORE,
    TenantStore,
    bought_together,
    connect,
    friends_also_bought,
    fuzzy_search_python,
    fuzzy_search_udf,
    load_shop_graph,
    products_for_customer,
)
from shop_graph.connection import server_reachable  # noqa: E402
from shop_graph.flex import ensure_flex, flex_path  # noqa: E402
from shop_graph.fuzzy import load_custom_udf  # noqa: E402


def banner(title: str) -> None:
    print(f"\n=== {title} ===")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--graph", default="shop")
    parser.add_argument("--keep", action="store_true", help="leave the demo graphs on the server when done")
    args = parser.parse_args()

    if not server_reachable(args.host, args.port):
        print("No FalkorDB server reachable. Start one with:\n"
              "  docker run --rm -p 6379:6379 -p 3000:3000 falkordb/falkordb\n"
              "(the matrix explanation needs no server: python scripts/matrix_demo.py)")
        return 1

    db = connect(args.host, args.port)
    g = db.select_graph(args.graph)

    banner("1. Load the store")
    counts = load_shop_graph(g, SAMPLE_STORE)
    print("loaded:", counts)

    banner("2. Frequently bought together with 'Gaming Laptop'")
    for product, n in bought_together(g, "Gaming Laptop"):
        print(f"  {product:<22} bought together {n}x")

    banner("3. What Alice's friends bought that she hasn't")
    print("  Alice owns:", [p for p, _ in products_for_customer(g, "Alice")])
    for product, n in friends_also_bought(g, "Alice"):
        print(f"  {product:<22} {n} friend(s)")

    banner("4. Fuzzy search for the typo 'Alcie'")
    print("  a) client-side Python :", fuzzy_search_python(g, "Customer", "Alcie"))
    lib = load_custom_udf(db)
    print(f"  b) custom JS UDF ({lib}) :", fuzzy_search_udf(g, "Customer", "Alcie", library=lib))
    if ensure_flex(db):
        print("  c) FLEX (flex.text.levenshtein):", fuzzy_search_udf(g, "Customer", "Alcie", library="flex"))
    else:
        print(f"  c) FLEX not loaded – download it first:\n"
              f"     curl -L -o {flex_path()} https://github.com/FalkorDB/flex/releases/latest/download/flex.js")

    banner("5. Multi-tenancy: one graph per customer account")
    tenants = TenantStore(db)
    acme, globex = tenants.graph("acme"), tenants.graph("globex")
    load_shop_graph(acme, SAMPLE_STORE)
    globex_store = dict(SAMPLE_STORE, customers=["Zed"], purchases=[("Zed", "Webcam")], friendships=[])
    load_shop_graph(globex, globex_store)
    print("  tenant graphs on server:", tenants.tenants())
    print("  acme   sees customers:", [r[0] for r in acme.query("MATCH (c:Customer) RETURN c.name ORDER BY c.name").result_set])
    print("  globex sees customers:", [r[0] for r in globex.query("MATCH (c:Customer) RETURN c.name ORDER BY c.name").result_set])

    if not args.keep:
        for name in ("acme", "globex"):
            tenants.drop(name)
        g.delete()
        print("\n(cleaned up demo graphs; pass --keep to browse them at http://localhost:3000)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
