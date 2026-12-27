import type { Config } from "tailwindcss";

export default {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        field: "var(--field)",
        panel: "var(--panel)",
        sunken: "var(--sunken)",
        ink: "var(--ink)",
        muted: "var(--muted)",
        faint: "var(--faint)",
        line: "var(--line)",
        edge: "var(--edge)",
        hairline: "var(--hairline)",
        jade: {
          DEFAULT: "var(--jade)",
          deep: "var(--jade-deep)",
          wash: "var(--jade-wash)",
          lift: "var(--jade-lift)",
        },
        signal: "var(--signal)",
        amber: "var(--amber)",
        rose: "var(--rose)",
        observ: {
          DEFAULT: "var(--observ)",
          panel: "var(--observ-panel)",
          ink: "var(--observ-ink)",
          muted: "var(--observ-muted)",
        },
      },
      boxShadow: {
        "lift-1": "var(--lift-1)",
        "lift-2": "var(--lift-2)",
        "lift-3": "var(--lift-3)",
      },
      fontFamily: {
        display: ["var(--font-display)", "system-ui", "sans-serif"],
        sans: [
          "-apple-system",
          "BlinkMacSystemFont",
          "SF Pro Text",
          "Segoe UI",
          "sans-serif",
        ],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      borderRadius: {
        control: "8px",
        card: "14px",
        glass: "20px",
      },
      transitionTimingFunction: {
        out: "cubic-bezier(0.22, 1, 0.36, 1)",
      },
      zIndex: {
        nav: "40",
        dropdown: "50",
        "modal-backdrop": "60",
        modal: "70",
        toast: "80",
        tooltip: "90",
      },
    },
  },
  plugins: [],
} satisfies Config;
