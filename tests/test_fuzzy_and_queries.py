"""Unit tests that need no server: a tiny fake Graph records queries and replays rows."""

import pytest

from shop_graph import fuzzy, queries
from shop_graph.fuzzy import levenshtein
from shop_graph.tenants import TenantStore, graph_name_for


class FakeResult:
    def __init__(self, rows):
        self.result_set = rows


class FakeGraph:
    """Returns canned rows and remembers the last query + params."""

    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def query(self, q, params=None):
        self.calls.append((q, params))
        return FakeResult(self.rows)


class FakeDB:
    def __init__(self):
        self.selected = []
        self.loaded = {}

    def select_graph(self, name):
        self.selected.append(name)
        return FakeGraph([])

    def list_graphs(self):
        return ["shop_acme", "shop_globex", "unrelated"]

    def udf_load(self, name, script, replace=False):
        self.loaded[name] = (script, replace)


# --- levenshtein -------------------------------------------------------------

@pytest.mark.parametrize(
    "a,b,d",
    [("kitten", "sitting", 3), ("Alice", "Alcie", 2), ("Alice", "alice", 0), ("", "abc", 3), ("abc", "", 3), ("flaw", "lawn", 2)],
)
def test_levenshtein(a, b, d):
    assert levenshtein(a, b) == d
    assert levenshtein(b, a) == d


def test_fuzzy_search_python_ranks_and_filters():
    g = FakeGraph([["Alice"], ["Bob"], ["Alicia"], ["Elliot"]])
    assert fuzzy.fuzzy_search_python(g, "Customer", "Alcie", max_distance=2) == [("Alice", 2), ("Alicia", 2)]
    assert "MATCH (n:Customer)" in g.calls[0][0]


def test_fuzzy_query_uses_the_right_function_per_library():
    assert "flex.text.levenshtein(n.name, $term)" in fuzzy.fuzzy_query("Customer", "flex")
    assert "shop.editDistance(n.name, $term)" in fuzzy.fuzzy_query("Product", "shop")
    with pytest.raises(ValueError):
        fuzzy.fuzzy_query("Customer", "nope")


def test_fuzzy_search_udf_passes_params_and_casts_rows():
    g = FakeGraph([["Alice", 2]])
    assert fuzzy.fuzzy_search_udf(g, "Customer", "Alcie", max_distance=2, library="shop") == [("Alice", 2)]
    q, params = g.calls[0]
    assert params == {"term": "Alcie", "max_distance": 2}
    assert "shop.editDistance" in q


@pytest.mark.parametrize("label", ["Customer) MATCH (x) WITH x AS n //", "Customer:Secret", "Customer`", "Customer Name", "é", "1Customer", "", None])
def test_invalid_labels_never_reach_the_database(label):
    g = FakeGraph([])
    with pytest.raises(ValueError):
        fuzzy.fuzzy_search_python(g, label, "Alcie")
    with pytest.raises(ValueError):
        fuzzy.fuzzy_search_udf(g, label, "Alcie", library="shop")
    assert g.calls == []


@pytest.mark.parametrize("label", ["Customer", "Product", "_private", "Customer_2"])
def test_valid_labels_work_in_both_query_paths(label):
    g = FakeGraph([])
    fuzzy.fuzzy_search_python(g, label, "Alcie")
    fuzzy.fuzzy_search_udf(g, label, "Alcie", library="flex")
    assert len(g.calls) == 2
    assert all(f"MATCH (n:{label})" in query for query, _ in g.calls)


def test_custom_udf_file_registers_functions():
    db = FakeDB()
    assert fuzzy.load_custom_udf(db) == "shop"
    script, replace = db.loaded["shop"]
    assert replace is True
    assert "falkor.register('editDistance', editDistance)" in script
    assert "falkor.register('similar', similar)" in script


# --- query wrappers ----------------------------------------------------------

def test_bought_together_wrapper():
    g = FakeGraph([["Gaming Mouse", 3], ["Mechanical Keyboard", 2]])
    assert queries.bought_together(g, "Gaming Laptop", limit=2) == [("Gaming Mouse", 3), ("Mechanical Keyboard", 2)]
    q, params = g.calls[0]
    assert params == {"name": "Gaming Laptop", "limit": 2}
    assert "<-[:PURCHASED]-(c:Customer)-[:PURCHASED]->" in q


def test_friends_also_bought_wrapper():
    g = FakeGraph([["Headset", 1]])
    assert queries.friends_also_bought(g, "Alice") == [("Headset", 1)]
    assert "NOT (me)-[:PURCHASED]->(p)" in g.calls[0][0]


def test_products_for_customer_wrapper():
    g = FakeGraph([["Gaming Laptop", 1499.0]])
    assert queries.products_for_customer(g, "Alice") == [("Gaming Laptop", 1499.0)]


# --- tenants -----------------------------------------------------------------

def test_graph_name_for_preserves_canonical_ids():
    assert graph_name_for("acme-corp") == "shop_acme-corp"
    assert graph_name_for("globex", prefix="store") == "store_globex"
    assert graph_name_for("a-b", prefix="shop-test") == "shop-test_a-b"


@pytest.mark.parametrize("tenant_id", ["Acme", "acme corp", "acme/finance", "acme_finance", " acme", "acme ", "acme--corp", "-acme", "acme-", "!!!", "", None])
def test_invalid_tenant_ids_cannot_select_or_delete_graphs(tenant_id):
    db = FakeDB()
    store = TenantStore(db)
    with pytest.raises(ValueError):
        graph_name_for(tenant_id)
    with pytest.raises(ValueError):
        store.graph(tenant_id)
    with pytest.raises(ValueError):
        store.drop(tenant_id)
    assert db.selected == []


@pytest.mark.parametrize("prefix", ["Shop", "shop_test", "shop/test", "shop ", "", None])
def test_invalid_prefixes_cannot_access_tenant_graphs(prefix):
    db = FakeDB()
    with pytest.raises(ValueError):
        TenantStore(db, prefix=prefix)
    with pytest.raises(ValueError):
        graph_name_for("acme", prefix=prefix)
    assert db.selected == []


def test_tenant_store_isolates_by_graph_name():
    db = FakeDB()
    store = TenantStore(db)
    store.graph("acme")
    store.graph("globex")
    assert db.selected == ["shop_acme", "shop_globex"]
    assert store.tenants() == ["acme", "globex"]
