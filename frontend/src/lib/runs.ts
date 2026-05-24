import { client } from "./langgraph";
import type { UserConstraints } from "./types";

// Heuristic ticker extraction: first 1-5 char uppercase token, $-prefixed, or "ticker AAPL" mention.
// Backend supervisor does the canonical parse; this is purely to label the sidebar entry.
export function guessTicker(text: string): string | undefined {
  const dollar = text.match(/\$([A-Z]{1,5})\b/);
  if (dollar) return dollar[1];
  const upper = text.match(/\b([A-Z]{2,5})\b/);
  if (upper) return upper[1];
  return undefined;
}

export function titleFromQuery(text: string): string {
  const t = text.trim().replace(/\s+/g, " ");
  return t.length > 60 ? t.slice(0, 57) + "…" : t;
}

export interface StartThreadResult {
  thread_id: string;
  ticker?: string;
  title: string;
}

// Creates a new LangGraph thread on the server. Errors propagate to the caller
// so the UI can show a clear "cannot reach the desk" state.
export async function startThread(
  query: string,
  _constraints: UserConstraints,
): Promise<StartThreadResult> {
  const ticker = guessTicker(query);
  const title = titleFromQuery(query);
  const thread = await client.threads.create();
  return { thread_id: thread.thread_id, ticker, title };
}

// Stops any active runs on the thread, then deletes the thread server-side.
// Local store removal is the caller's responsibility. Server errors are
// swallowed so the local UI can always proceed with the removal — useful
// for cleaning up stale thread ids that no longer exist on the server.
export async function deleteThread(threadId: string): Promise<void> {
  try {
    const runs = await client.runs.list(threadId);
    await Promise.all(
      runs
        .filter((r) => r.status === "pending" || r.status === "running")
        .map((r) =>
          client.runs.cancel(threadId, r.run_id, false, "interrupt").catch(() => undefined),
        ),
    );
    await client.threads.delete(threadId);
  } catch (err) {
    console.warn("[threads] server-side delete failed:", err);
  }
}
