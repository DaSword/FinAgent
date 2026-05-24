# Finagent — Frontend Plan

A React SPA that talks directly to a local `langgraph dev` server, streams agent activity in plain English, and renders the final decision as an auditable, non-technical-friendly report. Conversational follow-ups reuse the same LangGraph thread so cache and prior state carry over.

---

## 1. Environment

- **Runtime**: Node 20+, package manager `pnpm` (lockfile committed).
- **Backend**: local `langgraph dev` (default `http://127.0.0.1:2024`). No BFF for now — the browser talks to the LangGraph server directly via the JS SDK. CORS allowlist is configured server-side.
- **Auth**: none in dev. Single-user, localhost. (Flagged for production — see §7.)
- **Env**: `.env` with `VITE_LANGGRAPH_URL`, `VITE_ASSISTANT_ID` (the graph name from `langgraph.json`).

---

## 2. High-level flow

```
┌────────────────────────────────────────────────────────────────┐
│  Thread sidebar  │   Conversation pane (one thread at a time)  │
│  ───────────     │   ────────────────────────────────────────  │
│  • AAPL  (now)   │   ┌─ user msg ──────────────────────────┐   │
│  • MSFT  3h      │   │ "Should I buy AAPL?"                │   │
│  • + new chat    │   └─────────────────────────────────────┘   │
│                  │   ┌─ activity strip (live) ─────────────┐   │
│                  │   │ ▸ Reading 10-K… ▸ Checking news…    │   │
│                  │   └─────────────────────────────────────┘   │
│                  │   ┌─ decision card ─────────────────────┐   │
│                  │   │ [BUY]  size 4%  confidence ███▒▒    │   │
│                  │   │ Bull case │ Bear case │ Key risks    │   │
│                  │   │ Price chart + technicals             │   │
│                  │   │ ▸ How we got here (evidence ledger)  │   │
│                  │   └─────────────────────────────────────┘   │
│                  │   ┌─ followup chips ────────────────────┐   │
│                  │   │ Refresh news  •  More aggressive?   │   │
│                  │   │ Compare to MSFT  •  Explain bears   │   │
│                  │   └─────────────────────────────────────┘   │
│                  │   ┌─ input ─────────────────────────────┐   │
│                  │   │ Ask a follow-up…                    │   │
│                  │   └─────────────────────────────────────┘   │
└────────────────────────────────────────────────────────────────┘
```

---

## 3. SDK wiring

Use `@langchain/langgraph-sdk` from the browser. One `Client` instance, created once.

```ts
const client = new Client({ apiUrl: import.meta.env.VITE_LANGGRAPH_URL });

// Create or reuse a thread per chat
const thread = await client.threads.create();   // returns { thread_id }

// Stream a run
for await (const ev of client.runs.stream(thread.thread_id, ASSISTANT_ID, {
  input: { query: userMessage },
  streamMode: ["updates", "messages", "values"],
})) {
  // ev.event ∈ "updates" | "messages/partial" | "messages/complete" | "values" | "end"
  dispatch(ev);
}
```

Stream modes we use:
- **`updates`** — per-node state deltas. Drives the activity strip ("Fundamentals lead finished").
- **`messages`** — token stream of any LLM message. Drives the streaming rationale.
- **`values`** — full state snapshots at checkpoints. Used to hydrate the decision card once `decision` lands and to re-hydrate on page reload.

On reload / thread switch we call `client.threads.getState(thread_id)` once to repopulate the UI from the latest checkpoint — no replay needed.

---

## 4. Screen inventory

### 4.1 Conversation pane

Stacked turns. Each turn is one of:

| Turn type | Source | Renders as |
|---|---|---|
| `user_message` | user input | Chat bubble, right-aligned |
| `decision_card` | `state.decision` lands | Structured card (see 4.2) |
| `clarifying_reply` | supervisor short-circuit | Markdown bubble |
| `activity` | `updates` stream (ephemeral) | Live strip above the in-progress turn, collapses into a tiny "took 23s, 14 sources" footer when done |

### 4.2 Decision card (the product)

Top-down:
1. **Hero**: `BUY` / `HOLD` / `AVOID` pill, ticker, current price.
2. **Size & confidence**: position size %, confidence meter (bucketed: low/medium/high — never raw 0.73).
3. **One-line rationale** (streamed token-by-token).
4. **Key risks**: warning chips, max 3 — always visible, never collapsed.
5. **Bull / Bear** two-column bullets. Each bullet has an inline citation chip → popover with source URL + confidence.
6. **Price chart**: 1y candles, MA20/MA50 overlays, RSI panel underneath. Annotations in plain language ("RSI elevated — momentum stretched").
7. **"How we got here"** (collapsed by default):
   - Agent timeline (which buckets ran, how long, cache hit/miss per bucket)
   - Full evidence ledger as a sortable table (claim, source, confidence, bucket)
   - Raw research per bucket in tabs

