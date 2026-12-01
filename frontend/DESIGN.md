# AnalytIQ — Frontend Design & Architecture Specification (v2.0)

**Status**: Design Blueprint for Review (Pre-Implementation)  
**Design Direction**: **CRED Neo-Tactile Obsidian × Swiggy Kinetic Workbench**  
**Tech Stack**: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v3, Lucide React, Custom SVG/Canvas Visualizers, ReactBits UI Primitives  
**Target Standard**: Consumer-grade tactile polish paired with institutional analytical rigor. Every number carries provenance; every interaction gives physical, deterministic feedback.

---

## 1. Design Philosophy: CRED × Swiggy Applied to Data Science

AnalytIQ bridges two elite product philosophies without sacrificing technical precision:

| Influence | Principle | Application in AnalytIQ |
| :--- | :--- | :--- |
| **CRED** | **Neo-Tactile Obsidian Craft** | Deep matte obsidian surfaces (`#070709` → `#121216`), razor-thin 1px directional rim highlights (`inset 0 1px 0 rgba(255,255,255,0.08)`), oversized tabular hero numerals, restrained palette where data accents carry 100% of visual energy. |
| **CRED** | **Hardware Precision & Gravitas** | Milled-bevel metric cards, metallic shimmer accents (`ShinyText`), radial spotlight cursor tracking, deliberate breathing room around primary insights. |
| **Swiggy** | **Kinetic Fluidity & Micro-Feedback** | Spring-eased tab indicator pills, instant tactile button press compression (`scale(0.985)`), live telemetry step pulses during DAG execution, skeleton shimmers matching exact target geometry. |
| **Swiggy** | **Progressive Disclosure** | Clean primary surfaces that expand on intent—clicking any column row, anomaly, or evidence badge slides out an Inspector Drawer rather than cramming nested sub-tables inline. |
| **AnalytIQ Core** | **Zero-Hallucination Provenance** | Every chart, KPI, and AI claim remains visibly anchored to exact sample size (`N`), total matched vs. returned row counts, DuckDB latency (`ms`), and statistical caveat badges. |

---

## 2. Design System Tokens

### 2.1 Color & Surface Elevation System (5-Tier Obsidian Stack)
Instead of flat `#141415` boxes, elevation is communicated through subtle luminance steps, top-rim lighting, and border opacity:

| Tier | Token | Hex / Value | Usage |
| :--- | :--- | :--- | :--- |
| **L0 — Abyss** | `--bg-abyss` | `#070709` | App viewport backdrop, recessed code wells, chart plot backgrounds |
| **L1 — Rail** | `--bg-rail` | `#0C0C0F` | Fixed left sidebar, sticky top header bar, modal backdrop container |
| **L2 — Surface** | `--bg-surface` | `#121216` | Primary workspace panels, dataset cards, table containers |
| **L3 — Tactile Card** | `--bg-elevated` | `#18181E` | Interactive KPI cards, active filter pills, query builder sections |
| **L4 — Overlay** | `--bg-overlay` | `#202028` | Slide-over inspector drawers, hover tooltips, dropdown menus, `Cmd+K` palette |

**CRED Rim-Light & Hairline Borders**:
- **Default Hairline**: `1px solid rgba(255, 255, 255, 0.07)`
- **Top Edge Bevel**: `box-shadow: inset 0 1px 0 0 rgba(255, 255, 255, 0.08), 0 12px 32px -12px rgba(0, 0, 0, 0.75)`
- **Interactive Hover Border**: `rgba(255, 255, 255, 0.16)`
- **Active Focus Ring**: `0 0 0 2px #070709, 0 0 0 3.5px rgba(244, 244, 245, 0.55)` (WCAG AA compliant)

