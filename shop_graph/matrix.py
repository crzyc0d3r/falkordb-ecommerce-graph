"""Why matrix-native graph databases are fast – the queries as linear algebra.

FalkorDB stores every relationship type as a sparse adjacency matrix and
compiles Cypher into GraphBLAS matrix operations. This module shows the same
idea in plain NumPy on the sample store, with **no server required**, and the
tests check it against a naive pointer-chasing traversal.

Matrices used (rows/columns are indexed by the name lists in :func:`index_store`):

- ``F`` – customer×customer, ``F[i, j] = 1`` if *i* and *j* are friends
  (symmetrised, because the Cypher query matches ``-[:FRIENDS_WITH]-`` both ways).
- ``P`` – customer×product, ``P[i, k] = 1`` if customer *i* bought product *k*.

Then:

==============================================  =========================
Graph question                                   Linear algebra
==============================================  =========================
friends of *i*                                   row *i* of ``F``
friends-of-friends of *i* (2 hops)               row *i* of ``F @ F`` = ``F²``
products bought together with *k*               column *k* of ``Pᵀ @ P``
what *i*'s friends bought                        row *i* of ``F @ P``
==============================================  =========================

``F²[i, j]`` counts the number of distinct 2-hop paths from *i* to *j*; a value
of 2 means two different friends connect them even though they are not friends
themselves. One multiplication answers the question for *every* pair at once
instead of walking the graph pointer by pointer.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .seed import SAMPLE_STORE


def index_store(store: dict[str, list[Any]] | None = None):
    """Return ``(customers, products, F, P)`` for ``store`` (default sample store)."""
    store = store or SAMPLE_STORE
    customers = list(store["customers"])
    products = [p["name"] for p in store["products"]]
    ci = {name: i for i, name in enumerate(customers)}
    pi = {name: i for i, name in enumerate(products)}

    F = np.zeros((len(customers), len(customers)), dtype=np.int64)
    for a, b in store["friendships"]:
        F[ci[a], ci[b]] = 1
        F[ci[b], ci[a]] = 1  # undirected

    P = np.zeros((len(customers), len(products)), dtype=np.int64)
    for c, p in store["purchases"]:
        P[ci[c], pi[p]] = 1

    return customers, products, F, P


def friends_of_friends(F: np.ndarray, i: int) -> list[tuple[int, int]]:
    """``[(j, n_paths), ...]`` reachable from ``i`` in exactly two hops (excluding ``i`` and direct friends)."""
    F2 = F @ F
    row = F2[i].copy()
    row[i] = 0
    row[F[i] > 0] = 0
    return [(j, int(n)) for j, n in enumerate(row) if n > 0]


def bought_together(P: np.ndarray, k: int) -> list[tuple[int, int]]:
    """``[(other_product, n_customers), ...]`` co-purchased with product ``k``, best first."""
    C = P.T @ P  # product×product co-purchase counts
    row = C[k].copy()
    row[k] = 0
    hits = [(j, int(n)) for j, n in enumerate(row) if n > 0]
    return sorted(hits, key=lambda t: (-t[1], t[0]))


def friends_also_bought(F: np.ndarray, P: np.ndarray, i: int) -> list[tuple[int, int]]:
    """``[(product, n_friends), ...]`` bought by ``i``'s friends but not by ``i``."""
    FP = F @ P  # customer×product: how many of my friends bought each product
    row = FP[i].copy()
    row[P[i] > 0] = 0  # drop things I already own
    hits = [(k, int(n)) for k, n in enumerate(row) if n > 0]
    return sorted(hits, key=lambda t: (-t[1], t[0]))


# --- reference implementation: pointer chasing ------------------------------

def friends_of_friends_bfs(store: dict[str, list[Any]], name: str) -> dict[str, int]:
    """Count 2-hop paths by walking adjacency lists – what a pointer-based DB does."""
    adj: dict[str, set[str]] = {c: set() for c in store["customers"]}
    for a, b in store["friendships"]:
        adj[a].add(b)
        adj[b].add(a)
    counts: dict[str, int] = {}
    for friend in adj[name]:                 # hop 1
        for fof in adj[friend]:              # hop 2
            if fof != name and fof not in adj[name]:
                counts[fof] = counts.get(fof, 0) + 1
    return counts


def format_matrix(M: np.ndarray, rows: list[str], cols: list[str], width: int = 4) -> str:
    """Pretty-print a small matrix with labelled rows/columns."""
    head = " " * 12 + "".join(c[:width - 1].rjust(width) for c in cols)
    body = [r[:11].rjust(11) + " " + "".join(str(int(v)).rjust(width) for v in M[i]) for i, r in enumerate(rows)]
    return "\n".join([head, *body])
