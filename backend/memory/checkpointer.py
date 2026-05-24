"""Checkpointer + store factories for standalone (non-Studio) execution.

When running under `langgraph dev` / LangGraph Cloud, the runtime injects
a checkpointer and store automatically — `graph.py` compiles without
passing either. For CLI/script use, call `compile_standalone()` to get a
graph wired with on-disk persistence.
"""

from __future__ import annotations

import os
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.store.memory import InMemoryStore


def make_checkpointer():
    """SQLite if FINAGENT_SQLITE_PATH is set, else in-memory.

    Returns a *context manager* for SqliteSaver and a plain instance for
    MemorySaver. Callers should normalise (see compile_standalone)."""
    path = os.getenv("FINAGENT_SQLITE_PATH")
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        return SqliteSaver.from_conn_string(path)
    return MemorySaver()


def make_store() -> InMemoryStore:
    """In-memory store for dev. Prod will swap to PostgresStore."""
    return InMemoryStore()


def compile_standalone():
    """Compile the graph with a checkpointer + store for CLI use.

    Returns a tuple (graph, store, cleanup) where cleanup() should be
    called when done (closes SQLite connection if applicable).
    """
    from backend.graph import build_graph_uncompiled

    cp = make_checkpointer()
    store = make_store()

    # Normalise context-manager checkpointers (SqliteSaver).
    if hasattr(cp, "__enter__"):
        checkpointer = cp.__enter__()

        def cleanup() -> None:
            cp.__exit__(None, None, None)
    else:
        checkpointer = cp

        def cleanup() -> None:
            return None

    graph = build_graph_uncompiled().compile(checkpointer=checkpointer, store=store)
    return graph, store, cleanup
