# Askboard

**Ask your company's data a question in plain language, and turn the answers into a dashboard you can present.**

![Building a dashboard in Askboard: asking questions, saving the charts, arranging them and presenting the result](docs/images/create-dashboard.gif)

<sub>Sample data, not real results. The recording is sped up and replays saved AI answers.</sub>

## Who it's for

Askboard is for executives and sales or production managers who decide from reports, and for the people who prepare those reports. You connect the database your company already has, ask what you want to know, and keep the answers you'll need again.

## How it works

1. **Ask.** Type a question the way you would say it, in your own language: *"What is the total revenue by product type?"* You get a chart, the numbers behind it and a short explanation of how they were calculated.
2. **Save.** Keep the answer as a chart on a dashboard. The dashboard runs again on current data every time you open it.
3. **Present.** Arrange the charts, pick the period you want to talk about and switch to Present mode for a clean, full-screen view.

## What you can do

- **Choose the right chart.** Bars, lines, areas, pies, scatter plots and large single numbers.
- **Look at one period.** One date range filters the dashboard, for example last month for a monthly meeting. A chart it can't apply to says so.
- **Share with the right people.** Show a dashboard to the whole company or only to the people you choose.
- **Give each person the right access.** *Viewers* open the dashboards shared with them. *Builders* also ask questions and create dashboards. *Admins* also manage databases, people and settings.
- **Present in light or dark.** Pick the look that suits the room.

![A sales dashboard in Present mode with the dark look: large totals, revenue by month and share by category](docs/images/dashboard-dark.png)

<sub>Present mode in dark, with made-up data.</sub>

## Your data stays yours

- **It only reads.** Askboard never changes anything in your database.
- **The AI doesn't see your records.** It receives your question and a description of your tables, such as table and column names. The rows and results are never sent to it.
- **You can check every answer.** The query behind each answer is there to read, along with the numbers. AI can misread a question, so check an answer before you decide from it.
- **You host it.** Askboard runs on your own computer or server, one company per installation.

Free AI plans may keep what they receive, so out of the box Askboard only answers plain-language questions about sample data. An admin can change this once you have a paid plan.

## Try it

You need a computer with **Docker** (Engine + Compose v2) and **bash**. Nothing else has to be installed.

```bash
cp .env.example .env
bin/dev up
bin/dev migrate
bin/dev create-admin
```

Then open <http://localhost:8080> and sign in with the account you just created. Before you connect a database and ask your first question, add an encryption key and an AI key: the [development guide](docs/development.md#set-up) shows how. A small, made-up sample database is included, so you can start without your own data.

To put it online for your company, follow the [deployment guide](docs/deploy.md).

## Where it stands

Asking questions, dashboards, accounts, sharing and the settings page are ready. Askboard works with **PostgreSQL** databases today, on desktop screens. Next come backups, then learning from the charts your team approves or rejects. See the [roadmap](specs/roadmap.md).

## For developers

| Guide | What's in it |
|---|---|
| [Development](docs/development.md) | Setup, configuration, tests and CI |
| [Deployment](docs/deploy.md) | Running it on a server over HTTPS |
| [Architecture](docs/architecture.md) and [foundations](docs/foundations.md) | How it's built, and why |
| [Specs](specs/) | Product and feature specifications |

<details>
<summary><code>bin/dev</code> commands</summary>

| Command | What it does |
|---|---|
| `bin/dev up` | Build and start the stack, wait until healthy |
| `bin/dev down` | Stop the stack (volumes are kept) |
| `bin/dev logs [service]` | Follow logs |
| `bin/dev ps` | Show service status |
| `bin/dev sh <api\|web>` | Shell inside a service |
| `bin/dev build` | Rebuild images |
| `bin/dev test [api\|web]` | pytest / vitest |
| `bin/dev lint [api\|web]` | ruff + import-linter / eslint + prettier check |
| `bin/dev fmt [api\|web]` | ruff format + fix / prettier write |
| `bin/dev typecheck [api\|web]` | mypy --strict / tsc --noEmit |
| `bin/dev migrate [args]` | Alembic (default `upgrade head`) |
| `bin/dev create-admin` | Create the first admin (refuses when one exists) |
| `bin/dev psql [args]` | psql against the dev database |
| `bin/dev uv <args>` | uv inside the api container (e.g. `bin/dev uv add httpx`) |
| `bin/dev npm <args>` | npm inside the web container (e.g. `bin/dev npm install zod`) |
| `bin/dev e2e [playwright args]` | Run the Playwright end-to-end tests in a throwaway stack (see the [development guide](docs/development.md#end-to-end-tests-and-ci)) |
| `bin/dev ci-env` | Create `.env` from `.env.example` with throwaway secrets, the e2e admin's password and the fake LLM (refuses if `.env` exists) |
| `bin/dev reset-db` | Drop the database volume (asks for confirmation) |
| `bin/dev reset-sampledb` | Reload the sample database (asks for confirmation) |

Without a service argument, `test`, `lint`, `fmt` and `typecheck` run for both api and web.

</details>

<details>
<summary>Replacing the encryption key</summary>

1. Put the new key first in `ENCRYPTION_KEYS` in `.env` (`new,old`) and run `bin/dev up`.
2. Run `bin/dev uv run --no-sync python -m bibuilder.cli rotate-keys`, which encrypts every stored secret again with the new key.
3. Remove the old key and run `bin/dev up`.

</details>

## License

[MIT](LICENSE)
