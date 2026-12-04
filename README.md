# falkordb-ecommerce-graph

An e-commerce knowledge graph on [FalkorDB](https://github.com/FalkorDB/FalkorDB)
that shows, end to end, the four things that make a matrix-native graph database
useful in production:

1. **Multi-hop queries in OpenCypher** – "what is frequently bought together with a
   gaming laptop?", "what did my friends buy that I haven't?"
2. **User-defined functions (UDFs)** – fuzzy search that tolerates typos
   (`"Alcie"` → `Alice`), first as a hand-written JavaScript UDF, then with the
   ready-made [FLEX](https://github.com/FalkorDB/FLEX) library and no custom code.
3. **Multi-tenancy** – one isolated graph per customer account inside a single
   FalkorDB instance, selected with one line.
4. **The matrix formulation** – a NumPy-only module (no server needed) that uses
   small dense matrices to explain the products behind the database's sparse
   operations and checks their answers against pointer chasing.

## Why a graph, and why matrices

Recommendations, fraud detection, RAG over documents, agent memory – these are all
questions about *how things relate*. A vector database tells you what is
*similar*; it cannot answer "products this user bought that are like what their
**friends** bought", because that needs an explicit relationship traversal.

Traditional graph databases store relationships as pointers and answer multi-hop
questions by chasing them one at a time: start at node A, follow an edge to B,
read B's edges, jump to C, repeat. Every hop is a separate memory lookup, so
latency grows with the number of connections and the depth of the question.

FalkorDB takes a different route. The whole graph is a set of **sparse adjacency
matrices** (one per relationship type) and Cypher queries are compiled into
[GraphBLAS](https://graphblas.org) matrix operations. If `F[i, j] = 1` means
*i* is friends with *j*, then "friends of friends" for everyone at once is one
multiplication, `F × F = F²`, and `F²[Alice, Dave] = 2` means Alice reaches Dave
by two different paths although they are not friends. Matrix kernels have been
optimised for decades and can exploit SIMD, parallelism and sparse storage.
This project demonstrates the mathematics; its NumPy arrays are dense and it
does not benchmark database speed, memory use or scaling.

`scripts/matrix_demo.py` prints exactly this on the sample store:

```
F x F = F^2  (F^2[i,j] = number of 2-hop paths from i to j):
             Ali Bob Car Dav Ell Fio
      Alice    2   0   0   1   1   0
        Bob    0   2   1   0   0   1
...
P^T x P = co-purchase counts (products x products):
             Gam Gam Mec Hea USB ...
Gaming Lapt    4   3   2   1   1
Gaming Mous    3   3   2   1   0

Frequently bought together with 'Gaming Laptop' (column of P^T P):
  Gaming Mouse           3x
  Mechanical Keyboard    2x
```

The Cypher query for the same question is two hops
(`Product <-PURCHASED- Customer -PURCHASED-> Product`); inside FalkorDB that is
one row of `Pᵀ·P`.

## Architecture

```mermaid
flowchart LR
    subgraph client["Python client (shop_graph/)"]
        seed["seed.py<br/>sample store → UNWIND loaders"]
        q["queries.py<br/>co-purchase / friends-bought"]
        fz["fuzzy.py<br/>python · custom UDF · FLEX"]
        tn["tenants.py<br/>graph per tenant"]
        mx["matrix.py<br/>NumPy F², PᵀP, F·P"]
    end
    subgraph server["FalkorDB (docker, :6379 / UI :3000)"]
        g1[("shop")]
        g2[("shop_acme")]
        g3[("shop_globex")]
        udf["QuickJS UDF engine<br/>shop.editDistance · flex.text.levenshtein"]
    end
    seed -- "CREATE (:Customer)-[:PURCHASED]->(:Product)" --> g1
    q -- "OpenCypher MATCH" --> g1
    fz -- "GRAPH.UDF LOAD + MATCH ... WHERE udf(...)" --> udf
    udf --- g1
    tn -- "select_graph('shop_<tenant>')" --> g2 & g3
    js["udf/shop_fuzzy.js"] --> fz
    flex["udf/flex.js (downloaded)"] --> fz
    mx -. "same answers, no server" .-> q
```

Data model:

```
(:Customer {name})-[:PURCHASED]->(:Product {name, category, price})
(:Customer)-[:FRIENDS_WITH]->(:Customer)
```

## Code map

| Path | Responsibility |
| --- | --- |
| `shop_graph/__init__.py` | Public API re-exports. |
| `shop_graph/connection.py` | `connect()` / `graph_from_env()` / `server_reachable()`; reads `FALKORDB_HOST`, `FALKORDB_PORT`, `FALKORDB_GRAPH`. |
| `shop_graph/seed.py` | `SAMPLE_STORE` (8 products, 6 customers, purchases, friendships) and `load_shop_graph()`, which writes it with four `UNWIND` statements and creates name indexes. |
| `shop_graph/queries.py` | The OpenCypher queries as constants plus thin wrappers: `bought_together()`, `friends_also_bought()`, `products_for_customer()`. |
| `shop_graph/fuzzy.py` | Fuzzy name search three ways: `fuzzy_search_python()` (client-side Levenshtein), `load_custom_udf()` + `fuzzy_search_udf(library="shop")` (our JS UDF), `fuzzy_search_udf(library="flex")` (FLEX). |
| `shop_graph/flex.py` | `load_flex()` / `ensure_flex()` – load the FLEX bundle via `GRAPH.UDF LOAD`. |
| `shop_graph/tenants.py` | `TenantStore` – `graph(tenant)`, `tenants()`, `drop(tenant)`; one graph key per tenant. |
| `shop_graph/matrix.py` | NumPy versions of every query (`F²`, `PᵀP`, `F·P`) and a pointer-chasing reference used by the tests. |
| `udf/shop_fuzzy.js` | Hand-written UDF library (`shop.editDistance`, `shop.similar`) – the "without FLEX" path. |
| `udf/flex.js` | *Not vendored.* Download the FLEX release here (see below); git-ignored. |
| `scripts/demo.py` | End-to-end demo against a live server (load → queries → fuzzy ×3 → tenants). |
| `scripts/matrix_demo.py` | Server-free demo of the matrix formulation. |
| `scripts/load_flex.py` | Load `udf/flex.js` into the server and smoke-test it. |
| `tests/test_matrix.py` | Matrix answers == pointer-chasing answers, and the hand-countable results on the sample store. |
| `tests/test_fuzzy_and_queries.py` | Query text, parameter passing, Levenshtein, UDF registration, tenant naming – using a fake graph, no server. |
| `tests/test_live_falkordb.py` | Integration tests; skipped automatically unless a server answers. Checks Cypher == matrix, UDF == Python, tenant isolation. |
| `tests/conftest.py` | Makes the project package importable when tests run from the source checkout. |
| `docker-compose.yml` | FalkorDB with the database on 6379 and the browser UI on 3000. |

How the pieces fit: `seed.py` fills a graph; `queries.py` and `fuzzy.py` ask it
questions (the fuzzy path needs a UDF library loaded by `fuzzy.py`/`flex.py`);
`tenants.py` decides *which* graph you are talking to; `matrix.py` is the
explanation of what the server does with those queries, kept executable so it
can be tested against the Cypher results.

## Run it

### 1. Start FalkorDB

```bash
docker run --rm -p 6379:6379 -p 3000:3000 falkordb/falkordb
# or: docker compose up -d
```

Database on port `6379`, browser UI at `http://localhost:3000`.

### 2. Install and run the demo

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/demo.py            # --keep leaves the graphs for browsing in the UI
```

Expected output (abridged):

```
=== 2. Frequently bought together with 'Gaming Laptop' ===
  Gaming Mouse           bought together 3x
  Mechanical Keyboard    bought together 2x
  Headset                bought together 1x
  USB-C Hub              bought together 1x

=== 3. What Alice's friends bought that she hasn't ===
  Alice owns: ['Gaming Laptop', 'Gaming Mouse', 'Mechanical Keyboard']
  Headset                1 friend(s)

=== 4. Fuzzy search for the typo 'Alcie' ===
  a) client-side Python : [('Alice', 2)]
  b) custom JS UDF (shop) : [('Alice', 2)]
  c) FLEX (flex.text.levenshtein): [('Alice', 2)]

