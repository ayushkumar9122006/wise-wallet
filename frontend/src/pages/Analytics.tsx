import { Box, List, ListItem, Stack, Typography, useTheme } from "@mui/material";
import { useMemo } from "react";
import { Link as RouterLink } from "react-router-dom";
import { useGet } from "../api/hooks";
import { Forecast, Trends, UnusualTransaction } from "../api/types";
import Chart, { BarList, Series } from "../charts/Chart";
import { Dot, StatTile } from "../components/data";
import { EmptyState, Loaded } from "../components/feedback";
import { Columns, PageHeader, Section } from "../components/layout";
import { useFormat } from "../format";

type Ready = Extract<Forecast, { available: true }>;

function ForecastCharts({ data }: { data: Ready }) {
  const { chart } = useTheme().palette;
  const format = useFormat();
  const { labels, series } = useMemo(() => {
    const past = data.history.slice(-12);
    const labels = [...past.map((p) => p.month), ...data.expense.points.map((p) => p.month)].map(format.month);
    const blank = past.map(() => null);
    const last = Number(past[past.length - 1].expense);
    const hasRange = data.expense.points[0].low !== null;
    const series: Series[] = [
      { name: "Expenses", color: chart.expense, type: "line", values: [...past.map((p) => Number(p.expense)), ...data.expense.points.map(() => null)] },
      { name: "Predicted", color: chart.expense, type: "line", dashed: true,
        // Starts at the last known month, so the two lines join up
        values: [...blank.slice(1), last, ...data.expense.points.map((p) => Number(p.predicted))] },
    ];
    if (hasRange) series.unshift({ name: "Likely range", color: chart.expense, type: "rangeArea", values: [],
      ranges: [...blank, ...data.expense.points.map((p) => [Number(p.low), Number(p.high)] as [number, number])] });
    return { labels, series };
  }, [data, chart, format]);
  const next = data.expense.points[1];
  const accuracy = data.expense.accuracy.slice(-12);

  return (
    <>
      <Columns min={210}>
        <StatTile label={`Expenses in ${format.longMonth(next.month)}`} value={format.money(next.predicted)}>
          <Typography variant="caption" color="text.secondary">
            {next.low !== null ? `Most likely ${format.compact(next.low)} to ${format.compact(next.high!)}` : "Too little history for a range"}
          </Typography>
        </StatTile>
        <StatTile label={`Income in ${format.longMonth(next.month)}`} value={format.money(data.income.points[1].predicted)}>
          <Typography variant="caption" color="text.secondary">Estimate</Typography></StatTile>
        <StatTile label={`Savings in ${format.longMonth(next.month)}`} value={format.money(data.savings[1].predicted)}>
          <Typography variant="caption" color="text.secondary">Income minus expenses</Typography></StatTile>
        <StatTile label="Typical error" value={format.money(data.expense.typical_error)}>
          <Typography variant="caption" color="text.secondary">Tested on {data.expense.tested_months} past months</Typography></StatTile>
      </Columns>
      <Columns min={420}>
        <Chart title="Expense forecast" subtitle={`This month and the next two, from ${data.months_of_data} complete months`} kind="line"
          categories={labels} series={series} description="Monthly expenses so far and predicted. Use “Show as table” for the figures." />
        <Chart title="Predicted and actual" subtitle="What the same method would have said before each month" kind="line"
          categories={accuracy.map((a) => format.month(a.month))}
          description="Past monthly expenses next to what would have been predicted. Use “Show as table” for the figures."
          series={[
            { name: "Actual", color: chart.expense, type: "line", values: accuracy.map((a) => Number(a.actual)) },
            { name: "Predicted", color: chart.neutral, type: "line", dashed: true, values: accuracy.map((a) => Number(a.predicted)) },
          ]} />
      </Columns>
      <Columns min={340}>
        <Section title="Expected by category" subtitle="Per month, average of the last three">
          <BarList items={data.categories.map((c) => ({ key: c.category_id ?? "none", name: <><Dot color={c.color} />{c.name}</>,
            value: Number(c.predicted), text: format.money(c.predicted) }))} />
        </Section>
        <Section title="How this is worked out" subtitle="Forecasts are estimates, not guarantees">
          <List dense disablePadding sx={{ listStyle: "disc", pl: 2.5 }}>
            {data.assumptions.map((text) => <ListItem key={text} disablePadding sx={{ display: "list-item", mb: 0.75 }}><Typography variant="body2">{text}</Typography></ListItem>)}
          </List>
        </Section>
      </Columns>
    </>
  );
}

