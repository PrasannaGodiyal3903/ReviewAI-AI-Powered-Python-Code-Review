---
name: "ReviewAI Design System"
description: "A precision dark-mode developer SaaS design system for AI-powered Python code review, built on deep charcoal surfaces, subtle indigo accents, and crisp technical typography."
stitch_project: "projects/13410999694462519464"
---

## Overview

ReviewAI is an AI-powered Python code review platform designed for professional software engineers and engineering teams. The interface embodies a **precision technical minimalism** inspired by Linear and Vercel: high signal-to-noise ratio, disciplined spatial alignment, and restrained color usage where semantic hues are reserved strictly for code severity and status.

The target audience expects speed, clarity, and zero visual clutter. Every surface, border, and typographic level is calibrated for extended reading of source code, stack traces, and diagnostic diffs without eye strain.

## Colors

The palette is anchored on a deep charcoal canvas (`#111318`) with stepped tonal elevations for the persistent sidebar (`#151820`), primary cards (`#1A1D26`), and elevated code/modal surfaces (`#222632`). Subtle indigo and violet accents (`#4854BB`, `#7B88F2`) guide primary actions and active navigation states without overwhelming code syntax or severity indicators.

- **Surfaces:** Deep neutral charcoal tiers create hierarchy through subtle lightness steps and `1px` hairline borders (`#2A2E3B`) rather than heavy drop shadows.
- **Primary & Accents:** Indigo (`#4854BB`) anchors primary buttons and active states, paired with soft lavender (`#9AA4FF` / `#DFE0FF`) for readable interactive text on dark backgrounds.
- **Semantic Severity:** Critical/Error, Warning, Success, and Info hues are used exclusively to communicate finding severity, analysis status, and code diff state—never decoratively.

```yaml
colors:
  surface: "#111318"
  on-surface: "#E2E2E9"
  on-surface-variant: "#9497A6"
  surface-container-low: "#151820"
  surface-container: "#1A1D26"
  surface-container-high: "#222632"
  surface-container-highest: "#2B303E"
  outline: "#454754"
  outline-variant: "#2A2E3B"

  primary: "#4854BB"
  on-primary: "#FFFFFF"
  primary-container: "#242952"
  on-primary-container: "#DFE0FF"
  primary-hover: "#5764CF"
  primary-accent: "#9AA4FF"

  secondary: "#2E3244"
  on-secondary: "#E2E2E9"
  secondary-container: "#1E2230"
  on-secondary-container: "#C0C3F2"

  error: "#BA1A1A"
  on-error: "#FFFFFF"
  error-container: "#361417"
  on-error-container: "#FFB4AB"
  error-text: "#FF897D"

  warning: "#885200"
  on-warning: "#FFFFFF"
  warning-container: "#30200B"
  on-warning-container: "#FFB867"
  warning-text: "#E69B3E"

  success: "#0F6B4B"
  on-success: "#FFFFFF"
  success-container: "#0F2920"
  on-success-container: "#86EFAC"
  success-text: "#4ADE80"

  info: "#2E3AA2"
  on-info: "#FFFFFF"
  info-container: "#1C2144"
  on-info-container: "#BDC2FF"
  info-text: "#9AA4FF"
```

## Typography

ReviewAI pairs **Red Hat Display** for geometric, authoritative headings with **Instrument Sans** for crisp UI labels and body copy, and **Source Code Pro** for Python source code, file paths, line numbers, and tabular metrics.

All numeric metrics, timestamps, line numbers, and issue counts use `tabular-nums` to ensure vertical column alignment across tables and stat cards.

```yaml
typography:
  display-lg:
    fontFamily: "Red Hat Display"
    fontSize: 36px
    fontWeight: 600
    lineHeight: 44px
    letterSpacing: -0.75px
  display-lg-mobile:
    fontFamily: "Red Hat Display"
    fontSize: 28px
    fontWeight: 600
    lineHeight: 34px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Red Hat Display"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 32px
    letterSpacing: -0.4px
  headline-md:
    fontFamily: "Red Hat Display"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.2px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: -0.1px
  title-sm:
    fontFamily: "Instrument Sans"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  label-md:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 14px
    letterSpacing: 0.2px
  code-md:
    fontFamily: "Source Code Pro"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  code-sm:
    fontFamily: "Source Code Pro"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

ReviewAI is a **desktop-first** web application built on a persistent left-sidebar shell (`240px` fixed navigation rail on desktop, collapsible on smaller viewports) paired with a fluid main workspace (`max-w-[1440px]`).

Spacing adheres strictly to an `8px` base grid with a `4px` half-step for dense developer controls, code gutters, and badge padding. Component-internal padding (`8px`–`16px`) is kept distinct from section and page-level gutters (`24px`–`32px`).

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 40px
  page-margin: 28px
```

