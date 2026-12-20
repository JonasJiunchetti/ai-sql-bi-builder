# ai-sql-bi-builder

## Problem
Executives and sales or production managers who decide from BI reports wait too long for numbers to be pulled and shaped into something they can present or use to monitor operations. Generic BI tools (Power BI, Looker) don't easily fit company-specific visuals and calculations, can't save a company-tailored template and rerun it on fresh data, and don't learn from which outputs people accept or reject. The result is slow decisions, or decisions made without the numbers.

## Evidence
- Assumption — needs validation via user research (interviews with the contacts who may adopt it): decision-makers wait too long for reports.
- Assumption — needs validation via user research: Power BI and Looker are too limited for the visuals and calculations these companies need.
- Assumption — needs validation via prototype (demo of M1 + M2 to contacts): reusable templates on current data cut the wait enough to change behavior.

## Users
- **Primary**: executives and sales or production managers in small and mid-size companies that make decisions with BI reports. The need comes up at weekly or monthly management presentations and when they monitor operations.
- **Secondary**: the person who prepares those reports today (analyst or ops lead). In the MVP they ask the questions and build the dashboards.
- **Not for**: data engineers who need a warehouse or ETL tool, teams that need real-time operational monitoring, and anyone who expects the tool to change data in their databases.

## Hypothesis
We believe **asking questions about a company's data in plain language, and saving the answers as dashboard templates that rerun on current data,** will **cut the wait for decision-ready numbers** for **executives and sales or production managers**.
We'll know we're right when **a contact uses a saved dashboard in their weekly or monthly presentations to managers or executives, or to make an operational decision.**

## Success Metrics
| Metric | Target | How measured |
|---|---|---|
| A contact uses a saved dashboard in a real management presentation or operational decision | At least 1 contact | Follow-up with the contact after the demo |
| Repeat use of the same saved dashboard | TBD — needs validation via prototype | Count of reruns of a saved dashboard over time |
| Time from question to a presentable chart | TBD — needs validation via user research (baseline from contacts today) | Contact-reported baseline vs. timed demo |

## Scope
**MVP (M1 + M2)**: connect a read-only Postgres database, ask a question in plain language, get the SQL, a result table and a chart, then save results as a dashboard template that reruns on current data. Demos use public sample datasets (e.g. Kaggle) loaded into Postgres.

**Out of scope**
- Writing to users' databases — generated SQL is read-only by design (foundations non-goal).
- Mobile app — presentations and monitoring happen on desktop.
- Replacing the data warehouse or ETL — the product reads the data where it already lives.
- Real-time streaming — the use case is periodic reporting and monitoring.
- Billing and multiple paying customers — not needed to test the hypothesis with a few contacts.

## Delivery Milestones
<!-- Business outcomes in delivery order. Status: pending | in-progress | complete -->
| # | Milestone | Outcome | Status | Plan |
|---|---|---|---|---|
| M1 | Ask and see | A user connects a read-only Postgres database, asks a question in plain language, and sees the SQL, a result table and a chart | complete | F001, F002, F003, F004, F005 |
| M2 | Save and reuse | A user saves charts into a dashboard template that reruns on current data whenever it's opened | complete | F006, F007, F008 |
| M3 | Accounts and access | Executives and employees sign in with their own account, and their role decides what they can do: viewers open the dashboards shared with them, builders also ask questions and create and share dashboards, admins also manage connections and users. Executives open dashboards without building anything | complete | F010, F011, F012, F013 |
| M4 | Admin-managed settings | An admin changes the app's runtime settings (AI provider, model and API keys, query limits) from a settings screen, tests them before saving, and the change takes effect without a redeploy or editing `.env`. `.env` keeps only bootstrap values. Brief: [M4 brief](briefs/M4-admin-managed-settings.md) | in-progress | F014, F015, F016 |
| M5 | Learn from approval | Users approve or reject generated charts and dashboards, and later output follows the company's preferences | pending | — |

## Open Questions
- [ ] Which sample datasets best mirror the contacts' business (sales, production)? Pick them before the first demo.
- [ ] Are other databases (SQL Server, MySQL) needed? Postgres comes first. Decide per client.
- [ ] Can a client's schema and sample rows be sent to an external AI provider? Depends on the client. Ask before connecting real data.
- [ ] What does "follows the company's preferences" mean in M5 (chart types, colors, metric definitions, wording)? Validate with contacts before planning M5.
- [ ] M4: user database connections already live in the app database and are managed by admins (M1, M3). Does the "target database connection" in the M4 brief mean those connections, or a separate default one? Decide at `/plan-dev M4`.

## Decisions
- **M3 accounts plan** (owner, 2026-12-20):
  - Three roles. **Viewer**: opens the dashboards shared with them and changes their date range, nothing else. **Builder**: everything a viewer does, plus asking questions, running SQL, and creating, editing and sharing dashboards. **Admin**: everything a builder does, plus managing connections and users.
  - A dashboard can be shared with specific people, not only with the whole company.
  - Single tenant: one company per installation.
  - Accounts are the app's own (sign-in with the app's own credentials), not Google or Microsoft sign-in, for now.
  - No tracking of inactive users. An admin can delete a user for good (hard delete), not only disable them.
  - When an admin deletes a builder for good, the dashboards that builder made are handed over to another builder, not deleted.

## Risks
| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Generated SQL is wrong but looks plausible, and a decision is made on bad numbers | Medium | High | Always show the SQL and the result table next to the chart, and let users check before saving |
| No real demand: contacts like the demo but don't adopt it | Medium | High | Interview contacts and demo M1 + M2 while M3 is built (owner decision 2026-12-20: building does not wait for the interviews), and measure against the success metric |
| Clients won't share their schema with an external AI provider | Medium | High | Ask early (open question), and demo on sample data until it's settled |
| Sample data doesn't convince contacts it fits their business | Medium | Medium | Pick datasets close to their domain, and offer a pilot on their own read-only data |
| Scope drifts into competing with Power BI or Looker on every feature | Medium | Medium | Keep to templates, reuse and the feedback loop; hold the out-of-scope list |

---
*Status: DRAFT — requirements only.*
