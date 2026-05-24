"""RAG layer: filings + transcripts → Qdrant.

See rag_plan.md for design. Public surface for now:
    from backend.rag.client import get_qdrant, ensure_collection
    from backend.rag.embed import embed_dense, embed_sparse
    from backend.rag.models import Chunk
"""
