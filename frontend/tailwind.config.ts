import type { Config } from "tailwindcss";
import forms from "@tailwindcss/forms";
import animate from "tailwindcss-animate";

const config: Config = {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Exact ReviewAI tokens from designs/DESIGN.md & Stitch exports
        surface: "#111318",
        "on-surface": "#E2E2E9",
        "on-surface-variant": "#9497A6",
        "surface-container-low": "#151820",
        "surface-container": "#1A1D26",
        "surface-container-high": "#222632",
        "surface-container-highest": "#2B303E",
        outline: "#454754",
        "outline-variant": "#2A2E3B",

        primary: {
          DEFAULT: "#4854BB",
          foreground: "#FFFFFF",
        },
        "on-primary": "#FFFFFF",
        "primary-container": "#242952",
        "on-primary-container": "#DFE0FF",
        "primary-hover": "#5764CF",
        "primary-accent": "#9AA4FF",

        secondary: {
          DEFAULT: "#2E3244",
          foreground: "#E2E2E9",
        },
        "on-secondary": "#E2E2E9",
        "secondary-container": "#1E2230",
        "on-secondary-container": "#C0C3F2",

        error: "#BA1A1A",
        "on-error": "#FFFFFF",
        "error-container": "#361417",
        "on-error-container": "#FFB4AB",
        "error-text": "#FF897D",

        warning: "#885200",
        "on-warning": "#FFFFFF",
        "warning-container": "#30200B",
        "on-warning-container": "#FFB867",
        "warning-text": "#E69B3E",

        success: "#0F6B4B",
        "on-success": "#FFFFFF",
        "success-container": "#0F2920",
        "on-success-container": "#86EFAC",
        "success-text": "#4ADE80",

        info: "#2E3AA2",
        "on-info": "#FFFFFF",
        "info-container": "#1C2144",
        "on-info-container": "#BDC2FF",
        "info-text": "#9AA4FF",

        // shadcn/ui semantic aliases mapped to Stitch tokens
        background: "#111318",
        foreground: "#E2E2E9",
        card: {
          DEFAULT: "#1A1D26",
          foreground: "#E2E2E9",
        },
        popover: {
          DEFAULT: "#222632",
          foreground: "#E2E2E9",
        },
        muted: {
          DEFAULT: "#222632",
          foreground: "#9497A6",
        },
        accent: {
          DEFAULT: "#222632",
          foreground: "#E2E2E9",
        },
        destructive: {
          DEFAULT: "#BA1A1A",
          foreground: "#FFFFFF",
        },
        border: "#2A2E3B",
        input: "#2A2E3B",
        ring: "#9AA4FF",
      },
      borderRadius: {
        sm: "4px",
        DEFAULT: "6px",
        md: "8px",
        lg: "12px",
        xl: "16px",
        full: "9999px",
      },
      spacing: {
        "gutter-xs": "4px",
        "gutter-sm": "8px",
        "gutter-md": "16px",
        "gutter-lg": "24px",
        "gutter-xl": "32px",
        section: "40px",
        "page-margin": "28px",
      },
      fontFamily: {
        display: ['"Red Hat Display"', "sans-serif"],
        headline: ['"Red Hat Display"', "sans-serif"],
        title: ['"Instrument Sans"', "sans-serif"],
        body: ['"Instrument Sans"', "sans-serif"],
        label: ['"Instrument Sans"', "sans-serif"],
        code: ['"Source Code Pro"', "monospace"],
      },
      fontSize: {
        "display-lg": ["36px", { lineHeight: "44px", letterSpacing: "-0.75px", fontWeight: "600" }],
        "display-lg-mobile": ["28px", { lineHeight: "34px", letterSpacing: "-0.5px", fontWeight: "600" }],
        "headline-lg": ["24px", { lineHeight: "32px", letterSpacing: "-0.4px", fontWeight: "600" }],
        "headline-md": ["18px", { lineHeight: "26px", letterSpacing: "-0.2px", fontWeight: "600" }],
        "title-md": ["15px", { lineHeight: "22px", letterSpacing: "-0.1px", fontWeight: "600" }],
        "title-sm": ["13px", { lineHeight: "18px", letterSpacing: "0px", fontWeight: "600" }],
        "body-md": ["14px", { lineHeight: "22px", letterSpacing: "0px", fontWeight: "400" }],
        "body-sm": ["13px", { lineHeight: "20px", letterSpacing: "0px", fontWeight: "400" }],
        "label-lg": ["13px", { lineHeight: "18px", letterSpacing: "0px", fontWeight: "500" }],
        "label-md": ["12px", { lineHeight: "16px", letterSpacing: "0.1px", fontWeight: "500" }],
        "label-sm": ["11px", { lineHeight: "14px", letterSpacing: "0.2px", fontWeight: "500" }],
        "code-md": ["13px", { lineHeight: "20px", letterSpacing: "0px", fontWeight: "400" }],
        "code-sm": ["12px", { lineHeight: "18px", letterSpacing: "0px", fontWeight: "400" }],
      },
      transitionDuration: {
        "state-change": "100ms",
        "surface-enter": "200ms",
        "surface-exit": "150ms",
      },
      transitionDelay: {
        "state-change": "0ms",
        "surface-enter": "0ms",
        "surface-exit": "0ms",
      },
      transitionTimingFunction: {
        "state-change": "ease-out",
        "surface-enter": "cubic-bezier(0.2, 0, 0, 1)",
        "surface-exit": "cubic-bezier(0.3, 0, 1, 1)",
      },
    },
  },
  plugins: [forms, animate],
};

export default config;
