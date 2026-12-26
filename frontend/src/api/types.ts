/** Amounts are decimal strings, exactly as the API sends them. */
export type Money = string;
/** YYYY-MM-DD */
export type DateString = string;

export interface User {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  currency: string;
  timezone: string;
  email_notifications: boolean;
}

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export type TransactionType = "EXPENSE" | "EARNING" | "TRANSFER";

export interface Transaction {
  id: number;
  title: string;
  type: TransactionType | null;
  amount: Money;
  date: DateString;
  is_refund: boolean;
  account: number;
  account_name: string;
  transfer_account: number | null;
  transfer_account_name: string | null;
  category: number | null;
  category_detail: { id: number; name: string; color: string; parent_name: string | null } | null;
  payment_method: string;
  notes: string;
  affects_balance: boolean;
  needs_review: boolean;
  recurring: number | null;
  receipt_count: number;
}

export interface Category {
  id: number;
  name: string;
  color: string;
  kind: "EXPENSE" | "EARNING" | "ANY";
  parent: number | null;
  parent_name: string | null;
  archived: boolean;
}

export type AccountKind = "CASH" | "BANK" | "SAVINGS" | "INVESTMENT" | "PROPERTY" | "CREDIT_CARD" | "LOAN";

export interface Account {
  id: number;
  name: string;
  kind: AccountKind;
  is_liability: boolean;
  balance: Money;
  is_default: boolean;
  archived: boolean;
}

export type Frequency = "DAILY" | "WEEKLY" | "MONTHLY" | "QUARTERLY" | "YEARLY";

export interface Recurring {
  id: number;
  title: string;
  type: TransactionType;
  amount: Money;
  account: number;
  account_name: string;
  transfer_account: number | null;
  category: number | null;
  category_name: string | null;
  category_color: string | null;
  payment_method: string;
  notes: string;
  frequency: Frequency;
  interval: number;
  start_date: DateString;
  end_date: DateString | null;
  next_date: DateString | null;
  is_active: boolean;
  remind_days_before: number;
  monthly_amount: Money;
}

export interface UpcomingItem {
  recurring_id: number;
  title: string;
  type: TransactionType;
  amount: Money;
  date: DateString;
  days_left: number;
  color: string | null;
}

export type BudgetState = "OK" | "WARNING" | "CRITICAL" | "EXCEEDED" | "UPCOMING" | "ENDED";

export interface BudgetStatus {
  period_start: DateString;
  period_end: DateString;
  days_left: number;
  limit: Money;
  carried_over: Money;
  spent: Money;
  remaining: Money;
  percent: string;
  state: BudgetState;
  per_day_left: Money;
}

export interface Budget {
  id: number;
  name: string;
  category: number | null;
  category_name: string | null;
  category_color: string | null;
  amount: Money;
  period: "WEEKLY" | "MONTHLY" | "CUSTOM";
  start_date: DateString;
  end_date: DateString | null;
  rollover: boolean;
  is_active: boolean;
  status: BudgetStatus;
}

export interface BudgetRecommendations {
  months: number;
  items: {
    category_id: number;
    category_name: string;
    color: string;
    average: Money;
    suggested: Money;
    reason: "NEW" | "RAISE_OR_CUT" | "LOWER";
    budget_id: number | null;
    current_amount: Money | null;
  }[];
}

export interface GoalStatus {
  saved: Money;
  remaining: Money;
  percent: string;
  completed: boolean;
  estimated_date: DateString | null;
  estimate_basis: "ACTUAL" | "PLANNED" | null;
  monthly_pace: Money | null;
  required_monthly: Money | null;
  overdue: boolean;
  on_track: boolean | null;
}

export type GoalKind = "EMERGENCY" | "VACATION" | "EDUCATION" | "CUSTOM";

export interface Goal {
  id: number;
  name: string;
  description: string;
  kind: GoalKind;
  priority: 1 | 2 | 3;
  target_amount: Money;
  target_date: DateString | null;
  monthly_contribution: Money | null;
  active: boolean;
  status: GoalStatus;
}

export interface Contribution {
  id: number;
  amount: Money;
  date: DateString;
  note: string;
}

export interface EmergencyFund {
  months_of_data: number;
  monthly_expenses: Money | null;
  targets: { months: number; amount: Money }[];
}

export interface Totals {
  income: Money;
  expense: Money;
  net: Money;
  savings_rate: string | null;
}

export interface Change {
  previous: Money;
  difference: Money;
  percent: string | null;
}

export interface CategoryTotal {
  category_id: number | null;
  name: string;
  color: string | null;
  total: Money;
  share: string | null;
  children: { category_id: number; name: string; total: Money }[];
}

