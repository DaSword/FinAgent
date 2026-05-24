"""Qdrant singleton + collection bootstrap.

CLI:
    uv run python -m finagent.rag.client init
"""

from __future__ import annotations

import logging
import os
import sys
from functools import lru_cache

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    PayloadSchemaType,
    SparseVectorParams,
    VectorParams,
)

from backend.config import rag_config

load_dotenv()

log = logging.getLogger(__name__)

DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "bm25"


@lru_cache(maxsize=1)
def get_qdrant() -> QdrantClient:
    """Local-mode in dev (path on disk), server in prod (URL + API key)."""
    url = os.getenv("QDRANT_URL")
    if url:
        return QdrantClient(url=url, api_key=os.getenv("QDRANT_API_KEY"))
    path = os.getenv("QDRANT_PATH", "./.qdrant")
    return QdrantClient(path=path)


def collection_name() -> str:
    return rag_config().get("collection", "finagent_docs")


def embed_dim() -> int:
    return int(rag_config().get("embed_dim", 1024))


def ensure_collection() -> None:
    """Create the collection + payload indexes if missing. Idempotent."""
    client = get_qdrant()
    name = collection_name()

    if not client.collection_exists(name):
        client.create_collection(
            collection_name=name,
            vectors_config={
                DENSE_VECTOR_NAME: VectorParams(size=embed_dim(), distance=Distance.COSINE),
            },
            sparse_vectors_config={SPARSE_VECTOR_NAME: SparseVectorParams()},
        )
        log.info("Created Qdrant collection %s", name)

    for field, schema in [
        ("ticker", PayloadSchemaType.KEYWORD),
        ("doc_type", PayloadSchemaType.KEYWORD),
        ("section", PayloadSchemaType.KEYWORD),
        ("accession_number", PayloadSchemaType.KEYWORD),
        ("filing_date", PayloadSchemaType.DATETIME),
    ]:
        try:
            client.create_payload_index(
                collection_name=name, field_name=field, field_schema=schema
            )
        except Exception as e:  # noqa: BLE001 — qdrant raises generic on "already exists"
            if "already exists" not in str(e).lower():
                log.warning("payload index %s: %s", field, e)


def _cli() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "info"
    client = get_qdrant()
    name = collection_name()

    if cmd == "init":
        ensure_collection()
        info = client.get_collection(name)
        print(f"collection={name}")
        print(f"vectors_count={info.points_count}")
        print(f"dense_dim={embed_dim()}")
        print("payload_indexes=ticker,doc_type,section,accession_number,filing_date")
    elif cmd == "info":
        if not client.collection_exists(name):
            print(f"collection={name} does not exist — run `init`")
            return
        info = client.get_collection(name)
        print(f"collection={name}")
        print(f"points_count={info.points_count}")
        print(f"status={info.status}")
    elif cmd == "drop":
        if client.collection_exists(name):
            client.delete_collection(name)
            print(f"dropped {name}")
        else:
            print(f"{name} did not exist")
    else:
        print(f"unknown command: {cmd}. valid: init | info | drop")
        sys.exit(2)


if __name__ == "__main__":
    _cli()
