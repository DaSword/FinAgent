/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        bone: "var(--bone)",
        "bone-raised": "var(--bone-raised)",
        ink: "var(--ink)",
        "ink-soft": "var(--ink-soft)",
        "ink-mute": "var(--ink-mute)",
        hairline: "var(--hairline)",
        green: {
          DEFAULT: "var(--green)",
          soft: "var(--green-soft)",
        },
        red: {
          DEFAULT: "var(--red)",
          soft: "var(--red-soft)",
        },
        gold: {
          DEFAULT: "var(--gold)",
          soft: "var(--gold-soft)",
        },
      },
      fontFamily: {
        display: ["Fraunces Variable", "Georgia", "serif"],
        body: ["Fraunces Variable", "Georgia", "serif"],
        mono: ['"JetBrains Mono Variable"', "SFMono-Regular", "Menlo", "monospace"],
      },
      transitionTimingFunction: {
        ink: "cubic-bezier(0.16, 1, 0.3, 1)",
        hairline: "cubic-bezier(0.4, 0, 0.2, 1)",
      },
      borderRadius: {
        DEFAULT: "0",
        sm: "1px",
        md: "2px",
        lg: "3px",
        pill: "9999px",
      },
    },
  },
  plugins: [],
};