function TrendSections({ data }: { data: Trends }) {
  const { chart } = useTheme().palette;
  const format = useFormat();
  if (!data.months.length) return <Section title="Trends"><EmptyState title="Trends need a complete month">Come back after a full month of transactions.</EmptyState></Section>;
  const labels = data.months.map((m) => format.month(m.month));
  return (
    <>
      <Columns min={420}>
        <Chart title="Income and expenses" subtitle="Complete months" kind="line" categories={labels}
          description="Monthly income and expenses. Use “Show as table” for the figures."
          series={[
            { name: "Income", color: chart.income, type: "line", values: data.months.map((m) => Number(m.income)) },
            { name: "Expenses", color: chart.expense, type: "line", values: data.months.map((m) => Number(m.expense)) },
          ]} />
        <Chart title="Net savings" subtitle="Complete months" kind="bar" categories={labels} negativeColor={chart.negative}
          description="Income minus expenses per month. Use “Show as table” for the figures."
          series={[{ name: "Net savings", color: chart.positive, values: data.months.map((m) => Number(m.net)) }]} />
      </Columns>
      <Columns min={340}>
        <Section title="What changed" subtitle={data.compared_months ? `Average per month, last ${data.compared_months} against the ${data.compared_months} before` : undefined}>
          {data.categories.length ? (
            <Stack spacing={1.25}>
              {data.categories.map((c) => (
                <Stack key={c.category_id ?? "none"} direction="row" justifyContent="space-between" spacing={2}>
                  <Typography variant="body2" sx={{ display: "flex", alignItems: "center", gap: 1 }}><Dot color={c.color} />{c.name}</Typography>
                  <Box textAlign="right">
                    <Typography variant="body2" fontWeight={600}>{format.signed(c.difference)}</Typography>
                    <Typography variant="caption" color="text.secondary">{format.money(c.previous_average)} → {format.money(c.average)}</Typography>
                  </Box>
                </Stack>
              ))}
            </Stack>
          ) : <EmptyState title="Needs two complete months" />}
        </Section>
        <Section title="Spending by weekday" subtitle="Average per day over up to six months, without recurring payments">
          <BarList items={data.weekdays.map((d) => ({ key: d.day, name: d.day, value: Number(d.average), text: format.money(d.average) }))} />
        </Section>
      </Columns>
    </>
  );
}

export default function Analytics() {
  const format = useFormat();
  const forecast = useGet<Forecast>("/analytics/forecast/");
  const trends = useGet<Trends>("/analytics/trends/");
  const unusual = useGet<UnusualTransaction[]>("/analytics/unusual/");
  return (
    <>
      <PageHeader title="Analytics" subtitle="Where your spending is heading, and what stands out." />
      <Stack spacing={2}>
        <Loaded query={forecast}>
          {(data) => data.available ? <ForecastCharts data={data} /> : (
            <Section title="Forecast"><EmptyState title="Not enough history for a forecast">
              It needs {data.months_needed} complete months of transactions. You have {data.months_of_data}.
            </EmptyState></Section>
          )}
        </Loaded>
        <Loaded query={trends}>{(data) => <TrendSections data={data} />}</Loaded>
        <Section title="Unusual spending" subtitle="Last 60 days, compared with what is typical in the same category">
          <Loaded query={unusual}>
            {(items) => items.length === 0 ? <EmptyState title="Nothing unusual">Each category needs at least eight other expenses before one can stand out.</EmptyState> : (
              <Stack spacing={1.5}>
                {items.map((item) => (
                  <Stack key={item.transaction_id} direction="row" justifyContent="space-between" spacing={2}>
                    <div>
                      <Typography component={RouterLink} to={`/transactions?start=${item.date}&end=${item.date}`} variant="body2" color="text.primary">{item.title}</Typography>
                      <Typography variant="caption" color="text.secondary" component="div">
                        {format.date(item.date)} · {Number(item.times_typical)} times your typical {item.category} expense of {format.money(item.typical)}
                      </Typography>
                    </div>
                    <Typography variant="body2" fontWeight={600}>{format.money(item.amount)}</Typography>
                  </Stack>
                ))}
              </Stack>
            )}
          </Loaded>
        </Section>
      </Stack>
    </>
  );
}
