import { Link, NavLink, useNavigate, useParams } from "react-router-dom";
import { useApp } from "../store/app";
import { useState } from "react";
import { SettingsDrawer } from "./SettingsDrawer";
import { deleteThread } from "../lib/runs";

function relTime(ts: number): string {
  const diffMin = Math.round((Date.now() - ts) / 60000);
  if (diffMin < 1) return "now";
  if (diffMin < 60) return `${diffMin}m`;
  const diffH = Math.round(diffMin / 60);
  if (diffH < 24) return `${diffH}h`;
  return `${Math.round(diffH / 24)}d`;
}

export function Sidebar() {
  const threads = useApp((s) => s.threads);
  const removeThread = useApp((s) => s.removeThread);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const navigate = useNavigate();
  const { threadId: activeThreadId } = useParams();

  const onDelete = async (id: string, e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (busy) return;
    setBusy(id);
    try {
      await deleteThread(id);
    } finally {
      removeThread(id);
      setBusy(null);
      if (id === activeThreadId) navigate("/");
    }
  };

  return (
    <aside className="w-[280px] shrink-0 border-r border-hairline bg-bone min-h-screen sticky top-0 flex flex-col">
      <div className="px-6 pt-8 pb-6">
        <Link to="/" className="block group">
          <p className="display text-3xl leading-none">Finagent</p>
          <p className="label mt-2 group-hover:text-ink">Research desk</p>
        </Link>
      </div>

      <hr className="hairline" />

      <div className="px-6 py-4">
        <Link
          to="/"
          className="label flex items-center gap-2 hover:text-ink transition-colors duration-150"
        >
          <span className="text-base">+</span> New briefing
        </Link>
      </div>

      <hr className="hairline" />

      <nav className="flex-1 overflow-y-auto px-2 py-4">
        {threads.length === 0 ? (
          <p className="body text-xs text-ink-mute px-4 italic">
            No briefings yet. Start by asking about a ticker.
          </p>
        ) : (
          <ul className="space-y-0.5">
            {threads.map((t) => (
              <li key={t.thread_id} className="group relative">
                <NavLink
                  to={`/t/${t.thread_id}`}
                  className={({ isActive }) =>
                    `flex items-baseline gap-2 px-4 py-2 pr-10 transition-colors duration-150 ${
                      isActive ? "bg-bone-raised text-ink" : "text-ink-soft hover:bg-bone-raised"
                    }`
                  }
                >
                  <span className="num text-xs w-12 shrink-0">{t.ticker ?? "—"}</span>
                  <span className="body text-sm flex-1 truncate">{t.title}</span>
                  <span className="num text-[0.65rem] text-ink-mute shrink-0">{relTime(t.updated_at)}</span>
                </NavLink>
                <button
                  onClick={(e) => onDelete(t.thread_id, e)}
                  disabled={busy === t.thread_id}
                  title={busy === t.thread_id ? "Stopping & deleting…" : "Stop run and delete this briefing"}
                  className="absolute right-2 top-1/2 -translate-y-1/2 w-6 h-6 flex items-center justify-center text-ink-mute opacity-0 group-hover:opacity-100 hover:text-red focus:opacity-100 focus:text-red transition-opacity duration-150 disabled:opacity-50 disabled:cursor-wait"
                  aria-label={`Delete ${t.title}`}
                >
                  {busy === t.thread_id ? (
                    <span className="num text-[0.6rem]">…</span>
                  ) : (
                    <DeleteGlyph />
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}
      </nav>

      <hr className="hairline" />

      <div className="px-6 py-4 flex items-center justify-between">
        <button
          onClick={() => setSettingsOpen(true)}
          className="label hover:text-ink transition-colors duration-150"
        >
          Defaults
        </button>
        <Link to="/_design" className="label !text-[0.6rem] text-ink-mute hover:text-ink">
          Specimen
        </Link>
      </div>

      <SettingsDrawer open={settingsOpen} onOpenChange={setSettingsOpen} />
    </aside>
  );
}

// Engraved-style trash can, drawn in hairlines to match the editorial register.
function DeleteGlyph() {
  return (
    <svg
      width="12"
      height="12"
      viewBox="0 0 12 12"
      fill="none"
      stroke="currentColor"
      strokeWidth="1"
      strokeLinecap="square"
      aria-hidden
    >
      {/* handle */}
      <line x1="4.5" y1="2" x2="7.5" y2="2" />
      {/* lid */}
      <line x1="1.5" y1="3.5" x2="10.5" y2="3.5" />
      {/* body — slightly tapered to feel drawn, not iconographic */}
      <path d="M 2.75 4 L 3.25 10.75 L 8.75 10.75 L 9.25 4" />
      {/* interior staves */}
      <line x1="5" y1="5.5" x2="5" y2="9.75" />
      <line x1="7" y1="5.5" x2="7" y2="9.75" />
    </svg>
  );
}
