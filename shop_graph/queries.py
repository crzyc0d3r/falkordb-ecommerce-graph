"""OpenCypher queries over the shop graph, wrapped as Python functions.

Every function takes a ``falkordb.Graph`` (anything with ``.query(q, params)``
returning an object with ``.result_set``) and returns plain Python data, so the
query text stays in one place and the callers never parse rows themselves.

Each query is also a matrix operation under the hood – see ``matrix.py`` for the
NumPy version of the same questions.
"""

from __future__ import annotations

# "Products frequently bought together with X"
# Two hops: Product <- PURCHASED - Customer - PURCHASED -> Product.
# In matrix terms this is one row of Pᵀ·P where P is the customer×product
# purchase matrix.
BOUGHT_TOGETHER = """
MATCH (p:Product {name: $name})<-[:PURCHASED]-(c:Customer)-[:PURCHASED]->(other:Product)
WHERE other <> p
RETURN other.name AS product, count(c) AS times_bought_together
ORDER BY times_bought_together DESC, product ASC
LIMIT $limit
"""

# "What have this customer's friends bought that the customer hasn't?"
# Three hops: Customer - FRIENDS_WITH - Customer - PURCHASED -> Product,
# minus the customer's own purchases. Matrix form: row of F·P, masked by P.
FRIENDS_ALSO_BOUGHT = """
MATCH (me:Customer {name: $name})-[:FRIENDS_WITH]-(friend:Customer)-[:PURCHASED]->(p:Product)
WHERE NOT (me)-[:PURCHASED]->(p)
RETURN p.name AS product, count(DISTINCT friend) AS friends_who_bought
ORDER BY friends_who_bought DESC, product ASC
LIMIT $limit
"""

PRODUCTS_FOR_CUSTOMER = """
MATCH (c:Customer {name: $name})-[:PURCHASED]->(p:Product)
RETURN p.name AS product, p.price AS price
ORDER BY product
"""


def bought_together(graph, product_name: str, limit: int = 5) -> list[tuple[str, int]]:
    """Return ``[(product, count), ...]`` of products co-purchased with ``product_name``."""
    res = graph.query(BOUGHT_TOGETHER, {"name": product_name, "limit": limit})
    return [(row[0], int(row[1])) for row in res.result_set]


def friends_also_bought(graph, customer_name: str, limit: int = 5) -> list[tuple[str, int]]:
    """Return ``[(product, n_friends), ...]`` bought by friends but not by the customer."""
    res = graph.query(FRIENDS_ALSO_BOUGHT, {"name": customer_name, "limit": limit})
    return [(row[0], int(row[1])) for row in res.result_set]


def products_for_customer(graph, customer_name: str) -> list[tuple[str, float]]:
    """Return ``[(product, price), ...]`` purchased by ``customer_name``."""
    res = graph.query(PRODUCTS_FOR_CUSTOMER, {"name": customer_name})
    return [(row[0], float(row[1])) for row in res.result_set]
