# F013 evidence

| Criterion | Result | Evidence |
|---|---|---|
| A builder's dashboard shared with one viewer: that viewer sees it; another viewer gets 404 for it and does not see it in the list | Pass. Bia Builder shared "Bia orders" with Vera Viewer from the Share dialog. Vera's list shows it as "Shared with you · By Bia Builder", and she opened it and ran a tile with a date range (200). Victor Viewer's list is empty. His detail and tile-run requests got 404 `dashboard_not_found`, the same body as for an id that does not exist, and the page says "This dashboard does not exist." | [share-dialog-vera.jpg](share-dialog-vera.jpg), [vera-list-shared-with-you.jpg](vera-list-shared-with-you.jpg), [victor-list-without-it.jpg](victor-list-without-it.jpg), [victor-url-not-found.jpg](victor-url-not-found.jpg), [checks.txt](checks.txt) |
| With "Everyone in the company" on, every user sees it | Pass. Ana Admin switched it on for "Pre-M3 revenue". Vera, Victor, Beto (now a viewer) and Bia each list it marked "Everyone" and open it (200) | [share-dialog-everyone.jpg](share-dialog-everyone.jpg), [victor-list-everyone.jpg](victor-list-everyone.jpg), [checks.txt](checks.txt) |
| After a share is removed, the viewer's refreshed list no longer has the dashboard and its URL answers 404 | Pass. Bia unticked Vera and saved, which left no share rows. Vera's reloaded list has only "Pre-M3 revenue". Her detail request got 404, and the page says "This dashboard does not exist." | [vera-list-after-removal.jpg](vera-list-after-removal.jpg), [checks.txt](checks.txt) |
| A viewer with a shared dashboard who tries to change its layout or share it gets 403 | Pass. Vera got `403 forbidden` on `PUT …/layout`, `PUT …/shares` and `GET …/shares`, and nothing changed. Her page has no Share button. A builder who can see another builder's dashboard gets "Only the owner of this dashboard or an admin can change it." (`test_shares_give_view_access_only`) | [checks.txt](checks.txt) |
| An admin lists every dashboard | Pass. Ana lists all 5 dashboards in the database, including "Bia orders", which was then shared with nobody but Vera | [admin-list-all.jpg](admin-list-all.jpg), [checks.txt](checks.txt) |

Other checks:
- **New dashboards are shared with nobody.** After migration 0006, every existing dashboard had `shared_with_everyone = false` and no share rows. Vera saw nothing until Bia shared.
- **A handed-over dashboard keeps its shares** (the open item in [F011's evidence](../F011/README.md)). Builder Hugo Handover shared "Hugo pipeline" with Victor. Ana deleted Hugo and received the dashboard, and the share to Victor stayed. Victor still lists and opens it, now "By Ana Admin" ([checks.txt](checks.txt), `test_a_handed_over_dashboard_keeps_its_shares`).
- **The picker leaves out the owner and admins.** Bia's dialog offered Beto, Vera and Victor, but not Bia or Ana. The API drops the owner, admins and repeated ids. An unknown user id answers `422 unknown_users` and changes nothing.
- **Cascades.** Deleting a user removes their shares, and so does deleting the dashboard (`test_deleting_a_user_or_the_dashboard_removes_the_share`).
- **Every route still declares its minimum role.** The two share routes were added to the F012 table, which now lists 32 routes.
- **Web** (`share.test.tsx`): list marks and owner, the dialog's offered people, filter and save body, and who is offered Share.
- **e2e journey** (`share-dashboard.spec.ts`): a builder shares a dashboard with one viewer from the dialog. That viewer sees it marked "Shared with you"; another viewer does not, and gets "This dashboard does not exist." at its URL. `viewer.spec.ts` now shares its dashboard with the viewer first ([automated-tests.txt](automated-tests.txt)).

## How this was checked

Checked on 2026-12-20 against commit `56d20c0`, in a cloud session, not on the owner's machine.
- **How the stack ran.** The dev stack was still running from the F012 check and was migrated to 0006 with `bin/dev migrate`. It had Ana Admin, Vera Viewer, Victor Viewer, Beto (a viewer since F011), Bia Builder, and five dashboards.
- **How the checks were driven.** Scripted headless Chromium (Playwright) at `http://localhost:8080`. Sharing went through the Share dialog. The 403 and 404 checks, and Hugo's set-up, called `/api` with a signed-in browser context.
- **Same limits as [F010](../F010/README.md#how-this-was-checked).**
  - No real AI model: `LLM_PROVIDER=fake`.
  - The synthetic sample-data fixture was loaded instead of `sampledb.csv`.
  - The Dockerfiles, compose override and `bin/dev e2e` copy were changed for the sandbox only, and none of that is committed.
