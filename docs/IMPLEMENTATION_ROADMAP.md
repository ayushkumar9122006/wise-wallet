# Implementation roadmap

Ordered by risk: wrong totals and security first, features second, polish last.

| Phase | Scope | Status |
|---|---|---|
| 1. Audit | This folder | Done |
| 2. Foundation | Installable dependencies, supported Django, env-based settings, auth fixes, schema and data migration, old API preserved | Done |
| 3. Dashboard and transactions | Accounts, transfers, refunds, filters, import/export, duplicates; new UI shell | Done |
| 4. Planning | Budgets, recurring, savings goals | Done |
| 5. Assistant | Tools, provider interface, chat UI | Done, but not tried with a live provider |
| 6. Analytics and OCR | Forecast, anomalies, insights, receipts | Done |
| 7. Notifications and reports | Center, email, reports | Done |
| 8. Hardening | Security review, tests, query counts | Done |
| 9. Delivery | Docker, docs | Done, but the images have not been built |

## Not verified

- **A live AI provider.** The assistant is tested against a stand-in for the provider. Before relying on it, set
  `AI_API_KEY` and ask each suggested question.
- **Docker images.** The machine used had no Docker daemon. The Compose file validates, and the same gunicorn command, nginx
  configuration, PostgreSQL, Redis and backup commands were run directly, with the browser tests passing.
- **Real receipts and bank files.** OCR and imports were tested with generated samples.

## Next

1. Password reset by email.
2. Run the checks on every push (CI).
3. Leave future-dated transactions out of today's balance.
4. Several currencies, with exchange rates.
5. Split one receipt over several categories.
