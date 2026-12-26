# WiseWallet

A personal finance app: see where your money goes, plan budgets and goals, and ask questions about your own numbers.
Built with **Django** and **React**. You run it yourself, so your records stay with you.

![Overview](docs/images/overview.png)

<details>
<summary>More screenshots (demo data)</summary>

![Analytics](docs/images/analytics.png)
![Assistant](docs/images/assistant.png)
![Dark mode](docs/images/overview-dark.png)

</details>

## Features

- **Overview**: balance, income, expenses, savings rate, net worth and health indicators by week, month, quarter,
  year or custom dates. A running month is compared with the same days of the previous one.
- **Transactions**: income, expenses, transfers and refunds; accounts, categories with subcategories, notes, payment
  methods and receipts; search and filters; duplicate warnings; CSV import with a preview; CSV and Excel export;
  PDF receipts for Brazilian PIX payments (Santander and Banco do Brasil).
- **Budgets**: weekly, monthly or custom, with carry-over, warnings at 70, 90 and 100 %, and suggestions from your spending.
- **Savings goals**: what you planned and what you actually set aside, kept apart, with an estimated finish date and an emergency fund planner.
- **Recurring payments**: recorded on the day they are due in your timezone, never twice, with pause and reminders.
- **Analytics**: expense and income forecast with a likely range and a check against past months, trends, unusual spending.
- **Assistant**: answers questions about your finances. It works without AI; with an API key, a language model
  chooses what to look up and writes the reply.
- **Receipt scanning**: reads merchant, date, total and items on your server. Nothing is saved until you confirm it.
- **Reports** with Excel export, **notifications** in the app and by email, light and dark mode, phone to desktop.

## Setup

Choose one: **Docker** to use the app, or [Development](#development) to work on the code.

### With Docker

You need [Docker](https://docs.docker.com/get-docker/) with Compose. Nothing else has to be installed.

1. Get the code:

   ```bash
   git clone https://github.com/ayushkumar9122006/wise-wallet.git
   cd wise-wallet
   ```

2. Create your settings file:

   ```bash
   cp .env.example .env
   ```

3. Run this twice, to get two different random values:

   ```bash
   openssl rand -hex 32
   ```

   Open `.env` and paste one after `SECRET_KEY=` and the other after `POSTGRES_PASSWORD=`. Keep this file private.

4. Build and start. The first time takes a few minutes:

   ```bash
   docker compose up -d --build
   ```

5. Open <http://localhost:8080> and create your account. In Safari, first set `COOKIE_SECURE=False` in `.env`
   and repeat step 4.

If something does not start, `docker compose ps` shows which part, and `docker compose logs` why. `docker compose down` stops
the app and keeps your data. **`docker compose down -v` deletes your data.**

### First steps in the app

1. **Settings → Accounts**: add your accounts and what is in them now. Enter what you owe as a negative balance.
2. **Transactions → Import**: load a CSV file from your bank, or add transactions by hand.
3. **Budgets**, **Savings goals** and **Recurring payments**: set up what you want to follow.

Forecasts and suggestions appear after a few complete months of transactions.

### Optional extras

Edit `.env`, then run `docker compose up -d` again.

| To get | Set |
|---|---|
| AI-written answers | `AI_API_KEY`, from the [Claude Console](https://platform.claude.com/). See [AI and your data](#ai-and-your-data) |
| Notification emails | `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`. Each user then turns email on in Settings |
| Access from the internet | HTTPS and a domain: follow [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md#publishing-it) |

### Upgrading from the original version

Copy `backend/db.sqlite3` somewhere safe, then follow
[the upgrade notes](docs/DEPLOYMENT.md#from-the-version-before-accounts-and-budgets). Everyone signs in again once, old recurring
transactions arrive paused, and the currency is set to BRL.

## Development

You need Python 3.12 and Node 22, and for reading receipts [Tesseract](https://tesseract-ocr.github.io/) (`apt install tesseract-ocr`,
`brew install tesseract`). Without Tesseract everything else works.

1. Settings: copy `.env.example` to `.env` in the main folder, set `SECRET_KEY` to any long text and `DEBUG=True`.

2. Backend, on <http://localhost:8000> with SQLite:

   ```bash
   cd backend
   python -m venv ../env && source ../env/bin/activate
   pip install -r requirements-dev.txt
   python manage.py migrate
   python manage.py runserver
   ```

3. Frontend, in a second terminal, on <http://localhost:5173>:

   ```bash
   cd frontend
   npm ci
   npm run dev
   ```

4. Optional: invented data to look at, for `demo@example.com` with the password you choose. In a third terminal:

   ```bash
   cd backend && source ../env/bin/activate
   python manage.py seed_demo --password <password>
   ```

### Checks

```bash
cd backend && ruff check . && python manage.py test --settings=hubSettings.settings_test --parallel
```

```bash
cd frontend && npm run lint && npm test && npm run build
```

## Configuration

Set through environment variables or `.env`; all of them are explained in [.env.example](.env.example).

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Required. Signs sessions |
| `DEBUG` | `True` only for development. Off by default |
| `ALLOWED_HOSTS` | Host names the server answers to |
| `DATABASE_URL` | PostgreSQL address. Default: SQLite |
| `REDIS_URL` | Shared rate limits when several processes run |
| `BEHIND_TLS_PROXY`, `NUM_PROXIES` | When a proxy handles HTTPS |
| `EMAIL_*` | SMTP server for notification email |
| `AI_API_KEY`, `AI_MODEL` | Optional language model for the assistant |

## AI and your data

Without `AI_API_KEY`, nothing leaves your server. With it, the assistant sends each question and the figures
needed to answer it to the provider (Anthropic); the page says so. The model can only call read-only lookups for the signed-in user:
it has no database access. The figures on the cards are calculated by WiseWallet, and a reply containing an
amount that was not in the looked-up data is thrown away in favour of a calculated answer. That
check does not prove that a sentence describes the right amount, so trust the cards over the prose.

The default model, Claude Opus 5.6, requires 30-day data retention at the provider. Organizations with a
zero-retention agreement should set `AI_MODEL=claude-opus-5-5`. If the model declines a request, the provider may
answer with another of its models. Other providers can be added by implementing `ai_assistant.providers.LLMProvider` and setting `AI_PROVIDER`.

## API

Interactive documentation is at `/api/docs/` and the OpenAPI schema at `/api/schema/`. The app uses `/api/v1/`;
the original `/api/` endpoints still work. Amounts are decimal strings, and errors look like
`{"detail": "...", "errors": {"field": ["..."]}}`.

## Documentation

- [Architecture and decisions](docs/UPDATED_ARCHITECTURE.md)
- [Database design](docs/DATABASE_DESIGN.md)
- [Deployment, backup and recovery](docs/DEPLOYMENT.md)
- [Audit of the original version](docs/PROJECT_AUDIT.md) and [roadmap](docs/IMPLEMENTATION_ROADMAP.md)

## Known limits

- The assistant has only been tested with a stand-in for the AI provider, and the Docker images were not built during
  development. Please open an issue if either gives you trouble.
- One currency per user. Changing it changes the symbol and does not convert amounts.
- There is no "forgot password" email yet; whoever runs the server can set a new password with
  `docker compose exec backend python manage.py changepassword <email>`.
- No direct bank connections: use CSV import. Nubank PDF receipts are not supported.
- Transactions dated in the future already count in account balances.

## About the project

WiseWallet began as a study project by two computer science undergraduates. Their initial UML model, made with
Visual Paradigm, is in `backend/modelling`.
