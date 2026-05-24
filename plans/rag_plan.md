# Finagent — RAG Plan (Filings & Transcripts)

Companion to `plan.md`. Adds a retrieval layer so the Fundamentals specialists can ask narrow questions against long-form documents (10-K, 10-Q, 8-K, DEF 14A, earnings call transcripts) without stuffing them into the LLM context.

---

## 1. Scope

In scope for v1:
- **SEC filings**: 10-K, 10-Q, 8-K, DEF 14A (proxy), plus 8-K exhibits (investor decks, supplementals).
- **Earnings call transcripts**: most recent 4–8 quarters per ticker.

Out of scope for v1 (revisit later):
- Sell-side research, conference presentations beyond IR-posted decks, podcast/interview transcripts.
- Whisper-transcribed audio from webcasts (overkill until coverage gaps justify it).

---

## 2. Data sources

### Filings — SEC EDGAR (free, authoritative)

| Need | Source | Notes |
|---|---|---|
| Raw filing text/HTML | SEC EDGAR (`data.sec.gov`, `www.sec.gov/Archives`) | Free; requires `User-Agent` header with contact email. No hard rate limit but be polite (~10 req/s ceiling). |
| Filing index per ticker | EDGAR submissions JSON (`data.sec.gov/submissions/CIK{cik}.json`) | Lists every filing with accession number + form type. |
| Section-aware parsing | `edgartools` (preferred) or `sec-parser` | Extracts Risk Factors, MD&A, Business, Segments as labeled sections. Rolling our own HTML parsing is a tar pit. |
| Structured financials | EDGAR XBRL facts API | Already covered by the Financials Specialist in `plan.md` §3; not part of RAG. |

### Transcripts — tiered, no single free source covers everything

| Tier | Source | Why |
|---|---|---|
| Primary | **Financial Modeling Prep** transcripts endpoint | Already a listed vendor in `plan.md`; freemium (~250 calls/day free), good coverage of US large/mid-caps. |
| Fallback | **Discounting Cash Flows** (`discountingcashflows.com`) free transcripts API | Decent coverage, free, fills FMP gaps. |
| Last resort | Company IR page (HTML/PDF transcript posted by company) | Brittle, inconsistent formatting — only attempt if both APIs miss. |

Explicitly avoided: Seeking Alpha, Motley Fool scraping (ToS gray area, fragile selectors).

---

## 3. Ingestion pipeline

Single pipeline, runs lazily on first request per `(ticker, doc_type)` and incrementally afterwards.

```
fetch ──▶ section-parse ──▶ chunk ──▶ embed (dense + sparse) ──▶ upsert(qdrant)
```

1. **Fetch**
   - Filings: EDGAR submissions JSON → filter by form type → download document for accession.
   - Transcripts: FMP → fall back to Discounting Cash Flows on 404/empty.
2. **Section-parse**
   - Filings: `edgartools` to label sections (Risk Factors, MD&A, Business, Segments, Legal Proceedings, etc.). Preserve section name as chunk metadata.
   - Transcripts: split into `prepared_remarks` and `qa`; tag each Q&A turn with `speaker` (CEO, CFO, analyst firm).
3. **Chunk**
   - Target ~800 tokens per chunk with 100-token overlap.
   - Respect section/turn boundaries — never split mid-section. Long sections get split on paragraph boundaries.
4. **Embed**
   - **Dense**: `perplexity/pplx-embed-v1-0.6b` via OpenRouter (`POST /api/v1/embeddings`, OpenAI-compatible). 1024-dim, 32K context, $0.004 / 1M tokens. Supports MRL — we keep full 1024 dims for v1.
   - **Sparse**: BM25-style sparse vectors via FastEmbed's `Qdrant/bm25` model (runs locally, no API cost). Generated at ingest and stored alongside the dense vector.
   - Batched (100 chunks/call) through OpenRouter.
5. **Upsert**
   - One Qdrant collection (`finagent_docs`) holding both dense and sparse vectors per point. Payload carries all metadata.

### Qdrant point schema

