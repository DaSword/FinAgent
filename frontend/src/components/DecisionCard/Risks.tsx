import { motion } from "motion/react";
import { duration, easing } from "../../styles/tokens";

interface Props {
  risks: string[];
  reveal?: boolean;
}

export function Risks({ risks, reveal = true }: Props) {
  return (
    <section className="mb-10">
      <p className="label mb-3 text-red">Key risks</p>
      <ul className="space-y-2 max-w-2xl">
        {risks.map((r, i) => (
          <motion.li
            key={r}
            className="flex gap-3 body text-base text-ink-soft"
            initial={reveal ? { opacity: 0, x: -4 } : false}
            animate={{ opacity: 1, x: 0 }}
            transition={{
              duration: 0.35,
              delay: reveal ? duration.verdict + 0.5 + i * duration.stagger : 0,
              ease: easing.ink,
            }}
          >
            <span className="num text-red text-sm pt-1">{String(i + 1).padStart(2, "0")}</span>
            <span>{r}</span>
          </motion.li>
        ))}
      </ul>
    </section>
  );
}
