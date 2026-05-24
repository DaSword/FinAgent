import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Sidebar } from "../components/Sidebar";
import { Composer } from "../components/Composer";
import { useApp } from "../store/app";
import { startThread } from "../lib/runs";

const SUGGESTIONS = [
  "Should I buy AAPL given recent weakness?",
  "How does NVDA's valuation look against its growth?",
  "Walk me through TSLA's risks at current levels.",
  "Compare MSFT and GOOGL on cloud margins.",
];

export function NewThread() {
  const navigate = useNavigate();
  const upsertThread = useApp((s) => s.upsertThread);
  const constraints = useApp((s) => s.constraints);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const begin = async (text: string) => {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const { thread_id, ticker, title } = await startThread(text, constraints);
      upsertThread({
        thread_id,
        ticker,
        title,
        updated_at: Date.now(),
      });
      navigate(`/t/${thread_id}`, { state: { initialQuery: text } });
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      console.error("[new-thread] failed to start thread:", err);
      setError(msg);
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 flex flex-col">
        <div className="flex-1 flex flex-col justify-center px-12 py-16 max-w-[760px] mx-auto w-full">
          <p className="label mb-4">An editorial briefing on any public company.</p>
          <h1 className="display text-7xl leading-[0.95] mb-6">
            Ask <em className="text-ink-mute">about</em> a ticker.
          </h1>
          <p className="deck text-2xl text-ink-soft mb-12 max-w-xl">
            The desk will pull filings, news, technicals, and peer context, then return a sourced
            recommendation you can audit claim-by-claim.
          </p>

          {error && (
            <div className="border border-red px-4 py-3 mb-8 max-w-xl">
              <p className="label text-red mb-1">Cannot reach the desk</p>
              <p className="body text-sm text-ink-soft">{error}</p>
              <p className="body text-xs text-ink-mute mt-2 italic">
                Start <code className="num">langgraph dev</code> from the project root, then retry.
              </p>
            </div>
          )}

          <div className="space-y-2 mb-12">
            <p className="label mb-3">Or try</p>
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                onClick={() => begin(s)}
                disabled={busy}
                className="block text-left body text-base text-ink-soft hover:text-ink py-1.5 border-b border-hairline hover:border-ink w-full transition-colors duration-150 ease-hairline italic disabled:opacity-50 disabled:cursor-wait"
              >
                {s}
              </button>
            ))}
          </div>
        </div>
        <Composer
          onSubmit={begin}
          autoFocus
          placeholder="What would you like the desk to look into?"
          disabled={busy}
        />
      </main>
    </div>
  );
}