```python
{
  "id": str,                                  # uuid
  "vector": {
      "dense": list[float],                   # 1024-dim, cosine (pplx-embed-v1-0.6b)
      "sparse": {"indices": [...], "values": [...]},  # BM25 sparse vec
  },
  "payload": {
      "ticker": str,
      "doc_type": Literal["10-K", "10-Q", "8-K", "DEF 14A", "transcript"],
      "filing_date": str,                     # ISO date; also call_date for transcripts
      "fiscal_period": str | None,            # "FY2025", "Q3 2025"
      "section": str,                         # "risk_factors", "mdna", "qa", "prepared_remarks", ...
      "speaker": str | None,                  # transcripts only
      "source_url": str,                      # EDGAR accession URL or transcript URL — feeds the evidence ledger
      "chunk_index": int,
      "text": str,
      "ingested_at": str,                     # ISO timestamp
  },
}
```

Payload indexes (created at collection init, required for fast pre-filtering): `ticker` (keyword), `doc_type` (keyword), `section` (keyword), `filing_date` (datetime), `accession_number` (keyword — used for idempotent re-ingest). Dense index: HNSW (Qdrant default). Sparse index: Qdrant's built-in inverted index.

---

## 4. Retrieval API

Specialists call a single function; they don't talk to pgvector directly.

```python
def retrieve(
    ticker: str,
    query: str,
    doc_types: list[str] | None = None,      # ["10-K", "10-Q"] etc.
    sections: list[str] | None = None,        # ["risk_factors", "mdna"]
    since: date | None = None,                # recency filter
    k: int = 8,
) -> list[Chunk]: ...
```

Behavior:
- Embed `query` with the same dense + sparse models used at ingest.
- Build a Qdrant `Filter` from `ticker` + optional `doc_types`/`sections`/`since` against the indexed payload fields. Qdrant pre-filters before ANN, so latency stays low even with millions of points.
- Issue a Qdrant **Query API** request with both dense and sparse prefetches, fused server-side via Reciprocal Rank Fusion (`fusion: RRF`).
- Return points with full payload so the specialist can cite `source_url` in the evidence ledger.

### Hybrid retrieval

Native to Qdrant: dense (`text-embedding-3-small`) + sparse (BM25) live in the same collection, and the Query API fuses them with RRF in one round-trip. No app-side merging, no second store.

### Reranking (on by default)

Now that rerank is one API call away — `cohere/rerank-v3.5` via OpenRouter (`POST /api/v1/rerank`, Cohere-compatible shape) — we run it by default for the Filings and Earnings specialists. Fetch `k*3` candidates from Qdrant's RRF fusion, pass to OpenRouter rerank with `{model, query, documents, top_n: k}`, return reranked top-`k`. Cost is `$0.001`/search and adds ~200ms; the precision win on filings (where exact section / numeric match matters) is worth it. Env-flag-gated (`rag.rerank_enabled`) so we can disable cheaply if eval pushes back.

---

## 5. Integration with the LangGraph topology

No graph-topology changes. RAG is a tool the existing specialists call.

| Specialist (from `plan.md` §3) | New tool calls |
|---|---|
| **Filings Specialist** | `retrieve(ticker, q, doc_types=["10-K","10-Q","8-K","DEF 14A"], sections=[...])` for risk factors, MD&A, segments, related-party, legal proceedings. |
| **Earnings Specialist** | `retrieve(ticker, q, doc_types=["transcript"], since=...)` for guidance language, margin commentary, capex direction, analyst Q&A tone. |
| **News & Sentiment Lead** | *(later)* could RAG over its own dedup'd news corpus — out of scope for v1. |

### Evidence ledger plumbing

Each retrieved chunk carries `source_url` + section + filing_date. When the specialist quotes or paraphrases a chunk, it emits an evidence entry:

```python
{"claim": "...", "source": chunk.source_url + "#" + chunk.section, "confidence": 0.0–1.0}
```

This is the contract that lets the final customer report stay fully sourceable (`plan.md` §7.3).

---

## 6. Caching & freshness

Reuse the long-term store layer from `plan.md` §6 for non-RAG state. RAG-specific rules:

| Artifact | Refresh trigger |
|---|---|
| Filings | Re-check EDGAR submissions JSON every 24h; ingest only new accession numbers. Old filings are immutable — never re-ingest. |
| Transcripts | Re-check FMP/DCF every 24h around earnings windows; ingest only new calls. |
| Embeddings | Never regenerated unless the embedding model changes (then write to a new collection, e.g. `finagent_docs_v2`, and cut over). |

