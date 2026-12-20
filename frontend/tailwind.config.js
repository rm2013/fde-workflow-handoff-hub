/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#15191c",
        paper: "#f7f3ea",
        canvas: "#ece7dc",
        ember: "#d4652f",
        amber: "#e7a14a",
        signal: "#2f6f5e",
        alert: "#a9422e",
        steel: "#59656d",
      },
      fontFamily: {
        sans: [
          "Inter",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "BlinkMacSystemFont",
          "Segoe UI",
          "sans-serif",
        ],
        mono: [
          "JetBrains Mono",
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "Consolas",
          "monospace",
        ],
      },
      boxShadow: {
        panel: "0 1px 0 rgba(21,25,28,.05), 0 12px 30px -24px rgba(21,25,28,.4)",
      },
      backgroundImage: {
        "paper-grid":
          "linear-gradient(rgba(21,25,28,.035) 1px, transparent 1px), linear-gradient(90deg, rgba(21,25,28,.035) 1px, transparent 1px)",
      },
      backgroundSize: {
        "paper-grid": "24px 24px",
      },
    },
  },
  plugins: [],
};
