import { useEffect, useReducer, useRef } from "react";
import { client, ASSISTANT_ID } from "./langgraph";
import type { AgentState, BucketName } from "./types";

export type NodeStatus = "queued" | "running" | "done" | "skipped";

export interface NodeTrace {
  node: string;
  status: NodeStatus;
  startedAt?: number;
  endedAt?: number;
  durationMs?: number;
}

interface RunState {
  state: AgentState | null;
  // Ordered list of every known node we've planned/seen this run, with status.
  trace: NodeTrace[];
  streaming: boolean;
  streamedRationale: string;
  error: string | null;
  runStartedAt: number | null;
}

type Action =
  | { type: "start" }
  | { type: "stop" }
  | { type: "values"; values: Partial<AgentState> }
  | { type: "update"; node: string; delta: Partial<AgentState> }
  | { type: "rationale_token"; token: string }
  | { type: "rationale_complete"; text: string }
  | { type: "error"; message: string }
  | { type: "reset"; state: AgentState | null };

const DEFAULT_PIPELINE: string[] = [
  "supervisor",
  "market_data_lead",
  "fundamentals_lead",
  "news_sentiment_lead",
  "macro_lead",
  "competitors_lead",
  "insider_lead",
  "analyst",
  "critic",
  "portfolio_manager",
];

// Project the research plan (bucket names) onto the canonical pipeline node
// order, returning the trace seed with everything queued.
function seedTraceFromPlan(plan: BucketName[] | undefined): NodeTrace[] {
  const planNodes = new Set(["supervisor", "analyst", "critic", "portfolio_manager"]);
  if (plan && plan.length) {
    for (const b of plan) planNodes.add(`${b}_lead`);
  } else {
    // No plan known yet — assume every bucket runs.
    for (const n of DEFAULT_PIPELINE) planNodes.add(n);
  }
  return DEFAULT_PIPELINE.map((n) => ({
    node: n,
    status: planNodes.has(n) ? "queued" : "skipped",
  }));
}

function advanceTrace(trace: NodeTrace[], completedNode: string): NodeTrace[] {
  const now = Date.now();
  const idx = trace.findIndex((t) => t.node === completedNode);
  if (idx === -1) {
    // Unknown node — append at the end.
    return [...trace, { node: completedNode, status: "done", endedAt: now }];
  }
  // Mark completed; mark the next queued node as running (optimistic — updates
  // fires on completion, so by the time we see N done, N+1 is in flight).
  const next = trace.map((t, i) => {
    if (i === idx) {
      const startedAt = t.startedAt ?? t.endedAt ?? now - 600;
      return {
        ...t,
        status: "done" as const,
        endedAt: now,
        durationMs: now - startedAt,
      };
    }
    return t;
  });
  for (let i = idx + 1; i < next.length; i++) {
    if (next[i].status === "queued") {
      next[i] = { ...next[i], status: "running", startedAt: now };
      break;
    }
  }
  return next;
}

function reducer(s: RunState, a: Action): RunState {
  switch (a.type) {
    case "start":
      return {
        ...s,
        streaming: true,
        error: null,
        trace: seedTraceFromPlan(s.state?.research_plan),
        streamedRationale: "",
        runStartedAt: Date.now(),
      };
    case "stop": {
      // Any still-running node is implicitly done at this point.
      const closed = s.trace.map((t) =>
        t.status === "running"
          ? { ...t, status: "done" as const, endedAt: Date.now(), durationMs: Date.now() - (t.startedAt ?? Date.now()) }
          : t,
      );
      return { ...s, streaming: false, trace: closed };
    }
    case "values": {
      const merged = { ...(s.state ?? ({} as AgentState)), ...a.values } as AgentState;
      // If the plan just arrived and trace is empty (or only has placeholders),
      // re-seed using the plan.
      let trace = s.trace;
      if (a.values.research_plan && trace.every((t) => t.status === "queued" || t.status === "skipped")) {
        trace = seedTraceFromPlan(a.values.research_plan);
        // Mark supervisor as running optimistically — it's what produced the plan.
        const sup = trace.findIndex((t) => t.node === "supervisor");
        if (sup >= 0 && trace[sup].status === "queued") {
          trace[sup] = { ...trace[sup], status: "running", startedAt: Date.now() };
        }
      }
      return { ...s, state: merged, trace };
    }
    case "update": {
      const merged = { ...(s.state ?? ({} as AgentState)), ...a.delta };
      // First update of the run? Initialize trace if it's empty.
      const seed = s.trace.length === 0 ? seedTraceFromPlan(merged.research_plan) : s.trace;
      const advanced = advanceTrace(seed, a.node);
      return { ...s, state: merged as AgentState, trace: advanced };
    }
    case "rationale_token":
      return { ...s, streamedRationale: s.streamedRationale + a.token };
    case "rationale_complete":
      return { ...s, streamedRationale: a.text };
    case "error":
      return { ...s, error: a.message, streaming: false };
    case "reset":
      return {
        state: a.state,
        trace: [],
        streaming: false,
        streamedRationale: "",
        error: null,
        runStartedAt: null,
      };
  }
}

interface Options {
  threadId: string;
  initialInput?: Record<string, unknown>;
  initialState?: AgentState | null;
}