Cache-bust path: critic can force a re-ingest for a `(ticker, doc_type)` if it suspects a missing recent filing, same mechanism as §6 in `plan.md`.

---

## 7. Cost & latency back-of-envelope

Embedding via `perplexity/pplx-embed-v1-0.6b` on OpenRouter at $0.004 / 1M tokens:
- Avg 10-K ≈ 80k tokens → ~100 chunks → ~$0.00032 to embed.
- Avg transcript ≈ 15k tokens → ~20 chunks → ~$0.00006.
- A new ticker cold-start (4× 10-Q + 1× 10-K + 4 transcripts) ≈ **<$0.002** in embeddings, one-time.

Per-query retrieval:
- 1 embedding call (~50–150ms over OpenRouter) + 1 Qdrant Query API call (~10–30ms) + 1 rerank call (~150–250ms, $0.001) = **~250–450ms, ~$0.001 / query**.

Conclusion: still a rounding error vs. the LLM calls. The rerank is the dominant retrieval cost at $0.001/query but precision-positive.

---

## 8. Decisions

1. **Vector store** — **Qdrant.** Native pre-filtered ANN on payload fields (our queries are always scoped by `ticker` + `doc_type`) and native sparse + dense hybrid in a single collection. Local-mode client (`QdrantClient(path=...)`) for dev; Docker / Qdrant Cloud for prod. Sibling persistence to the LangGraph store, not part of it.
2. **Embedding model** — Dense: `perplexity/pplx-embed-v1-0.6b` via OpenRouter (1024-dim, 32K context, $0.004/1M). Sparse: FastEmbed `Qdrant/bm25` (local, free). Both env-configurable.
3. **Reranker** — `cohere/rerank-v3.5` via OpenRouter, **on by default** for Filings/Earnings specialists. Fetch `k*3`, rerank to `k`. Flag-gated for cheap disable.
4. **Single gateway** — All hosted model calls (LLM, embeddings, rerank) go through OpenRouter. One API key, one billing surface, one place to swap providers.
5. **Hybrid retrieval** — Dense + sparse fused server-side via Qdrant Query API + RRF from day one, then OpenRouter rerank on top.
6. **Transcripts vendor** — FMP primary, Discounting Cash Flows fallback. IR pages last resort.
7. **Filing parser** — `edgartools`. Do not hand-roll HTML parsing.
8. **Ingestion** — Lazy on first specialist request per `(ticker, doc_type)`; incremental refresh on a 24h check.

---

## 9. Build plan

Slots into `plan.md` §8 step 6.2 (Fundamentals). RAG infra (R0–R3) must land **before** the Filings/Earnings specialists are wired, since those specialists are RAG consumers.

### Module layout

```
finagent/
  rag/
    __init__.py
    client.py        # Qdrant singleton, collection bootstrap
    embed.py         # dense (OpenRouter /embeddings) + sparse (FastEmbed BM25) wrappers
    rerank.py        # OpenRouter /rerank wrapper (cohere/rerank-v3.5)
    chunk.py         # section-aware chunker (~800 tok, 100 overlap)
    retrieve.py      # retrieve(ticker, query, ...) -> list[Chunk]; LangGraph tool wrappers
    ingest.py        # orchestrator: fetch → parse → chunk → embed → upsert
    sources/
      edgar.py       # 10-K / 10-Q / 8-K / DEF 14A via edgartools
      fmp.py         # transcripts primary
      dcf.py         # transcripts fallback (discountingcashflows.com)
    models.py        # Pydantic: Chunk, IngestRequest, RetrieveResult
```

### Phase R0 — Dependencies & config

- Add to `pyproject.toml`: `qdrant-client`, `fastembed`, `httpx`, `edgartools`, `tenacity`. **No `openai` package needed** — we hit OpenRouter's `/embeddings` and `/rerank` endpoints directly via `httpx` (the OpenAI SDK works against `/embeddings` but doesn't speak Cohere's `/rerank` shape, so a thin `httpx` client is simpler for both).
- New env vars in `.env.example`:
  - `OPENROUTER_API_KEY` — already exists for LLM calls; reused for embeddings + rerank.
  - `OPENROUTER_BASE_URL=https://openrouter.ai/api/v1` — already set per `plan.md` §1.
  - `QDRANT_PATH=./.qdrant` for local mode; `QDRANT_URL` + `QDRANT_API_KEY` for Cloud.
  - `SEC_EDGAR_USER_AGENT="finagent (seif@catlabs.io)"` — required by EDGAR.
  - `FMP_API_KEY`.
