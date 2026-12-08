# Expenses made simple: design system

Calm surfaces, one accent, and charts that carry the color. The prototype (`docs/prototype/index.html`) is the reference for look and motion.

## Principle: the data is the loud thing

- Surfaces are near-black (dark, the default) or near-white (light). Text is two grays. The accent blue is for the primary action, the selected option and "this month".
- Color belongs to the charts. Text never wears a series color; a small swatch, line key or dot next to the text carries identity.
- Reward moments (an import added, a merchant learned) may animate more, because they answer an action the person just took.

## Color

Tokens live in `apps/web/src/styles/tokens.css`, both themes.

| Token | Dark | Light | Use |
|---|---|---|---|
| `--page` | `#0b0b0b` | `#f9f9f9` | App background |
| `--surface` | `#191919` | `#ffffff` | Cards, the chart surface |
| `--surface-2/3` | `#222` / `#2b2b2b` | `#f3f3f3` / `#e9e9e9` | Inputs, hovers, tracks |
| `--ink`, `--ink-2`, `--ink-3` | `#efefef` … | `#191919` … | Primary, secondary, tertiary text |
| `--grid`, `--axis` | `#303030`, `#474747` | `#e7e7e7`, `#c2c2c2` | Hairline gridlines and baselines |
| `--accent` | `#338ced` | `#257de0` | Primary buttons, selection, the current series |

### Chart palette

Eight categorical slots, validated for color-vision deficiency in both themes with the `dataviz` skill's validator (worst adjacent CVD ΔE 10.1 dark, 11.8 light). **The order is the safety mechanism: never reorder, cycle or add a ninth.** Categories map to slots in `apps/api/src/resources/categories.json`; Unsorted and "everyone else" use the neutral `--c0`. A category a person makes shares one of the eight slots (the least used, unless they pick), so two categories can share a color: legends and labels always carry the name.

| Slot | Dark | Light | Category |
|---|---|---|---|
| `--c1` blue | `#338ced` | `#257de0` | Groceries |
| `--c2` orange | `#e76624` | `#f47230` | Dining |
| `--c3` aqua | `#00a888` | `#00b894` | Transport |
| `--c4` yellow | `#d28e05` | `#f2a600` | Shopping |
| `--c5` magenta | `#e24d8b` | `#ee7fac` | Subscriptions |
| `--c6` green | `#0aac23` | `#008a17` | Health |
| `--c7` violet | `#9887ef` | `#6a4ce2` | Home & bills |
| `--c8` red | `#eb6263` | `#ec4647` | Travel |

- Magnitude (the heatmap, top merchants) uses one blue ramp, `--h0` (nothing) to `--h5`.
- Deltas: up (more spent) is `--up` red, down is `--down` green, always with ▲/▼ and words.

## Type

- The system UI font everywhere, including the hero number. No display or serif face.
- Hero number 56 px (42 px on phones), weight 680, tight tracking. Page titles 20 px, card titles 14 px, body 14 px, labels 11.5–12.5 px.
- `tabular-nums` for columns and axes only; big standalone numbers keep proportional figures.
- Sentence case. No all-caps labels.

## Shape and components

- Radius: cards 18 px, buttons and inputs 10–11 px, chips 999 px, sheets 22 px (20 px top corners on phones).
- Buttons: primary (accent), ghost (surface), quiet (text), danger. Icons sit beside a label (Lucide, decorative).
- Segmented control: a surface track whose accent thumb slides to the chosen option. Used for month, currency, language and model choices.
- Sheet: centered dialog on desktop, bottom sheet on phones; Escape and the backdrop close it.
- Toast: ink-on-page pill at the bottom, 3 s.
- Badges show who identified a purchase: check (you), sparkle (AI with its confidence), question mark on a warm tint (needs you).

## Charts

Follow the `dataviz` skill. In short:

- Thin marks: 2 px lines with round joins, bars ≤ 24 px with 4 px rounded data ends, ≥ 8 px end dots with a 2 px surface ring.
- A 2 px surface gap between touching parts (stacked segments, donut slices); never a stroke around marks.
- Hairline solid gridlines, recessive axes, labels only where they matter (the line's end, the tallest bar, the selected month's total).
- Every chart has a hover tooltip (`data-tip`) and a screen-reader table (`ChartTable`).
- Donuts are for part-to-whole at a glance (the person likes them); a ranked list sits beside the category donut for exact comparison, and hovering either lights both.

## Motion

- Cards rise in one after another; lines draw themselves; bars grow from the baseline; numbers count up; the category list reorders by sliding; segmented thumbs and the nav highlight spring to their target.
- The import pipeline animates the scan of the page, the table lines arriving, and rows matching one by one.
- Everything turns off with `prefers-reduced-motion`. Durations come from `--dur` / `--dur-fast` and the `--ease` / `--spring` curves.

## Layout

- Desktop: 248 px side rail, a sticky blurred top bar, a 12-column grid of cards with 16 px gaps.
- Phones (< 960 px): a dock of five icons at the bottom, pickers wrap under the title, every card full width. Nothing scrolls sideways at 390 px.
