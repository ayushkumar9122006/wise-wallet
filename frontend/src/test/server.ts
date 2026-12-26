import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { Account, Category, Dashboard, Transaction, User } from "../api/types";

export const url = (path: string) => `*/api/v1${path}`;

export const user: User = {
  id: 1, email: "ana@example.com", first_name: "Ana", last_name: "", currency: "USD", timezone: "UTC", email_notifications: false,
};
export const accounts: Account[] = [
  { id: 1, name: "Main", kind: "BANK", is_liability: false, balance: "100.00", is_default: true, archived: false },
  { id: 2, name: "Savings", kind: "SAVINGS", is_liability: false, balance: "50.00", is_default: false, archived: false },
];
const category = (id: number, name: string, kind: Category["kind"]): Category =>
  ({ id, name, kind, color: "#257de0", parent: null, parent_name: null, archived: false });
export const categories = [category(1, "Groceries", "EXPENSE"), category(2, "Salary", "EARNING")];
export const transaction: Transaction = {
  id: 7, title: "Market", type: "EXPENSE", amount: "12.50", date: "2026-03-04", is_refund: false, account: 1, account_name: "Main",
  transfer_account: null, transfer_account_name: null, category: 1,
  category_detail: { id: 1, name: "Groceries", color: "#257de0", parent_name: null }, payment_method: "", notes: "",
  affects_balance: true, needs_review: false, recurring: null, receipt_count: 0,
};
const change = { previous: "100.00", difference: "20.00", percent: "20.0" };
export const dashboard: Dashboard = {
  period: { name: "month", start: "2026-03-01", end: "2026-03-31" },
  compared_with: { start: "2026-02-01", end: "2026-02-28", partial: false },
  total_balance: "1234.56", assets: "1234.56", liabilities: "200.00", net_worth: "1034.56",
  totals: { income: "900.00", expense: "120.00", net: "780.00", savings_rate: "86.7" },
  comparison: { income: change, expense: change, net: change, savings_rate: "80.0" },
  cash_flow: { unit: "day", points: [{ date: "2026-03-01", income: "900.00", expense: "120.00", net: "780.00" }] },
  categories: [{ category_id: 1, name: "Groceries", color: "#257de0", total: "120.00", share: "100.0", children: [] }],
  upcoming: [], budgets: [], goals: [], health: [], has_data: true, needs_review: 0,
};
export const page = <T,>(results: T[]) => ({ count: results.length, next: null, previous: null, results });

/** A signed-in user with a little data. Tests override what they are about. */
export const server = setupServer(
  http.post(url("/auth/refresh/"), () => HttpResponse.json({ access: "token" })),
  http.get(url("/auth/me/"), () => HttpResponse.json(user)),
  http.post(url("/sync/"), () => HttpResponse.json({ posted: 0, notified: 0 })),
  http.get(url("/notifications/unread-count/"), () => HttpResponse.json({ count: 0 })),
  http.get(url("/accounts/"), () => HttpResponse.json(accounts)),
  http.get(url("/categories/"), () => HttpResponse.json(categories)),
  http.get(url("/transactions/"), () => HttpResponse.json(page([transaction]))),
  http.get(url("/dashboard/"), () => HttpResponse.json(dashboard)),
  http.get(url("/analytics/insights/"), () => HttpResponse.json([])),
  http.get(url("/receipts/"), () => HttpResponse.json(page([]))),
  http.get(url("/budgets/"), () => HttpResponse.json([])),
  http.get(url("/budgets/recommendations/"), () => HttpResponse.json({ months: 0, items: [] })),
);

export const signedOut = http.post(url("/auth/refresh/"), () => HttpResponse.json({ detail: "Signed out." }, { status: 401 }));
export const failing = (path: string, status = 500) => http.get(url(path), () => HttpResponse.json({ detail: "secret stack" }, { status }));
