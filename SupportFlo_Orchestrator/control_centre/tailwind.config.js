/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: { brand: { 50: "#fff4ed", 100: "#ffe6d4", 500: "#f26b1d", 600: "#dc5710", 700: "#b44510" }, ink: { 900: "#151a23", 800: "#1e2531", 700: "#2a3342" } },
      fontFamily: { sans: ["Inter", "Segoe UI", "system-ui", "sans-serif"], mono: ["Cascadia Code", "Consolas", "monospace"] },
    },
  },
  plugins: [],
};
