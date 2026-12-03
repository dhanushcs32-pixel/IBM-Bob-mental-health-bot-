/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        surface: "#f7f8fa",
        border: "#e5e7eb",
        muted: "#57606a",
        accent: "#3b82d4",
        crisis: "#dc2626",
        warn: "#d97706",
        safe: "#16a34a",
      },
      fontFamily: {
        sans: [
          "-apple-system",
          "Segoe UI",
          "system-ui",
          "sans-serif",
        ],
      },
    },
  },
  plugins: [],
};
