import { motion } from "motion/react";
import type { AgentState } from "../../lib/types";
import { duration, easing } from "../../styles/tokens";
import { VerdictMark } from "../VerdictMark";

interface Props {
  state: AgentState;
  reveal?: boolean;
}

export function Hero({ state, reveal = true }: Props) {
  const d = state.decision!;
  const md = state.market_data;
  const confidenceLabel = d.confidence < 0.4 ? "Low" : d.confidence < 0.7 ? "Moderate" : "High";

  return (
    <header className="mb-8">
      <div className="flex items-baseline justify-between mb-2">
        <p className="label">
          {state.ticker} · Briefing · {new Date().toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}
        </p>
        {md && (
          <p className="num text-sm text-ink-mute">
            ${md.price.toFixed(2)}{" "}
            <span className={md.change_pct >= 0 ? "text-green" : "text-red"}>
              {md.change_pct >= 0 ? "+" : ""}
              {md.change_pct.toFixed(2)}%
            </span>
          </p>
        )}
      </div>

      {/* Asymmetric grid — verdict + size on left, confidence narrow on right */}
      <div className="grid grid-cols-[1fr_220px] gap-8 items-start">
        {/* Left: verdict word + size */}
        <div>
          <motion.h1
            className="display text-[8rem] leading-none"
            initial={reveal ? { opacity: 0, y: 24 } : false}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: duration.verdict, ease: easing.ink }}
            style={{
              color: d.action === "BUY" ? "var(--green)" : d.action === "AVOID" ? "var(--red)" : "var(--ink)",
            }}
          >
            {d.action}
          </motion.h1>
          <motion.div
            className="flex items-baseline gap-6 mt-2"
            initial={reveal ? { opacity: 0, y: 12 } : false}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: duration.size, delay: duration.verdict * 0.8, ease: easing.ink }}
          >
            <div className="flex items-baseline gap-2">
              <span className="num text-5xl">{d.size_pct.toFixed(1)}</span>
              <span className="label">% position</span>
            </div>
            <span className="text-ink-mute">·</span>
            <p className="deck text-xl max-w-md">
              {d.report.summary}
            </p>
          </motion.div>
        </div>

        {/* Right: verdict mark + confidence meter */}
        <motion.div
          className="flex flex-col items-end gap-4"
          initial={reveal ? { opacity: 0 } : false}
          animate={{ opacity: 1 }}
          transition={{ duration: duration.confidence, delay: duration.verdict + 0.15 }}
        >
          <VerdictMark action={d.action} size={96} />
          <div className="w-full">
            <div className="flex items-baseline justify-between mb-1.5">
              <span className="label">Confidence</span>
              <span className="num text-xs text-ink-mute">{(d.confidence * 100).toFixed(0)}%</span>
            </div>
            <div className="relative h-[2px] bg-hairline">
              <motion.div
                className="absolute inset-y-0 left-0"
                style={{
                  background: "linear-gradient(90deg, var(--gold) 0%, var(--ink) 100%)",
                }}
                initial={reveal ? { width: 0 } : { width: `${d.confidence * 100}%` }}
                animate={{ width: `${d.confidence * 100}%` }}
                transition={{ duration: duration.confidence, delay: duration.verdict + 0.2, ease: easing.ink }}
              />
            </div>
            <p className="label mt-1.5 text-right">{confidenceLabel}</p>
          </div>
        </motion.div>
      </div>
    </header>
  );
}
