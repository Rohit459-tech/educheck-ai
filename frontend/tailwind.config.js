/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#1c2430",
        paper: "#f3efe6",
        pine: "#122229",
        foam: "#e7f3f0",
        line: "#e4dccb",
        tide: "#0f6e68",
        gold: "#b7791f",
      },
      fontFamily: {
        sans: ["Outfit", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ["Fraunces", "ui-serif", "Georgia", "serif"],
      },
      boxShadow: {
        card: "0 16px 40px rgba(28, 36, 48, 0.06)",
      },
    },
  },
  plugins: [],
};
