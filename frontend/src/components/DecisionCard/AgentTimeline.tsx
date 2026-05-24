import type { AgentState, BucketName, BucketMeta } from "../../lib/types";
import { nodeLabel } from "../../lib/nodeLabels";

interface Props {
  state: AgentState;
  onRefresh?: (bucket: BucketName) => void;
}

const BUCKET_ORDER: BucketName[] = [
  "market_data",
  "fundamentals",
  "news_sentiment",
  "macro",
  "competitors",
  "insider",
];

export function AgentTimeline({ state, onRefresh }: Props) {
  const meta = state.bucket_meta ?? {};
  return (
    <div>
      <ul className="space-y-3">
        {BUCKET_ORDER.map((b) => {
          const m: BucketMeta | undefined = meta[b];
          const ran = !!m;
          return (
            <li key={b} className="grid grid-cols-[14rem_1fr_auto] items-center gap-4">
              <p className={`label !text-[0.7rem] ${ran ? "text-ink" : "text-ink-mute/60"}`}>
                {nodeLabel(`${b}_lead`, "short")}
              </p>
              <div className="flex items-center gap-3">
                {ran ? (
                  <>
                    <span
                      className="label !text-[0.6rem] px-1.5 py-0.5"
                      style={{
                        backgroundColor: m.cache === "hit" ? "var(--bone-raised)" : "transparent",
                        border: `1px solid var(--hairline)`,
                        color: m.cache === "hit" ? "var(--green)" : "var(--ink-soft)",
                      }}
                    >
                      {m.cache === "hit" ? "cache hit" : m.cache === "refreshed" ? "refreshed" : "fresh"}
                    </span>
                    <span className="num text-xs text-ink-mute">{m.duration_ms}ms</span>
                    <span className="num text-xs text-ink-mute">·</span>
                    <span className="num text-xs text-ink-mute">{m.source_count} sources</span>
                    <span className="num text-xs text-ink-mute">·</span>
                    <span className="num text-xs text-ink-mute">{relativeTime(m.as_of)}</span>
                  </>
                ) : (
                  <span className="label !text-[0.6rem] text-ink-mute/60">skipped this turn</span>
                )}
              </div>
              {ran && onRefresh && (
                <button
                  onClick={() => onRefresh(b)}
                  className="label !text-[0.6rem] underline decoration-hairline underline-offset-2 hover:text-ink hover:decoration-ink transition-colors duration-150 ease-hairline"
                  title="Force refresh this bucket on next turn"
                >
                  ↻ Refresh
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function relativeTime(iso: string): string {
  const now = Date.now();
  const t = new Date(iso).getTime();
  const diffMin = Math.round((now - t) / 60000);
  if (diffMin < 1) return "just now";
  if (diffMin < 60) return `${diffMin} min ago`;
  const diffH = Math.round(diffMin / 60);
  if (diffH < 24) return `${diffH}h ago`;
  const diffD = Math.round(diffH / 24);
  return `${diffD}d ago`;
}
