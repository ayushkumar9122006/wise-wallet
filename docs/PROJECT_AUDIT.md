# Project audit

State of the repository at commit `525b200`, before the upgrade. Everything marked
**confirmed** was reproduced by running the code, not inferred from reading it.

## Baseline

| Check | Result |
|---|---|
| `pip install -r requirements.txt` | **Fails**: `psycopg2==2.9.5` needs a C toolchain and libpq |
| `manage.py check` after a clean install | **Fails**: `pypdf` is imported but not listed; `simplejwt==5.2.2` needs `pkg_resources`, which current setuptools no longer ships |
| `manage.py test` (after working around the above) | **5 of 5 tests error** |
| `npm run build` | **Fails**: 14 TypeScript errors |
| `npm run lint` | **Fails**: 41 problems |
| `npm audit` | 33 vulnerabilities (3 critical, 21 high) |
| README | `npm start` does not exist (it is `npm run dev`); recurring transactions and saving plans are described but do not work |

## What exists

**Backend**: Django 4.1.7 (end of life), DRF, simplejwt, SQLite.

- `hubSettings`: project settings
- `hubModels`: every model, plus managers, serializers and the PDF importer
- `hubAPI`: function and class views under `/api/`

**Models**: `HubUser` (custom, email login) → `Wallet` (one per user by convention) →
`Transaction`, `CustomLabel`, `SavingPlan`; `TransactionRecurrency` hangs off `Transaction`.

**Frontend**: React 18, TypeScript, Vite 5, MUI 5, TanStack Query, react-hook-form + zod,
ApexCharts, axios, react-router 6. Auth state in a React context, server state in Query.

| Feature | Status |
|---|---|
| Register / sign in | Works, with the defects below |
| Balance, create/delete transactions, labels | Works. There is no edit |
| Daily expense bar chart, label pie chart | Works |
| PIX invoice import (PDF) | **Broken for every bank** |
| Recurring transactions | Stored, never executed; UI commented out |
| Saving plans | Model only; the endpoint always returns an empty list |
| Transaction search box | Decorative |
| Settings page | Hardcoded name and email of an original author; date control does nothing |

## Critical: wrong money

1. **Monthly totals add the same month of every year** (confirmed: 100 this month reported as
   300). `Wallet.get_monthly_*` filters on `date__month` only. Recurring templates are counted too.
2. **PDF import loses cents** (confirmed: `R$ 1.234,56` → `1234.0`) and uses `float`.
   Banco do Brasil always raises `TypeError`; Nubank is `NotImplementedError`.
3. **Balance updates race**: read-modify-write in Python with no lock or transaction, and
   editing a balance passes through `float`.
4. **"Latest" transactions are not the latest**: `limit` is applied with no ordering.

## Critical: security

1. **Access tokens are printed to stdout** on every login and refresh (confirmed).
2. **The httpOnly refresh token is also returned in the refresh response body** (confirmed), which
   defeats the point of the cookie. Refresh never rotates despite `ROTATE_REFRESH_TOKENS`.
3. **Logout does not log out**: the cookie is neither cleared nor revoked, so a reload signs back in.
4. **No password validation** at registration (confirmed: a one-character password is accepted).
5. `DEBUG = True`, `ALLOWED_HOSTS = []` and the CORS origin are hardcoded.
6. No rate limiting anywhere, including login.
7. Uploaded PDFs are written to one shared file, `hubAPI/imported_files/buffer.pdf`. Two
   simultaneous imports could read each other's bank document. The folder is not in the
   repository, so today every import returns 500 (confirmed). No size or type check server-side.

User isolation itself holds: queries go through the user's wallet, and cross-user deletes are
refused. They are refused with a 500, though, rather than a 404.

## Unhandled errors (all confirmed as HTTP 500)

Wrong password · duplicate email · `GET /transactions/` without `chart_type` · deleting a missing
transaction · importing any invoice.

## Other bugs

**Backend**

- `Wallet.constraints` is declared outside `Meta`, so one-wallet-per-user is not enforced.
- `values_months(year=datetime.now().year)` freezes the year at import time.
- The refresh cookie expires after 5 minutes (it uses the *access* lifetime), so sessions die early.
- Tests pass a `description` field that was removed from the model.
- `Pipfile` and `requirements.txt` disagree on versions; neither is complete.

**Frontend**

- Dashboard and Transactions share the query key `["transactions"]` with `staleTime: Infinity`.
  After visiting the dashboard, the Transactions page shows only its 10 rows.
- A failed sign-in is swallowed and navigates to `/` as if it had worked.
- "Confirm password" is never compared with the password.
- Delete label calls `/label/<id>`, which does not exist (the route is `/labels/<id>`).
- Mobile menu items have no links.
- Dates go through `toISOString()`, shifting by a day away from UTC; the default date is parsed
  as `DD-MM-YYYY` whatever the locale.
- API URL, currency (BRL) and locale (pt-BR) are hardcoded.
- One 1.67 MB bundle. Dead files: `WalletContext`, `Options`, `ConfirmModal`.

## Performance

Fine at today's size, but nothing is paginated, there is no index on
`(wallet, date)`, and the browser receives the entire transaction history.

## Missing

`.env.example`, Docker files, production settings, health check, logging configuration, API
documentation, frontend tests, and any notion of accounts, transfers or budgets.