export interface PeriodInfo {
  period: { name: string; start: DateString; end: DateString };
  compared_with: { start: DateString; end: DateString; partial: boolean };
}

export interface HealthIndicator {
  key: string;
  label: string;
  value: string | null;
  unit: "percent" | "months";
  status: "GOOD" | "FAIR" | "POOR" | "UNKNOWN";
  explanation: string;
}

export interface CashFlow {
  unit: "day" | "week" | "month";
  points: { date: DateString; income: Money; expense: Money; net: Money }[];
}

export interface Dashboard extends PeriodInfo {
  total_balance: Money;
  assets: Money;
  liabilities: Money;
  net_worth: Money;
  totals: Totals;
  comparison: { income: Change; expense: Change; net: Change; savings_rate: string | null };
  cash_flow: CashFlow;
  categories: CategoryTotal[];
  upcoming: UpcomingItem[];
  budgets: (BudgetStatus & { id: number; name: string; color: string | null })[];
  goals: (GoalStatus & { id: number; name: string; target_amount: Money })[];
  health: HealthIndicator[];
  has_data: boolean;
  needs_review: number;
}

export interface Insight {
  key: string;
  tone: "POSITIVE" | "NEGATIVE" | "NEUTRAL";
  title: string;
  body: string;
  link: string;
}

export interface Trends {
  months: ({ month: DateString } & Totals)[];
  categories: {
    category_id: number | null;
    name: string;
    color: string | null;
    average: Money;
    previous_average: Money;
    difference: Money;
    percent: string | null;
  }[];
  weekdays: { day: string; average: Money }[];
  compared_months: number;
}

export interface SeriesForecast {
  method: string;
  method_description: string;
  points: { month: DateString; predicted: Money; low: Money | null; high: Money | null }[];
  typical_error: Money;
  tested_months: number;
  accuracy: { month: DateString; actual: Money; predicted: Money }[];
}

export type Forecast =
  | { available: false; months_of_data: number; months_needed: number }
  | {
      available: true;
      months_of_data: number;
      history: { month: DateString; income: Money; expense: Money; net: Money }[];
      this_month_so_far: { income: Money; expense: Money };
      expense: SeriesForecast;
      income: SeriesForecast;
      savings: { month: DateString; predicted: Money }[];
      categories: { category_id: number | null; name: string; color: string | null; predicted: Money }[];
      assumptions: string[];
    };

export interface UnusualTransaction {
  transaction_id: number;
  title: string;
  amount: Money;
  date: DateString;
  category: string;
  color: string;
  typical: Money;
  times_typical: string;
  compared_with: number;
}

export interface Report extends PeriodInfo {
  totals: Totals;
  comparison: { income: Change; expense: Change; net: Change };
  daily_average: Money | null;
  transaction_count: number;
  categories: (CategoryTotal & Change)[];
  income_sources: CategoryTotal[];
  months: ({ month: DateString } & Totals)[];
  largest_expenses: { id: number; title: string; amount: Money; date: DateString; category: string | null }[];
}

export interface Notification {
  id: number;
  kind: "BUDGET" | "RECURRING" | "GOAL" | "SUMMARY" | "UNUSUAL";
  level: "INFO" | "SUCCESS" | "WARNING" | "CRITICAL";
  title: string;
  body: string;
  link: string;
  is_read: boolean;
  created_at: string;
}

export interface Receipt {
  id: number;
  transaction: number | null;
  original_name: string;
  status: "SCANNED" | "UNREADABLE" | "CONFIRMED" | "ATTACHED";
  extracted: {
    merchant?: string;
    date?: DateString | null;
    total?: Money | null;
    items?: { name: string; amount: Money }[];
    warnings?: string[];
    category_id?: number | null;
  };
  created_at: string;
}

export interface ImportResult {
  total: number;
  valid: number;
  invalid: number;
  duplicates: number;
  created: number;
  rows: {
    line: number;
    error: string;
    duplicate: boolean;
    title: string;
    date: DateString | null;
    type: TransactionType | null;
    category: string;
    amount: Money | null;
  }[];
}

export interface Fact {
  title: string;
  subtitle: string;
  note: string;
  rows: { label: string; value: string | null; kind: "money" | "percent" | "date" | "text"; hint: string }[];
}

export interface Conversation {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: number;
  role: "USER" | "ASSISTANT";
  content: string;
  payload: {
    facts?: Fact[];
    suggestions?: string[];
    follow_ups?: string[];
    source?: "AI" | "COMPUTED";
    notice?: string;
  };
}

export interface AssistantStatus {
  ai_enabled: boolean;
  provider: string | null;
  suggested_questions: string[];
}
