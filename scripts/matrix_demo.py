"""Show the shop queries as matrix algebra using dense NumPy arrays, with no server.

    python scripts/matrix_demo.py
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from shop_graph.matrix import (  # noqa: E402
    bought_together,
    format_matrix,
    friends_also_bought,
    friends_of_friends,
    friends_of_friends_bfs,
    index_store,
)
from shop_graph.seed import SAMPLE_STORE  # noqa: E402


def main() -> None:
    customers, products, F, P = index_store(SAMPLE_STORE)

    print("Friendship matrix F  (F[i,j] = 1 if i and j are friends):")
    print(format_matrix(F, customers, customers))

    F2 = F @ F
    print("\nF x F = F^2  (F^2[i,j] = number of 2-hop paths from i to j):")
    print(format_matrix(F2, customers, customers))

    alice = customers.index("Alice")
    print("\nFriends-of-friends of Alice (2 hops):")
    for j, n in friends_of_friends(F, alice):
        print(f"  {customers[j]:<8} via {n} path(s)")
    print("  pointer-chasing reference:", friends_of_friends_bfs(SAMPLE_STORE, "Alice"))

    print("\nPurchase matrix P (customers x products):")
    print(format_matrix(P, customers, products))

    print("\nP^T x P = co-purchase counts (products x products):")
    print(format_matrix(P.T @ P, products, products))

    laptop = products.index("Gaming Laptop")
    print("\nFrequently bought together with 'Gaming Laptop' (column of P^T P):")
    for j, n in bought_together(P, laptop):
        print(f"  {products[j]:<22} {n}x")

    print("\nF x P = what my friends bought; row 'Alice' minus Alice's own purchases:")
    for k, n in friends_also_bought(F, P, alice):
        print(f"  {products[k]:<22} {n} friend(s)")

    print("\nThese answers use small dense NumPy matrix products; FalkorDB uses sparse storage.")


if __name__ == "__main__":
    main()