- Add to `config.yaml`:
  - `rag.embed_model: perplexity/pplx-embed-v1-0.6b`
  - `rag.rerank_model: cohere/rerank-v3.5`
  - `rag.chunk_tokens: 800`, `rag.chunk_overlap: 100`
  - `rag.top_k: 8`, `rag.rerank_enabled: true`, `rag.rerank_candidates: 24` (k*3)

### Phase R1 — Qdrant bootstrap + OpenRouter clients (`rag/client.py`, `rag/embed.py`)

- `get_qdrant()` singleton — returns `QdrantClient(path=os.environ["QDRANT_PATH"])` in dev, server client in prod.
- `ensure_collection()` — creates `finagent_docs` if missing with:
  - Dense vector config: **1024-dim, cosine** (pplx-embed-v1-0.6b).
  - Sparse vector config (named `bm25`).
  - Payload indexes on `ticker`, `doc_type`, `section`, `filing_date`, `accession_number`.
- `embed_dense(texts: list[str]) -> list[list[float]]`:
  - `POST {OPENROUTER_BASE_URL}/embeddings` with `{"model": cfg.embed_model, "input": texts, "encoding_format": "float"}`.
  - Headers: `Authorization: Bearer $OPENROUTER_API_KEY`, `HTTP-Referer` + `X-Title` (OpenRouter attribution).
  - Batch 100, `tenacity` retry on 429/5xx.
  - Response: `{"data": [{"embedding": [...], "index": i}, ...]}` — sort by index, return raw arrays.
- `embed_sparse(texts)` → FastEmbed `Qdrant/bm25`, returns `{indices, values}` per text.

**Done when**: `python -m finagent.rag.client init` creates the collection and prints index status; `embed_dense(["hello"])` returns a 1024-length vector.

### Phase R2 — Filings ingestion (`rag/sources/edgar.py`, `rag/chunk.py`, `rag/ingest.py`)

- `edgar.list_filings(ticker, forms=["10-K","10-Q"])` — submissions JSON → list of accession numbers + URLs.
- `edgar.fetch_filing(accession)` — `edgartools` parses into labeled sections.
- `chunk.chunk_sections(sections)` — respects section boundaries, ~800/100 with paragraph-aware splits.
- `ingest.ingest_filing(ticker, accession)` — full pipeline; idempotent (skip if accession already in collection — check via Qdrant `count` with `accession_number` filter, which we add to payload).
- `ingest.refresh_ticker(ticker, forms)` — diff EDGAR submissions list against what's already ingested; ingest new only.

**Done when**: a one-off script ingests AAPL's last 4 10-Qs + 1 10-K and Qdrant reports the expected point count.

### Phase R3 — Retrieval + rerank (`rag/retrieve.py`, `rag/rerank.py`)

- `retrieve(ticker, query, doc_types=None, sections=None, since=None, k=8) -> list[Chunk]`:
  1. Embed query (dense + sparse) in parallel.
  2. Build Qdrant `Filter` from args.
  3. Issue Qdrant Query API with two prefetches (dense, sparse) + `fusion=RRF`, `limit=cfg.rerank_candidates` if rerank on else `limit=k`.
  4. If `cfg.rerank_enabled`: pass candidates through `rerank()`, take top `k`.
  5. Return `Chunk` Pydantic models with full payload.
- `rerank(query, chunks, top_n) -> list[Chunk]`:
  - `POST {OPENROUTER_BASE_URL}/rerank` with `{"model": cfg.rerank_model, "query": query, "documents": [c.text for c in chunks], "top_n": top_n}`.
  - Response: `{"results": [{"index": i, "relevance_score": s}, ...]}` — re-index into the original chunks list, return reordered.
- LangGraph tool wrappers (one per specialist consumer):
  - `filings_search(ticker, query, doc_types, since)` — for the Filings Specialist.
  - `transcript_search(ticker, query, since, speaker_filter)` — for the Earnings Specialist.

