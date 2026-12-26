import { useMemo } from "react";
import { DateString } from "./api/types";
import { useUser } from "./auth/context";

/** Midday, so that no timezone can shift it to the next or previous day. */
export const parseDate = (value: DateString) => new Date(`${value}T12:00:00`);

export const toDateString = (date: Date): DateString =>
  [date.getFullYear(), String(date.getMonth() + 1).padStart(2, "0"), String(date.getDate()).padStart(2, "0")].join("-");

/** Today where the user lives, which may not be where this device's clock says. */
export const todayIn = (timeZone: string): DateString =>
  new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());

type Amount = string | number;

export function buildFormat(currency: string, locale?: string) {
  const plain = new Intl.NumberFormat(locale, { style: "currency", currency });
  const signed = new Intl.NumberFormat(locale, { style: "currency", currency, signDisplay: "exceptZero" });
  const compact = new Intl.NumberFormat(locale, { style: "currency", currency, notation: "compact", maximumFractionDigits: 1 });
  const date = (options: Intl.DateTimeFormatOptions) => {
    const formatter = new Intl.DateTimeFormat(locale, options);
    return (value: DateString) => formatter.format(parseDate(value));
  };
  const dayOptions = { day: "numeric", month: "short", year: "numeric" } as const;
  const day = date(dayOptions);
  const days = new Intl.DateTimeFormat(locale, dayOptions);
  // A real minus sign lines up with the plus sign and is not broken from its number
  const minus = (text: string) => text.replace("-", "\u2212");
  return {
    money: (value: Amount) => minus(plain.format(Number(value))),
    signed: (value: Amount) => minus(signed.format(Number(value))),
    compact: (value: Amount) => minus(compact.format(Number(value))),
    percent: (value: Amount) =>
      `${minus(Number(value).toLocaleString(locale, { maximumFractionDigits: 1 }))}%`,
    date: day,
    dayMonth: date({ day: "numeric", month: "short" }),
    month: date({ month: "short", year: "numeric" }),
    longMonth: date({ month: "long", year: "numeric" }),
    range: (start: DateString, end: DateString) => days.formatRange(parseDate(start), parseDate(end)),
  };
}

export type Format = ReturnType<typeof buildFormat>;

export function useFormat(): Format {
  const { currency } = useUser();
  return useMemo(() => buildFormat(currency), [currency]);
}
