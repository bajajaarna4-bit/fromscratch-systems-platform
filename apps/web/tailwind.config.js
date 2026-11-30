/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        background: "#06080f",
        foreground: "#f8fafc",
        card: "rgba(13, 17, 30, 0.75)",
        cardBorder: "rgba(255, 255, 255, 0.08)",
        cardBorderHover: "rgba(255, 255, 255, 0.2)",
        surface: "#0c101d",
        surfaceBorder: "#192238",
        
        // Track Accent Colors
        trackDebate: {
          DEFAULT: "#818cf8",
          glow: "rgba(129, 140, 248, 0.35)",
          bg: "rgba(129, 140, 248, 0.1)"
        },
        trackLlm: {
          DEFAULT: "#2dd4bf",
          glow: "rgba(45, 212, 191, 0.35)",
          bg: "rgba(45, 212, 191, 0.1)"
        },
        trackClaude: {
          DEFAULT: "#fbbf24",
          glow: "rgba(251, 191, 36, 0.35)",
          bg: "rgba(251, 191, 36, 0.1)"
        },
        trackAntigravity: {
          DEFAULT: "#38bdf8",
          glow: "rgba(56, 189, 248, 0.35)",
          bg: "rgba(56, 189, 248, 0.1)"
        },
        trackGithub: {
          DEFAULT: "#f43f5e",
          glow: "rgba(244, 63, 94, 0.35)",
          bg: "rgba(244, 63, 94, 0.1)"
        },
        trackVercel: {
          DEFAULT: "#60a5fa",
          glow: "rgba(96, 165, 250, 0.35)",
          bg: "rgba(96, 165, 250, 0.1)"
        }
      },
      fontFamily: {
        sans: ["Inter", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "Roboto", "sans-serif"],
        mono: ["JetBrains Mono", "Courier New", "monospace"],
      },
      keyframes: {
        pulseGlow: {
          "0%, 100%": { opacity: 0.4, transform: "scale(1)" },
          "50%": { opacity: 0.8, transform: "scale(1.05)" },
        },
        packetFlow: {
          "0%": { strokeDashoffset: "100" },
          "100%": { strokeDashoffset: "0" },
        }
      },
      animation: {
        "pulse-glow": "pulseGlow 3s ease-in-out infinite",
        "packet-flow": "packetFlow 2s linear infinite",
      }
    },
  },
  plugins: [],
};
