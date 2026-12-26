import dayjs from "dayjs";
import { useCallback, useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import { DateString } from "./api/types";
import { useUser } from "./auth/context";
import { todayIn } from "./format";

export const PERIODS = ["week", "month", "quarter", "year"] as const;
export type CalendarPeriod = (typeof PERIODS)[number];
export type PeriodParams = { period: CalendarPeriod; date?: DateString } | { start: DateString; end: DateString };

/** The period being viewed, kept in the address so it can be bookmarked and survives a reload. */
export function usePeriod() {
  const [search, setSearch] = useSearchParams();
  const today = todayIn(useUser().timezone);
  const start = search.get("start");
  const end = search.get("end");
  const named = search.get("period") as CalendarPeriod | null;
  const period = named && PERIODS.includes(named) ? named : "month";
  const date = search.get("date") ?? undefined;

  const params = useMemo<PeriodParams>(
    () => (start && end ? { start, end } : date ? { period, date } : { period }),
    [start, end, period, date]
  );

  const setParams = useCallback(
    (next: PeriodParams) =>
      setSearch(
        (current) => {
          for (const key of ["period", "date", "start", "end"]) current.delete(key);
          for (const [key, value] of Object.entries(next)) if (value) current.set(key, value);
          return current;
        },
        { replace: true }
      ),
    [setSearch]
  );

  const custom = "start" in params;
  const step = (direction: 1 | -1) => {
    if (custom) return;
    const months = { week: 0, month: 1, quarter: 3, year: 12 }[period];
    // From the first of the month, because 31 March minus a month is not in February
    const from = dayjs(date ?? today);
    const next = months ? from.startOf("month").add(direction * months, "month") : from.add(direction * 7, "day");
    setParams({ period, date: next.format("YYYY-MM-DD") });
  };

  return { params, setParams, custom, period, step, today };
}
