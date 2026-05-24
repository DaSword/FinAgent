import * as Dialog from "@radix-ui/react-dialog";
import { motion } from "motion/react";
import { useApp } from "../store/app";
import type { RiskTolerance } from "../lib/types";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

const RISK_OPTIONS: RiskTolerance[] = ["conservative", "moderate", "aggressive"];

export function SettingsDrawer({ open, onOpenChange }: Props) {
  const constraints = useApp((s) => s.constraints);
  const setConstraints = useApp((s) => s.setConstraints);

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-ink/30 backdrop-blur-[1px] z-40" />
        <Dialog.Content asChild>
          <motion.div
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 320, damping: 32 }}
            className="fixed right-0 top-0 bottom-0 w-[420px] bg-bone border-l border-hairline z-50 px-10 py-12 overflow-y-auto"
          >
            <Dialog.Title asChild>
              <h2 className="display text-4xl mb-2">Defaults.</h2>
            </Dialog.Title>
            <Dialog.Description asChild>
              <p className="deck text-base mb-10">
                The constraints applied to every briefing, unless overridden in your query.
              </p>
            </Dialog.Description>

            <div className="space-y-10">
              <Field label="Risk tolerance">
                <div className="flex gap-2">
                  {RISK_OPTIONS.map((r) => (
                    <button
                      key={r}
                      onClick={() => setConstraints({ risk_tolerance: r })}
                      className={`flex-1 label !text-[0.65rem] py-2 border transition-colors duration-150 ${
                        constraints.risk_tolerance === r
                          ? "border-ink bg-ink text-bone"
                          : "border-hairline hover:border-ink-soft"
                      }`}
                    >
                      {r}
                    </button>
                  ))}
                </div>
              </Field>

              <Field label={`Horizon · ${constraints.horizon_months} months`}>
                <input
                  type="range"
                  min={1}
                  max={60}
                  value={constraints.horizon_months}
                  onChange={(e) =>
                    setConstraints({ horizon_months: Number(e.target.value) })
                  }
                  className="w-full accent-ink"
                />
                <div className="flex justify-between mt-2 num text-[0.65rem] text-ink-mute">
                  <span>1m</span>
                  <span>1y</span>
                  <span>3y</span>
                  <span>5y</span>
                </div>
              </Field>

              <Field label={`Max position · ${constraints.max_position_pct}%`}>
                <input
                  type="range"
                  min={1}
                  max={25}
                  step={0.5}
                  value={constraints.max_position_pct}
                  onChange={(e) =>
                    setConstraints({ max_position_pct: Number(e.target.value) })
                  }
                  className="w-full accent-ink"
                />
                <div className="flex justify-between mt-2 num text-[0.65rem] text-ink-mute">
                  <span>1%</span>
                  <span>10%</span>
                  <span>25%</span>
                </div>
              </Field>
            </div>

            <hr className="hairline my-12" />

            <p className="body text-xs text-ink-mute italic">
              You can override these on any single query — e.g. "I'm aggressive with a 15% max here." The
              supervisor merges the override on top of these defaults for that turn only.
            </p>

            <div className="mt-8">
              <Dialog.Close asChild>
                <button className="label hover:text-ink">Close ↗</button>
              </Dialog.Close>
            </div>
          </motion.div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="label mb-3">{label}</p>
      {children}
    </div>
  );
}
