import * as Popover from "@radix-ui/react-popover";
import { motion } from "motion/react";

interface Props {
  n: number;
  source: string;
  claim?: string;
  confidence?: number;
}

export function CitationChip({ n, source, claim, confidence }: Props) {
  return (
    <Popover.Root>
      <Popover.Trigger asChild>
        <button className="cite" aria-label={`Citation ${n}`}>
          [{n}]
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          asChild
          side="top"
          sideOffset={6}
          collisionPadding={16}
        >
          <motion.div
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ type: "spring", stiffness: 300, damping: 24 }}
            className="bg-bone border border-hairline px-4 py-3 max-w-sm shadow-[0_4px_24px_-12px_rgba(26,24,20,0.25)]"
          >
            <p className="label mb-2">Source {String(n).padStart(2, "0")}</p>
            {claim && (
              <p className="body text-sm mb-2 leading-snug">{claim}</p>
            )}
            <a
              href={source}
              target="_blank"
              rel="noopener noreferrer"
              className="num text-xs text-gold underline decoration-gold underline-offset-2 break-all hover:text-ink"
            >
              {prettyHost(source)}
            </a>
            {typeof confidence === "number" && (
              <div className="mt-3 flex items-center gap-2">
                <span className="label">Confidence</span>
                <span className="num text-xs">{(confidence * 100).toFixed(0)}%</span>
              </div>
            )}
            <Popover.Arrow fill="var(--bone)" stroke="var(--hairline)" />
          </motion.div>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

function prettyHost(url: string): string {
  try {
    const u = new URL(url);
    return u.hostname.replace(/^www\./, "") + u.pathname.replace(/\/$/, "");
  } catch {
    return url;
  }
}
