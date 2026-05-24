# FinAgent

A multi-agent stock-decision system. You ask "should I buy AAPL?", a team of specialized LangGraph agents researches the company from multiple angles, validates each other's work, and produces a sourced buy/hold/avoid recommendation with a position size.

The product is a React chat UI streaming agent activity in plain English, backed by a LangGraph server orchestrating six research buckets, a synthesizer, an adversarial critic, and a portfolio manager.

---

## High-level flow

```
                   ┌──────────────┐
   user query ───▶ │  supervisor  │  parse query → ticker, intent, constraints, research_plan
                   └──────┬───────┘
                          │  (Send fanout — only to buckets in research_plan)
       ┌──────────┬───────┼────────┬────────┬──────────┐
       ▼          ▼       ▼        ▼        ▼          ▼
  market_data  fundamentals  news  macro  competitors  insider
   (quote/      (filings,    (head- (rates, (peers,    (Form 4,
    technicals)  financials, lines, geo,    subs,      13F, short
                 earnings)   sent.) sector) moat)      interest)
       └──────────┴───────┬────────┴────────┴──────────┘
                          ▼
                   ┌──────────────┐
                   │   analyst    │  bull case / bear case / evidence ledger
                   └──────┬───────┘
                          ▼
                   ┌──────────────┐
                   │    critic    │  adversarial review, gap detection
                   └──────┬───────┘
                   gaps?  │  ──── yes (≤ 2 extra loops) ──▶ supervisor (targeted re-research)
                          ▼ no
                   ┌──────────────────┐
                   │ portfolio_manager│  BUY/HOLD/AVOID + size + confidence
                   └──────┬───────────┘
                          ▼
                         END
```

Each research bucket is a **mini sub-team** — a lead that can fan to specialists internally via `Send`, but appears as a single node at the top level. The critic can route back to the supervisor with *targeted* follow-up questions per bucket; the loop is capped at 2 extra rounds.

---

## Stack

