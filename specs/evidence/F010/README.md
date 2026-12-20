# F010 evidence

| Criterion | Result | Evidence |
|---|---|---|
| No admin: `bin/dev create-admin` creates one and the pre-M3 dashboards belong to them; run again, it refuses | Pass. A dashboard saved with no owner ("Pre-M3 revenue") was given to the new admin. A short password was refused first, and the second run refused before asking for a password | [create-admin.txt](create-admin.txt) |
| The right email in another letter case and the right password sign in | Pass. `ANA.ADMIN@EXAMPLE.COM` signed in, and the asked-for page `/dashboards/1` opened | [signed-in-pre-m3-dashboard-opens.jpg](signed-in-pre-m3-dashboard-opens.jpg), [checks.txt](checks.txt) |
| A wrong password, or an unknown email: the same message, about the same time | Pass. Both get `401 wrong_credentials` "Wrong email or password.". Five tries each took 66–87 ms and 63–128 ms: an unknown email is checked against a dummy Argon2 hash. The automated test found and fixed a first version that skipped the hash for unknown emails | [wrong-email-or-password.jpg](wrong-email-or-password.jpg), [checks.txt](checks.txt) |
| 10 wrong passwords in a row: the 11th with the right password is refused; it works again after 15 minutes | Pass. `429 account_locked`, locked for 14:59. The lock time was then moved to the past in the database instead of waiting 15 minutes, and the right password worked | [locked-after-10-failures.jpg](locked-after-10-failures.jpg), [checks.txt](checks.txt) |
| No session: every page leads to sign-in, every `/api` route but health and login answers 401 | Pass in the browser for pages and a sample of routes. The api test `test_without_a_session_every_route_but_two_is_401` calls every route in the API description, plus the API docs | [no-session-sign-in-page.jpg](no-session-sign-in-page.jpg), [checks.txt](checks.txt), [automated-tests.txt](automated-tests.txt) |
| Sign out: the old cookie no longer works, even if replayed | Pass. The cookie copied before sign-out was replayed in a new browser context: 401 | [user-menu.jpg](user-menu.jpg), [signed-out.jpg](signed-out.jpg), [checks.txt](checks.txt) |
| A session unused for longer than `SESSION_IDLE_DAYS` no longer works | Pass. A session last used 7 days and 1 minute ago got 401; one used 6 days 23 hours ago still worked. Its time was changed in the database | [checks.txt](checks.txt) |
| `must_change_password`: a new password before anything else | Pass. After sign-in, and on any other page, the app shows "Choose a new password"; the api answers `403 password_change_required`. After the change, Dashboards opened. The user was added in the api container, because adding users in the app is F011 | [temporary-password-must-change.jpg](temporary-password-must-change.jpg), [after-new-password.jpg](after-new-password.jpg), [checks.txt](checks.txt) |
| A `POST` with `Origin: http://evil.example` is refused and nothing changes | Pass. `POST` and `DELETE` got `403 bad_origin`; still 1 dashboard. The same `POST` from the app's own origin worked | [checks.txt](checks.txt) |
| A fresh clone: CI passes lint, typecheck, tests and the e2e journeys with sign-in | Partly checked. All four suites pass here, including the three F009 journeys and a new sign-in journey, which all sign in. `bin/dev ci-env` was run in a fresh clone of the branch and wrote the throwaway e2e admin password. GitHub Actions itself did not run: no pull request is open yet | [automated-tests.txt](automated-tests.txt) |

Other checks:
- The session cookie is `HttpOnly`, `SameSite=Lax`, host-only, 30 days, 43 characters (256 bits). The database holds only its 32-byte SHA-256 ([checks.txt](checks.txt)).
- It is not `Secure` here, because `APP_ENV` is `ci` on this stack. The flag is on outside `local`, `test` and `ci`: those three run on this machine over plain HTTP.
- A security review of the auth code before the commit found no exploitable issue. Its one follow-up, that routes ask only for "signed in" until F012, is F012's work.

## How this was checked

Checked on 2026-12-20, at commit `9a432b8` (the F010 feature commit) plus its evidence commit, in a cloud session, not on the owner's machine.
- **How the stack ran.** The stack ran with `bin/dev up`, `bin/dev migrate` and `bin/dev create-admin`. The create-admin prompts were answered through a pseudo-terminal (`script`).
- **How the checks were driven.** Scripted headless Chromium (Playwright) at `http://localhost:8080`, with `psql` in the db container to set times and read results.
- **No real AI model.** `LLM_PROVIDER=fake` (no keys in this session).
- **Synthetic sample data.** `sampledb.csv` is not in the repo, so the committed 12-row fixture was loaded. The pre-M3 dashboard and its connection were written straight to the app database, as an M2 install would have them.
- **Sandbox-only build changes, not committed.**
  - The images were built from copies of the two Dockerfiles with the session proxy, its CA certificate and HTTPS Debian mirrors added, and with `HOST_UID`/`HOST_GID` 1000 through a compose override kept outside the repository.
  - npm in the web and e2e containers reached the registry through a small local TCP forwarder to the proxy.
  - `bin/dev e2e` ran from a copy of `bin/dev` that only adds those override files to its `-f` list and sets the UID to 1000.
  - The app code, compose files and `bin/dev` logic were used as they are.
