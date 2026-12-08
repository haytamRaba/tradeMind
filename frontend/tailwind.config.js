/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        mono: ['"IBM Plex Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', '"Liberation Mono"', '"Courier New"', 'monospace'],
        sans: ['"IBM Plex Sans"', 'ui-sans-serif', 'system-ui', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'Roboto', '"Helvetica Neue"', 'Arial', 'sans-serif'],
      },
      colors: {
        paper: "var(--paper)",
        bg: "var(--paper)",
        panel: "var(--panel)",
        "panel-hover": "var(--panel-hover)",
        border: "var(--border)",
        "border-focus": "var(--border-focus)",
        ink: "var(--ink)",
        text: "var(--ink)",
        "ink-secondary": "var(--ink-secondary)",
        muted: "var(--muted)",
        slate: { 900: "#0f172a", 950: "#020617" },
        buy: "#059669",
        "buy-soft": "var(--buy-soft)",
        sell: "#dc2626",
        "sell-soft": "var(--sell-soft)",
        hold: "#b45309",
        "hold-soft": "var(--hold-soft)",
      },
    },
  },
  plugins: [],
}