**Typography & Semantic Accents (Strict 90/10 Rule)**:
- **Text Primary**: `#F4F4F6` (Contrast ratio `16.4:1` on L2)
- **Text Secondary**: `#A1A1AA` (Contrast ratio `7.1:1` on L2)
- **Text Muted / Null**: `#71717A` (Minimum `4.5:1` for interactive/readable copy; decorative micro-labels `>= 3.8:1`)
- **Metric Positive / Operational**: `#10B981` (`emerald-500`) + subtle `rgba(16, 185, 129, 0.12)` wash
- **Warning / Caveat / Skew**: `#F59E0B` (`amber-500`) + `rgba(245, 158, 11, 0.12)` wash
- **Anomaly / Error / Destructive**: `#FB7185` (`rose-400`) + `rgba(251, 113, 133, 0.12)` wash
- **Quantitative / Numeric Accent**: `#38BDF8` (`sky-400`)
- **AI Investigation / DAG Accent**: `#818CF8` (`indigo-400`)

### 2.2 Typography Architecture
Loaded via `next/font/google` in `app/layout.tsx` (zero layout shift):
- **Display Font (`--font-display`)**: `Plus Jakarta Sans` (Weights `600, 700, 800`, tight tracking `-0.025em`) — Hero headlines, KPI callouts, section titles.
- **Body / UI Font (`--font-sans`)**: `Inter` (Weights `400, 500, 600`) — Controls, narrative reports, explanations, table text.
- **Numeric / Code Font (`--font-mono`)**: `JetBrains Mono` (Weights `400, 500, 600`, `font-variant-numeric: tabular-nums`) — Every count, p-value, z-score, duration badge, column identifier, and timestamp.

**Type Scale**:
- `Hero KPI`: `28px–36px` (`text-3xl font-bold font-mono tracking-tight tabular-nums`)
- `Page / Panel Header`: `18px` (`text-lg font-bold tracking-tight`)
- `Card Title`: `13px` (`text-[13px] font-semibold`)
- `Micro Telemetry Label`: `10px` (`text-[10px] font-mono uppercase tracking-[0.08em]`)

### 2.3 Motion & Spring Physics System
All animations run exclusively on GPU-composited properties (`transform`, `opacity`, `clip-path`) and respect `@media (prefers-reduced-motion: reduce)`:

| Motion Token | Curve / Timing | Usage |
| :--- | :--- | :--- |
| `--ease-spring-snappy` | `cubic-bezier(0.34, 1.56, 0.64, 1)` (`240ms`) | Sliding tab pills, filter tag insertion, active toggle snaps |
| `--ease-out-expo` | `cubic-bezier(0.16, 1, 0.3, 1)` (`320ms`) | Slide-over drawers, modal entrance, staggered card reveals |
| `--ease-press` | `120ms ease-out` + `active:scale-[0.985]` | Primary CTAs, execute query buttons, card click feedback |
| `--shimmer-skeleton` | `1.6s linear infinite` | Obsidian sheen gradient across structured loading skeletons |

---

## 3. Spatial Architecture & Navigation Shell

### 3.1 Desktop Workbench (`>= 1280px`)
```
+----------------------------------------------------------------------------------------------------------+
| SIDEBAR (272px, collapsible) | GLASS TOP BAR (64px, backdrop-blur-md)                                    |
|                              | [file.csv] [CSV] 285 rows · 11 cols  |  [Sliding Pill Navigation Tabs]    |
| [Q AnalytIQ]       [Cmd+K]   +---------------------------------------------------------------------------+
| [+ Ingest Dataset]           |                                                                           |
|                              | MAIN WORKSPACE CANVAS (max-w-7xl, fluid grid)             | SLIDE-OVER    |
| WORKSPACE DATASETS           |                                                           | INSPECTOR     |
| > sample_ecommerce.csv  ●    |   [Interactive Charts / Query Workbench / DAG Canvas]     | DRAWER        |
|   285 rows · 24.1 KB         |                                                           | (420px)       |
|                              |                                                           | Column / Row  |
| RECENT INVESTIGATIONS        |                                                           | Evidence      |
|   "Why did return rate..."   |                                                           | Deep-Dive     |
+----------------------------------------------------------------------------------------------------------+
```