### Backend — `src/finagent/`
- **Orchestration**: [LangGraph](https://langchain-ai.github.io/langgraph/) — supervisor → fanout to research buckets → analyst → critic loop → portfolio manager. Conditional `Send` fanout so simple queries don't run every bucket.
- **Models**: Single [OpenRouter](https://openrouter.ai) gateway for everything hosted.
  - LLM: `deepseek/deepseek-v4-pro`
  - Embeddings: `perplexity/pplx-embed-v1-0.6b` (1024-dim)
  - Rerank: `cohere/rerank-v3.5`
- **State & memory**: LangGraph checkpointer (per-thread) + cross-thread store (cache + user prefs) with per-bucket TTLs.
- **RAG**: [Qdrant](https://qdrant.tech) hybrid (dense + BM25 sparse via FastEmbed) for SEC filings & earnings transcripts, fused server-side with RRF and reranked.
- **Data sources**: SEC EDGAR (`edgartools`, `sec-edgar-downloader`), `yfinance`, Financial Modeling Prep, Tavily, Finnhub, FRED, PRAW (Reddit), Discounting Cash Flows (transcript fallback).
- **Tooling**: `uv` (package manager), `pydantic`, `tenacity`, `httpx`, `ruff`, `pytest`.

### Frontend — `frontend/`
- **Framework**: React 18 + TypeScript + Vite.
- **LangGraph SDK**: `@langchain/langgraph-sdk` — browser talks directly to local `langgraph dev` (no BFF). Streams `updates`, `messages`, and `values`.
- **State**: Zustand. **Routing**: React Router. **Styling**: Tailwind + custom Fraunces / JetBrains Mono type pairing.
- **Components**: Radix primitives (dialog, popover), Motion for animation, Lightweight Charts + Recharts for price/technicals, `react-markdown` + `remark-gfm` for streamed rationale.

### Infra
- `docker-compose.yml` runs Qdrant locally (v1.18.0, REST 6333 / gRPC 6334, named volume).
- `langgraph.json` exposes the graph for Studio + `langgraph dev`.

---

## Key decisions (from `plan.md` and `rag_plan.md`)

1. **One OpenRouter gateway for all hosted calls.** LLM, embeddings, and rerank go through a single API key and billing surface; per-call models are env-configurable so A/B swaps stay cheap.
2. **One LLM everywhere.** Every agent uses `deepseek/deepseek-v4-pro` for cost predictability and uniform reasoning behavior. Per-node overrides exist but are off by default.
3. **Real tools from day one.** No stub phase — first boot pulls live `yfinance` / EDGAR / Tavily data so the topology is validated against real outputs.
4. **Sub-teams under each lead.** Each research bucket is a lead that can fan to specialists via internal `Send`, but appears as a single node at the top level — keeps Studio readable.
5. **Bounded critic loop.** Max 2 extra rounds; the critic emits *targeted* follow-up questions per bucket, not blanket redos.
6. **Citations are mandatory.** Every claim in the evidence ledger is URL-anchored (`{claim, source, confidence}`). RAG-derived sources include a `#section` anchor so users can jump straight to the cited passage.
7. **Two-layer cache, sibling stores.** LangGraph store caches *synthesized bucket outputs* with TTLs (6h–7d, longer for structural data). Qdrant caches *raw source chunks* — immutable once ingested. They are siblings, not nested.
8. **Cache scope.** Public data (market, filings, news, macro) is shared across users; preferences and decision history are per-user.
9. **Min 6h TTLs, force-refresh on demand.** Favoring cost/latency over freshness; explicit "current" queries set `force_refresh=[bucket]`.
10. **Qdrant for RAG with hybrid retrieval.** Native pre-filtered ANN on payload (`ticker` + `doc_type`), dense + sparse in one collection, RRF fusion in one round-trip, Cohere rerank on by default for filings/earnings (~$0.001/query, +200ms, precision-positive).
11. **`edgartools` for filing parsing.** No hand-rolled HTML parsing; `sec-edgar-downloader` coexists for raw fetch.
12. **Transcripts: FMP → DCF → IR page.** Tiered fallback; explicitly avoiding Seeking Alpha / Motley Fool scraping.
13. **Lazy, incremental ingestion.** First request for a `(ticker, doc_type)` triggers ingestion; afterward, 24h diff against EDGAR submissions JSON ingests only new accessions.
14. **Constraints: config defaults + per-query overrides.** `config.yaml` holds defaults (`risk_tolerance`, `horizon_months`, `max_position_pct`); the supervisor extracts per-query overrides and merges them.
15. **Frontend talks straight to LangGraph.** No BFF in dev; browser uses the JS SDK against `langgraph dev`. CORS allowlist server-side. Auth deferred until leaving localhost.
16. **Confidence shown bucketed, not raw.** UI shows low/medium/high — never `0.73` — to keep the decision card legible to non-technical users.

---

## Layout

```
finagent/
├── src/finagent/
│   ├── graph.py          # top-level LangGraph wiring
│   ├── state.py          # shared state schema
│   ├── config.py         # config.yaml + .env loader
│   ├── llm.py            # OpenRouter client wrapper
│   ├── agents/           # supervisor, analyst, critic, PM, research leads
│   ├── rag/              # qdrant client, embed, rerank, chunk, retrieve, ingest
│   ├── memory/           # checkpointer + cross-thread store + TTL helpers
│   └── tools/            # yfinance, edgar, tavily, finnhub, fred, praw, …
├── frontend/             # React + Vite SPA
├── plan.md               # backend / topology plan
├── rag_plan.md           # RAG plan (filings & transcripts)
├── FE_plan.md            # frontend plan
├── config.yaml
├── docker-compose.yml    # Qdrant
├── langgraph.json
└── pyproject.toml        # uv-managed
```

---

## Running locally

```bash
# 1. Backend
cp .env.example .env          # fill OPENROUTER_API_KEY, FMP_API_KEY, etc.
uv sync
docker compose up -d qdrant   # or: podman compose up -d
uv run langgraph dev          # serves on http://127.0.0.1:2024

# 2. Frontend (separate terminal)
cd frontend
pnpm install
pnpm dev                      # http://localhost:5173
```

LangGraph Studio is available at the URL `langgraph dev` prints.

---

## Relevant skills

These Claude Code skills are useful when working on this repo:

- **`frontend-design`** (`FrontendDesignSkill.md`) — guides the chat UI / decision card aesthetic; used whenever building or revising frontend surfaces. Pushes for a distinctive, intentional visual direction rather than generic AI-template UI.
- **`claude-api`** — when touching LLM/embeddings/rerank calls or migrating between Claude/OpenRouter models, ensures prompt caching and SDK conventions are right.
- **`review`** / **`security-review`** — run before merging changes that touch tool credentials, EDGAR fetch headers, or the browser-to-LangGraph CORS surface.
- **`simplify`** — for trimming over-engineered agent or RAG code (sub-teams and critic loops attract incidental complexity).
- **`init`** — to regenerate `CLAUDE.md` codebase docs as the agent roster evolves.
- **`update-config`** — for managing per-project Claude Code permissions and hooks (e.g., allowlisting `uv`, `pnpm`, `docker compose`).

---

## Pointers

- `plan.md` — the source of truth for the agent topology, state schema, memory model, and implementation order.
- `rag_plan.md` — Qdrant schema, hybrid retrieval, ingestion pipeline, phased build plan (R0–R7).
- `FE_plan.md` — frontend flow, SDK wiring, screen inventory, and the decision-card layout.
# FinAgent
