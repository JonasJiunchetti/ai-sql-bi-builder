# F005: Chart the Answer

## Status
done. Evidence: [F005](../evidence/F005/README.md)

## Source
Milestone M1 in [`../product.md`](../product.md) ("and a chart").

## Objective
The answer to a question also appears as a clean, consistent chart, ready to show to a manager.

## Scope
- Included: chart spec in the model output, its validation, six chart types, switching type, one shared theme.
- Excluded: saving charts (M2), color or label editing, image export, company templates, more types.

## Requirements
- FR-1: The model suggests a chart with the fixed spec: `type`, `x`, `y`, `series`, `title`.
- FR-2: Supported types are bar, line, area, pie, scatter and KPI.
- FR-3: The chart appears above the table. SQL and table stay available.
- FR-4: The user can switch to any type that fits the result. Types that do not fit are disabled. Switching makes no AI call.
- FR-5: If no chart fits, or the spec is invalid, the table is shown with a short note. The answer itself never fails because of the chart.
- FR-6: After the user edits and reruns the SQL, the chart is kept if its columns still exist; otherwise the table is shown.
- FR-7: When the result was cut at the row cap, the chart shows the same notice as the table.

## Business Rules and Constraints
- `x`, `y` and `series` must be columns of the result, and `y` must be numeric.
- KPI needs exactly one row and one `y`. Scatter needs a numeric `x`. Pie needs one `y`, no `series`, no negative values and at most 12 slices; otherwise it is shown as bar.
- Every chart uses the shared theme. The model never sets colors or raw ECharts options.
- The spec must work again with new rows of the same columns, because M2 reruns it.
- Capability: foundations Part B, "Charting (web)", including the note on the cost of the fixed spec.

## Acceptance Criteria
- Given "Total revenue by product type", when the answer arrives, then a bar or pie chart shows three categories whose values match the table.
- Given "Revenue by month", then a line, area or bar chart shows the months in time order.
- Given "What is the total revenue?", then a KPI shows one formatted number.
- Given a spec naming a missing column or a non-numeric `y`, then the table and the note are shown.
- Given a displayed chart, when the user switches type, then it redraws from the same data without a network request.
- Given a series with a missing value, then the chart shows a gap, not zero.
- Given a column value containing HTML, then tooltips and labels show it as text.

## Dependencies
- F004.

## Technical Approach
- Module `charts` (api) owns the spec schema and validates it after the query runs, when the column kinds are known.
- `apps/web/src/shared/charts/` holds the hook, the theme, one builder per type, and the check of which types fit a result.
- Adding a type later means one new enum value, one fit rule and one builder.
- Numbers arrive as strings and are converted for drawing only; the table keeps the exact value.

## Data and API Impact
- `POST /api/questions` also returns `chart` (nullable) and an optional note. No database change.

## Testing and Verification
- Unit (api): spec validation for each rule.
- Unit (web): each builder's output, the fit rules, missing values, HTML in values.
- Component: type switch, fallback to table, KPI. jsdom cannot draw a canvas, so the chart library is stubbed there.
- Browser: all six types checked at `http://localhost:8080`, including a resized window. Rerun the F004 question set and record whether each suggested chart makes sense.
- `bin/dev test`, `bin/dev lint`, `bin/dev typecheck`.

## Risks and Open Questions
- Six types may feel limited, which is the accepted cost recorded in foundations. Note the charts contacts ask for and add the most requested first.
- The longer model output uses slightly more of the free quota.
