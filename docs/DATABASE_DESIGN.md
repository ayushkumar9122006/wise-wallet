# Database design

The existing tables are extended in place. No existing model was duplicated.

## Mapping from the brief to the schema

| Requested | Implemented as | Note |
|---|---|---|
| User | `hubModels.HubUser` | + `currency`, `timezone`, `email_notifications` |
| Account | `hubModels.Account` (new) | Belongs to the existing `Wallet` |
| Transaction | `hubModels.Transaction` | Extended |
| Category | `hubModels.CustomLabel` | The old "label", + `parent`, `kind`, `archived` |
| Budget | `budgets.Budget` | New |
| SavingsGoal | `hubModels.SavingPlan` | Extended; it was unused |
| SavingsContribution | `savings.SavingsContribution` | New |
| RecurringTransaction | `hubModels.RecurringTransaction` | Replaces `TransactionRecurrency` |
| Notification | `notifications.Notification` | New |
| Receipt | `receipts.Receipt` | New; also used for attachments |
| ChatConversation / ChatMessage | `ai_assistant.*` | New |
| FinancialInsight | *Not a table* | Derived from transactions on request. A stored copy would go stale as soon as a transaction is edited. Insights in a chat reply are kept in `ChatMessage.payload` |
| – | `core.AuditEvent` | Security log, never contains amounts |

```mermaid
erDiagram
    HubUser ||--|| Wallet : owns
    HubUser ||--o{ Notification : receives
    HubUser ||--o{ ChatConversation : has
    HubUser ||--o{ AuditEvent : generates
    ChatConversation ||--o{ ChatMessage : contains
    Wallet ||--o{ Account : has
    Wallet ||--o{ CustomLabel : has
    CustomLabel ||--o{ CustomLabel : "parent of"
    Wallet ||--o{ Transaction : has
    Account ||--o{ Transaction : "source of"
    Account ||--o{ Transaction : "transfer target of"
    CustomLabel ||--o{ Transaction : classifies
    Wallet ||--o{ RecurringTransaction : schedules
    RecurringTransaction ||--o{ Transaction : generates
    Transaction ||--o{ Receipt : has
    Wallet ||--o{ Budget : sets
    CustomLabel ||--o{ Budget : limits
    Wallet ||--o{ SavingPlan : plans
    SavingPlan ||--o{ SavingsContribution : "funded by"
```

## Rules that matter

**Balances are derived, never stored.**
`balance = opening_balance + Σ income − Σ expenses − transfers out + transfers in`, over rows with
`update_wallet = true`. Editing or deleting a transaction cannot leave a stale balance, and there is
no read-modify-write to race. "Set balance" changes `opening_balance`, so it never appears as income.

**Amounts are always ≥ 0; meaning comes from other columns.** `type` gives the direction, and
`is_refund` reverses it. A refund therefore lowers spending in its category instead of inflating income.

**Transfers** have a source and a destination account and are in neither the income nor the expense total.

**Liabilities** (credit card, loan) are accounts with a negative balance. Net worth is the sum
of all accounts, so it includes only what the user has recorded.

**Savings contributions** earmark money. They do not move account balances, and a *planned*
monthly contribution is never counted as saved.

## Constraints and indexes

| Table | Constraint | Purpose |
|---|---|---|
| Wallet | one-to-one with user | Was intended, never enforced |
| Transaction | `value >= 0` | Sign comes from type |
| Transaction | target account set **iff** `TRANSFER`, and ≠ source | |
| Transaction | unique `(recurring, date)` | A schedule cannot post twice for one date, even if two workers run at once |
| RecurringTransaction | `interval >= 1`, `end_date >= start_date`, `value > 0` | |
| Budget | `amount > 0`; custom period needs both dates | |
| SavingsContribution | `amount <> 0` | Negative = withdrawal |
| Notification | unique `(user, dedupe_key)` | Each alert fires once |

Indexes: `Transaction (wallet, date)`, `(wallet, type, date)`; `RecurringTransaction (is_active,
next_date)`; `Notification (user, read_at)`. Foreign keys are indexed by Django.

Ownership (for example, a transaction's category belonging to the same wallet) spans tables and cannot be a
portable check constraint. It is enforced in serializers by `OwnedPrimaryKeyRelatedField`, and tested.

## Migrating existing data

`0013` adds columns and tables, `0014` moves data, `0015` applies constraints and drops the
replaced columns. All three reverse.

| Before | After |
|---|---|
| `Wallet.current_amount` | An account "Main account" whose derived balance equals it exactly |
| Transactions | Attached to that account. `update_wallet = false` rows still do not affect it |
| Negative `value` | Absolute value with `is_refund = true`: same effect on totals |
| Recurring templates | `RecurringTransaction`, **paused**. They never ran before, and the old "amount" was ambiguous, so the user should confirm them |
| Users | `currency = BRL`, which is what the old UI always displayed |
| Duplicate wallets for one user | Merged into the oldest, balances summed |

Back up first: see [DEPLOYMENT.md](DEPLOYMENT.md).
