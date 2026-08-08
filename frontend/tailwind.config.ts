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
        void: "var(--void)",
        surface: { DEFAULT: "var(--surface)", 2: "var(--surface-2)" },
        ink: "var(--ink)",
        muted: "var(--muted)",
        faint: "var(--faint)",
        ember: { DEFAULT: "var(--ember)", hot: "var(--ember-hot)" },
        starlight: "var(--starlight)",
        line: "var(--border)",
        success: "var(--success)",
        info: "var(--info)",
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
