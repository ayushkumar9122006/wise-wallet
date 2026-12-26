# Architecture

```
Browser ── React SPA ──► nginx ──► /api/ ──► Django + DRF (gunicorn) ──► PostgreSQL / SQLite
                                                 │
                            Tesseract (local) ◄──┼──► LLM provider (optional)
                                                 │
                    scheduler: manage.py process_scheduled ──► same services
```

## Backend apps

The original three packages keep their names: `hubModels` holds `AUTH_USER_MODEL`, and renaming it would
mean rewriting migration history for no user benefit.

| App | Owns |
|---|---|
| `hubSettings` | Settings, root URLs |
| `hubModels` | The ledger: user, wallet, account, category, transaction, schedule, goal |
| `hubAPI` | The original `/api/` endpoints, kept as thin adapters over the new services |
| `core` | Periods, money, ownership, errors, audit log, health check |
| `accounts` | Registration, session, profile, financial accounts |
| `transactions` | Transactions, categories, CSV/PDF import, duplicate detection |
| `recurring` | Schedules and their execution |
| `budgets`, `savings` | Budgets; goals and contributions |
| `analytics` | Dashboard, insights, forecast, anomalies |
| `reports` | Period reports, CSV/Excel export |
| `receipts` | Attachments and OCR |
| `ai_assistant` | Conversations, tools, LLM providers |
| `notifications` | Notification center, email |

**Layers**: `views` (HTTP) → `serializers` (validation, ownership) → `services` (rules) → models.
Reports, the dashboard, budgets and the assistant all call the same totals function, so they cannot disagree.

## API

- `/api/v1/…`: used by the frontend. Docs at `/api/docs/`, schema at `/api/schema/`.
- `/api/…`: the original contract, preserved. Responses keep their shape; crashes became proper 4xx.

Errors on v1 are always `{"detail": "...", "errors": {field: [..]}}`. Money is a decimal **string**.

## Decisions

**No Celery.** The only background job is "post what is due", which is idempotent and
takes milliseconds. `manage.py process_scheduled` runs from cron or the `scheduler` container.
The app also triggers it for the signed-in user when it opens, so a single-process install works
with no scheduler. Revisit if OCR or email volume grows.

**Dates in the user's timezone.** "This month" and "due today" use `HubUser.timezone`.
Transaction dates are plain dates and never shift.

**Comparisons are like for like.** A period still in progress is compared with the same number of days
of the previous one, not with the whole of it.

**One currency per user.** Mixing currencies without exchange rates would give wrong totals.

## AI assistant

```
question ─► provider configured? ─ no ──► rule-based intent matching ──┐
                     │ yes                                            ▼
                     └─► LLM chooses tools ─► read-only tools, bound to request.user ─► facts
                                  ▲                                                      │
                                  └──────────── tool results ────────────────────────────┤
                                                                                         ▼
                         reply = facts (computed) + text (validated) + suggestions (labelled)
```

- The model never sees SQL, IDs of other users, or a user parameter. Tools are closures over the
  authenticated user, with validated enum and integer arguments.
- **Facts are rendered from tool results, not from model text.** Model text must be valid JSON for a fixed schema.
  Any amount in it that is not found in the tool results is rejected, and the computed answer is shown instead.
- Without an API key the same tools answer the common questions.
- Transaction titles are user-controlled text, so they are passed as data and the system prompt says so. The tools can only read, which bounds what an injected instruction could do.

## Forecasting

Candidates: last month, 3-month mean, 6-month mean, and (with 18+ complete months) a scikit-learn
ridge regression on trend and season. Each is scored by predicting past months using only earlier
data; the lowest error wins, so ML is used only when it beats the averages. The range comes from those past
errors, and is not shown with fewer than 6 of them.

## Security

Access token in memory (5 min); refresh token in an httpOnly, `SameSite=Lax` cookie scoped to the API,
rotated and blacklisted on use, revoked on logout and password change. Throttling on login, registration, AI and OCR. Uploads are
decoded, size-limited, stored under random names and served only through an authenticated endpoint.
