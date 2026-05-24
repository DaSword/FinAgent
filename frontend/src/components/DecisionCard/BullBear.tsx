import { motion } from "motion/react";
import { duration, easing } from "../../styles/tokens";
import { renderCitations } from "../../lib/citations";
import type { EvidenceItem } from "../../lib/types";

interface Props {
  bull: string[];
  bear: string[];
  evidence: EvidenceItem[];
  reveal?: boolean;
}

export function BullBear({ bull, bear, evidence, reveal = true }: Props) {
  return (
    <section className="mb-12">
      <div className="grid grid-cols-[1fr_1px_1fr] gap-x-8">
        <Column
          heading="Bull case"
          items={bull}
          evidence={evidence}
          accent="green"
          reveal={reveal}
          delayBase={duration.verdict + 0.6}
        />
        <div className="bg-hairline self-stretch" aria-hidden />
        <Column
          heading="Bear case"
          items={bear}
          evidence={evidence}
          accent="red"
          reveal={reveal}
          delayBase={duration.verdict + 0.68}
        />
      </div>
    </section>
  );
}

interface ColProps {
  heading: string;
  items: string[];
  evidence: EvidenceItem[];
  accent: "green" | "red";
  reveal: boolean;
  delayBase: number;
}

function Column({ heading, items, evidence, accent, reveal, delayBase }: ColProps) {
  const accentClass = accent === "green" ? "text-green" : "text-red";
  return (
    <div>
      <p className={`label mb-4 ${accentClass}`}>{heading}</p>
      <ul className="space-y-4">
        {items.map((it, i) => (
          <motion.li
            key={`${heading}-${i}`}
            className="body text-base text-ink-soft leading-relaxed grid grid-cols-[auto_1fr] gap-3"
            initial={reveal ? { opacity: 0, y: 8 } : false}
            animate={{ opacity: 1, y: 0 }}
            transition={{
              duration: 0.45,
              delay: reveal ? delayBase + i * duration.stagger : 0,
              ease: easing.ink,
            }}
          >
            <span className={`num text-xs ${accentClass} pt-1.5`}>{String(i + 1).padStart(2, "0")}</span>
            <span>{renderCitations(it, evidence)}</span>
          </motion.li>
        ))}
      </ul>
    </div>
  );
}