### 4.3 Activity strip

Translates LangGraph `updates` events into human prose via a single `nodeLabels.ts` map. **Never leak internal node names** (`fundamentals_lead`, etc.) to the UI. Examples:

| Internal | User-facing |
|---|---|
| `supervisor` | "Planning research…" |
| `market_data_lead` | "Pulling price & technicals…" |
| `fundamentals_lead` | "Reading filings & financials…" |
| `news_sentiment_lead` | "Scanning news & sentiment…" |
| `analyst` | "Building the case…" |
| `critic` | "Stress-testing the conclusion…" |
| `portfolio_manager` | "Sizing the position…" |

### 4.4 Thread sidebar

- List of threads, newest first, each showing ticker(s) + last activity timestamp.
- "+ New chat" button.
- Threads persisted client-side in `localStorage` (`thread_id`, `ticker`, `title`, `updated_at`). LangGraph holds the real state; we just remember the IDs.

### 4.5 Settings drawer

Default user constraints (`risk_tolerance`, `horizon_months`, `max_position_pct`). Stored locally and sent in the run input so the supervisor can merge them. Per-query overrides parsed by the supervisor as designed in `plan.md`.

---

## 5. Follow-up handling

Same `thread_id`, new `runs.stream()` call. Supervisor classifies the follow-up and the UI reacts to which buckets actually re-ran.

| Follow-up type | Example | What runs | UI behavior |
|---|---|---|---|
| Drill-down | "more on China exposure" | Analyst only | Decision card stays; rationale block animates new content |
| Refresh | "any news today?" | One bucket + analyst + PM | That bucket's "as of" badge resets; rest stays |
| Constraint tweak | "what if aggressive, 10% max?" | PM only | Size %, confidence diff-highlighted (`5% → 8%`) |
| Lateral | "what about MSFT instead?" | New thread auto-spawned | New sidebar entry; old thread untouched |
| Compare | "compare to GOOGL" | Multi-ticker fanout in same thread | Decision card swaps to side-by-side variant |
| Clarifying | "what does ROIC mean?" | No graph traversal | Plain markdown bubble |

Diffing rule: the conversation pane appends a **new turn** for every follow-up. The latest turn renders the full decision card; older turns render compact summary cards (ticker, action, timestamp, "view details" to re-expand). Keeps the pane scannable.

**Suggested follow-up chips** under each decision card map 1:1 to the taxonomy. They teach users what the system can do and short-circuit typing.

**Force-refresh affordance**: each bucket section in "How we got here" has a ↻ button that sends a follow-up with `force_refresh=[bucket]`. This is the user-facing version of the cache-bust hook in `plan.md` §6.

---

## 6. Frontend state model

Three layers, kept small:

- **Server state** (TanStack Query): thread list metadata, `threads.getState` snapshots. Cached, invalidated on run completion.
- **Stream state** (component-local `useReducer`): the in-flight run's activity events, partial messages, last `values` snapshot. Discarded on `end`.
- **App state** (Zustand, one slim store): active `thread_id`, user constraints, UI prefs (sidebar collapsed, etc.). Persisted to `localStorage`.

No Redux. No global event bus. The SDK's async iterator is the event source; reducers translate it into view state per turn.

---

## 7. Decisions

