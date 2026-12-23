# F019: Presentation-Ready Look

## Status
done. Evidence: [F019](../evidence/F019/README.md)

Approved by the owner on 2026-12-23, with dark mode added to the scope. Known deviation: chart tooltips do not use the app font (FR-11), explained in the evidence.

## Source
- Small feature: "make the app look good for the README and client presentations." It serves the success metric in [`../product.md`](../product.md): a contact uses a saved dashboard in a real management presentation.

## Objective
A user opens a saved dashboard and shows it on a projector or shared screen, full screen, readable from a distance and without editing controls. The app has its own name, color and font, in a light and a dark version.

## Scope
- Included: presentation mode; product name, brand color, icon and font; light and dark mode; a new chart palette; chart and KPI styling; number and label formatting; service status shown only when something is wrong.
- Excluded:
  - KPI units (R$, %) and comparisons such as "vs. last month". They need a larger chart spec in the api.
  - Sidebar, new dashboard list, loading skeletons, and export to image or PDF.
  - Automatic refresh and slideshows of several dashboards.
  - README text and screenshots.
  - Renaming the repository, containers, images or database.
  - Keeping the light or dark choice in the user's account.

## Requirements

Presentation mode
- FR-1: A dashboard with charts has a "Present" button for everyone who can open it, viewers included. It is not offered while the layout is being edited.
- FR-2: "Present" fills the screen with the dashboard. If the browser refuses full screen, the dashboard fills the window instead.
- FR-3: While presenting, only these stay visible: the dashboard name, last run time, date range, Refresh, "Exit" and the tiles. The app header, edit, share, rename and delete controls, and each tile's view buttons, date-column line and action icons are hidden.
- FR-4: A tile showing its table keeps the table. A tile showing SQL shows its chart, or its table if it has no chart. After leaving, each tile is back in the view it had.
- FR-5: Messages that change how the numbers are read stay visible: errors, "The date range does not apply to this chart" and "Only the first … rows are shown".
- FR-6: "Exit" and Esc leave presentation mode. Esc closes an open date picker first when the browser is not in full screen.
- FR-7: Entering and leaving never reruns a query, and the date range stays.
- FR-8: Tiles use the full screen width and keep the proportions they were arranged in. Chart text is at least 16 px. A dashboard taller than the screen scrolls.

Brand
- FR-9: The product name replaces `ai-sql-bi-builder` in the header, the sign-in page and the browser tab, and the tab has an icon.
- FR-10: Primary buttons, focus rings and the current menu link use the brand color. Delete actions stay red.
- FR-11: The whole app, charts included, uses one font served by the app itself.

Charts and numbers
- FR-12: Charts use the eight-color palette below, in that order. From the ninth series or slice on, all are gray. Names stay in the legend and tooltip.
- FR-13: Scatter groups also differ by marker shape.
- FR-14: Pie charts are drawn as a ring, and the tooltip shows each slice's value and share.
- FR-15: Tooltips show numbers with thousands separators and at most 2 decimals. Value axes shorten large numbers (1.2M).
- FR-16: A KPI number grows with its tile. From one million up it is shortened (12.3M), with the full number below it.
- FR-17: Column names used as chart or KPI labels are made readable: `total_revenue` becomes "Total revenue". Tables, SQL and data values stay exactly as returned.

Dark mode
- FR-19: The user menu offers Light, Dark and System. System is the default and follows the device, also when the device changes while the app is open.
- FR-20: The choice is kept in this browser and applies to every page, the sign-in page included. Other open tabs follow it. No light page flashes before a dark one.
- FR-21: Charts change with the mode, using the dark palette below. Changing the mode never reruns a query.

Service status
- FR-18: The header shows the api and database status only when one of them is not working.

## Business Rules and Constraints
- Dragging and resizing stay off while presenting ([foundations](../../docs/foundations.md) Part B, "Dashboard grid").
- The model still never sets colors, sizes or labels. All styling is in our code, with one shared theme (Part B, "Charting").
- Nothing loads from another site, so no font CDN.
- Formatting uses English conventions (`1,545.75`), like the rest of the interface.

### Identity

| Item | Value | Check |
|---|---|---|
| Name | **Askboard** | One web search found no product with this name. Trademarks and domains were not checked. |
| Brand color | `#1d4f9e` (deep blue) | White text on it has a contrast of 7.9:1 |
| Brand color in dark mode | `#7fb0f5`, with dark text on it | Contrast 7.8:1 with its text and 7.5:1 or more with the dark surfaces |
| Font | Inter | Free license (OFL-1.1), allowed in commercial products |
| Icon | The letter "A" in white on the brand color | — |

### Chart palette

| Mode | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 and up |
|---|---|---|---|---|---|---|---|---|---|
| Light | `#257de0` | `#f47230` | `#00b894` | `#f2a600` | `#ee7fac` | `#008a17` | `#6a4ce2` | `#ec4647` | `#64748b` |
| Dark | `#338ced` | `#e76624` | `#00a888` | `#d28e05` | `#e24d8b` | `#0aac23` | `#9887ef` | `#eb6263` | `#8a94a3` |

