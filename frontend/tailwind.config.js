/** @type {import('tailwindcss').Config} */

// Every colour resolves to a CSS variable defined in src/index.css, so the
// palette lives in exactly one place. Values are space-separated RGB channels
// so Tailwind's opacity modifiers (bg-primary/10) keep working.
const token = (name) => `rgb(var(--color-${name}) / <alpha-value>)`;

export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        // Loaded from Google Fonts in index.html; system fonts if that fails
        sans: ["Instrument Sans", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        display: ["Oxanium", "system-ui", "sans-serif"],
        // Homepage hero and header
        hero: ["Oxanium", "system-ui", "sans-serif"],
        herotext: ["Instrument Sans", "system-ui", "sans-serif"],
        mono: ["IBM Plex Mono", "JetBrains Mono", "Consolas", "monospace"],
      },
      fontSize: {
        "2xs": ["0.6875rem", { lineHeight: "1rem" }],
      },
      colors: {
        navy: {
          950: token("navy-950"),
          900: token("navy-900"),
          800: token("navy-800"),
          700: token("navy-700"),
          300: token("navy-300"),
          100: token("navy-100"),
        },
        canvas: token("canvas"),
        paper: token("paper"),
        graphite: token("graphite"),
        surface: {
          DEFAULT: token("surface"),
          raised: token("surface-raised"),
          sunken: token("surface-sunken"),
        },
        ink: {
          DEFAULT: token("ink"),
          secondary: token("ink-secondary"),
          muted: token("ink-muted"),
        },
        line: {
          DEFAULT: token("line"),
          strong: token("line-strong"),
        },
        primary: {
          DEFAULT: token("primary"),
          hover: token("primary-hover"),
          soft: token("primary-soft"),
        },
        success: { DEFAULT: token("success"), soft: token("success-soft") },
        warning: { DEFAULT: token("warning"), soft: token("warning-soft") },
        danger:  { DEFAULT: token("danger"),  soft: token("danger-soft") },
      },
      spacing: {
        sidebar: "var(--layout-sidebar-width)",
        topbar: "var(--layout-topbar-height)",
      },
      borderRadius: {
        control: "var(--radius-control)",
        card: "var(--radius-card)",
      },
      boxShadow: {
        card: "var(--shadow-card)",
        raised: "var(--shadow-raised)",
        overlay: "var(--shadow-overlay)",
      },
      ringColor: {
        focus: "rgb(var(--color-focus) / 0.55)",
      },
      maxWidth: {
        content: "var(--layout-content-max)",
      },
      // Entrance animations end on `transform: none` and use backwards fill,
      // so nothing lingers afterwards (a leftover transform would trap
      // position: fixed children such as dialogs).
      keyframes: {
        "fade-in":   { from: { opacity: "0" }, to: { opacity: "1" } },
        "fade-up":   { from: { opacity: "0", transform: "translateY(14px)" }, to: { opacity: "1", transform: "none" } },
        "fade-down": { from: { opacity: "0", transform: "translateY(-10px)" }, to: { opacity: "1", transform: "none" } },
        "slide-in-left":  { from: { transform: "translateX(-100%)" }, to: { transform: "none" } },
        "slide-in-right": { from: { opacity: "0", transform: "translateX(18px)" }, to: { opacity: "1", transform: "none" } },
        "scale-in":  { from: { opacity: "0", transform: "scale(0.96)" }, to: { opacity: "1", transform: "none" } },
        "grow-x":    { from: { transform: "scaleX(0)" }, to: { transform: "none" } },
        "grow-y":    { from: { transform: "scaleY(0)" }, to: { transform: "none" } },
        draw:        { from: { strokeDashoffset: "var(--draw-length, 400)" }, to: { strokeDashoffset: "0" } },
        float:       { "0%, 100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-8px)" } },
        glow:        { "0%, 100%": { opacity: "0.55", transform: "scale(1)" }, "50%": { opacity: "1", transform: "scale(1.08)" } },
        "ping-soft": { "0%": { transform: "scale(1)", opacity: "0.5" }, "80%, 100%": { transform: "scale(1.6)", opacity: "0" } },
      },
      animation: {
        "fade-in":   "fade-in 400ms ease-out backwards",
        "fade-up":   "fade-up 550ms cubic-bezier(0.22, 1, 0.36, 1) backwards",
        "fade-down": "fade-down 450ms cubic-bezier(0.22, 1, 0.36, 1) backwards",
        "slide-in-left":  "slide-in-left 300ms cubic-bezier(0.22, 1, 0.36, 1) backwards",
        "slide-in-right": "slide-in-right 450ms cubic-bezier(0.22, 1, 0.36, 1) backwards",
        "scale-in":  "scale-in 400ms cubic-bezier(0.22, 1, 0.36, 1) backwards",
        "page-in":   "fade-up 400ms cubic-bezier(0.22, 1, 0.36, 1) backwards",
        "grow-x":    "grow-x 900ms cubic-bezier(0.22, 1, 0.36, 1) backwards",
        "grow-y":    "grow-y 800ms cubic-bezier(0.22, 1, 0.36, 1) backwards",
        draw:        "draw 1600ms cubic-bezier(0.65, 0, 0.35, 1) backwards",
        float:       "float 6s ease-in-out infinite",
        glow:        "glow 8s ease-in-out infinite",
        "ping-soft": "ping-soft 2.4s cubic-bezier(0, 0, 0.2, 1) infinite",
      },
    },
  },
  plugins: [],
};
