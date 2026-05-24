# Finagent — Multi-Agent Stock Decision System

A LangGraph multi-agent system that researches a stock from multiple angles and produces a sized, validated buy/hold/avoid recommendation.

---

## 1. Environment & providers

- **Package manager**: `uv` (`uv.lock`, `uv sync`, `uv run`)
- **Model gateway**: OpenRouter — single billing surface for **all** hosted model calls (LLM, embeddings, rerank). `base_url=https://openrouter.ai/api/v1`.
  - **LLM**: `deepseek/deepseek-v4-pro` for every agent (single model for cost predictability; DeepSeek's reasoning is strong for finance analysis). Verified live on 2026-05-24 (resolves to `deepseek-v4-pro-20260423`).
  - **Embeddings**: `perplexity/pplx-embed-v1-0.6b` (1024-dim, 32K context, $0.004/1M tokens). Verified live on 2026-05-24.
  - **Rerank**: `cohere/rerank-v3.5` (4096-token context). Verified live on 2026-05-24.
  - All three are configurable per-node via env so we can A/B later if needed.
- **Vector store**: Qdrant — local-mode (`QdrantClient(path=...)`) in dev, Docker/Cloud in prod. Sibling persistence to the LangGraph store, not part of it. Backs the filings/transcripts RAG layer (see `rag_plan.md`).
- **Visual validation**: LangGraph Studio via `langgraph.json`.

---

## 2. High-level flow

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

---

## 3. Agent roster

Each research "bucket" is a **mini sub-team** (a lead agent that dispatches to specialists), not one monolithic agent. This is what gives us the breadth + depth.

### Top-level agents

| Agent | Role | Tools |
|---|---|---|
| **Supervisor** | Parse query → `ticker(s)`, `intent` (buy / hold / sell / explain / compare), `user_constraints` (risk tolerance, horizon, position cap). Selects which research buckets to fan out to via `research_plan`. | no tools
| **Analyst (Synthesizer)** | Reads all research buckets → structured **bull case**, **bear case**, **evidence ledger** with `{claim, source, confidence}` per item. No new tool calls — pure synthesis. | None (LLM only, reads state) |
| **Critic** | Adversarial: where is the evidence thin? Which claims lack a source? What didn't we check that we should have? Emits `gaps[]` and a `pass/fail` flag; can set `needs_research={bucket: [questions]}` to trigger targeted re-runs. | None (LLM only) |
| **Portfolio Manager** | Apply user constraints to the evidence → `action (BUY/HOLD/AVOID)`, `position_size_pct`, `confidence (0–1)`, `key_risks[]`, `rationale`. | `position_sizer` (Kelly-lite / fixed-fractional given confidence + max-loss tolerance) |

### Research leads + specialists

| Lead | Specialists it can spawn | Tools |
|---|---|---|
| **Market Data Lead** | (single agent) | `yfinance` (primary, free), Financial Modeling Prep (fallback), `pandas-ta` for RSI / MACD / MAs / ATR / beta |
| **Fundamentals Lead** | Filings Specialist (10-K/10-Q/8-K/proxy → risk factors, MD&A, segments) — uses `filings_search` RAG tool; Financials Specialist (statements, ratios — ROIC, FCF yield, debt/EBITDA, trends); Earnings Specialist (surprises, guidance, transcript highlights) — uses `transcript_search` RAG tool | SEC EDGAR API (free, direct), `sec-edgar-downloader` (raw fetch) + `edgartools` (section-aware parsing for RAG ingestion; both coexist), XBRL facts API, `yfinance`, FMP, Finnhub, Earnings Whispers, `filings_search` / `transcript_search` (Qdrant RAG — see `rag_plan.md`) |
| **News & Sentiment Lead** | News Researcher (7/30/90-day headlines, dedupe + summarize); Sentiment Analyst (Reddit, StockTwits, X tone delta) | Tavily search, Finnhub news, NewsAPI, PRAW (Reddit), StockTwits public API, Finnhub sentiment |
| **Macro & Geopolitical Lead** | (single agent) | FRED API (free), World Bank, GDELT, Tavily search for current events |
| **Competitors & Alternatives** | (single agent) | `yfinance` peers, FMP peer API, web search for "X vs Y" articles |
| **Insider & Institutional** | (single agent) | SEC EDGAR (Form 4, 13F), OpenInsider, Finnhub insider, FINRA short interest |

Sub-team leads use the LangGraph `Send` API internally to fan to specialists. From the top-level graph, each lead is a single node — keeps the Studio view readable.

---

## 4. Topology details

- **Conditional fanout**: Supervisor returns `research_plan: list[str]`; we `Send` only to those buckets. "What's AAPL's P/E?" only needs `market_data + fundamentals`.
- **Critic loop**: Hard cap at 2 extra rounds. The critic emits *targeted* follow-up questions per bucket, not blanket "redo everything." `iteration` counter on state.
- **Citations**: Every claim in the evidence ledger is URL-anchored, so the final rationale is fully sourceable. This is the backbone of "strong validation."

---

## 5. State schema (top-level)

```python
{
  # Inputs
  "query": str,
  "ticker": str | list[str],
  "intent": Literal["buy", "hold", "sell", "explain", "compare"],
  "user_constraints": {
      "risk_tolerance": Literal["conservative", "moderate", "aggressive"],
      "horizon_months": int,
      "max_position_pct": float,
  },

  # Plan & loop control
  "research_plan": list[str],      # which bucket nodes to run
  "iteration": int,                # critic-loop counter (cap 2)
  "needs_research": dict[str, list[str]],  # bucket -> targeted follow-up questions

  # Research buckets
  "market_data": {...},
  "fundamentals": {...},
  "news_sentiment": {...},
  "macro": {...},
  "competitors": {...},
  "insider": {...},

  # Synthesis
  "bull_case": list[str],
  "bear_case": list[str],
  # `source` is a URL. For RAG-derived fundamentals evidence, it includes a
  # section anchor (e.g. ".../aapl-10k-2025.htm#risk_factors") so the customer
  # can jump straight to the cited passage.
  "evidence": list[{"claim": str, "source": str, "confidence": float}],

  # Validation
  "critique": str,
  "gaps": list[{"bucket": str, "questions": list[str]}],
  "critic_passed": bool,

  # Decision (also the customer-facing report payload)
  "decision": {
      "action": Literal["BUY", "HOLD", "AVOID"],
      "size_pct": float,
      "confidence": float,
      "rationale": str,
      "key_risks": list[str],
      "report": {                      # rendered customer-facing report
          "summary": str,
          "bull_case": list[str],
          "bear_case": list[str],
          "evidence": list[{"claim": str, "source": str, "confidence": float}],
      },
  },
}
```

---

## 6. Memory & caching

Two layers, both native to LangGraph.

### Short-term: per-chat checkpointer
- Every node writes the shared state to a checkpoint keyed by `thread_id`.
- A follow-up turn in the same chat resumes with `ticker`, `bull_case`, `evidence`, all research buckets, etc. already populated.
- Enables conversational follow-ups ("what about its main competitor?", "any news today?") without restarting from zero.
- Dev: `MemorySaver`. Prod: `SqliteSaver`.

### Long-term: cross-thread store
- Shared cache keyed by `("cache", ticker, bucket)` so identical fetches don't repeat across chats. **Holds the specialist's synthesis output** (the `state.fundamentals` blob, the `state.news_sentiment` blob, etc.).
- User preferences keyed by `("user", user_id)` — `risk_tolerance`, `horizon_months`, `max_position_pct`, prior decisions.
- RAG ingestion freshness lives here too: `("cache", "ticker", <ticker>, "edgar_refresh_at")` records when we last diffed EDGAR submissions for this ticker, so the Fundamentals lead knows when to re-ingest into Qdrant.
- Dev: `InMemoryStore`. Prod: stays in-memory for v1; revisit if/when we need cross-process durability.

### RAG vector store (sibling persistence)
- **Qdrant** holds the raw chunked source documents (10-K, 10-Q, 8-K, DEF 14A, transcripts) with dense + sparse vectors. See `rag_plan.md` for schema, ingestion, retrieval.
- The plan.md store and Qdrant cache **different things**: the store caches *synthesized outputs* (per bucket, TTL'd); Qdrant caches *source chunks* (immutable once ingested). Both can be in-process for v1 (`QdrantClient(path=...)`).

### TTLs per bucket

All TTLs are **minimum 6 hours** — favoring cost/latency over freshness. If a user explicitly asks for "current" / "right now" data, the supervisor sets `force_refresh=[bucket]` to bypass the cache for that turn.

| Bucket | TTL | Rationale |
|---|---|---|
| Market data — quote | 6h | Min TTL; user can force-refresh for live quotes |
| Market data — history / technicals | 6h | Doesn't move intra-day for decision purposes |
| News | 6h | Min TTL; force-refresh for "today's news" |
| Fundamentals / filings | 24h | Filed quarterly |
| Earnings (post-event) | 24h | Static once reported |
| Macro | 6h | FRED updates slowly |
| Insider / 13F | 6h | Filed in batches |
| Competitors (peer set) | 7d | Structural |

### How it plugs into the flow
- **Supervisor** consults state + store **before** fanout. For each bucket: if `state[bucket]` is populated (same thread) OR store entry is within TTL → drop from `research_plan`. Hot follow-ups only re-run stale buckets.
- **Each research lead** writes results to both state (so the analyst sees them) and the store with a timestamp.
- **Critic loop** can force-bust the cache for a specific bucket if it identifies a gap there ("you used stale news — re-fetch").

### Cache scope
- **Shared across users**: market data, filings, news, macro, competitors, insider. Public information — big cost/latency win.
- **Per user**: `("user", user_id)` preferences and decision history.

---

## 7. Decisions

1. **User constraints input** — **Config-level defaults, per-query override.** A `config.yaml` (or `.env`) holds defaults (`risk_tolerance: moderate, horizon_months: 12, max_position_pct: 5`). The supervisor extracts overrides from each query (e.g., "I'm aggressive and willing to risk 10%") and merges them on top of the defaults for that turn. The merged constraints live in `state.user_constraints`.
2. **Tool depth for v1** — **Real tools from the start.** No stub phase. First boot pulls real `yfinance` / EDGAR / Tavily data. Slower first run, but the topology is validated against real outputs from day one.
3. **Citations** — **Yes, every claim URL-anchored.** The evidence ledger (`list[{claim, source, confidence}]`) is the backbone. The final response includes a structured **customer report** with: decision, position size, confidence, the bull/bear cases, and the full evidence ledger with clickable sources so the customer can audit the reasoning.
4. **Models — single OpenRouter gateway for everything hosted.** LLM (`deepseek/deepseek-v4-pro`), embeddings (`perplexity/pplx-embed-v1-0.6b`), rerank (`cohere/rerank-v3.5`). One API key, one billing surface, per-call model env-configurable. All three slugs verified live on 2026-05-24.
5. **Cache scope** — Shared across users for public data (market, filings, news, macro, competitors, insider); per-user for preferences and decision history. *(Default — flag if you want to revisit.)*

---

## 8. Implementation order (once plan is locked)

1. `uv` project scaffolding (`pyproject.toml`, `uv.lock`), `langgraph.json`, `.env.example`, `config.yaml` defaults
2. State schema + graph skeleton — boots in Studio with a single trivial node
3. OpenRouter client wrapper (one place to swap models / read env)
4. Memory layer: checkpointer + store with TTL helpers
5. Supervisor (constraint merge + conditional fanout + cache check)
6. Research buckets, one at a time, with **real tools** from the start:
   1. Market Data
   2. Fundamentals:
      - Financials Specialist first (XBRL ratios — no RAG dependency, ships standalone)
      - **Then RAG infra** (`rag_plan.md` phases R0–R3: Qdrant bootstrap → filings ingestion → retrieve + rerank). Must land before the next two specialists.
      - Filings Specialist (consumes `filings_search`)
      - Earnings Specialist (consumes `transcript_search`; depends on `rag_plan.md` R5 transcripts ingestion)
   3. News & Sentiment (News → Sentiment specialists)
   4. Macro & Geopolitical
   5. Competitors
   6. Insider & Institutional
7. Analyst (synthesis → bull/bear/evidence)
8. Critic + targeted re-research loop (cap 2)
9. Portfolio Manager + `position_sizer` tool + customer report renderer
10. Eval harness (regression set of historical "should we buy X on date D" questions)
