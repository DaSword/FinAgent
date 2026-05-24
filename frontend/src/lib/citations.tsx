import { Fragment, type ReactNode } from "react";
import { CitationChip } from "../components/CitationChip";
import type { EvidenceItem } from "./types";

// Parses inline citation markers like "[[3]]" in text and replaces them
// with a CitationChip referencing evidence[index - 1].
//
// Backend convention: every bullet/claim that wants a footnote ends with
// "[[n]]" where n is a 1-indexed pointer into the evidence ledger.
export function renderCitations(text: string, evidence: EvidenceItem[]): ReactNode[] {
  const parts: ReactNode[] = [];
  const re = /\[\[(\d+)\]\]/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let key = 0;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) {
      parts.push(<Fragment key={key++}>{text.slice(last, m.index)}</Fragment>);
    }
    const n = Number(m[1]);
    const ev = evidence[n - 1];
    if (ev) {
      parts.push(
        <CitationChip
          key={key++}
          n={n}
          source={ev.source}
          claim={ev.claim}
          confidence={ev.confidence}
        />,
      );
    } else {
      parts.push(<Fragment key={key++}>[{n}]</Fragment>);
    }
    last = re.lastIndex;
  }
  if (last < text.length) {
    parts.push(<Fragment key={key++}>{text.slice(last)}</Fragment>);
  }
  return parts;
}