## Elevation & Depth

Hierarchy is established primarily through **tonal surface stepping** (`surface` → `surface-container-low` → `surface-container` → `surface-container-high`) combined with crisp `1px` hairline borders (`outline-variant`).

Ambient shadows are ultra-subtle (`0 4px 16px rgba(0, 0, 0, 0.28)`) and reserved for floating menus, command palettes, or elevated active cards. Glassmorphism, backdrop blurs, neon glow blobs, and gradient overlays are strictly avoided.

## Shapes

Corners are crisp and technical—never overly rounded or pill-heavy outside of status badges. Inputs, buttons, and code blocks use `6px` (`DEFAULT`) to `8px` (`md`), while primary cards and panels use `10px`–`12px` (`lg`).

```yaml
rounded:
  sm: 4px
  DEFAULT: 6px
  md: 8px
  lg: 12px
  xl: 16px
  full: 9999px
```

## Motion & Micro-interaction

Motion is fast, crisp, and mechanical. Interactive hover and focus transitions complete within `100ms` so the tool feels instantaneous under keyboard and mouse navigation. Panel and drawer entrances decelerate cleanly over `200ms`. Nothing loops or animates decoratively.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone of voice:** Direct, technical, and objective. Speak like a senior staff engineer—concise explanations, actionable fixes, and zero marketing fluff.
- **Capitalisation:** Sentence case for headings, navigation items, table headers, and button labels (`Run analysis`, `Upload ZIP archive`, `Apply suggested fix`).
- **Terminology:** Use *finding* (not "bug" or "alert") for detected issues, *review* (not "scan") for analysis runs, and *archive* for ZIP uploads.
- **Button and action labels:** Verb-first phrases naming the outcome (`Analyze Python file`, `Export SARIF`, `View finding`).
- **Numbers, dates, and units:** ISO-style or clean abbreviated dates (`Dec 7, 2026`, `14:22 UTC`), exact counts with `tabular-nums`, and line ranges formatted as `L42–L48`.

## Components

Component sticker sheet HTML files exported from the Stitch Design System live in `components/`:

- **Badge** → `components/badge.html` — Severity & status pills (`Critical`, `High`, `Medium`, `Completed`), `badge-numeric`, `badge-dot`
- **Button** → `components/button.html` — `button-primary`, `button-primary-disabled`, `button-secondary`, `button-tertiary`, `button-icon`, `button-with-icon`
- **Card** → `components/card.html` — `card-elevated`, `card-action`, `card-interactive`
- **Input Field** → `components/input-field.html` — `input-field-text`, `input-field-icon` (search)
- **Table** → `components/table.html` — `table-interactive`

---

## Exported Screens (7 Total)

All 7 screens are preserved unmodified in `screens/<screen-folder>/` so relative cross-screen links (`../dashboard/Dashboard.html`, `../quick-review/QuickReview.html`, etc.) continue to resolve.

### 1. Dashboard (`1280×1024`)
- **File:** `screens/dashboard/Dashboard.html`
- **Stitch Node:** `node_17381148142079288024`
- **Description:** Main authenticated workspace overview. Features the persistent `240px` left sidebar (`Dashboard`, `Quick Review`, `Full Project Review`, `Analysis Results`, `Review History`), top header actions (`Quick review`, `Upload ZIP project`), 3 KPI summary cards (`Total reviews`, `Python files analyzed`, `Issues detected`), a segmented **Severity distribution** bar (`Critical`, `High`, `Medium`, `Low`), 2 quick-launch cards (`Quick Python review`, `Full project ZIP review`), and a **Recent reviews** summary table.

### 2. Quick Review (`1280×1024`)
- **File:** `screens/quick-review/QuickReview.html`
- **Stitch Node:** `node_5078657502877216649`
- **Description:** Single-file Python analyzer view. Includes file metadata bar (`auth_middleware.py`, `Python 3.12`, `UTF-8 · LF`), ruleset selector (`OWASP + PEP8`), editor toolbar (`Load sample`, `Clear`, `Analyze Python file`), and a line-numbered syntax-highlighted Python code editor.

