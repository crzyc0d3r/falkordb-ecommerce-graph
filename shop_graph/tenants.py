"""Multi-tenancy: one isolated graph per customer, one FalkorDB instance.

A FalkorDB server holds many named graphs (10,000+ in a single instance).
Each graph is a separate key with its own sparse matrices, so there is no
shared index to leak across tenants and no ``WHERE tenant_id = ...`` to forget.
Selecting a tenant's graph is one line::

    graph = db.select_graph(f"shop_{tenant_id}")

:class:`TenantStore` wraps that convention and adds listing/deleting helpers.
"""

from __future__ import annotations

import re

_CANONICAL_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.ASCII)


def _canonical_id(value: str, field: str) -> str:
    if not isinstance(value, str) or _CANONICAL_ID.fullmatch(value) is None:
        raise ValueError(f"{field} must use lowercase letters or digits separated by single hyphens")
    return value


def graph_name_for(tenant_id: str, prefix: str = "shop") -> str:
    """Build ``"<prefix>_<tenant>"`` from canonical IDs without changing either value."""
    return f"{_canonical_id(prefix, 'prefix')}_{_canonical_id(tenant_id, 'tenant_id')}"


class TenantStore:
    """Hand out per-tenant graphs from a single FalkorDB connection."""

    def __init__(self, db, prefix: str = "shop"):
        self.db = db
        self.prefix = _canonical_id(prefix, "prefix")

    def graph(self, tenant_id: str):
        """The tenant's own graph – isolated by default."""
        return self.db.select_graph(graph_name_for(tenant_id, self.prefix))

    def tenants(self) -> list[str]:
        """Tenant ids that currently have a graph on the server."""
        head = f"{self.prefix}_"
        return sorted(name[len(head):] for name in self.db.list_graphs() if name.startswith(head))

    def drop(self, tenant_id: str) -> None:
        """Delete a tenant's graph (and only theirs)."""
        self.graph(tenant_id).delete()
