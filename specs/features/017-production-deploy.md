# F017: Production Deploy

## Status
in-progress

Built and tested locally on amd64 with a test certificate server (2026-12-21). Left before `done`: the arm64 build and the first Release run on GitHub, then the server checks: a real certificate, a reboot, the open ports seen from outside, and two client IPs seen as different.

## Source
- Small feature: "run the app on the owner's OCI server over HTTPS, and release new versions to it." Foundations change of 2026-12-21 ([foundations](../../docs/foundations.md) §5.3, §6.4, §7.3, §9).

## Objective
The owner opens the app at its own HTTPS address and signs in. They release a new version, or go back to an older one, with one command on the server.

## Scope
- Included: production images; `compose.prod.yaml`; the production nginx config with automatic certificates; `release.yml`; a CI check of the production stack; `bin/prod` with `deploy`, `status`, `logs`, `create-admin` and a local `backup`; `.env.prod.example`; `.dockerignore`; a setup guide in `docs/deploy.md`; the README status line, which still describes M1.
- Excluded: backup upload, schedule, cleanup and restore ([F018](018-backups-and-restore.md)); staging; automatic deploys; deploys without downtime; monitoring and alerts; a full Content-Security-Policy; creating OCI or DuckDNS resources.

## Requirements
- FR-1 (images): the api and proxy production images build for arm64 as foundations §5.3 describes. They contain no dev dependency, no `.env` and no sample CSV. `.dockerignore` keeps those files out of the build context.
- FR-2 (stack): `compose.prod.yaml` starts `proxy`, `api`, `db` and `sampledb` without any other compose file. Only `proxy` publishes ports: 80 and 443.
- FR-3 (HTTPS): nginx gets and renews the certificate for `APP_DOMAIN` by itself. Certificates survive a restart and a new deploy. `ACME_DIRECTORY_URL` selects the certificate server: Let's Encrypt by default, its staging server for a first try, a test server in CI.
- FR-4: Plain HTTP requests for `APP_DOMAIN` are redirected to HTTPS, except the certificate check. Requests for any other host name are refused on both ports.
- FR-5 (web app): the proxy serves the built app. Unknown paths outside `/api/` return `index.html`. Files with a hash in their name are cached for a long time; `index.html` is always checked again.
- FR-6 (hardening): responses carry HSTS (this host only, no preload), `X-Content-Type-Options`, `Referrer-Policy` and a rule against being shown in a frame. `POST /api/auth/login` is limited per client IP; over the limit it returns 429 in the API's error format.
- FR-7: The proxy replaces any `X-Forwarded-*` and `X-Real-IP` headers sent by the client.
- FR-8 (release): when CI passes for a push to `main`, `release.yml` builds that commit and pushes both images tagged with its full SHA. A pull request never publishes an image.
- FR-9 (deploy): `bin/prod deploy [sha]` uses the latest `origin/main` when no SHA is given. In order, it: checks `.env`; downloads both images; backs up the database if one exists; switches the checkout to the same SHA; runs migrations; starts the stack; waits until it is healthy. A failure before the migrations leaves the running version untouched.
- FR-10 (rollback): deploying an older SHA works the same way. When the database has a migration the older version doesn't know, the migration step is skipped with a clear warning that a restore may be needed.
- FR-11 (`.env` check): deploy refuses, naming the variable, when a required value is missing or still a placeholder, when `APP_ENV` is not `production`, or when other users can read the file. It never prints a value.
- FR-12 (other commands): `status` shows the running SHA, service health and certificate end date. `logs [svc]` follows logs. `create-admin` runs the existing command.
- FR-13 (backup): `bin/prod backup` writes a dated dump of the app database that only the server's user can read. An incomplete dump is never left under a final name.
- FR-14 (CI): a CI job builds the production images and starts the production stack against a test certificate server.

## Business Rules and Constraints
- Foundations §9: production secrets exist only in the server's `.env`.
- Production starts with `LLM_TIER=free`, so questions work only on the sample database until the owner sets paid keys.
- The server uses the synthetic sample fixture; the original CSV has an unconfirmed license and is not in the repo.
- `bin/prod` needs only Docker, git and bash on the server.

