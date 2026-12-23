# F019 evidence

| Criterion | Result | Evidence |
|---|---|---|
| A viewer clicks "Present": the dashboard fills the screen, and the controls hidden by FR-3 cannot be seen or reached with the keyboard | Pass. Besides the table's sort buttons, only the date range, Clear, Refresh and Exit are rendered | `viewer.spec.ts`, [presenting-light.png](presenting-light.png) |
| With a date range, entering and leaving runs no chart again and keeps the range | Pass. No run request, same address | `viewer.spec.ts`, `presentation.test.tsx` |
| Esc in full screen returns the normal page with its header | Pass | `viewer.spec.ts`, `presentation.test.tsx` |
| A browser that refuses full screen: the dashboard fills the window, and Esc leaves it | Pass, with a simulated refusal | `presentation.test.tsx` |
| A tile showing SQL shows its chart while presenting, then SQL again | Pass | `presentation.test.tsx` |
| The note of a tile the date range does not apply to stays visible | Pass | `presentation.test.tsx` |
| A failing tile shows its error, and the others still show | Pass | `presentation.test.tsx`, [presenting-dark.png](presenting-dark.png) |
| KPI 12345678.9 reads "12.3M" with "12,345,678.9" below; 1545.75 reads "1,545.75" | Pass | `charts.test.ts`, [presenting-light.png](presenting-light.png) |
| Ten series: the ninth and tenth are gray, and all 10 names are in the legend | Pass. The legend has pages when the tile is too narrow for all names | `charts.test.ts`, [presenting-light-scrolled.png](presenting-light-scrolled.png) |
| `total_revenue` is "Total revenue" in the legend and unchanged in the table header | Pass. The table in the screenshot shows other columns (`revenue_generated`), unchanged | `charts.test.ts`, [presenting-light-scrolled.png](presenting-light-scrolled.png) |
| A text value such as `SKU_01` is unchanged | Pass | `charts.test.ts`, [presenting-dark.png](presenting-dark.png) |
| No status while the service works; one on a database failure | Pass, with simulated answers | `HealthStatus.test.tsx`, [dashboard-light.png](dashboard-light.png) |
| Dark survives a reload and signing out, and runs no chart again | Pass | `present-dashboard.spec.ts`, `presentation.test.tsx`, [theme-menu-dark.png](theme-menu-dark.png), [sign-in-dark.png](sign-in-dark.png) |
| System follows the device without a reload | Pass, with a simulated device | `theme.test.ts` |
| No request goes to another site | Pass on a dashboard, Dashboards, Connections, Users, Settings and sign-in | `present-dashboard.spec.ts` |

Results of every check: [automated-tests.txt](automated-tests.txt).

Known deviation from FR-11 ("one font, charts included"): chart **tooltips** use the system sans-serif, not Inter ([tooltip-scatter-dark.png](tooltip-scatter-dark.png)). ECharts gives no font option for tooltips drawn on the canvas. HTML tooltips would allow it, but [foundations](../../../docs/foundations.md) forbid them. No acceptance criterion depends on this.

Seen and left as they are:
- Date axes show the time (`2026-01-01 00:00:00`) when the database returns timestamps, because FR-17 keeps data values unchanged.
- On the normal page, titles of tiles three columns wide are cut off by the view buttons. They show in full while presenting.

## How this was checked

Checked on 2026-12-23 against commit `07d37ce` plus the uncommitted F019 changes, on the owner's machine.
- **How the stack ran.** Throwaway end-to-end stacks with an empty database, removed afterwards. The production web image was also built and contains the icon and the fonts. It was not deployed.
- **How the checks were driven.** Vitest, and Playwright with headless Chromium. A scripted browser took the screenshots at 1920×1080 and 1366×768 in both modes, before two last changes that touched tests only.
- **Limits.** No other browser and no real projector was used. The data in the screenshots is made up.