=== 5. Multi-tenancy: one graph per customer account ===
  tenant graphs on server: ['acme', 'globex']
  acme   sees customers: ['Alice', 'Bob', 'Carol', 'Dave', 'Elliot', 'Fiona']
  globex sees customers: ['Zed']
```

### 3. (Optional) FLEX – fuzzy matching with no custom code

```bash
curl -L -o udf/flex.js https://github.com/FalkorDB/flex/releases/latest/download/flex.js
python scripts/load_flex.py
```

After that step 4c of the demo runs, and you can write queries such as:

```cypher
MATCH (c:Customer)
WHERE flex.text.levenshtein(c.name, 'Alcie') <= 2
RETURN c.name
```

or rank by `flex.text.jaroWinkler(c.name, 'Alcie')`. FLEX also ships
case/padding/regex helpers, collection and map utilities, JSON parsing and date
functions – see its [function reference](https://github.com/FalkorDB/FLEX/tree/main/docs).

The Python matcher and custom `shop.editDistance` lowercase both inputs.
FLEX's `flex.text.levenshtein` is case-sensitive, so those paths can return
different distances for names with different capitalization. All query helpers
accept labels matching `[A-Za-z_][A-Za-z0-9_]*`; other label syntax is rejected
before sending a query.

### 4. The matrix view (no server needed)

```bash
python scripts/matrix_demo.py
```

### 5. Tests

```bash
pip install -r requirements-dev.txt
pytest            # unit tests always run; live tests skip without a server
```

## The queries

Frequently bought together (two hops; `PᵀP` in matrix form):

```cypher
MATCH (p:Product {name: $name})<-[:PURCHASED]-(c:Customer)-[:PURCHASED]->(other:Product)
WHERE other <> p
RETURN other.name AS product, count(c) AS times_bought_together
ORDER BY times_bought_together DESC
LIMIT $limit
```

What my friends bought that I haven't (three hops; row of `F·P` masked by `P`):

```cypher
MATCH (me:Customer {name: $name})-[:FRIENDS_WITH]-(friend:Customer)-[:PURCHASED]->(p:Product)
WHERE NOT (me)-[:PURCHASED]->(p)
RETURN p.name AS product, count(DISTINCT friend) AS friends_who_bought
ORDER BY friends_who_bought DESC
```

Multi-tenancy, the whole of it:

```python
graph = db.select_graph(f"shop_{tenant_id}")
```

Use `TenantStore` to validate graph keys before selecting or deleting a tenant's
graph. Both tenant IDs and store prefixes must match
`[a-z0-9]+(?:-[a-z0-9]+)*`, for example `acme-corp` and `shop-test`. Uppercase,
spaces, underscores and punctuation are rejected rather than normalized, so
distinct accepted IDs cannot collapse to the same graph key. Named graphs
partition data; database credentials and access control are still required to
restrict who may select a graph.

## Upstream projects

- [FalkorDB](https://github.com/FalkorDB/FalkorDB) – the database (OpenCypher over GraphBLAS sparse matrices).
- [falkordb-py](https://github.com/FalkorDB/falkordb-py) – the Python client used here.
- [FLEX](https://github.com/FalkorDB/FLEX) – FalkorDB's standard UDF library (MIT).
- [GraphBLAS](https://graphblas.org) – the linear-algebra standard underneath.
