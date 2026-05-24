// Single source of truth for design tokens.
// CSS consumes these via variables in globals.css; TS code (Motion variants,
// lightweight-charts configs, Recharts) imports them from here.

export const colors = {
  bone: "#F4EFE6",
  boneRaised: "#EFE8DB",
  ink: "#1A1814",
  inkSoft: "#3A352D",
  inkMute: "#8B8275",
  hairline: "rgba(26, 24, 20, 0.18)",
  green: "#3F5F4A",
  greenSoft: "#7A9C85",
  red: "#8B3A2F",
  redSoft: "#B16A5F",
  gold: "#A8843A",
  goldSoft: "#C9A769",
  // dark
  slate: "#15171B",
  slateRaised: "#1E2127",
} as const;

export const easing = {
  // Custom easing curves used across motion choreography.
  // "Ink" — for editorial reveals; settles like dropped ink.
  ink: [0.16, 1, 0.3, 1] as [number, number, number, number],
  // "Hairline" — for restrained UI transitions.
  hairline: [0.4, 0, 0.2, 1] as [number, number, number, number],
} as const;

export const duration = {
  verdict: 0.3,
  size: 0.45,
  confidence: 0.6,
  stagger: 0.08,
  popover: 0.22,
} as const;

export const typography = {
  display: '"Fraunces Variable", Georgia, serif',
  body: '"Fraunces Variable", Georgia, serif',
  mono: '"JetBrains Mono Variable", "SFMono-Regular", Menlo, monospace',
} as const;
