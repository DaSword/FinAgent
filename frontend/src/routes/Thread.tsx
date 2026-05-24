import { useEffect, useMemo, useState } from "react";
import { useLocation, useParams } from "react-router-dom";
import { Sidebar } from "../components/Sidebar";
import { Composer } from "../components/Composer";
import { DecisionCard } from "../components/DecisionCard";
import { LiveActivity } from "../components/LiveActivity";
import { useRun } from "../lib/useRun";
import { useApp } from "../store/app";
import type { AgentState, BucketName, Turn } from "../lib/types";

interface LocationState {
  initialQuery?: string;
}

export function Thread() {
  const { threadId = "" } = useParams();
  const location = useLocation();
  const initialQuery = (location.state as LocationState | null)?.initialQuery;
  const constraints = useApp((s) => s.constraints);
  const upsertThread = useApp((s) => s.upsertThread);

  const [pendingInput] = useState(() =>
    initialQuery
      ? {
          query: initialQuery,
          user_constraints: constraints,
        }
      : undefined,
  );

  const {
    state,
    trace,
    streaming,
    streamedRationale,
    error,
    runStartedAt,
    refreshBuckets,
    sendFollowup,
  } = useRun({
    threadId,
    initialInput: pendingInput,
    initialState: null,
  });

  const turns: Turn[] = useMemo(() => {
    const out: Turn[] = [];
    if (initialQuery) {
      out.push({ type: "user_message", id: `u-${threadId}-0`, ts: Date.now(), text: initialQuery });
    }
    return out;
  }, [initialQuery, threadId]);

  // Decision card rendered separately from turns so we can place LiveActivity
  // between the user message and the (possibly not-yet-arrived) decision.
  const decisionState: AgentState | null = state?.decision
    ? streamedRationale && state.decision
      ? ({ ...state, decision: { ...state.decision, rationale: streamedRationale } } as AgentState)
      : state
    : null;

  useEffect(() => {
    if (!state) return;
    upsertThread({
      thread_id: threadId,
      ticker: state.ticker,
      title: state.query || "Briefing",
      updated_at: Date.now(),
    });
  }, [state, threadId, upsertThread]);

  const onRefreshBucket = (b: BucketName) => refreshBuckets([b]);

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 flex flex-col relative">
        <div className="flex-1 overflow-y-auto">
          <div className="max-w-[760px] mx-auto px-12 py-10">
            {error && (
              <div className="border border-red px-4 py-3 mb-8">
                <p className="label text-red mb-1">Stream error</p>
                <p className="body text-sm text-ink-soft">{error}</p>
                <p className="body text-xs text-ink-mute mt-2 italic">
                  Is <code className="num">langgraph dev</code> running on{" "}
                  <code className="num">
                    {import.meta.env.VITE_LANGGRAPH_URL ?? "127.0.0.1:2024"}
                  </code>
                  ?
                </p>
              </div>
            )}

            <div className="space-y-12">
              {turns.map((t) => (
                <TurnView key={t.id} turn={t} />
              ))}

              <LiveActivity
                trace={trace}
                streaming={streaming}
                runStartedAt={runStartedAt}
                hasDecision={!!decisionState}
              />

              {decisionState && (
                <DecisionCard
                  state={decisionState}
                  streaming={streaming}
                  reveal
                  onRefreshBucket={onRefreshBucket}
                  onFollowup={sendFollowup}
                />
              )}

              {!decisionState && !streaming && trace.length === 0 && (
                <p className="deck text-xl text-ink-mute italic mt-24">
                  Waiting on the desk…
                </p>
              )}
            </div>
          </div>
        </div>
        <Composer
          onSubmit={sendFollowup}
          placeholder="Ask a follow-up…"
          disabled={streaming}
        />
      </main>
    </div>
  );
}

function TurnView({ turn }: { turn: Turn }) {
  if (turn.type === "user_message") {
    return (
      <section>
        <p className="label mb-2">You asked</p>
        <p className="display text-3xl italic text-ink-soft max-w-2xl leading-snug">
          “{turn.text}”
        </p>
      </section>
    );
  }
  if (turn.type === "clarifying_reply") {
    return (
      <section>
        <p className="body text-base text-ink-soft max-w-2xl">{turn.text}</p>
      </section>
    );
  }
  return null;
}
