import { useState } from "react";
import { nodeLabel } from "../../lib/nodeLabels";
import type { EvidenceItem } from "../../lib/types";

interface Props {
  evidence: EvidenceItem[];
}

type SortKey = "n" | "confidence" | "bucket";

export function EvidenceLedger({ evidence }: Props) {
  const [sortKey, setSortKey] = useState<SortKey>("n");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");

  const rows = evidence
    .map((e, i) => ({ ...e, n: i + 1 }))
    .sort((a, b) => {
      let cmp = 0;
      if (sortKey === "n") cmp = a.n - b.n;
      if (sortKey === "confidence") cmp = a.confidence - b.confidence;
      if (sortKey === "bucket") cmp = (a.bucket ?? "").localeCompare(b.bucket ?? "");
      return sortDir === "asc" ? cmp : -cmp;
    });

  const flip = (k: SortKey) => {
    if (sortKey === k) setSortDir(sortDir === "asc" ? "desc" : "asc");
    else {
      setSortKey(k);
      setSortDir("asc");
    }
  };

  return (
    <div className="mt-2">
      <table className="w-full text-left">
        <thead>
          <tr className="border-b border-hairline">
            <Th onClick={() => flip("n")} active={sortKey === "n"} dir={sortDir} className="w-[3rem]">№</Th>
            <Th>Claim</Th>
            <Th onClick={() => flip("bucket")} active={sortKey === "bucket"} dir={sortDir} className="w-[10rem]">Bucket</Th>
            <Th onClick={() => flip("confidence")} active={sortKey === "confidence"} dir={sortDir} className="w-[8rem]">Confidence</Th>
            <Th className="w-[10rem]">Source</Th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.n} className="border-b border-hairline align-top">
              <td className="py-3 pr-3 num text-xs text-ink-mute">{String(r.n).padStart(2, "0")}</td>
              <td className="py-3 pr-3 body text-sm">{r.claim}</td>
              <td className="py-3 pr-3 label !text-[0.65rem]">{r.bucket ? nodeLabel(`${r.bucket}_lead`) : "—"}</td>
              <td className="py-3 pr-3">
                <div className="flex items-center gap-2">
                  <div className="flex-1 h-[2px] bg-hairline relative">
                    <div
                      className="absolute inset-y-0 left-0"
                      style={{
                        width: `${r.confidence * 100}%`,
                        background:
                          r.confidence > 0.85 ? "var(--green)" : r.confidence > 0.7 ? "var(--gold)" : "var(--ink-mute)",
                      }}
                    />
                  </div>
                  <span className="num text-xs w-8 text-right">{(r.confidence * 100).toFixed(0)}</span>
                </div>
              </td>
              <td className="py-3">
                <a
                  href={r.source}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="num text-xs text-gold underline decoration-gold underline-offset-2 hover:text-ink break-all"
                >
                  {prettyHost(r.source)}
                </a>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Th({
  children,
  onClick,
  active,
  dir,
  className = "",
}: {
  children: React.ReactNode;
  onClick?: () => void;
  active?: boolean;
  dir?: "asc" | "desc";
  className?: string;
}) {
  return (
    <th
      className={`label pb-2 pr-3 text-left font-medium select-none ${onClick ? "cursor-pointer" : ""} ${className}`}
      onClick={onClick}
    >
      {children}
      {active && <span className="ml-1 text-ink">{dir === "asc" ? "↑" : "↓"}</span>}
    </th>
  );
}

function prettyHost(url: string): string {
  if (!url.startsWith("http")) return url;
  try {
    const u = new URL(url);
    return u.hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}