1. **Bundler/framework — Vite + React 18 + TypeScript.** No SSR need (auth'd, dynamic, single user in dev), no SEO surface. Next.js would add server complexity for zero gain here. Revisit only if we need server-side auth/session handling.
2. **Styling — Tailwind + shadcn/ui as headless primitives, not defaults.** Radix under the hood for a11y, Tailwind for layout/spacing utilities. The visible look is defined by our own design system (see §8) — we override shadcn's default tokens (font, color, radius, shadow) wholesale so the app does **not** read as "generic shadcn." Mantine was the runner-up but pulls in more than we need and is harder to re-skin.
3. **Charts — `lightweight-charts` (TradingView).** Finance-native (candles, volume, RSI panes), fast, MIT. Recharts is fine for the confidence meter and small bar charts; we'll use both — `lightweight-charts` for price, Recharts for everything else.
4. **Data fetching — TanStack Query** for thread/state reads, **direct SDK streams** for runs. Don't wrap streams in Query — its model is request/response.
5. **Global state — Zustand** (one ~50-line store). Not Redux, not Context-as-state. If the store grows past two slices, revisit.
6. **Routing — React Router v6**, one route per thread (`/t/:threadId`) so browser back/forward and refresh work naturally. URL is the source of truth for active thread.
7. **Form/input — plain `<textarea>` + `useState`.** No react-hook-form for a single chat input.
8. **Markdown — `react-markdown` + `remark-gfm`**, with a custom renderer for our citation chip syntax (`[[1]]` → popover).
9. **Backend coupling — direct browser → `langgraph dev`.** No BFF in v1. CORS open to `http://localhost:5173`. Flagged: production will need a thin BFF for auth, rate limiting, secret-bearing run config, and to hide the LangGraph URL.
10. **Testing — Vitest + React Testing Library** for component logic; **Playwright** for one end-to-end happy path against a running `langgraph dev`. No unit tests on the SDK wrapper itself — it's thin and integration-tested by the e2e.
11. **Lint/format — Biome** (linter + formatter, single tool). Falls back to ESLint + Prettier if a plugin we need is missing.
12. **Node label mapping** lives in one file (`src/lib/nodeLabels.ts`) — single source of truth so renaming a node in the graph requires a one-line frontend change.
13. **Typography — Fraunces (display + body, variable optical axis) + JetBrains Mono (tabular figures, citations).** Both free via Google Fonts. Fraunces is a contemporary serif with a real optical-size axis, giving us editorial gravitas at headline sizes and clean readability at body. JetBrains Mono locks tabular numerals for price/size/confidence and footnote-style citation chips. **Explicit ban**: Inter, Roboto, Arial, system-ui, Space Grotesk — these are the generic-AI defaults the design skill warns against.
14. **Color — committed dominant + accent palette, not a balanced rainbow.** Background is warm bone (`#F4EFE6`), text is deep ink (`#1A1814`), with two earned-color accents: oxidized green (`#3F5F4A`) for bull/BUY signals and iron-oxide red (`#8B3A2F`) for bear/AVOID. Confidence and highlights use a muted antique gold (`#A8843A`). Dark mode mirrors with deep slate (`#15171B`) ground and slightly raised accents. Defined as CSS variables, consumed via Tailwind theme extension.
15. **Motion — `motion` (formerly Framer Motion).** Used sparingly for the high-impact moments listed in §8.4. No incidental hover bounce, no scroll-triggered confetti. The vibe is "ink drying," not "app springing."

---

## 8. Aesthetic direction — *Editorial financial journal*

Committed POV: this app should feel like a **considered briefing from a research desk**, not a SaaS dashboard. The visual language borrows from long-form financial journalism (deck → body → footnotes), engraved currency / old-map palettes, and the typographic conventions of printed analyst reports. Non-technical users should feel that what they're reading was *written*, not generated.

### 8.1 What someone will remember

The decision rendering as a **single editorial feature**: a serif verdict headline, a deck-line rationale that types itself out, two columns of bull and bear arguments with inline footnote chips, and a hairline-ruled evidence ledger underneath. No card-on-card stacking, no rainbow status pills, no avatar-on-gradient hero.

### 8.2 Typography system

```
Display       Fraunces, opsz 144, wght 600, slight negative tracking
Deck          Fraunces, opsz 24,  wght 400, italic
Body          Fraunces, opsz 9,   wght 400
UI labels     Fraunces, opsz 9,   wght 500, uppercase, +0.12em tracking
Numbers       JetBrains Mono, wght 500, tabular-nums, slashed-zero
Citations     JetBrains Mono, wght 400, 0.75em, raised baseline
```

A **drop cap** opens the streamed rationale paragraph — small editorial signal that the system is committing to a written answer, not spitting JSON.

### 8.3 Color & atmosphere

- Background is **not white.** Bone (`#F4EFE6`) with a subtle film-grain noise overlay (SVG turbulence, ~3% opacity) for paper texture.
- **Hairline rules** (1px, ink at 40% opacity) divide sections — no boxed cards with shadows.
- **No gradients on UI chrome.** Gradients reserved for one place: the confidence meter, where antique gold fades into ink along the bar.
- Charts use the same palette — oxidized green for upward bars, iron red for downward, ink for the price line, gold for moving averages. No default Recharts/TradingView blue.

### 8.4 Motion choreography

Three orchestrated moments, nothing else:

1. **Verdict reveal** — when `state.decision` lands, the verdict word (`BUY`/`HOLD`/`AVOID`) fades up from below the baseline (300ms, custom easing `[0.16, 1, 0.3, 1]`), then size %, then confidence meter fills left-to-right (600ms), then bull/bear columns stagger in (80ms apart). One cascade, then stillness.
2. **Rationale typing** — token stream renders with a single 2px ink caret that blinks only while idle between tokens. No per-character bounce.
3. **Citation popover** — footnote chip springs to a small ink-on-bone card (stiffness 300, damping 24), source URL underlined in gold on hover.

Activity strip is **deliberately undramatic**: each running node is a marginal line item that fades from 40% to 100% ink opacity when active, draws a hairline through itself on completion. Reads like a checklist being ticked, not a progress bar pulsing.

### 8.5 Layout principles

- **Two-column editorial spine** at ≥1024px: thread sidebar (narrow, 280px) | conversation column (max 760px, centered, generous left/right margins for footnotes). Activity strip lives in the **left margin** of the conversation column as a byline, not as a banner above.
- **Asymmetry** in the decision card: verdict + size in a wide left block, confidence meter alone in a narrow right block, bull/bear below as equal columns separated by a single vertical hairline.
- **Mobile** collapses to one column but preserves typography — body stays Fraunces, numbers stay mono, margin footnotes become inline expandables.

### 8.6 Anti-patterns (do not ship)

- shadcn default look (rounded-md, slate-900 on slate-50, Inter)
- Purple-to-pink gradients anywhere
- Emoji status icons (✅ ⚠️ 📈) — use the verdict mark and typographic conventions
- Avatars or chat-bubble tails on assistant turns — assistant output is editorial copy, not "a person talking"
- Toast notifications for routine events — use the activity strip
- More than two accent colors visible at once

---

## 9. File layout

```
frontend/
  index.html
  vite.config.ts
  package.json
  src/
    main.tsx
    App.tsx
    routes/
      Thread.tsx               # /t/:threadId — main conversation
      NewThread.tsx            # / — empty state + first-message input
    components/
      Sidebar.tsx
      Composer.tsx             # textarea + send
      Turn.tsx                 # discriminated union renderer
      DecisionCard/
        index.tsx
        Hero.tsx
        BullBear.tsx
        Risks.tsx
        Chart.tsx              # lightweight-charts wrapper
        EvidenceLedger.tsx
        AgentTimeline.tsx
      ActivityStrip.tsx
      CitationChip.tsx
      SettingsDrawer.tsx
    lib/
      langgraph.ts             # Client singleton + helpers
      nodeLabels.ts            # internal → user-facing labels
      streamReducer.ts         # SDK events → view state
      types.ts                 # mirrors plan.md §5 state schema
    store/
      app.ts                   # Zustand: active thread, constraints, prefs
    styles/
      globals.css              # CSS vars: --ink, --bone, --green, --red, --gold; grain SVG; type scale
      tokens.ts                # same tokens, TS export for Motion variants & chart configs
```

---

## 10. Implementation order

1. **Scaffold + design foundation**: Vite + TS + Tailwind + shadcn init, Biome, Playwright, Motion, env wiring. Load Fraunces + JetBrains Mono via `@fontsource-variable`. Override shadcn theme tokens (font, color, radius, shadow) with our CSS vars. Apply the grain background. Build a one-page **type & color specimen** route (`/_design`) to verify the system before any product UI. Then render a hardcoded decision card from a JSON fixture mirroring `plan.md` §5 `state.decision` — this is the visual target the rest of the build must hit.
2. **SDK wiring**: `Client` singleton, `threads.create`, `runs.stream` against a trivial backend graph. Console-log every event; confirm modes.
3. **Thread routing + sidebar**: React Router, `/t/:id`, `localStorage` thread list, "+ new chat".
4. **Stream reducer + activity strip**: translate `updates` events through `nodeLabels` into the live strip.
5. **Decision card hydration**: subscribe to `values` events, render the card the moment `state.decision` lands. Token-stream the rationale via `messages`.
6. **Evidence ledger + citation chips**: connects bullets in bull/bear to source popovers.
7. **Price chart**: `lightweight-charts` panel with MA + RSI; data from `state.market_data`.
8. **Follow-up chips + force-refresh buttons**: wire to the supervisor's `force_refresh` / `needs_research` inputs.
9. **Settings drawer + constraint merging**: user defaults persisted, included in every run input.
10. **Compare variant**: side-by-side decision card for multi-ticker turns.
11. **E2E happy path** in Playwright: "Should I buy AAPL?" → activity strip → decision card → follow-up "more aggressive?" → size diff visible.
12. **Polish**: empty states, error toasts on stream failure, reconnect on transient disconnect, mobile layout pass.