// Module-level tracker: which thread_ids we've already kicked off a stream
// for in this app lifetime. Survives React StrictMode remounts and Vite HMR.
// Without this, every remount fires a fresh POST /runs/stream → multiple
// concurrent runs on the same thread → events get routed to whichever run
// the server considers "current" while our iterator listens to a stale one.
const startedThreads = new Set<string>();

export function useRun({ threadId, initialInput, initialState }: Options) {
  const [s, dispatch] = useReducer(reducer, {
    state: initialState ?? null,
    trace: [],
    streaming: false,
    streamedRationale: "",
    error: null,
    runStartedAt: null,
  });
  const prevThreadRef = useRef<string>(threadId);

  // Reset state only when the user navigates to a different thread —
  // NOT on every remount or prop-change.
  useEffect(() => {
    if (prevThreadRef.current !== threadId) {
      prevThreadRef.current = threadId;
      dispatch({ type: "reset", state: initialState ?? null });
    }
  }, [threadId, initialState]);

  // Real backend stream — fires at most once per (threadId, JSON input).
  useEffect(() => {
    if (!initialInput) return;
    const key = `${threadId}::${JSON.stringify(initialInput)}`;
    if (startedThreads.has(key)) {
      if (import.meta.env.DEV) console.debug("[useRun] skip duplicate start", key);
      return;
    }
    startedThreads.add(key);

    let cancelled = false;
    (async () => {
      dispatch({ type: "start" });
      if (import.meta.env.DEV) console.debug("[useRun] starting stream", { threadId, ASSISTANT_ID, initialInput });
      try {
        const stream = client.runs.stream(threadId, ASSISTANT_ID, {
          input: initialInput,
          streamMode: ["updates", "messages", "values"],
        });
        for await (const ev of stream) {
          if (cancelled) break;
          handleEvent(ev as { event: string; data: unknown }, dispatch);
        }
        if (!cancelled) {
          if (import.meta.env.DEV) console.debug("[useRun] stream ended cleanly");
          dispatch({ type: "stop" });
        }
      } catch (err) {
        if (cancelled) return;
        const msg = err instanceof Error ? err.message : String(err);
        console.error("[useRun] stream error:", err);
        dispatch({ type: "error", message: msg });
      }
    })();

    return () => {
      // Do NOT cancel on unmount — let the run keep streaming so a re-mount
      // (StrictMode) can pick up where it left off via state hydration.
      cancelled = false;
    };
  }, [threadId, initialInput]);

  const refreshBuckets = (buckets: BucketName[]) => {
    if (!s.state) return;
    const input = {
      query: `Refresh ${buckets.join(", ")} and update the recommendation.`,
      force_refresh: buckets,
    };
    void streamFollowup(threadId, input, dispatch);
  };

  const sendFollowup = (text: string) => {
    void streamFollowup(threadId, { query: text }, dispatch);
  };

  return {
    state: s.state,
    trace: s.trace,
    streaming: s.streaming,
    streamedRationale: s.streamedRationale,
    error: s.error,
    runStartedAt: s.runStartedAt,
    refreshBuckets,
    sendFollowup,
  };
}

async function streamFollowup(
  threadId: string,
  input: Record<string, unknown>,
  dispatch: React.Dispatch<Action>,
) {
  dispatch({ type: "start" });
  try {
    const stream = client.runs.stream(threadId, ASSISTANT_ID, {
      input,
      streamMode: ["updates", "messages", "values"],
    });
    for await (const ev of stream) {
      handleEvent(ev as { event: string; data: unknown }, dispatch);
    }
    dispatch({ type: "stop" });
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    dispatch({ type: "error", message: msg });
  }
}

// LangGraph SDK can namespace events for fan-out tasks: "updates|<task_id>",
// "values|<task_id>", "messages/partial|<task_id>", etc. Strip the suffix
// before dispatching.
function baseEvent(event: string): string {
  const bar = event.indexOf("|");
  return bar === -1 ? event : event.slice(0, bar);
}

function handleEvent(ev: { event: string; data: unknown }, dispatch: React.Dispatch<Action>) {
  const { event, data } = ev;
  const base = baseEvent(event);

  if (import.meta.env.DEV) {
    // Surface every event so anything we're not handling is visible at a glance.
    console.debug("[useRun] event", event, data);
  }

  if (base === "updates") {
    if (data && typeof data === "object") {
      for (const [node, delta] of Object.entries(data as Record<string, Partial<AgentState>>)) {
        dispatch({ type: "update", node, delta: (delta as Partial<AgentState>) ?? {} });
      }
    }
    return;
  }
  if (base === "values") {
    if (data && typeof data === "object") {
      dispatch({ type: "values", values: data as Partial<AgentState> });
    }
    return;
  }
  if (base === "messages/partial" || base === "messages/complete" || base === "messages") {
    if (Array.isArray(data) && data[0] && typeof data[0] === "object") {
      const msg = data[0] as { content?: string; type?: string };
      const meta = (data[1] as { langgraph_node?: string }) ?? {};
      if (meta.langgraph_node === "portfolio_manager" && typeof msg.content === "string") {
        if (base === "messages/complete") {
          dispatch({ type: "rationale_complete", text: msg.content });
        } else {
          dispatch({ type: "rationale_token", token: msg.content });
        }
      }
    }
    return;
  }
  if (base === "error") {
    const msg =
      data && typeof data === "object" && "message" in data
        ? String((data as { message: unknown }).message)
        : "Stream error";
    dispatch({ type: "error", message: msg });
    return;
  }
}
