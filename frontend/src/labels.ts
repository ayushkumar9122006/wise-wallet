import { AccountKind, Frequency, GoalKind, TransactionType } from "./api/types";

export const TYPE_LABELS: Record<TransactionType, string> = {
  EXPENSE: "Expense",
  EARNING: "Income",
  TRANSFER: "Transfer",
};

export const PAYMENT_METHODS: Record<string, string> = {
  CASH: "Cash",
  DEBIT_CARD: "Debit card",
  CREDIT_CARD: "Credit card",
  BANK_TRANSFER: "Bank transfer",
  MOBILE: "Mobile payment",
  CHEQUE: "Cheque",
  OTHER: "Other",
};

export const ACCOUNT_KINDS: Record<AccountKind, string> = {
  CASH: "Cash",
  BANK: "Bank account",
  SAVINGS: "Savings account",
  INVESTMENT: "Investment",
  PROPERTY: "Property or other asset",
  CREDIT_CARD: "Credit card",
  LOAN: "Loan or other debt",
};

export const FREQUENCIES: Record<Frequency, string> = {
  DAILY: "Daily",
  WEEKLY: "Weekly",
  MONTHLY: "Monthly",
  QUARTERLY: "Quarterly",
  YEARLY: "Yearly",
};

const UNITS: Record<Frequency, string> = {
  DAILY: "days", WEEKLY: "weeks", MONTHLY: "months", QUARTERLY: "quarters", YEARLY: "years",
};

export const describeFrequency = (frequency: Frequency, interval: number) =>
  interval === 1 ? FREQUENCIES[frequency] : `Every ${interval} ${UNITS[frequency]}`;

export const GOAL_KINDS: Record<GoalKind, string> = {
  EMERGENCY: "Emergency fund",
  VACATION: "Vacation",
  EDUCATION: "Education",
  CUSTOM: "Something else",
};

export const PRIORITIES: Record<string, string> = { 1: "High", 2: "Medium", 3: "Low" };

export const options = (labels: Record<string, string>) =>
  Object.entries(labels).map(([value, label]) => ({ value, label }));

export const COMMON_CURRENCIES = ["USD", "EUR", "GBP", "INR", "BRL", "CAD", "AUD", "JPY", "CHF", "CNY", "SGD", "ZAR"];

export const allCurrencies = () => Intl.supportedValuesOf("currency");

/** Includes UTC, which browsers leave out of their list. */
export const allTimezones = () => ["UTC", ...Intl.supportedValuesOf("timeZone")];
