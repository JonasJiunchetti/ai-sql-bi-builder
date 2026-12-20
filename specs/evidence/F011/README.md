# F011 evidence

| Criterion | Result | Evidence |
|---|---|---|
| An admin adds a viewer with a temporary password; the viewer can sign in and must choose a new password first | Pass. "Victor Viewer" was added from the Users page and signed in with the temporary password. The app opened "Choose a new password", then Dashboards | [add-user-dialog.jpg](add-user-dialog.jpg), [new-viewer-must-choose-password.jpg](new-viewer-must-choose-password.jpg), [checks.txt](checks.txt) |
| A builder owning two dashboards: a delete without a receiver is refused; with a receiver the builder is gone and both dashboards belong to the receiver, shares unchanged | Pass for the delete and the hand-over. Without a receiver: `409 receiver_required` naming both dashboards, and the dialog's button stays disabled. With Ana Admin chosen: no user row and no session left, and both dashboards belong to Ana. Shares do not exist until F013; [F013's evidence](../F013/README.md) checks that a handed-over dashboard keeps them | [delete-needs-receiver.jpg](delete-needs-receiver.jpg), [delete-receiver-chosen.jpg](delete-receiver-chosen.jpg), [after-delete.jpg](after-delete.jpg), [checks.txt](checks.txt) |
| A viewer as the chosen receiver: the API refuses it | Pass. `422 invalid_receiver`. The dialog lists only builders and admins, without the user being deleted | [checks.txt](checks.txt) |
| A deleted user's old session cookie no longer works | Pass. Bruno's cookie, copied before the delete, got 401 | [checks.txt](checks.txt) |
| The only admin cannot delete or demote themselves, with a clear message | Pass. `409 not_allowed`: "You cannot delete your own account. Ask another admin." and "You cannot change your own role. Ask another admin." Their own row has no action buttons. The separate last-admin rule (another admin cannot remove the last admin) is covered by `test_the_last_admin_cannot_be_deleted_or_demoted` | [users-list.jpg](users-list.jpg), [checks.txt](checks.txt), [automated-tests.txt](automated-tests.txt) |
| A builder who owns dashboards, demoted to viewer: the admin must choose a receiver, as for a delete | Pass. Without one: `409 receiver_required`. With Ana chosen in the dialog, "Beto margins" moved to Ana, and Beto's session ended with the role change | [demote-needs-receiver.jpg](demote-needs-receiver.jpg), [checks.txt](checks.txt) |
| A non-admin calling any `/api/users` route gets 403 | Pass. A viewer and a builder got 403 `forbidden` on all five routes. Message: "Your role (viewer) cannot manage users." | [checks.txt](checks.txt) |
| An email already used, in any letter case, is refused | Pass. `VICTOR.viewer@example.COM` was refused with "There is already a user with the email …", and still only one user has that email | [email-taken.jpg](email-taken.jpg), [checks.txt](checks.txt) |

Other checks:
- **Reset password.** It ended Victor's session. His old password stopped working, and the temporary one signed in with `must_change_password`. It also clears a lockout ([reset-password.jpg](reset-password.jpg), api test).
- **One transaction.** `test_a_delete_that_fails_half_way_changes_nothing` makes the step after the hand-over fail. The user and the dashboard's owner stay as they were.
- **e2e journey** (`manage-users.spec.ts`): an admin adds a builder, the builder signs in, changes the password and saves a dashboard, and the admin deletes the builder and takes the dashboard ([automated-tests.txt](automated-tests.txt)).

## How this was checked

Checked on 2026-12-20 against commit `63b1208`, in a cloud session, not on the owner's machine.
- **How the stack ran.** The dev stack was still running from the F010 check, with the admin Ana Admin and the pre-M3 dashboard.
- **How the checks were driven.** Scripted headless Chromium (Playwright) at `http://localhost:8080`. Some steps called `/api` with a signed-in browser context, for example the builders creating dashboards and the 403 checks.
- **Not on this stack yet.** Role checks on the other routes are F012, so the builders here could create dashboards even before F012.
- **Same limits as [F010](../F010/README.md#how-this-was-checked).**
  - No real AI model: `LLM_PROVIDER=fake`.
  - The synthetic sample-data fixture was loaded instead of `sampledb.csv`.
  - The Dockerfiles, compose override and `bin/dev e2e` copy were changed for the sandbox only, and none of that is committed.
