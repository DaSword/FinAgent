// Mirrors plan.md §5 — the LangGraph state schema.
// Kept loose where the backend hasn't materialized yet; tightened as buckets land.

export type Intent = "buy" | "hold" | "sell" | "explain" | "compare";
export type Action = "BUY" | "HOLD" | "AVOID";
export type RiskTolerance = "conservative" | "moderate" | "aggressive";

export type BucketName =
  | "market_data"
  | "fundamentals"
  | "news_sentiment"
  | "macro"
  | "competitors"
  | "insider";

export interface UserConstraints {
  risk_tolerance: RiskTolerance;
  horizon_months: number;
  max_position_pct: number;
}

export interface EvidenceItem {
  claim: string;
  source: string;       // URL — every claim must be anchored
  confidence: number;   // 0–1
  bucket?: BucketName;
}

export interface PricePoint {
  time: string;         // ISO date
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number;
}

export interface Technical {
  label: string;        // e.g. "RSI(14)"
  value: number;
  interpretation?: string;
}

export interface MarketData {
  ticker: string;
  price: number;
  change_pct: number;
  history: PricePoint[];
  ma20?: number[];
  ma50?: number[];
  rsi14?: number;
  technicals?: Technical[];
  as_of: string;        // ISO timestamp for "as of X min ago" badge
}

export interface BucketMeta {
  as_of: string;
  cache: "hit" | "miss" | "refreshed";
  duration_ms?: number;
  source_count?: number;
}

export interface Decision {
  action: Action;
  size_pct: number;
  confidence: number;   // 0–1
  rationale: string;    // streamed token-by-token
  key_risks: string[];
  report: {
    summary: string;
    bull_case: string[];
    bear_case: string[];
    evidence: EvidenceItem[];
  };
}

export interface AgentState {
  // Inputs
  query: string;
  ticker: string;
  intent: Intent;
  user_constraints: UserConstraints;

  // Plan & loop
  research_plan: BucketName[];
  iteration: number;
  needs_research?: Partial<Record<BucketName, string[]>>;
  force_refresh?: BucketName[];

  // Buckets — kept generic where the schema isn't pinned yet
  market_data?: MarketData;
  fundamentals?: Record<string, unknown>;
  news_sentiment?: Record<string, unknown>;
  macro?: Record<string, unknown>;
  competitors?: Record<string, unknown>;
  insider?: Record<string, unknown>;

  bucket_meta?: Partial<Record<BucketName, BucketMeta>>;

  // Synthesis
  bull_case?: string[];
  bear_case?: string[];
  evidence?: EvidenceItem[];

  // Validation
  critique?: string;
  gaps?: Array<{ bucket: BucketName; questions: string[] }>;
  critic_passed?: boolean;

  // Decision
  decision?: Decision;
}

// --- UI-only types ---

export type TurnType = "user_message" | "decision_card" | "clarifying_reply" | "activity";

export interface UserTurn {
  type: "user_message";
  id: string;
  ts: number;
  text: string;
}

export interface DecisionTurn {
  type: "decision_card";
  id: string;
  ts: number;
  state: AgentState;
  isLatest: boolean;
}

export interface ClarifyingTurn {
  type: "clarifying_reply";
  id: string;
  ts: number;
  text: string;
}

export type Turn = UserTurn | DecisionTurn | ClarifyingTurn;

export interface ActivityEvent {
  node: string;         // internal node name; map via nodeLabels
  status: "running" | "done" | "skipped";
  detail?: string;
  ts: number;
}

export interface ThreadMeta {
  thread_id: string;
  title: string;
  ticker?: string;
  updated_at: number;
}
