"""An e-commerce knowledge graph on FalkorDB.

The package is split into small, independent pieces:

- ``connection``  – connect to a FalkorDB server (env-configurable).
- ``seed``        – the sample store data and the loader that writes it as a graph.
- ``queries``     – OpenCypher queries (co-purchase recommendations, friend-based
                    recommendations) wrapped as plain Python functions.
- ``fuzzy``       – fuzzy product/customer search three ways: a pure-Python
                    fallback, a hand-written JavaScript UDF, and the FLEX library.
- ``flex``        – helpers for loading FLEX (FalkorDB's standard UDF library).
- ``tenants``     – one isolated graph per tenant in a single FalkorDB instance.
- ``matrix``      – a NumPy-only explanation of *why* the queries above are fast:
                    multi-hop traversals are sparse matrix multiplications.
"""

from .connection import connect, graph_from_env
from .seed import load_shop_graph, SAMPLE_STORE
from .queries import bought_together, friends_also_bought, products_for_customer
from .fuzzy import levenshtein, fuzzy_search_python, fuzzy_search_udf
from .tenants import TenantStore

__all__ = [
    "connect",
    "graph_from_env",
    "load_shop_graph",
    "SAMPLE_STORE",
    "bought_together",
    "friends_also_bought",
    "products_for_customer",
    "levenshtein",
    "fuzzy_search_python",
    "fuzzy_search_udf",
    "TenantStore",
]