## Acceptance Criteria
- Given a new server with a valid `.env`, when the owner runs `bin/prod deploy`, then `https://APP_DOMAIN` shows the sign-in page with a trusted certificate.
- Given the running stack, when someone opens `http://APP_DOMAIN/dashboards`, then they are redirected to the same path over HTTPS.
- Given the running stack, when a request uses the server's IP address or another host name, then the app does not answer.
- Given the first admin, when they sign in, then the session cookie is `Secure`, and saving a change passes the origin check.
- Given a page such as a dashboard, when it is reloaded, then the same page opens instead of a 404.
- Given one IP that sends many sign-in attempts quickly, then it gets 429 while another IP can still sign in.
- Given a restart, when the stack is healthy again, then the same certificate is used and no new one is requested.
- Given a SHA with no published image, when it is deployed, then the command fails with a clear message and the running version keeps working.
- Given a deployed version, when an older SHA is deployed, then the older version runs, or the warning of FR-10 is shown.
- Given `.env` with a placeholder password, when deploy runs, then it stops and names the variable without its value.
- Given a server reboot, then the app comes back by itself.
- Given the server, when its public ports are checked from outside, then only 22, 80 and 443 answer.

## Dependencies
- F010 (sign-in and `create-admin`) and F014 (encryption keys).
- External: the OCI server, a DuckDNS name pointing to it, Let's Encrypt, GitHub Actions and GHCR.

## Technical Approach
Proposed unless marked confirmed.
- **ACME:** confirmed: `nginx:1.30-alpine` ships module 0.4.1, checked on amd64. It needs `load_module` in the main context, so production uses its own `nginx.conf`, a `resolver`, and a listener on port 80. Its state directory holds private keys and goes in a named volume. The module's `contact` setting is optional and stays unset, so no email address is sent.
- **nginx config:** a template filled from `APP_DOMAIN` and `ACME_DIRECTORY_URL`. Keep the re-resolving upstream from `infra/nginx/default.conf`, so a recreated api does not end in 502.
- **Health:** the proxy health check uses a listener reachable only inside the container, so the stack becomes healthy before the first certificate arrives. `deploy` then checks HTTPS separately and reports a missing certificate as a warning with the likely causes (DNS, port 80).
- **Release:** `release.yml` runs on `workflow_run` of CI, only for a successful `push` to `main` in this repository, and checks out that run's commit. Actions are pinned to SHAs. It uses a native arm64 runner.
- **Matching config:** compose file, seed script and images always come from the same SHA. `bin/prod` loads fully before running, because the checkout replaces it.
- **Migrations:** a one-off `api` container runs `alembic upgrade head` before the new api starts.
- **CI job:** Pebble, Let's Encrypt's test server, runs from an extra compose file used only in CI.
- **Delivery:** one pull request; the server steps follow after merge, guided by `docs/deploy.md`.

## Data and API Impact
- No new migration, route or API contract.
- Creates new production volumes for the databases and certificates. No `bin/prod` command deletes a volume.

## Testing and Verification
- CI job (FR-14): valid HTTPS from the test server, HTTP redirect, wrong host refused, app fallback, security headers, sign-in over HTTPS with a `Secure` cookie, the sign-in limit, only ports 80 and 443 published, and the same certificate after a restart.
- `bin/prod`: `.env` refusals, missing image, unknown database migration, and a backup that fails midway.
- Images: no dev tools, no `.env`, not running as root (api).
- Existing: `bin/dev lint`, `bin/dev typecheck`, `bin/dev test`, `bin/dev e2e`.
- On the server: first with Let's Encrypt staging, then the real certificate; a reboot; a rollback; an outside port check; two client IPs seen as different in the logs.

## Risks and Open Questions
1. The ACME module is young (0.4.1), but the CI job gets, serves and reuses a certificate with it. A real Let's Encrypt certificate is still untested.
2. If Docker on the server hides client IPs, the per-IP limit would affect everyone at once. Checked on the server before real use.
3. New GHCR packages may start private; the owner then makes them public once.
4. Let's Encrypt limits repeated requests, so the first try uses staging.
5. A deploy causes a short interruption, which is accepted for a personal project.
6. Certificates are stored per certificate server, so switching from staging to the real one never reuses the staging certificate.
