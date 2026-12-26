/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      colors: {
        ops: {
          bg: "#0B1120",
          sidebar: "#0E1628",
          card: "#111C2E",
          elevated: "#172539",
          border: "#263449",
          accent: "#38BDF8",
          indigo: "#818CF8",
          success: "#34D399",
          warning: "#FBBF24",
          critical: "#F87171",
          info: "#60A5FA",
        },
      },
    },
  },
  plugins: [],
};
