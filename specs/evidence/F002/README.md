# F002 evidence

Checked on 2026-12-13 in Chrome at `http://localhost:8080`, against the running stack.

| Criterion | Result | Evidence |
|---|---|---|
| "Add sample database" adds it to the list; it opens to `supply_chain_products` with columns and comments | Pass | [sample-in-list.jpg](sample-in-list.jpg), [sample-schema.jpg](sample-schema.jpg) |
| The sample is not offered again once added | Pass | [sample-in-list.jpg](sample-in-list.jpg) |
| Wrong password, unknown host, unreachable port: specific message within 10 s, nothing saved | Pass. Slowest case 8.6 s | [wrong-password-test.jpg](wrong-password-test.jpg), [wrong-password-save.jpg](wrong-password-save.jpg), [unknown-host.jpg](unknown-host.jpg), [closed-port.jpg](closed-port.jpg), [no-answer-test.jpg](no-answer-test.jpg), [no-answer-save.jpg](no-answer-save.jpg), timings in [failed-connections.txt](failed-connections.txt) |
| No response has the password; the stored value is not the plain password | Pass | [failed-connections.txt](failed-connections.txt), [stored-password.txt](stored-password.txt) |
| Empty key: stack healthy, saving explains how to create the key | Pass | [stack-healthy-with-empty-key.txt](stack-healthy-with-empty-key.txt), [no-encryption-key.jpg](no-encryption-key.jpg) |
| Key changed after saving: the user is told to delete and add again | Pass. The api ran with another key for this check only | [key-changed.jpg](key-changed.jpg) |
| A role that can read no tables: the view says so | Pass. Used a temporary role, removed afterwards | [no-readable-tables.jpg](no-readable-tables.jpg) |

Also seen: the form ([connection-form.jpg](connection-form.jpg)), a successful test
([connection-works.jpg](connection-works.jpg)) and the confirmation before deleting
([delete-confirmation.jpg](delete-confirmation.jpg)).

Only checked by automated tests, not in Chrome: refusing the app's own database, and a duplicate name.

## Defect found and fixed

After `bin/dev up` recreated the api container, which is what the missing-key message asks for, the proxy
answered 502: nginx had cached the old container address. `infra/nginx/default.conf` now resolves service
names again at run time. Verified by swapping the addresses of api and web without restarting the proxy.
