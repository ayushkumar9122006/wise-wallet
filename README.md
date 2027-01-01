<div align="center">

# 💰 WiseWallet

**See where your money goes, plan budgets and goals, and ask questions about your own numbers.**

A self-hosted personal finance app, so your records stay with you.

![Django](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
![React](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

[Screenshots](#screenshots) · [Features](#features) · [Workflows](#workflows) · [Setup](#setup) · [Development](#development) · [Contributor](#contributor)

</div>

<img src="docs/images/overview.png" alt="Overview screen" width="100%">

## Screenshots

All figures are invented demo data.

<table>
<tr>
<td width="50%" valign="top"><b>Transactions</b><br><img src="docs/images/transactions.png" alt="Transactions" width="100%"></td>
<td width="50%" valign="top"><b>Budgets</b><br><img src="docs/images/budgets.png" alt="Budgets" width="100%"></td>
</tr>
<tr>
<td width="50%" valign="top"><b>Savings goals</b><br><img src="docs/images/goals.png" alt="Savings goals" width="100%"></td>
<td width="50%" valign="top"><b>Recurring payments</b><br><img src="docs/images/recurring.png" alt="Recurring payments" width="100%"></td>
</tr>
<tr>
<td width="50%" valign="top"><b>Analytics and forecast</b><br><img src="docs/images/analytics.png" alt="Analytics and forecast" width="100%"></td>
<td width="50%" valign="top"><b>Assistant</b><br><img src="docs/images/assistant.png" alt="Assistant" width="100%"></td>
</tr>
<tr>
<td width="50%" valign="top"><b>Reports</b><br><img src="docs/images/reports.png" alt="Reports" width="100%"></td>
<td width="50%" valign="top"><b>Dark mode</b><br><img src="docs/images/overview-dark.png" alt="Dark mode" width="100%"></td>
</tr>
<tr>
<td width="50%" valign="top"><b>Sign in, with show password</b><br><img src="docs/images/sign-in.png" alt="Sign in, with show password" width="100%"></td>
</tr>
</table>

**On a phone**

<p>
<img src="docs/images/mobile-overview.png" alt="Overview on a phone" width="260">
<img src="docs/images/mobile-budgets.png" alt="Budgets on a phone" width="260">
</p>

## Features

| Area | What you get |
|---|---|
| 📊 **Overview** | Balance, income, expenses, savings rate, net worth and health indicators, for a week, month, quarter, year or custom dates |
| 💳 **Transactions** | Income, expenses, transfers and refunds; search and filters; duplicate warnings; CSV import with preview; CSV and Excel export; PIX PDF receipts (Santander, Banco do Brasil) |
| 🎯 **Budgets** | Weekly, monthly or custom, with carry-over, warnings at 70, 90 and 100 %, and suggestions from your spending |
| 🐖 **Savings goals** | Planned and actual contributions, estimated finish date, emergency fund planner |
| 🔁 **Recurring payments** | Recorded on the due date in your timezone, never twice, with pause and reminders |
| 📈 **Analytics** | Forecast with a likely range, checked against past months; trends and unusual spending |
| 🤖 **Assistant** | Answers questions about your finances, with or without an AI key |
| 🧾 **Receipt scanning** | Reads merchant, date, total and items on your server; nothing is saved until you confirm |
| 🔔 **Reports and alerts** | Excel reports, notifications in the app and by email |
| 🌗 **Everywhere** | Light and dark mode, from phone to desktop |

**Security:** short-lived access token kept in memory, rotating `httpOnly` refresh cookie, rate limits on sign-in,
private receipt files and an audit log.

## Tech stack

| Layer | Tools |
|---|---|
| Backend | Python 3.12, Django 5.2, Django REST Framework, SimpleJWT, scikit-learn, Tesseract, gunicorn |
| Frontend | React 18, TypeScript, Vite, MUI, TanStack Query, react-hook-form, zod, ApexCharts |
| Data | PostgreSQL (SQLite in development), Redis |
| Delivery | Docker Compose, nginx |

## Workflows

### How the parts fit together

```mermaid
flowchart LR
    U([Browser]) --> N[nginx<br>React app]
    N -->|/api| A[Django REST API]
    A --> D[(PostgreSQL)]
    A --> R[(Redis<br>rate limits)]
    A -.->|optional| L[AI provider]
    S[Scheduler] --> D
```

### Using the app

```mermaid
flowchart LR
    A[Create account] --> B[Add accounts<br>and balances]
    B --> C[Add transactions:<br>by hand, CSV or receipt]
    C --> D[Set budgets, goals<br>and recurring payments]
    D --> E[Read overview,<br>analytics and reports]
    E --> F[Ask the assistant]
    D --> G[Get notifications]
```

### Signing in

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API
    B->>A: Email and password
    A-->>B: Access token (5 min) + httpOnly refresh cookie
    B->>A: Requests with the access token
    B->>A: Token expired: refresh with the cookie
    A-->>B: New access token and new cookie
    B->>A: Sign out
    A-->>B: Refresh token revoked, cookie cleared
```

### Importing a CSV file or a receipt

```mermaid
flowchart LR
    F[Choose CSV] --> P[Preview:<br>readable, duplicates, errors]
    P -->|Confirm| S[(Saved)]
    I[Upload receipt] --> O[Text read on<br>your server]
    O --> C[You check and correct]
    C -->|Save| S
```

### Asking the assistant

```mermaid
flowchart TD
    Q[Your question] --> K{AI key set?}
    K -->|No| R[Match the question to a lookup]
    K -->|Yes| M[Model chooses lookups]
    R --> T[Read-only lookups<br>of your own data]
    M --> T
    T --> V{Model wrote text with<br>amounts found in the data?}
    V -->|Yes| AI[Figures plus model text]
    V -->|No text, or rejected| C[Figures plus calculated answer]
```

### Background work

Every 30 minutes the scheduler records due recurring payments and creates notifications and emails. It is safe to
run twice, and opening the app does the same for the signed-in user.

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

## Contributor

| | |
|---|---|
| **Ayush Kumar** | [@ayushkumar9122006](https://github.com/ayushkumar9122006) |

Found a bug or have an idea? Open an [issue](https://github.com/ayushkumar9122006/wise-wallet/issues).
If the project helps you, a ⭐ is appreciated.

## About the project

WiseWallet began as a study project by two computer science undergraduates. Their initial UML model, made with
Visual Paradigm, is in `backend/modelling`.