In light mode, a color-blindness check on white passes for neighboring colors (lowest difference 11.8, target 8). The current palette fails it: its pink and slate differ by 3.6. Colors 2 to 5 have less than 3:1 contrast with white, so names and values must always be readable without color, through the legend, the tooltip and the Table view. In dark mode the check passes too (lowest difference 10.1), and every color has at least 3:1 contrast with the tile.

## Acceptance Criteria
- Given a viewer on a shared dashboard, when they click "Present", then the dashboard fills the screen and none of the controls hidden by FR-3 can be seen or reached with the keyboard.
- Given a dashboard with a date range, when the user enters and leaves presentation mode, then no chart runs again and the range is unchanged.
- Given presentation mode in full screen, when the user presses Esc, then the normal page returns with its header.
- Given a browser that refuses full screen, when the user clicks "Present", then the dashboard fills the window and Esc leaves it.
- Given a tile that shows its SQL, when the user presents, then the tile shows its chart, and shows the SQL again after leaving.
- Given a tile the date range does not apply to, when presenting, then its note is visible.
- Given a tile that fails, when presenting, then its error is visible and the other tiles still show.
- Given a KPI of 12345678.9, then it reads "12.3M" with "12,345,678.9" below. Given 1545.75, then it reads "1,545.75".
- Given a result with 10 series, then the ninth and tenth are gray and all 10 names are in the legend.
- Given a column `total_revenue`, then the chart legend says "Total revenue" and the table header says `total_revenue`.
- Given a text value such as `SKU_01` on an axis, then it is unchanged.
- Given a working service, then the header shows no status. Given a database failure, then it shows one.
- Given a user who picks Dark, when they reload or sign out, then the app and its charts stay dark and no chart ran again because of the change.
- Given System, when the device switches to dark, then the app follows without a reload.
- Given any page, when it loads, then no request goes to another site.

## Dependencies
- F005 (charts), F007 (dashboard grid) and F008 (date range).
- Foundations Part B: "Charting", "Web app shell" and "Dashboard grid". No new capability is needed.

## Technical Approach
Web only.
- **Presentation state** is kept in the page, not in the URL or the api. `Layout` must know about it to hide its header. Tiles stay mounted, because unmounting would rerun them.
- **Full screen** is requested on the whole document, from the click itself. Dialogs and the date picker are drawn outside the dashboard element, so making only the dashboard full screen would hide them. Leaving through the browser is detected with `fullscreenchange`.
- **Tile proportions:** the grid's row height, fixed at 80 px today (confirmed), grows with the width while presenting (from the 1120 px the page has at most). The saved layout does not change.
- **Colors:** brand tokens in `app/index.css`; chart colors stay as hex in `shared/charts/theme.ts`, because the ECharts canvas may not read `oklch()`. The comment there that claims the Okabe-Ito order is wrong and is replaced.
- **Font:** `@fontsource-variable/inter`, exact version. Charts are drawn on a canvas, so they name the font directly instead of `inherit` and are first drawn once it has loaded or failed to.
- **One chart theme**, built from the mode and the text size. The builders set neither.
- **Dark mode** is a `dark` class on the document, set by a small script in `index.html` before the first paint, and then by `shared/theme.ts`. The choice is in `localStorage`. Tailwind's `dark:` follows the class instead of the device.
- **KPI size** uses CSS container units, without measuring in code.
- **Formatting** goes in one file in `shared/charts/`, used by the builders and the KPI.

## Data and API Impact
None. No migration, api change or change to saved dashboards.

## Testing and Verification
- Web tests: hidden and visible controls while presenting, by role; full screen refused; leaving by button, by Esc and through the browser; no extra run requests; the view restored; number and label formatting; the ninth color; status shown only on failure; the mode's default, choice, storage and device changes. jsdom has no full screen, so it is stubbed.
- End to end: a viewer presents a shared dashboard and leaves; Dark survives a reload; no page asks another site for anything. The control checks in `viewer.spec.ts` stay as they are.
- By eye, at 1920×1080 and 1366×768, in light and dark: every chart type, a KPI at its smallest and largest size, a long title, and full screen with the date picker open.
- `bin/dev lint web`, `bin/dev typecheck web`, `bin/dev test web`, `bin/dev e2e`.

## Risks and Open Questions
1. **Decided on 2026-12-23: the name is Askboard.** Check trademarks and domains before using it publicly.
2. **Decided on 2026-12-23: the brand color is `#1d4f9e`.** A later change needs at least 4.5:1 contrast with white.
3. A scatter chart with more than three groups cannot be told apart by color alone for every reader. FR-13 reduces this.
4. Readable labels come from column names, so a poor name stays poor (`amt` becomes "Amt"). Custom labels need a chart spec change.
5. A Brazilian audience may read `1,545.75` differently from `1.545,75`. A language setting is a separate feature.
