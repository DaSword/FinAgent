import { useState } from "react";
import type { AgentState, BucketName } from "../../lib/types";
import { Hero } from "./Hero";
import { Rationale } from "./Rationale";
import { Risks } from "./Risks";
import { BullBear } from "./BullBear";
import { Chart } from "./Chart";
import { EvidenceLedger } from "./EvidenceLedger";
import { AgentTimeline } from "./AgentTimeline";

interface Props {
  state: AgentState;
  streaming?: boolean;
  reveal?: boolean;
  onRefreshBucket?: (bucket: BucketName) => void;
  onFollowup?: (text: string) => void;
}

export function DecisionCard({
  state,
  streaming = false,
  reveal = true,
  onRefreshBucket,
  onFollowup,
}: Props) {
  const [openMethod, setOpenMethod] = useState(false);
  const d = state.decision;
  if (!d) return null;

  const followups: Array<{ label: string; text: string }> = [
    { label: "Refresh news", text: "Any news today?" },
    { label: "More aggressive", text: "What if I'm aggressive with a 10% max position?" },
    { label: "Compare to peer", text: "How does this compare to its biggest competitor?" },
    { label: "Explain the bears", text: "Explain the bear case in more depth." },
  ];

  return (
    <article className="py-4">
      <Hero state={state} reveal={reveal} />

      <hr className="hairline mb-8" />

      <Rationale
        text={d.rationale}
        evidence={d.report.evidence}
        streaming={streaming}
        reveal={reveal}
      />

      <Risks risks={d.key_risks} reveal={reveal} />

      <hr className="hairline mb-10" />

      <BullBear
        bull={d.report.bull_case}
        bear={d.report.bear_case}
        evidence={d.report.evidence}
        reveal={reveal}
      />

      {state.market_data && (
        <>
          <hr className="hairline mb-10" />
          <Chart data={state.market_data} />
        </>
      )}

      {/* Follow-up chips */}
      {onFollowup && (
        <section className="mb-12">
          <p className="label mb-4">Continue the briefing</p>
          <div className="flex flex-wrap gap-2">
            {followups.map((f) => (
              <button
                key={f.label}
                onClick={() => onFollowup(f.text)}
                className="label !text-[0.7rem] px-3 py-2 border border-hairline hover:border-ink hover:bg-bone-raised transition-colors duration-150 ease-hairline"
              >
                {f.label} ↗
              </button>
            ))}
          </div>
        </section>
      )}

      {/* Collapsible "How we got here" */}
      <section>
        <hr className="hairline mb-6" />
        <button
          onClick={() => setOpenMethod(!openMethod)}
          className="label flex items-center gap-3 hover:text-ink transition-colors duration-150"
        >
          <span>{openMethod ? "▾" : "▸"}</span>
          How we got here
        </button>
        {openMethod && (
          <div className="mt-8 space-y-12">
            <div>
              <p className="label mb-4">Agent timeline</p>
              <AgentTimeline state={state} onRefresh={onRefreshBucket} />
            </div>
            <div>
              <p className="label mb-4">Evidence ledger</p>
              <EvidenceLedger evidence={d.report.evidence} />
            </div>
          </div>
        )}
      </section>
    </article>
  );
}
