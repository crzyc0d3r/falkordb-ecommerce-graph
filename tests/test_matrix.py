"""The matrix formulation must agree with naive pointer chasing on the sample store."""

import numpy as np

from shop_graph.matrix import (
    bought_together,
    friends_also_bought,
    friends_of_friends,
    friends_of_friends_bfs,
    index_store,
)
from shop_graph.seed import SAMPLE_STORE


def test_matrices_have_expected_shape_and_symmetry():
    customers, products, F, P = index_store()
    assert F.shape == (len(customers), len(customers))
    assert P.shape == (len(customers), len(products))
    assert (F == F.T).all()
    assert int(P.sum()) == len(SAMPLE_STORE["purchases"])


def test_friends_of_friends_matches_bfs_for_every_customer():
    customers, _, F, _ = index_store()
    for i, name in enumerate(customers):
        matrix = {customers[j]: n for j, n in friends_of_friends(F, i)}
        assert matrix == friends_of_friends_bfs(SAMPLE_STORE, name)


def test_two_paths_show_up_as_count_two():
    # Alice-Bob-Dave and ... only one path to Dave, but Alice-Bob & Alice-Carol
    # both lead back to Alice: F^2[Alice, Alice] = degree(Alice) = 2.
    customers, _, F, _ = index_store()
    a = customers.index("Alice")
    assert (F @ F)[a, a] == 2


def test_bought_together_with_gaming_laptop():
    customers, products, _, P = index_store()
    laptop = products.index("Gaming Laptop")
    ranked = [(products[j], n) for j, n in bought_together(P, laptop)]
    # Alice, Bob, Carol all bought a mouse with the laptop; Alice & Carol a keyboard.
    assert ranked[0] == ("Gaming Mouse", 3)
    assert ranked[1] == ("Mechanical Keyboard", 2)
    assert ("Gaming Laptop", 4) not in ranked  # the product itself is excluded
    assert all(n > 0 for _, n in ranked)


def test_bought_together_matches_hand_count():
    customers, products, _, P = index_store()
    laptop = products.index("Gaming Laptop")
    expected = {}
    buyers = {c for c, p in SAMPLE_STORE["purchases"] if p == "Gaming Laptop"}
    for c, p in SAMPLE_STORE["purchases"]:
        if c in buyers and p != "Gaming Laptop":
            expected[p] = expected.get(p, 0) + 1
    assert {products[j]: n for j, n in bought_together(P, laptop)} == expected


def test_friends_also_bought_excludes_own_purchases():
    customers, products, F, P = index_store()
    alice = customers.index("Alice")
    result = {products[k]: n for k, n in friends_also_bought(F, P, alice)}
    # Alice's friends are Bob and Carol. Bob bought a Headset; both own the
    # laptop/mouse/keyboard Alice already has.
    assert result == {"Headset": 1}


def test_matrix_product_is_pure_numpy():
    _, _, F, P = index_store()
    assert isinstance(F @ P, np.ndarray)
