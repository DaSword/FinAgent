import type { Action } from "../lib/types";

interface Props {
  action: Action;
  size?: number;
}

// Engraved-style verdict marks.
// BUY  — upward triangle resting on a baseline rule, within a hairline circle
// HOLD — hairline circle bisected by a single horizontal rule
// AVOID — downward triangle hanging from a top rule, within a hairline circle
//
// Color: ink for the figure, green/red/ink for the accent ring.
export function VerdictMark({ action, size = 120 }: Props) {
  const accent =
    action === "BUY" ? "var(--green)" : action === "AVOID" ? "var(--red)" : "var(--ink)";
  const r = 46;
  const cx = 50;
  const cy = 50;

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      role="img"
      aria-label={`${action} verdict mark`}
    >
      {/* Outer hairline ring */}
      <circle cx={cx} cy={cy} r={r} fill="none" stroke="var(--hairline)" strokeWidth="1" />
      {/* Inner accent arc — 270° of the circle, hinting at directionality */}
      <circle
        cx={cx}
        cy={cy}
        r={r - 4}
        fill="none"
        stroke={accent}
        strokeWidth="0.8"
        strokeDasharray={`${(2 * Math.PI * (r - 4) * 0.72).toFixed(2)} 999`}
        transform={`rotate(${action === "AVOID" ? 200 : action === "BUY" ? -110 : 0} ${cx} ${cy})`}
      />

      {action === "BUY" && (
        <>
          <line x1={32} y1={66} x2={68} y2={66} stroke="var(--ink)" strokeWidth="1" />
          <polygon points="50,34 64,62 36,62" fill="var(--ink)" />
        </>
      )}
      {action === "HOLD" && (
        <>
          <line x1={28} y1={50} x2={72} y2={50} stroke="var(--ink)" strokeWidth="1" />
          <circle cx={cx} cy={cy} r={3} fill="var(--ink)" />
        </>
      )}
      {action === "AVOID" && (
        <>
          <line x1={32} y1={34} x2={68} y2={34} stroke="var(--ink)" strokeWidth="1" />
          <polygon points="50,66 64,38 36,38" fill="var(--ink)" />
        </>
      )}
    </svg>
  );
}
