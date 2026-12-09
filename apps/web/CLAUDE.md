# CLAUDE.md: web

React 19 + TypeScript (strict) + Vite single-page app. In production it is built to static files and served by nginx, which also proxies `/api` to the api container.

The prototype at `docs/prototype/index.html` is the reference for look, motion and copy. Port behaviour from it, not its inline-template code. Where it disagrees with `docs/PRODUCT.md`, PRODUCT.md wins.

## Commands

```bash
npm ci
npm run dev          # Vite on :5173, proxies /api to localhost:8080
npm run build        # tsc --noEmit && vite build → dist/
npm run test         # vitest run
npm run lint         # eslint + prettier --check
npm run e2e          # playwright test (needs the dev stack and the demo account; E2E_CHANNEL=chrome uses an installed Chrome)
```

## Stack

- Routing: React Router. Pages: `/overview`, `/transactions`, `/import`, `/merchants`, `/settings/:section?`, `/admin` (admins only, in the side rail; phones reach it from Settings), and `/login` when signed out.
- Server state: TanStack Query. Every API call goes through `src/api/` (`client.ts` plus one hook per endpoint in `hooks.ts`). Components never call `fetch`.
- The month and currency a page shows live in the URL (`?month=2026-11&cur=USD`, `features/period.ts`; Transactions also takes `month=all`), so any view can be bookmarked.
- Charts are hand-built SVG in `src/charts/` that follow the `dataviz` skill: thin marks, 2px gaps between parts, hover tooltips through `data-tip`, and a `ChartTable` for screen readers. No chart library.
- Styling: plain CSS with the custom properties in `src/styles/tokens.css` and CSS Modules per component or page. No UI kit, no Tailwind. Shared pieces (cards, buttons, inputs, chips, badges) are in `components/ui.module.css`.
- Fonts: the system UI stack. Numbers that align in columns use `tabular-nums`; big standalone numbers don't.
- Testing: Vitest + Testing Library against a mocked `fetch` (`tests/renderApp.tsx`, `mockApi`), Playwright for e2e smoke and screenshots at 390×844 and 1440×900.

## i18n

- `src/i18n/en.ts` and `src/i18n/es.ts` export the same keys (type-checked: `es` must satisfy `Messages`). A test checks the keys and the placeholders match.
- **Every user-visible string goes through `t()`.** No hard-coded copy in components.
- Spanish is Argentine: voseo (*soltá, elegí, vos*) and local words (*súper, resumen de tarjeta, cotización, débitos*).
- Money is formatted by `formatMoney` in `i18n/format.ts`: `$` for pesos, `US$` for dollars, numbers in the UI language's locale (es-AR or en-US). Never format money by hand.
- The API sends codes and keys (`insight_moved`, error `code`s); the web turns them into copy.

## Rules

- **Never compute money.** Totals, comparisons, conversions, recurring charges and insights come from the api. The web formats and draws what it gets. The one exception is the hint under the amount in Add expense, which is labeled approximate.
- **Colors follow the entity, never its rank.** Category colors come from the person's categories (`registerCategories`, from `/api/categories`; the catalog until it loads), slots `--c1`…`--c8` in a fixed order; Unsorted is the neutral `--c0`. Categories they make share those slots: don't add a ninth color. Name a category with `categoryLabel`, never `t(categoryKey(...))`: their own have names, not keys.
- Mobile first: nothing may overflow horizontally at 390 px (the e2e smoke test checks `scrollWidth`). A desktop width (≥960 px) gets the side rail; phones get the dock.
- Touch targets ≥44 px on phones, focus is visible, `prefers-reduced-motion` turns motion off (`styles/motion.css`, `CountUp`).
- Data screens use `QueryState` (or `LoadingBlock` / `ErrorBlock`) so loading and error states are consistent; empty states say what to do next.
- After any UI change, take Playwright screenshots at 390×844 and 1440×900 and look at them before committing.