### 3.2 Responsive Breakpoints
- **Desktop (`>= 1280px`)**: Persistent sidebar + full multi-column bento grids + side-by-side chart/table split + 420px right slide-over inspector drawer.
- **Tablet (`768px–1279px`)**: Collapsible icon/overlay sidebar (`72px` collapsed rail or slide drawer), 2-column metric grid, stacked chart-above-table analytical view.
- **Mobile (`< 768px`)**: Bottom-edge or top-hamburger dataset switcher sheet, horizontal scrollable tab strip with snap alignment, full-screen inspector modal.

---

## 4. Module-by-Module Frontend-Heavy Redesign

Every visualization and interactive widget below maps **100% to existing backend responses** in `frontend/types/api.ts`—zero mocked metrics.

### 4.1 Landing Experience (`app/page.tsx`)
- **CRED-Style Hero Stage**:
  - Layered `Squares` interactive canvas grid under a subtle obsidian radial vignette (`radial-gradient` mask fading edges smoothly into `#070709`).
  - Staggered `BlurReveal` entrance for the status pill (`ShinyText`), bold display headline, and tactile Dropzone CTA button with inner top-rim glow.
- **Interactive Dropzone Card (Right inside Hero or Quick-Launch)**:
  - Drag-and-drop CSV/XLSX directly onto the landing stage (opening `DatasetUploadModal` pre-populated with the dropped file, validating extension & showing file-size preview immediately).
- **Bento Engine Showcase + Live Dataset Vault**:
  - Elevated `SpotlightCard` tiles with subtle corner icon badges, micro-metrics (`DuckDB In-Memory`, `SciPy Exact`, `AST-Validated DAG`), and tactile hover border glow.
  - Dataset Vault cards show format pill, row/column tabular counters, and safe two-click delete confirmation inline (preventing accidental clicks).

### 4.2 Dataset Overview (`components/DatasetOverview.tsx`)
Transforms flat profile tables into a **visual health & distribution dashboard**:
1. **Top KPI Bento Strip (4 `SpotlightCard` tiles)**:
   - **Data Hygiene Score** (computed client-side from `duplicate_rows_percentage` + aggregate `null_percentage` across columns): Animated SVG **radial progress ring** (`0–100`) paired with `CountUp` numeral.
   - **Record Footprint**: `row_count` (`CountUp`) + duplicate rows badge (`0 dupes` emerald or amber warning).
   - **Schema Composition**: Total columns + **segmented horizontal stacked bar** showing exact breakdown of `numeric` (sky), `categorical` (emerald), `datetime` (amber), `boolean` (purple), `text` (neutral).
   - **Source Provenance**: Format (`CSV`/`XLSX`), formatted byte size, sheet tag, and relative upload time.
2. **Quality Diagnostics Strip**:
   - Collapsible severity-grouped diagnostic cards (`error` / `warning` / `info`) with click-to-jump highlight to the affected column below.
3. **Visual Schema & Inline Distribution Table**:
   - Column search + quick type-filter pills (`All`, `Numeric`, `Categorical`, `Datetime`).
   - **Inline Micro-Visualizations per Row** (powered by existing `ColumnProfile` fields):
     - *Missingness Meter*: Crisp 48px inline progress track (`null_percentage`) colored emerald (`0%`), amber (`1–15%`), or rose (`>15%`).
     - *Numeric Columns*: Inline **SVG Box-and-Whisker Range Glyph** rendered directly from `numeric_summary` (`min`, `q25`, `median`, `q75`, `max`) with hover tooltip.
     - *Categorical Columns*: Inline **Top-3 Stacked Share Bar** rendered from `categorical_summary.top_values` showing dominant category weight at a glance.
4. **Slide-Over Column Inspector Drawer (Swiggy Progressive Disclosure)**:
   - Clicking any column row smoothly slides out a `420px` right-hand glass drawer containing:
     - Enlarged SVG quartile box plot / top-value horizontal bar chart (full `top_values` breakdown).
     - Complete summary grid (`Mean`, `Median`, `Std Dev`, `IQR = Q75 - Q25`, `Min`, `Max`, `Unique`, `Nulls`).
     - **One-Click Deep Links**: *"Filter this column in Analytics →"* or *"Check anomalies on this column →"*.

