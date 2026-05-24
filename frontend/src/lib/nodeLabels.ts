// Single source of truth for translating internal LangGraph node names
// into user-facing prose. Never leak raw node names to the UI.
//
// Keys mirror the node names in plan.md §3.

const LABELS: Record<string, { running: string; done: string; short: string }> = {
  supervisor: {
    running: "Planning research…",
    done: "Research plan set",
    short: "Plan",
  },
  market_data_lead: {
    running: "Pulling price & technicals…",
    done: "Price & technicals",
    short: "Market",
  },
  fundamentals_lead: {
    running: "Reading filings & financials…",
    done: "Filings & financials",
    short: "Fundamentals",
  },
  news_sentiment_lead: {
    running: "Scanning news & sentiment…",
    done: "News & sentiment",
    short: "News",
  },
  macro_lead: {
    running: "Checking macro backdrop…",
    done: "Macro backdrop",
    short: "Macro",
  },
  competitors_lead: {
    running: "Mapping competitors…",
    done: "Competitors",
    short: "Peers",
  },
  insider_lead: {
    running: "Reviewing insider activity…",
    done: "Insider activity",
    short: "Insider",
  },
  analyst: {
    running: "Building the case…",
    done: "Case built",
    short: "Analyst",
  },
  critic: {
    running: "Stress-testing the conclusion…",
    done: "Critique complete",
    short: "Critic",
  },
  portfolio_manager: {
    running: "Sizing the position…",
    done: "Position sized",
    short: "Sizing",
  },
};

export function nodeLabel(node: string, mode: "running" | "done" | "short" = "running"): string {
  const entry = LABELS[node];
  if (entry) return entry[mode];
  // Strip _lead suffix as a fallback so it reads less internal.
  return node.replace(/_lead$/, "").replace(/_/g, " ");
}

export function knownNodes(): string[] {
  return Object.keys(LABELS);
}
