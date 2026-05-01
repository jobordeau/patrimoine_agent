import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      // Palette "Warm Editorial Dark" — inspirée de la presse financière
      // de qualité (FT, Bloomberg Terminal) mais réchauffée.
      colors: {
        bg: {
          DEFAULT: "#0e0d0b",      // fond principal, presque noir mais chaud
          raised: "#161410",       // cartes
          elevated: "#1d1a15",     // hover, modals
          border: "#2a2620",
        },
        ink: {
          DEFAULT: "#f4ede0",      // texte principal, crème chaude
          muted: "#a39988",
          subtle: "#6e665a",
          dim: "#4a4339",
        },
        accent: {
          DEFAULT: "#d97706",      // amber brûlé, lisible et chaud
          hover: "#f59e0b",
          subtle: "#3a2a14",
        },
        positive: "#7cb342",       // vert olive, pas criard
        negative: "#c84a37",       // rouge brique
      },
      fontFamily: {
        // Display : Fraunces (serif moderne avec personnalité)
        display: ['"Fraunces"', "Georgia", "serif"],
        // Sans : Geist Sans (moderne, lisible, pas Inter)
        sans: ['"Geist"', "ui-sans-serif", "system-ui", "sans-serif"],
        // Mono : Geist Mono pour les chiffres tabulaires
        mono: ['"Geist Mono"', "ui-monospace", "Menlo", "monospace"],
      },
      fontSize: {
        // Échelle typographique éditoriale
        "display-lg": ["clamp(3rem, 8vw, 5.5rem)", { lineHeight: "1", letterSpacing: "-0.03em" }],
        "display-md": ["clamp(2rem, 5vw, 3rem)", { lineHeight: "1.05", letterSpacing: "-0.02em" }],
      },
      letterSpacing: {
        wider2: "0.15em",
      },
      animation: {
        "fade-in": "fadeIn 0.5s ease-out forwards",
        "slide-up": "slideUp 0.6s cubic-bezier(0.16, 1, 0.3, 1) forwards",
      },
      keyframes: {
        fadeIn: {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
        slideUp: {
          "0%": { opacity: "0", transform: "translateY(8px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
    },
  },
  plugins: [],
};

export default config;
