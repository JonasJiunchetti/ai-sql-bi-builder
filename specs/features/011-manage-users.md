# F011: Manage Users

## Status
done. Evidence: [F011](../evidence/F011/README.md)

## Source
Milestone M3 in [`../product.md`](../product.md) and its Decisions: three roles, admin-created accounts, hard delete with the admin choosing who receives the dashboards.

## Objective
An admin adds the company's executives and employees, gives each a role, helps them back in when they forget a password, and removes them for good when they leave, without losing their dashboards.

## Scope
- Included: an admin-only Users page; creating a user with a temporary password; changing a role; resetting a password; deleting a user for good with the hand-over of their dashboards.
- Excluded: self sign-up, invitations by e-mail, disabling without deleting, activity or "last seen" tracking (owner decision: no inactive-user tracking), bulk import.

## Requirements
- FR-1: Users page (admin only): name, email, role, and the number of dashboards each owns.
- FR-2: "Add user": name, email, role and a temporary password typed by the admin. The user must change it at the first sign-in (F010 FR-6).
- FR-3: "Change role" sets viewer, builder or admin. Demoting a user who owns dashboards to viewer asks the admin to choose the builder or admin who receives them, as in FR-5.
- FR-4: "Reset password" sets a new temporary password chosen by the admin and ends the user's sessions.
- FR-5: "Delete user" deletes the account for good. If the user owns dashboards, the admin must choose a builder or admin to receive all of them before the delete is allowed. The dialog names the dashboards and the receiver.
- FR-6: The admin cannot delete or demote their own account, and the last admin cannot be deleted or demoted.

## Business Rules and Constraints
- A delete is one transaction: dashboards move to the receiver, then the user's shares (F013) and sessions go, then the user row. Nothing else of the user is kept.
- The receiver keeps the dashboards' existing shares, layout and charts unchanged.
- A role change, a reset and a delete end that user's sessions at once (foundations constraint 6).
- Emails are unique, compared without letter case.

## Acceptance Criteria
- Given an admin, when they add a viewer with a temporary password, then the viewer can sign in and must choose a new password first.
- Given a builder who owns two dashboards, when the admin deletes them without choosing a receiver, then the delete is refused; with a receiver, the builder is gone and both dashboards belong to the receiver with their shares unchanged.
- Given a viewer as the chosen receiver, then the API refuses it.
- Given a deleted user's old session cookie, then it no longer works.
- Given the only admin, when they try to delete or demote themselves, then it is refused with a clear message.
- Given a builder demoted to viewer who owns dashboards, then the admin must choose a receiver, as for a delete.
- Given a non-admin, when they call any `/api/users` route, then the API returns 403.
- Given an email already used, in any letter case, then adding the user is refused.

## Dependencies
- F010: accounts, sessions and ownership.
- F013: shares are removed with the user and kept on handed-over dashboards. If F013 is not done yet, this rule applies when it lands.

## Technical Approach
- `accounts` gains the users router. Hand-over needs `dashboards`, which depends on `accounts`, so `accounts` exposes a "user is leaving" hook that `dashboards` registers in `create_app()`, as `connections` does for its usage check (architecture, M2).
- Web: `features/users/` with the list, the add and edit dialogs, and a delete dialog that loads the user's dashboards and a receiver select.

## Data and API Impact
- `GET /api/users`, `POST /api/users`, `PATCH /api/users/{id}` (name, role, with `receiver_id` when needed), `POST /api/users/{id}/password`, `DELETE /api/users/{id}?receiver_id=`.
- No new table.

## Testing and Verification
- API: every acceptance criterion; the transaction rolls back when a step fails.
- Web: dialogs, the receiver select listing only builders and admins, refusal messages.
- e2e: an admin adds a builder; the builder signs in, changes the password, creates a dashboard; the admin deletes the builder and hands the dashboard to themselves.

## Risks and Open Questions
- The admin types the temporary password and must pass it on outside the app. Accepted until e-mail exists.
