/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { DEFAULT: "#1f2933", soft: "#52606d", faint: "#9aa5b1" },
        brand: { DEFAULT: "#2457a6", dark: "#1b437f", light: "#e8f0fb" },
      },
    },
  },
  plugins: [],
};
