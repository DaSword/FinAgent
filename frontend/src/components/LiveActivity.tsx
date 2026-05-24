import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { nodeLabel } from "../lib/nodeLabels";
import type { NodeTrace } from "../lib/useRun";

interface Props {
  trace: NodeTrace[];
  streaming: boolean;
  runStartedAt: number | null;
  hasDecision: boolean;
}

// Primary surface for showing what the graph is doing. Sits in the main
// conversation column, not the margin. While streaming, fully expanded.
// After the decision lands, collapses to a single-line summary with a
// click-to-expand affordance.
export function LiveActivity({ trace, streaming, runStartedAt, hasDecision }: Props) {
  const [forceExpanded, setForceExpanded] = useState(false);
  const expanded = streaming || !hasDecision || forceExpanded;

  if (trace.length === 0 && !streaming) return null;

  const planned = trace.filter((t) => t.status !== "skipped");
  const done = planned.filter((t) => t.status === "done").length;
  const running = planned.find((t) => t.status === "running");
  const total = planned.length;

  return (
    <motion.section
      layout
      transition={{ layout: { duration: 0.45, ease: [0.16, 1, 0.3, 1] } }}
      className="mb-12 border-l-2 border-ink pl-6"
    >
      <header className="flex items-baseline justify-between mb-4">
        <div>
          <p className="label">
            {streaming ? "The desk is working" : hasDecision ? "Desk activity" : "Briefing prepared"}
          </p>
          {!expanded && (
            <p className="deck text-base mt-1 italic text-ink-soft">
              {done} of {total} steps complete · click to review the path
            </p>
          )}
        </div>
        <div className="flex items-center gap-4">
          <ElapsedClock runStartedAt={runStartedAt} streaming={streaming} />
          {hasDecision && !streaming && (
            <button
              onClick={() => setForceExpanded(!forceExpanded)}
              className="label hover:text-ink transition-colors"
            >
              {forceExpanded ? "Collapse ▴" : "Expand ▾"}
            </button>
          )}
        </div>
      </header>

      <AnimatePresence initial={false}>
        {expanded && (
          <motion.ol
            key="trace-list"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
            className="space-y-1 overflow-hidden"
          >
            {trace.map((t) => (
              <TraceRow key={t.node} trace={t} />
            ))}
          </motion.ol>
        )}
      </AnimatePresence>

      {streaming && running && expanded && (
        <p className="mt-4 body text-sm italic text-ink-soft max-w-md">
          {nodeLabel(running.node, "running")}
        </p>
      )}
    </motion.section>
  );
}

function TraceRow({ trace }: { trace: NodeTrace }) {
  const { node, status, durationMs } = trace;
  const label = nodeLabel(node, status === "done" ? "done" : "running");

  const indicator =
    status === "done" ? (
      <span className="inline-block w-3 h-3 relative" aria-hidden>
        <span className="absolute inset-0 border border-ink" />
        <span className="absolute inset-[3px] bg-ink" />
      </span>
    ) : status === "running" ? (
      <span className="inline-block w-3 h-3 relative" aria-hidden>
        <span className="absolute inset-0 border border-ink animate-pulse" />
        <motion.span
          className="absolute inset-[3px] bg-gold"
          animate={{ opacity: [0.35, 1, 0.35] }}
          transition={{ duration: 1.2, repeat: Infinity, ease: "easeInOut" }}
        />
      </span>
    ) : status === "queued" ? (
      <span className="inline-block w-3 h-3 border border-hairline" aria-hidden />
    ) : (
      <span className="inline-block w-3 h-3 relative" aria-hidden>
        <span className="absolute inset-0 border border-dashed border-hairline" />
      </span>
    );

  const labelColor =
    status === "done"
      ? "text-ink"
      : status === "running"
        ? "text-ink"
        : status === "queued"
          ? "text-ink-mute"
          : "text-ink-mute/60";

  return (
    <motion.li
      layout
      className="grid grid-cols-[1.5rem_1fr_auto] gap-3 items-center py-1"
    >
      {indicator}
      <span className={`body text-sm ${labelColor} ${status === "skipped" ? "italic line-through decoration-hairline" : ""}`}>
        {label}
      </span>
      <span className="num text-[0.65rem] text-ink-mute tabular-nums">
        {status === "done" && durationMs !== undefined ? `${(durationMs / 1000).toFixed(1)}s` : ""}
        {status === "running" ? "—" : ""}
        {status === "queued" ? "queued" : ""}
        {status === "skipped" ? "skipped" : ""}
      </span>
    </motion.li>
  );
}

function ElapsedClock({ runStartedAt, streaming }: { runStartedAt: number | null; streaming: boolean }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (!streaming) return;
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, [streaming]);
  if (!runStartedAt) return null;
  const elapsed = (now - runStartedAt) / 1000;
  return (
    <span className="num text-xs text-ink-mute tabular-nums">
      {elapsed.toFixed(1)}s
    </span>
  );
}