**Done when**: `retrieve("AAPL", "supply chain risk concentration in China", doc_types=["10-K"])` returns the expected Risk Factors / MD&A chunks with `source_url` populated, with rerank visibly reordering the candidate list.

### Phase R4 — Wire Filings Specialist

- The Filings Specialist node receives `(ticker, questions[])` from the Fundamentals Lead.
- For each question: call `filings_search` → format top-k chunks into an LLM prompt → produce `{claim, source, confidence}` entries.
- Each chunk's `source_url` becomes the evidence-ledger `source` field (with `#section` suffix).
- Ingestion is **lazy**: before the first retrieve for a ticker, call `ingest.refresh_ticker(ticker, ["10-K","10-Q"])` if last refresh > 24h ago (tracked in the plan.md store under `("cache","ticker",<ticker>,"edgar_refresh_at")`).

**Done when**: A run of "evaluate AAPL fundamentals" produces evidence entries citing real EDGAR URLs for risk factors and MD&A claims.

### Phase R5 — Transcripts (`rag/sources/fmp.py`, `rag/sources/dcf.py`)

- `fmp.list_transcripts(ticker)`, `fmp.fetch_transcript(ticker, year, quarter)`.
- `dcf.fetch_transcript(...)` as fallback on FMP 404/empty.
- Parser splits `prepared_remarks` / `qa`, tags `speaker` per turn.
- `ingest.ingest_transcript(...)` reuses chunker + upsert path.
- Wire Earnings Specialist to `transcript_search`.

**Done when**: Earnings Specialist can answer "what did mgmt guide for next-quarter gross margin?" with a transcript-anchored evidence entry.

### Phase R6 — Expand coverage

- Add 8-K and DEF 14A to `edgar.list_filings` allowed forms; ingestion path is unchanged.
- Backfill script: `python -m finagent.rag.ingest backfill --tickers AAPL,NVDA,MSFT,...` for common-watchlist warm start.

### Phase R7 — Promote infra

- Move Qdrant from local-mode to a `docker-compose.yml` service when leaving solo dev.
- Add a healthcheck + collection migration script for any future schema changes.

---

## 10. Conflicts with `plan.md` — resolved 2026-05-24

All eight deltas have been applied to `plan.md`. Summary of how each was resolved:

| # | Resolution applied |
|---|---|
| 1 | `plan.md` §1 now lists Qdrant as the vector store and notes embeddings + rerank flow through the existing OpenRouter gateway. |
| 2 | **Coexist** (not drop): `sec-edgar-downloader` stays for raw fetch; `edgartools` is added for section-aware parsing in the RAG ingestion path. Both listed in the Fundamentals Lead tools cell. |
| 3 | `filings_search` and `transcript_search` added to the Fundamentals Lead tools cell, scoped to Filings and Earnings specialists respectively. |
| 4 | `plan.md` §6 now documents the two-layer cache: store holds specialist *synthesis outputs*; Qdrant holds raw *source chunks*. Refresh-timestamp key `("cache","ticker",<ticker>,"edgar_refresh_at")` named explicitly. |
| 5 | `plan.md` §6 has a new "RAG vector store (sibling persistence)" subsection. |
| 6 | `plan.md` §8 step 6.2 reordered: Financials Specialist → RAG R0–R3 → Filings Specialist → Earnings Specialist (R5 ingestion). |
| 7 | `plan.md` §5 schema comment added explaining that RAG-derived evidence `source` URLs include `#section` anchors. |
| 8 | `plan.md` §7 decision #4 broadened to "single OpenRouter gateway for all hosted models," covering LLM + embeddings + rerank. |

### Verifications completed 2026-05-24

- `deepseek/deepseek-v4-pro` — HTTP 200 (resolves to `deepseek-v4-pro-20260423`).
- `perplexity/pplx-embed-v1-0.6b` — HTTP 200, returned 1024-dim vector.
- `cohere/rerank-v3.5` — HTTP 200, sensible relevance ordering on a smoke query.
- Discounting Cash Flows transcripts API confirmed live: `GET /api/transcript/list/?ticker=<T>&key=<k>`; free tier 250 req/hr unauth, 500 req/hr authed. Exact transcript-content endpoint shape to confirm during R5.