### 4.3 Raw Data Explorer (`components/DataExplorer.tsx`)
- **Tactile Data Grid**:
  - Sticky column headers displaying inferred type badge & sort indicator; sticky row index gutter on the left (`#1`, `#2`...) in muted mono.
  - Explicit `null` token badges (`bg-neutral-900 border border-neutral-800/80 text-neutral-500 italic px-1.5 rounded text-[10px]`) so missing values are never confused with empty strings (`""` gets a subtle `empty` chip).
  - **Row Inspector**: Clicking any row opens a compact JSON/key-value slide-over inspector for inspecting wide tables without horizontal scroll fatigue.
  - **Client-Side Quick Export**: *"Export Current Page CSV"* button (`Blob` download, zero backend changes needed).
  - **Geometry-Matched Skeleton Grid**: Smooth obsidian shimmer rows during page fetch instead of blank flicker.

### 4.4 Deterministic Analytics Workspace (`components/AnalyticsWorkspace.tsx`)
Elevates DuckDB query building into a **Split-Canvas Analytical Studio**:
1. **Top Execution Telemetry Bar (Provenance Contract)**:
   - Always distinguishes and displays three exact metrics from `AnalyticsResponse`:
     - **Returned Page**: `returned_rows` (e.g., `50 rows`)
     - **Total Matched**: `total_rows` (e.g., `55 matched`)
     - **Raw Records Evaluated**: `total_matching_records` (shown prominently when grouped/aggregated, e.g., `4 groups from 285 records`)
     - **Latency Pill**: `execution_duration_ms` in emerald/amber mono badge.
2. **Interactive Filter & Aggregation Builder**:
   - **Visual Query Pills**: Active filters render as tactile dark chips (`customer_segment = "Enterprise" ×`) with instant clear/edit; multi-value `IN` and `BETWEEN` operators adapt inputs dynamically (dual min/max inputs for `BETWEEN`, comma-chip builder for `IN`).
   - **Quick Preset Chips**: Auto-generated smart presets derived from the active dataset schema (e.g., *"Top Categories by Mean [Numeric]"*, *"Monthly Trend on [Datetime]"*, *"Correlate Top 2 Numeric Cols"*).
3. **Dual Visualization + Table Output Pane** (View toggle: `[Chart + Table]`, `[Chart Only]`, `[Table Only]` + **Export CSV**):
   - **Auto-Selected Custom SVG Chart** based on `operation_type` / shape of `result_rows`:
     - **Time Series (`time_dimension` active)**: Smooth **SVG Area + Line Chart** with interactive crosshair hover scrubbing, gradient fill under curve, and tabular tooltip.
     - **Grouped Aggregation (`group_by` active)**: Sorted **SVG Horizontal Bar Chart** with animated bar growth (`transform: scaleX()`), exact end-of-bar value labels, and click-to-highlight table row sync.
     - **Correlation (`statistics.correlation` active)**: **Interactive Correlation Gauge & Metric Card** (`-1.0` to `+1.0` bipolar meter) highlighting $r$, $p$-value significance badge, sample size $N$, and mandatory non-causal scientific caveat banner.
     - **Group Comparison (`statistics.comparison` active)**: **SVG Mean ± Std Dev Interval Plot** per group alongside statistical test badges ($t$-test / Mann-Whitney $U$ $p$-values).

### 4.5 ML Studio (`components/MLWorkspace.tsx`)
1. **Interactive Parameter Workbench**:
   - Custom **Scrubbable Range Slider** (`contamination: 0.01–0.20`, `k: 2–10`, `eps`) with live numeric badge feedback and scaling/missing-value segmented pills.
2. **Anomaly Detection Visuals**:
   - **Interactive 2D Feature Scatter Plot (Canvas/SVG)** built directly from `anomalies[].original_features` + axis selector dropdowns for any 2 selected features:
     - Highlights anomalous observations in pulsing Signal Rose (`#FB7185`) sized proportionally to `anomaly_score`.
     - Hover tooltip displays `row_index`, `anomaly_score`, and top `contributing_features` z-scores (`z = +4.2σ`).
   - **Preprocessing Provenance Strip**: Visualizes `initial_rows → processed_rows` funnel (`dropped_rows` badge, `scaling_applied`, `missing_value_handling`).
