"""Integration tests against a real FalkorDB. Skipped automatically when no server is reachable.

    docker run --rm -p 6379:6379 falkordb/falkordb
    pytest tests/test_live_falkordb.py
"""

import pytest

from shop_graph import (
    SAMPLE_STORE,
    TenantStore,
    bought_together,
    connect,
    friends_also_bought,
    fuzzy_search_python,
    fuzzy_search_udf,
    load_shop_graph,
)
from shop_graph.connection import server_reachable
from shop_graph.fuzzy import load_custom_udf
from shop_graph.matrix import bought_together as matrix_bought_together, index_store

pytestmark = pytest.mark.skipif(not server_reachable(), reason="no FalkorDB server on FALKORDB_HOST:FALKORDB_PORT")


@pytest.fixture(scope="module")
def db():
    return connect()


@pytest.fixture(scope="module")
def shop(db):
    g = db.select_graph("shop_test")
    load_shop_graph(g, SAMPLE_STORE)
    yield g
    g.delete()


def test_cypher_matches_matrix_answer(shop):
    customers, products, _, P = index_store()
    expected = [(products[j], n) for j, n in matrix_bought_together(P, products.index("Gaming Laptop"))]
    assert bought_together(shop, "Gaming Laptop", limit=10) == expected


def test_friends_also_bought(shop):
    assert friends_also_bought(shop, "Alice") == [("Headset", 1)]


def test_fuzzy_python_and_custom_udf_agree(db, shop):
    load_custom_udf(db)
    assert fuzzy_search_python(shop, "Customer", "Alcie") == fuzzy_search_udf(shop, "Customer", "Alcie", library="shop")


def test_tenants_are_isolated(db):
    tenants = TenantStore(db, prefix="shop-test-tenant")
    a, b = tenants.graph("a"), tenants.graph("b")
    try:
        load_shop_graph(a, SAMPLE_STORE)
        load_shop_graph(b, dict(SAMPLE_STORE, customers=["Zed"], purchases=[], friendships=[]))
        names_a = {r[0] for r in a.query("MATCH (c:Customer) RETURN c.name").result_set}
        names_b = {r[0] for r in b.query("MATCH (c:Customer) RETURN c.name").result_set}
        assert "Alice" in names_a and "Alice" not in names_b
        assert names_b == {"Zed"}
    finally:
        tenants.drop("a")
        tenants.drop("b")
