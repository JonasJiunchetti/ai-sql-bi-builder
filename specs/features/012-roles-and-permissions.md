# F012: Roles and Permissions

## Status
done. Evidence: [F012](../evidence/F012/README.md)

## Source
Milestone M3 in [`../product.md`](../product.md) ("their role decides what they can do") and its Decisions: viewers, builders, admins.

## Objective
Executives open dashboards without the tools they don't need, builders do the analysis, and only admins touch database connections and accounts. The api enforces it; the app hides what a role cannot use.

## Scope
- Included: a permission check on every existing `/api` route; the app's navigation and pages per role.
- Excluded: which dashboards a user can see (F013); per-connection permissions; custom roles.

## Requirements
- FR-1: The permissions are:

| Action | Viewer | Builder | Admin |
|---|---|---|---|
| Open dashboards they can see (F013), change the date range, refresh | ✓ | ✓ | ✓ |
| See connection names on dashboards | ✓ | ✓ | ✓ |
| Open a connection page, read its schema, ask questions, run SQL | — | ✓ | ✓ |
| Create dashboards, save charts, edit their own dashboards | — | ✓ | ✓ |
| Add, test and delete connections | — | — | ✓ |
| Manage users (F011) | — | — | ✓ |

- FR-2: A viewer's app shows only Dashboards and the user menu. Connections, the save dialog, "Edit layout", tile settings and delete buttons are not shown.
- FR-3: A builder's app shows Connections without "Add connection" and without delete buttons.
- FR-4: A refused request returns `403 forbidden` with a message naming what the role cannot do.

## Business Rules and Constraints
- Every route declares its minimum role; a test lists all routes and fails on any route without one.
- A viewer runs a chart only through a dashboard they can see (`/charts/{id}/run`), never as free SQL, so the guard and the saved SQL still decide what runs.
- Editing another builder's dashboard is not allowed to builders; admins can edit any dashboard.

## Acceptance Criteria
- Given a viewer, when they call `POST /api/connections/{id}/query` or `POST /api/questions`, then the API returns 403 and nothing runs.
- Given a viewer, when they open a dashboard they can see, then every tile runs and the date range works.
- Given a viewer, then the app has no Connections link and no edit, save or delete controls.
- Given a builder, when they try to add or delete a connection, then the API returns 403.
- Given a builder, when they try to change the layout of another builder's dashboard, then the API returns 403; an admin can.
- Given a role change by an admin, when the user's next request arrives, then the new role applies (their sessions were ended, F011).

## Dependencies
- F010 (current user and role), F011 (role changes), F013 (which dashboards are visible).

## Technical Approach
- `require_role("builder")` and friends from `accounts` on each router or route; ownership checks in `dashboards` service functions.
- Web: `GET /api/auth/me` returns the role; one `can(action)` helper drives what is shown.

## Data and API Impact
- No new table or route; existing routes gain 403 answers.

## Testing and Verification
- API: a table test of every route against each role.
- Web: rendering per role.
- e2e: a viewer journey (sign in, open a shared dashboard, set a date range, see no edit controls).

## Risks and Open Questions
- Builders can query any connection an admin added. Per-connection permissions are out of scope until a client asks.
