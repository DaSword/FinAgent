import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { ThreadMeta, UserConstraints } from "../lib/types";

interface AppState {
  threads: ThreadMeta[];
  activeThreadId: string | null;
  constraints: UserConstraints;
  setActiveThread: (id: string | null) => void;
  upsertThread: (t: ThreadMeta) => void;
  removeThread: (id: string) => void;
  setConstraints: (c: Partial<UserConstraints>) => void;
}

const DEFAULT_CONSTRAINTS: UserConstraints = {
  risk_tolerance: "moderate",
  horizon_months: 12,
  max_position_pct: 5,
};

export const useApp = create<AppState>()(
  persist(
    (set) => ({
      threads: [],
      activeThreadId: null,
      constraints: DEFAULT_CONSTRAINTS,
      setActiveThread: (id) => set({ activeThreadId: id }),
      upsertThread: (t) =>
        set((s) => {
          const without = s.threads.filter((x) => x.thread_id !== t.thread_id);
          return { threads: [t, ...without] };
        }),
      removeThread: (id) =>
        set((s) => ({
          threads: s.threads.filter((t) => t.thread_id !== id),
          activeThreadId: s.activeThreadId === id ? null : s.activeThreadId,
        })),
      setConstraints: (c) =>
        set((s) => ({ constraints: { ...s.constraints, ...c } })),
    }),
    {
      name: "finagent-app",
      partialize: (s) => ({ threads: s.threads, constraints: s.constraints }),
    },
  ),
);
