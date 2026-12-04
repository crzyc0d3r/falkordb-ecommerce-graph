"""Connection helpers for FalkorDB.

FalkorDB speaks the Redis protocol, so the connection is just host/port
(default ``localhost:6379`` – the port exposed by ``docker run falkordb/falkordb``).

Environment variables:

- ``FALKORDB_HOST``  (default ``localhost``)
- ``FALKORDB_PORT``  (default ``6379``)
- ``FALKORDB_GRAPH`` (default ``shop``)
"""

from __future__ import annotations

import os


def connect(host: str | None = None, port: int | None = None):
    """Open a ``falkordb.FalkorDB`` client. Arguments override the environment variables.

    The driver is imported lazily so the server-free parts of the package
    (``matrix.py``, ``scripts/matrix_demo.py``) work with NumPy alone.
    """
    from falkordb import FalkorDB  # noqa: PLC0415 - optional dependency for live use

    host = host or os.environ.get("FALKORDB_HOST", "localhost")
    port = int(port or os.environ.get("FALKORDB_PORT", "6379"))
    return FalkorDB(host=host, port=port)


def graph_from_env(name: str | None = None):
    """Return ``(db, graph)`` for the graph named by ``FALKORDB_GRAPH`` (or ``name``)."""
    db = connect()
    graph_name = name or os.environ.get("FALKORDB_GRAPH", "shop")
    return db, db.select_graph(graph_name)


def server_reachable(host: str | None = None, port: int | None = None) -> bool:
    """True if a FalkorDB server answers PING. Used by the demo and the live tests."""
    try:
        db = connect(host, port)
        return bool(db.connection.ping())
    except Exception:  # noqa: BLE001 - any connection failure means "not reachable"
        return False
