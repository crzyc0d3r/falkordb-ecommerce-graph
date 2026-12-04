"""Sample e-commerce store and the loader that turns it into a graph.

Schema
------
::

    (:Customer {name})-[:PURCHASED]->(:Product {name, category, price})
    (:Customer)-[:FRIENDS_WITH]->(:Customer)

The data is deliberately small so you can verify every query answer by hand
(see the README), but the loader uses ``UNWIND`` over parameters, so the same
code scales to thousands of rows per call.
"""

from __future__ import annotations

from typing import Any

SAMPLE_STORE: dict[str, list[Any]] = {
    "products": [
        {"name": "Gaming Laptop", "category": "computers", "price": 1499.0},
        {"name": "Gaming Mouse", "category": "peripherals", "price": 59.0},
        {"name": "Mechanical Keyboard", "category": "peripherals", "price": 129.0},
        {"name": "Headset", "category": "audio", "price": 89.0},
        {"name": "USB-C Hub", "category": "accessories", "price": 39.0},
        {"name": "Laptop Stand", "category": "accessories", "price": 45.0},
        {"name": "Office Chair", "category": "furniture", "price": 299.0},
        {"name": "Webcam", "category": "peripherals", "price": 79.0},
    ],
    "customers": ["Alice", "Bob", "Carol", "Dave", "Elliot", "Fiona"],
    # (customer, product) pairs
    "purchases": [
        ("Alice", "Gaming Laptop"),
        ("Alice", "Gaming Mouse"),
        ("Alice", "Mechanical Keyboard"),
        ("Bob", "Gaming Laptop"),
        ("Bob", "Gaming Mouse"),
        ("Bob", "Headset"),
        ("Carol", "Gaming Laptop"),
        ("Carol", "Mechanical Keyboard"),
        ("Carol", "Gaming Mouse"),
        ("Dave", "Gaming Laptop"),
        ("Dave", "USB-C Hub"),
        ("Elliot", "Office Chair"),
        ("Elliot", "Laptop Stand"),
        ("Fiona", "Webcam"),
        ("Fiona", "Headset"),
    ],
    # (customer, friend) pairs – stored as a directed edge, queried both ways
    "friendships": [
        ("Alice", "Bob"),
        ("Alice", "Carol"),
        ("Bob", "Dave"),
        ("Carol", "Elliot"),
        ("Dave", "Fiona"),
    ],
}

# One Cypher statement per entity type. Each statement UNWINDs a parameter list,
# so a whole table is written in a single round-trip.
CREATE_PRODUCTS = """
UNWIND $rows AS row
CREATE (:Product {name: row.name, category: row.category, price: row.price})
"""

CREATE_CUSTOMERS = """
UNWIND $rows AS row
CREATE (:Customer {name: row})
"""

CREATE_PURCHASES = """
UNWIND $rows AS row
MATCH (c:Customer {name: row[0]}), (p:Product {name: row[1]})
CREATE (c)-[:PURCHASED]->(p)
"""

CREATE_FRIENDSHIPS = """
UNWIND $rows AS row
MATCH (a:Customer {name: row[0]}), (b:Customer {name: row[1]})
CREATE (a)-[:FRIENDS_WITH]->(b)
"""


def load_shop_graph(graph, store: dict[str, list[Any]] | None = None, *, reset: bool = True) -> dict:
    """Write ``store`` (default: :data:`SAMPLE_STORE`) into ``graph``.

    ``graph`` is a ``falkordb.Graph``. With ``reset=True`` an existing graph of
    the same name is deleted first so the loader is idempotent.

    Returns a small dict of counts for display.
    """
    store = store or SAMPLE_STORE
    if reset:
        try:
            graph.delete()
        except Exception:  # noqa: BLE001 - graph did not exist yet
            pass

    graph.query(CREATE_PRODUCTS, {"rows": store["products"]})
    graph.query(CREATE_CUSTOMERS, {"rows": store["customers"]})
    graph.query(CREATE_PURCHASES, {"rows": [list(p) for p in store["purchases"]]})
    graph.query(CREATE_FRIENDSHIPS, {"rows": [list(f) for f in store["friendships"]]})

    # Unique names make MATCH-by-name an index lookup instead of a scan.
    graph.create_node_range_index("Product", "name")
    graph.create_node_range_index("Customer", "name")

    return {
        "products": len(store["products"]),
        "customers": len(store["customers"]),
        "purchases": len(store["purchases"]),
        "friendships": len(store["friendships"]),
    }
