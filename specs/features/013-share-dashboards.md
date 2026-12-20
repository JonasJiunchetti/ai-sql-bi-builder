# F013: Share Dashboards

## Status
done. Evidence: [F013](../evidence/F013/README.md)

## Source
Milestone M3 in [`../product.md`](../product.md) ("executives open saved dashboards") and its Decisions: dashboards shared with specific people as well as the whole company.

## Objective
A builder decides who sees each dashboard: the whole company, or named people, such as only the sales director for the sales dashboard.

## Scope
- Included: a "Share" dialog per dashboard; sharing with everyone or with chosen users; the Dashboards list filtered to what the user can see.
- Excluded: edit rights for others (shares give view access only), groups or teams, public links without sign-in, expiring shares, notifications.

## Requirements
- FR-1: A dashboard is visible to its owner, to admins, to everyone when "Everyone in the company" is on, and to each user it is shared with.
- FR-2: The owner (or an admin) opens "Share" on the dashboard: a switch "Everyone in the company" and a user picker that adds or removes named users. New dashboards are shared with nobody.
- FR-3: The Dashboards page lists only visible dashboards, with the owner's name and a "Shared with you" or "Everyone" mark.
- FR-4: A dashboard that is not visible answers 404 to that user, the same as one that does not exist.
- FR-5: Shares give view access: opening, running tiles and the date range. Editing stays with the owner and admins (F012).

## Business Rules and Constraints
- Shares are rows `(dashboard_id, user_id)`; deleting either side removes the row.
- A dashboard handed over (F011) keeps its shares.
- Sharing with the owner or an admin is allowed but changes nothing; the picker leaves them out.

## Acceptance Criteria
- Given a builder's dashboard shared with one viewer, then that viewer sees it and another viewer gets 404 for it and does not see it in the list.
- Given "Everyone in the company" on, then every user sees it.
- Given a share removed, when the viewer refreshes, then the dashboard is gone from their list and its URL answers 404.
- Given a viewer with a shared dashboard, when they try to change its layout or share it, then the API returns 403.
- Given an admin, then every dashboard is listed.

## Dependencies
- F010 (owners), F012 (who may edit). F011 relies on shares being kept on hand-over.

## Technical Approach
- `dashboards` gains a `dashboard_shares` table and a `shared_with_everyone` column. One query function returns "visible to user", used by the list, the detail and the run routes.
- Web: a Share dialog with a switch and a user picker (from `GET /api/users/directory`, names and emails only, for builders and admins).

## Data and API Impact
- Migration: `dashboards.shared_with_everyone` (default false), `dashboard_shares (dashboard_id, user_id)`, both foreign keys `ON DELETE CASCADE`.
- `GET /api/dashboards/{id}/shares`, `PUT /api/dashboards/{id}/shares` with `{everyone, user_ids}`.
- `GET /api/users/directory` (builders and admins): id, name, email.

## Testing and Verification
- API: visibility per role and share state on list, detail and run; 404 for invisible dashboards.
- Web: the dialog, list marks.
- e2e: a builder shares a dashboard with a viewer; the viewer sees it; another viewer does not.

## Risks and Open Questions
- Shares are per user. If companies want teams or departments, groups can be added later without changing this model.
