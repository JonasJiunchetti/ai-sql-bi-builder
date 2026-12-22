# Deploying to the server

How to run the app on one server over HTTPS, and how to release, check and roll back versions. The decisions behind it are in [foundations](foundations.md) §5.3, §6.4, §7.3 and §9.

After CI passes on `main`, GitHub publishes two images tagged with the commit SHA. You then run `bin/prod deploy` on the server, which downloads them and starts that version. Nothing deploys by itself.

## What you need

- An arm64 Linux server with Docker Engine, Compose v2, git and bash. Your user can run `docker` without `sudo`.
- Ports 80 and 443 open to everyone, in the cloud network and in the server's firewall. Port 80 stays open: certificates are checked through it.
- A DNS name pointing to the server's public IP, for example a DuckDNS one. Give the server a reserved public IP, or the name stops working when the IP changes.
- Docker starting with the server: `sudo systemctl enable --now docker`.

## First deploy

1. **Wait for the images.** On GitHub, the *Release* workflow must have finished for the latest commit on `main`.

2. **Make the images public, once.** On your GitHub profile, open **Packages**. For `ai-sql-bi-builder-api` and `ai-sql-bi-builder-proxy`, open **Package settings** and check that the visibility is **Public**. They contain no secrets.

3. **Get the code** on the server:

   ```bash
   git clone https://github.com/JonasJiunchetti/ai-sql-bi-builder.git
   ```

   ```bash
   cd ai-sql-bi-builder
   ```

4. **Create `.env`** and open it in an editor:

   ```bash
   cp .env.prod.example .env && chmod 600 .env
   ```

   Replace every `change-me`. The file has the commands that create each password and the encryption key. Create new values here; do not copy those of your computer. Save a copy of `ENCRYPTION_KEYS` in your password manager: without it, stored passwords and AI keys cannot be read again.

   Leave `ACME_DIRECTORY_URL` on the staging server for now. Let's Encrypt limits repeated requests, and staging lets you try safely.

5. **Deploy:**

   ```bash
   bin/prod deploy
   ```

   It should end with a warning that the certificate is not trusted by browsers. With the staging server, that means HTTPS works. If it says there is no certificate yet, see [Problems](#problems).

6. **Get the real certificate.** In `.env`, empty the value (`ACME_DIRECTORY_URL=`) and run `bin/prod deploy` again. It should now say `Certificate: trusted`. nginx renews it by itself.

7. **Create your account** and sign in at your address:

   ```bash
   bin/prod create-admin
   ```

8. **Add the AI keys** in the app, on the **Settings** page. With `LLM_TIER=free`, questions in plain language work only on the sample data.

### Check it once

- Restart the server with `sudo reboot`. The app comes back by itself.
- From your computer, only ports 22, 80 and 443 answer.
- Open the app from two networks, for example Wi-Fi and mobile data, and look at `bin/prod logs proxy`. The two addresses must be different. If they are the same, Docker is hiding the visitors' addresses and the sign-in limit would count everyone together.

## Release a new version

Merge to `main`, wait for the *Release* workflow, then on the server:

```bash
bin/prod deploy
```

It checks `.env`, downloads the images, backs up the database, runs the migrations and starts the new version. The app is unavailable for a few seconds. If something fails before the migrations, the running version stays as it is.

When a release adds variables, compare your `.env` with `.env.prod.example`.

## Go back to an older version

```bash
bin/prod deploy <full commit SHA>
```

`git log origin/main` lists them. The database is not taken back. When it has a migration the older version does not know, deploy skips the migrations and warns you. The older version may then fail in places, and the backup taken before the newer deploy may have to be restored.

## Commands

| Command | What it does |
|---|---|
| `bin/prod deploy [sha]` | Release the latest `main`, or a given commit |
| `bin/prod status` | Running version, service health, certificate end date |
| `bin/prod logs [service]` | Follow logs (`proxy`, `api`, `db`, `sampledb`) |
| `bin/prod create-admin` | Create the first admin |
| `bin/prod backup` | Write a dump of the app database to `backups/` |

## Backups

Every deploy writes a dump to `backups/` first. These files stay on the server, so losing the server loses them too, and old ones are not deleted. Nightly backups outside the server and a restore command are planned in [F018](../specs/features/018-backups-and-restore.md).

## Problems

| What you see | What to check |
|---|---|
| The images could not be downloaded | The *Release* workflow finished for that commit, and both packages are public |
| No HTTPS certificate yet | The DNS name points to this server, port 80 is open, and `bin/prod logs proxy`. If the name has an IPv6 record that is not this server's, remove it |
| The migration failed | The app containers were not changed. The error is printed above the message |
| The stack is not healthy | `bin/prod status`, then `bin/prod logs api`. `bin/prod deploy <previous sha>` goes back |
| `POSTGRES_PASSWORD` changed in `.env` and the api cannot connect | The password is stored in the database when it is first created. Put the old value back |
