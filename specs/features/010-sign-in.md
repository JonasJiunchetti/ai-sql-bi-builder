# F010: Sign In

## Status
done. Evidence: [F010](../evidence/F010/README.md)

## Source
Milestone M3 in [`../product.md`](../product.md) ("sign in with their own account") and its Decisions (the app's own accounts, single tenant).

## Objective
Nobody reaches the app's data without signing in. The first admin is created from the command line, and every dashboard has an owner from now on.

## Scope
- Included: the `users` and `sessions` tables; sign-in and sign-out; changing one's own password; a forced password change after a temporary password; `bin/dev create-admin`; every `/api` route behind sign-in; dashboard ownership; existing connections and dashboards handed to the first admin; e2e and CI signing in.
- Excluded: creating other users, roles beyond the first admin, and resets by an admin (F011); permission checks per role (F012); sharing (F013); Google or Microsoft sign-in; e-mail of any kind; "remember me"; two-factor sign-in.

## Requirements
- FR-1: A user has an email (the sign-in name, stored lower-case, unique), a display name, a role (`viewer`, `builder` or `admin`), a password hash, a `must_change_password` flag, a failed-attempt counter and a lock time.
- FR-2: `bin/dev create-admin` asks for email, name and password (twice, without echo) and creates an admin. It refuses when any admin exists. Ownerless dashboards (from before M3) are given to this admin in the same transaction.
- FR-3: The sign-in page asks for email and password. On success the api sets the session cookie and the app opens the page that was asked for, or Dashboards. On failure it shows one message, "Wrong email or password", whatever was wrong.
- FR-4: After 10 failed attempts in a row an account cannot sign in for 15 minutes; the page says to wait, without saying whether the email exists. A success resets the counter.
- FR-5: Signed-in pages show the user's name and a menu with "Change password" and "Sign out". Sign-out ends the session on the server.
- FR-6: With `must_change_password`, every page leads to "Choose a new password" until it is changed; the api refuses everything else with `403 password_change_required`.
- FR-7: Every `/api` route needs a session except `GET /api/health` and `POST /api/auth/login`. Without one the api returns `401 not_signed_in` and the app shows the sign-in page.
- FR-8: Requests that change data with an `Origin` header other than the app's own are refused with `403 bad_origin`.
- FR-9: A new dashboard belongs to the user who created it.

## Business Rules and Constraints
- Sessions and passwords follow foundations Part B, "Password hashing" and "Sign-in sessions and roles" (both [LOCKED]): server-side sessions, only the token's SHA-256 stored, idle and maximum lifetimes from settings, cookie rules from §7.1.
- Changing one's own password asks for the current one and ends the user's other sessions.
- The api never says whether an email exists.

## Acceptance Criteria
- Given no admin, when `bin/dev create-admin` runs, then an admin exists and the pre-M3 dashboards belong to them; run again, it refuses.
- Given the right email in another letter case and the right password, then sign-in works.
- Given a wrong password, or an unknown email, then the same message is shown and the response takes about as long.
- Given 10 wrong passwords in a row, then the 11th attempt with the right password is refused, and it works again after 15 minutes.
- Given no session, when any page or `/api` route other than health and login is requested, then the sign-in page or a 401 is the answer.
- Given a signed-in user, when they sign out, then the old cookie no longer works, even if replayed.
- Given a session unused for longer than `SESSION_IDLE_DAYS`, then it no longer works.
- Given `must_change_password`, when the user signs in, then they must choose a new password before anything else.
- Given a `POST` with `Origin: http://evil.example`, then it is refused and nothing changes.
- Given a fresh clone, when CI runs, then lint, typecheck, tests and the three e2e journeys pass with sign-in in place.

## Dependencies
- F006: dashboards gain an owner.
- F009: e2e journeys and CI must sign in.
- Foundations: the two M3 Part B blocks and the `bin/dev create-admin` core change, all [LOCKED] on 2026-12-20.

## Technical Approach
- New api module `accounts`: models, hashing, session service, `current_user` and `require_role(...)` dependencies, `auth` router. Other modules import only its `__init__`.
- The "signed in by default" rule is a router-level dependency added in `create_app()`, with an explicit allow-list of the two open routes.
- `bin/dev create-admin` runs `python -m bibuilder.cli create_admin` in the api container. `bin/dev e2e` and `bin/dev ci-env` create a throwaway admin from env values that exist only in those stacks; e2e journeys sign in through `/api/auth/login` in a shared helper.
- Web: `features/auth/` holds the sign-in page, the forced change page and the user menu. A guard around the routes asks `GET /api/auth/me`, and the shared client sends a 401 back to the sign-in page.

## Data and API Impact
- Migration `0005`: `users`, `sessions`; `dashboards.owner_id` (nullable at first, a foreign key to `users`).
- `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `POST /api/auth/password`.
- Every existing route answers 401 without a session.

## Testing and Verification
- Unit: hashing and rehash, token hashing, lockout counter, lifetimes.
- API: each FR above, including the open-route list (a test fails if a new route is open by accident), Origin check, and `create-admin` refusal.
- Web: sign-in form, redirect after sign-in, forced change, 401 handling.
- e2e: the three F009 journeys sign in first; a new journey signs in and out.
- Security review before merge.

## Risks and Open Questions
- Sign-in through a public network is not planned yet (local only, foundations §1). The `Secure` flag turns on outside local.
- The lockout can be used to keep a known user out for 15 minutes. Accepted for a small single-tenant app.
