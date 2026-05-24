import { motion } from "motion/react";
import { VerdictMark } from "../components/VerdictMark";
import { CitationChip } from "../components/CitationChip";
import { easing } from "../styles/tokens";

const SWATCHES: Array<[string, string, string]> = [
  ["Bone", "#F4EFE6", "--bone"],
  ["Bone raised", "#EFE8DB", "--bone-raised"],
  ["Ink", "#1A1814", "--ink"],
  ["Ink soft", "#3A352D", "--ink-soft"],
  ["Ink mute", "#8B8275", "--ink-mute"],
  ["Oxidized green", "#3F5F4A", "--green"],
  ["Iron-oxide red", "#8B3A2F", "--red"],
  ["Antique gold", "#A8843A", "--gold"],
  ["Hairline", "rgba(26,24,20,.18)", "--hairline"],
];

export function Design() {
  return (
    <div className="min-h-screen px-12 py-16 max-w-[960px] mx-auto">
      <header className="mb-16">
        <p className="label">Finagent · Design specimen</p>
        <h1 className="display text-7xl mt-3">Editorial financial journal.</h1>
        <p className="deck text-2xl mt-4 max-w-xl">
          A type, color, and motion register for a research-desk briefing — not a SaaS dashboard.
        </p>
      </header>

      <hr className="hairline mb-12" />

      {/* Typography */}
      <section className="mb-16">
        <p className="label mb-6">Typography</p>
        <div className="space-y-8">
          <Specimen label="Display · Fraunces opsz 144 / 600">
            <span className="display text-8xl">BUY</span>
          </Specimen>
          <Specimen label="Deck · Fraunces opsz 24 / italic">
            <p className="deck text-3xl max-w-2xl">
              A four-percent position in Apple respects the user's cap while reflecting moderate conviction.
            </p>
          </Specimen>
          <Specimen label="Body · Fraunces opsz 9">
            <p className="dropcap max-w-xl">
              Apple offers a rare combination of compounding services margin, a fortress balance sheet, and a
              buyable technical setup, partially offset by full valuation and China structural risk. The
              evidence ledger below shows the cited claims behind each conclusion<CitationChip n={1} source="https://example.com" claim="See evidence ledger" />.
            </p>
          </Specimen>
          <Specimen label="Numbers · JetBrains Mono tabular">
            <div className="flex gap-12">
              <span className="num text-5xl">$184.62</span>
              <span className="num text-5xl text-green">+1.4%</span>
              <span className="num text-5xl text-red">−2.1%</span>
              <span className="num text-5xl">0,123,456,789</span>
            </div>
          </Specimen>
          <Specimen label="UI label">
            <p className="label">Confidence · Moderate</p>
          </Specimen>
        </div>
      </section>

      <hr className="hairline mb-12" />

      {/* Colors */}
      <section className="mb-16">
        <p className="label mb-6">Palette</p>
        <div className="grid grid-cols-3 gap-x-6 gap-y-4">
          {SWATCHES.map(([name, hex, varName]) => (
            <div key={varName} className="flex items-center gap-4">
              <div
                className="w-12 h-12 border border-hairline"
                style={{ backgroundColor: hex }}
                aria-hidden
              />
              <div>
                <p className="body text-sm">{name}</p>
                <p className="num text-xs text-ink-mute">{hex}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      <hr className="hairline mb-12" />

      {/* Verdict marks */}
      <section className="mb-16">
        <p className="label mb-6">Verdict marks</p>
        <div className="flex gap-16 items-end">
          {(["BUY", "HOLD", "AVOID"] as const).map((v) => (
            <div key={v} className="text-center">
              <VerdictMark action={v} />
              <p className="num text-xs mt-3 text-ink-mute">{v}</p>
            </div>
          ))}
        </div>
      </section>

      <hr className="hairline mb-12" />

      {/* Motion */}
      <section className="mb-16">
        <p className="label mb-6">Motion · Ink easing</p>
        <div className="flex gap-12 items-center">
          <motion.div
            className="w-24 h-24 bg-ink"
            animate={{ x: [0, 220, 0] }}
            transition={{ duration: 2.4, ease: easing.ink, repeat: Infinity, repeatDelay: 0.4 }}
          />
          <p className="body text-sm max-w-sm text-ink-soft">
            <em>cubic-bezier(0.16, 1, 0.3, 1)</em> — used for the verdict reveal cascade. Movement
            decelerates sharply, as if the element settled rather than landed.
          </p>
        </div>
      </section>

      <hr className="hairline mb-12" />

      {/* Confidence meter sample */}
      <section className="mb-16">
        <p className="label mb-6">Confidence meter</p>
        <div className="space-y-4 max-w-md">
          {[0.3, 0.55, 0.72, 0.91].map((c) => (
            <div key={c} className="flex items-center gap-4">
              <div className="num text-xs w-12 text-ink-mute">{(c * 100).toFixed(0)}%</div>
              <div className="flex-1 h-[2px] bg-hairline relative">
                <motion.div
                  className="absolute inset-y-0 left-0"
                  style={{
                    background: `linear-gradient(90deg, var(--gold) 0%, var(--ink) 100%)`,
                  }}
                  initial={{ width: 0 }}
                  animate={{ width: `${c * 100}%` }}
                  transition={{ duration: 0.6, ease: easing.ink }}
                />
              </div>
              <div className="label w-24">
                {c < 0.4 ? "Low" : c < 0.7 ? "Moderate" : "High"}
              </div>
            </div>
          ))}
        </div>
      </section>

      <footer className="mt-24 mb-8">
        <hr className="hairline mb-4" />
        <p className="label">Finagent · Specimen v0</p>
      </footer>
    </div>
  );
}

function Specimen({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[200px_1fr] gap-8 items-baseline">
      <p className="label pt-2">{label}</p>
      <div>{children}</div>
    </div>
  );
}