3. **Clustering Visuals**:
   - **Silhouette Confidence Meter** (CRED-style segmented arc/bar gauge: Excellent `> 0.50`, Moderate `0.30–0.50`, Weak `< 0.30`) + Davies-Bouldin & Calinski-Harabasz cards.
   - **Interactive 2D Cluster Scatter Plot**: Uses `sample_assignments[].original_features` colored by `cluster_id` (plus distinct muted X glyphs for `is_noise: true` in DBSCAN).
   - **Cluster Centroid Profile Comparison**: Normalized horizontal dot/bar matrix comparing `feature_means` across clusters so users immediately see what makes Cluster 0 vs Cluster 1 distinct.

### 4.6 AI Investigation Workspace (`components/InvestigationWorkspace.tsx` & `InvestigationReportView.tsx`)
1. **Prompt Stage & Schema-Aware Suggestions**:
   - Tactile dark prompt bar with auto-suggested analytical questions synthesized from the dataset's actual numeric, datetime, and categorical column names.
   - **Clarification & Confidence Flow**: When `plan.requires_clarification` is true, renders interactive candidate chip buttons (`plan.clarification.candidates`) for one-click disambiguation.
   - **Semantic Column Mapping Traceability**: Visual pill bridge showing `[User Term] → [Physical Column]` with match confidence percentage (`mapped_metrics` & `mapped_dimensions`).
2. **Live Kinetic DAG Execution Pipeline**:
   - Replaces flat step lists with an **Interactive Node-and-Connector DAG Graph** built from `plan.steps` (`depends_on` edges) merged with `step_records` statuses:
     - *Pending*: Muted obsidian node (`opacity-50`).
     - *Running*: Animated indigo border glow + active flow pulse on incoming connector line.
     - *Completed*: Emerald checkmark + exact step execution latency (`duration_ms`).
     - *Failed*: Rose highlight + inline error diagnostics.
   - Clicking any completed node opens its bound `EvidenceRecord` payload in the Inspector Drawer.
3. **Editorial Evidence Report (`InvestigationReportView.tsx`)**:
   - High-readability report typography (`max-w-4xl`) with a persistent **Executive Brief Card**, verification status pills (`Verified`, `Partially Verified`, `Rejected`), inline expandable evidence provenance tables, and crisp light/high-contrast `@media print` stylesheet for executive PDF export.

---

## 5. ReactBits & Custom UI Primitives Inventory

### Existing Primitives (Enhanced for CRED/Swiggy Craft + Accessibility)
- `Squares.tsx` — Retain for Hero stage backdrop; add automatic `prefers-reduced-motion` static fallback and radial edge mask.
- `SpotlightCard.tsx` — Upgrade with **CRED 1px top-edge inner highlight bevel** (`inset 0 1px 0 rgba(255,255,255,0.08)`), subtle active border luminance shift, and reduced-motion guard.
- `CountUp.tsx` — Ensure `tabular-nums` alignment and immediate final-value render when `prefers-reduced-motion: reduce` is enabled.
- `ShinyText.tsx` — Refine metallic sheen contrast for crisp legibility on obsidian badges.

