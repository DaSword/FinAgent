import { motion } from "motion/react";
import { duration, easing } from "../../styles/tokens";
import { renderCitations } from "../../lib/citations";
import type { EvidenceItem } from "../../lib/types";

interface Props {
  text: string;
  evidence: EvidenceItem[];
  streaming?: boolean;
  reveal?: boolean;
}

export function Rationale({ text, evidence, streaming = false, reveal = true }: Props) {
  return (
    <motion.section
      className="mb-10 max-w-2xl"
      initial={reveal ? { opacity: 0, y: 10 } : false}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay: duration.verdict + 0.35, ease: easing.ink }}
    >
      <p className={`dropcap body text-lg leading-relaxed ${streaming ? "caret" : ""}`}>
        {renderCitations(text, evidence)}
      </p>
    </motion.section>
  );
}