### 3. Full Project Review (`1280×1024`)
- **File:** `screens/full-project-review/FullProjectReview.html`
- **Stitch Node:** `node_4120915876096548371`
- **Description:** Repository `.zip` ingestion and live analysis progress view. Contains a drag-and-drop archive upload zone (`Select ZIP archive`, up to 150 MB, auto-excluding `.venv` and `__pycache__`), selected archive metadata (`billing-worker-py-v2.4.1.zip`, size, SHA-256), a 3-stage pipeline progress card (`1. AST & Graph`, `2. Taint & Security`, `3. Fix Synthesis`), and a **Project details** summary panel (`pyproject.toml`, Python file count, LOC, target runtime, excluded items, `View partial results`).

### 4. Project Analysis Results (`1280×1024`)
- **File:** `screens/project-analysis-results/ProjectAnalysisResults.html`
- **Stitch Node:** `node_6707721160457044851`
- **Description:** Project-wide findings view. Displays the **Project health score** (`78 / 100`) and severity summary counters (`Critical`, `High`, `Medium`, `Low`), paired with a two-column layout: a collapsible **Project files** tree showing finding counts per `.py` file on the left, and findings grouped by file with rule IDs, line ranges (`L84–L91`), summaries, and drill-down links to Finding Details on the right.

### 5. Finding Details (`1280×1024`)
- **File:** `screens/finding-details/FindingDetails.html`
- **Stitch Node:** `node_9441622872497735105`
- **Description:** Deep-dive diagnostic view for an individual finding. Includes breadcrumb navigation (`Analysis Results / Finding Details`), `Copy suggested patch` action, severity/CWE/confidence badges (`Critical severity`, `CWE-89`, `Confidence 98%`), file & line range (`src/db/queries.py : Lines 84–91`), **Detected code snippet** with highlighted flagged lines, **Explanation & impact** (`Why it fails`, `Production impact`), and **Suggested correction** code block with copy button.

### 6. Review History (`1280×1024`)
- **File:** `screens/review-history/ReviewHistory.html`
- **Stitch Node:** `node_16657211661026062320`
- **Description:** Historical archive of past review runs (`1,284 total runs`). Provides a search bar (`Search review history`), filter chips (`All runs`, `Project ZIP`, `Quick file`), a paginated table (`Review date`, `Project name`, `Files analyzed`, `Issue counts`, `Status` — `Completed`, `Passed`, `Failed`, and `Open` / `Retry` actions), plus `Previous` / `Next` pagination controls.

### 7. Landing Page (`1280×2709`)
- **File:** `screens/landing-page/LandingPageRedesign.html`
- **Stitch Node:** `node_3601357595424885490`
- **Description:** Public marketing and product showcase page (`ReviewAI — Better Code. Better Reviews. Better Software.`). Includes top navigation (`Product`, `Features`, `How it works`, `Documentation`, `Sign in`, `Get Started`), hero section with CTAs (`Start Reviewing`, `Explore the Platform`), an interactive-style live product preview card showing file tree + flagged Python snippet + AI Review Findings, capabilities section, 3-step workflow section, and closing CTA/footer.

---

## Assets & External Dependencies

### Local Assets (`designs/assets/`)
- `assets/code-review-264fe9.png` — ReviewAI brand/logo PNG extracted from the embedded `data:image/png;base64,...` image used in all 7 screens.
- `assets/project-thumbnail.jpg` — Stitch project canvas preview thumbnail (`projects/13410999694462519464/files/8493310432658547831`).

### External CDN References Inside Unmodified Stitch HTML
To preserve the original Stitch HTML files without modification, the following external CDN assets remain referenced by URL in each screen's `<head>`:
- **Tailwind Play CDN:** `https://cdn.tailwindcss.com?plugins=forms,container-queries` (paired with the inline `<script id="tailwind-config">` token config embedded in every screen)
- **Google Fonts:** `Instrument Sans`, `Red Hat Display`, and `Source Code Pro` via `https://fonts.googleapis.com/css2?...`
- **Google Material Symbols Outlined:** Icon font via `https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined...`

*(Note: Individual per-screen raster screenshots were empty in the Stitch MCP `screenshot` metadata, so only the project-level `thumbnailScreenshot` and the embedded brand logo PNG were available for binary image export.)*