### New Primitives to Introduce (Zero Heavy External Dependencies)
1. `SlidingTabs.tsx` — Measured-DOM sliding indicator pill with spring cubic-bezier transition (`--ease-spring-snappy`) for top navigation & workspace mode switches.
2. `InspectorDrawer.tsx` — Spring-eased right slide-over sheet (`420px`, Escape key close, focus trap, backdrop dim + blur) for Column, Row, Anomaly, and Evidence deep-dives.
3. `BlurReveal.tsx` — Lightweight CSS-transition entrance wrapper with optional stagger index for bento grids and KPI strips.
4. `CommandPalette.tsx` — `Cmd+K` / `Ctrl+K` quick switcher across datasets, tabs, and columns (powered entirely by already-fetched workspace state).
5. `Skeleton.tsx` — Geometry-matched dark shimmer placeholders (`DataGridSkeleton`, `OverviewSkeleton`, `ChartSkeleton`).
6. `components/charts/` (Zero external charting bloat—pure responsive SVG/Canvas):
   - `SparkDistribution.tsx` (Inline boxplot whisker + top-value proportion bars + hygiene ring)
   - `TimeSeriesChart.tsx` (Interactive hover-scrubbing SVG area/line plot)
   - `CategoryBarChart.tsx` (Horizontal sorted SVG bar chart with row-sync hover)
   - `ScatterPlot2D.tsx` (Interactive 2D scatter plot for ML anomalies & clusters with zoom/hover tooltips)
   - `IntervalPlot.tsx` (Mean ± Std Dev range plot for ANOVA group comparisons + correlation gauge)

---

## 6. UI/UX Rules, Accessibility & Performance Guardrails

1. **Contrast & Legibility (WCAG AA Strict)**:
   - Never use `text-neutral-600` or lower on `#121216`/`#19191b` for meaningful text; minimum secondary text token is `#A1A1AA` (`neutral-400`) and muted labels `#71717A` (`neutral-500`) only when non-critical or `>= 12px` bold.
   - All buttons, inputs, tabs, and table actions have visible `:focus-visible` high-contrast rings and `aria-label` attributes on icon-only controls.
2. **Keyboard Ergonomics**:
   - `Cmd/Ctrl + K` opens global Command Palette.
   - `Escape` closes active modals, dropdowns, and slide-over Inspector Drawers.
   - Full `ArrowLeft`/`ArrowRight` + `Enter` support on tab bars.
3. **Motion Restraint & 60fps Budget**:
   - Zero layout-thrashing animations (`width`/`height`/`top`/`left` avoided; use `transform` and `opacity`).
   - Strict `@media (prefers-reduced-motion: reduce)` CSS rule disabling continuous pulse/shine loops and snapping transitions cleanly.
4. **Honest Empty, Error & Loading States**:
   - Distinct empty states for *"No dataset uploaded yet"* vs *"Query returned 0 matching rows"* (with one-click *"Reset Filters"* CTA).
   - Typed error banners surfacing `ApiClientError.code` cleanly without overflowing containers.

---

## 7. Phased Implementation Plan (Awaiting Approval)

1. **Phase 1 — Foundation & Shell**:
   - Update `app/layout.tsx` (`Plus Jakarta Sans`, `Inter`, `JetBrains Mono`), `globals.css` (CRED surface tokens, rim shadows, spring variables, `@media print` & `prefers-reduced-motion`), and upgrade ReactBits primitives (`SpotlightCard`, `SlidingTabs`, `InspectorDrawer`, `Skeleton`, `CommandPalette`).
   - Upgrade `app/page.tsx` (Landing dropzone hero, Bento cards) and `Sidebar.tsx` (collapsible rail, recent activity, tactile active state).
2. **Phase 2 — Visual Profiling & Explorer**:
   - Upgrade `DatasetOverview.tsx` (Hygiene ring, segmented type bar, inline boxplots/top-value bars, Column Inspector Drawer).
   - Upgrade `DataExplorer.tsx` (sticky index gutter, explicit null/empty pills, Row Inspector Drawer, CSV export).
3. **Phase 3 — Split-Canvas Analytics & ML Plots**:
   - Build pure SVG `components/charts/*` primitives.
   - Upgrade `AnalyticsWorkspace.tsx` (visual query chips, smart presets, interactive chart + table split view, CSV export).
   - Upgrade `MLWorkspace.tsx` (scrubbable controls, 2D anomaly & cluster scatter plots, silhouette arc gauge, centroid comparison matrix).
4. **Phase 4 — Investigation DAG & Polish Audit**:
   - Upgrade `InvestigationWorkspace.tsx` & `InvestigationReportView.tsx` (visual connected DAG graph, evidence drawer, print optimization).
   - Run full `npm test`, `npm run build`, WCAG contrast check, and responsive viewport verification.
