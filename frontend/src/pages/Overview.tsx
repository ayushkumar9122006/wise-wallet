import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import ErrorIcon from "@mui/icons-material/Error";
import HelpIcon from "@mui/icons-material/Help";
import InfoIcon from "@mui/icons-material/Info";
import TrendingDownIcon from "@mui/icons-material/TrendingDown";
import WarningIcon from "@mui/icons-material/Warning";
import { Alert, Box, Button, Link, Skeleton, Stack, Tooltip, Typography } from "@mui/material";
import { ReactNode } from "react";
import { Link as RouterLink } from "react-router-dom";
import { useGet } from "../api/hooks";
import { Dashboard, HealthIndicator, Insight, Page, Transaction } from "../api/types";
import { useUser } from "../auth/context";
import { BUDGET_STATES } from "../components/budgetStates";
import { Delta, Dot, Meter, StatTile, StatusLabel } from "../components/data";
import { EmptyState, ErrorState, Lines, Loaded } from "../components/feedback";
import { Columns, PageHeader, Section } from "../components/layout";
import PeriodPicker from "../components/PeriodPicker";
import { IncomeExpenseChart, NetChart } from "../features/CashFlowCharts";
import CategorySummary from "../features/CategorySummary";
import { useTransactionDialog } from "../features/transactionDialogContext";
import TransactionList from "../features/TransactionList";
import { useFormat } from "../format";
import { usePeriod } from "../period";

const HEALTH: Record<HealthIndicator["status"], { label: string; color: string; icon: ReactNode }> = {
  GOOD: { label: "Good", color: "chart.good", icon: <CheckCircleIcon /> },
  FAIR: { label: "Fair", color: "chart.warning", icon: <WarningIcon /> },
  POOR: { label: "Needs attention", color: "chart.critical", icon: <ErrorIcon /> },
  UNKNOWN: { label: "Not enough data", color: "chart.neutral", icon: <HelpIcon /> },
};
const TONES: Record<Insight["tone"], { color: string; icon: ReactNode; label: string }> = {
  POSITIVE: { color: "chart.good", icon: <TrendingDownIcon />, label: "Good news" },
  NEGATIVE: { color: "chart.serious", icon: <WarningIcon />, label: "Watch out" },
  NEUTRAL: { color: "chart.income", icon: <InfoIcon />, label: "Worth knowing" },
};

const More = ({ to, children = "View all" }: { to: string; children?: ReactNode }) => (
  <Link component={RouterLink} to={to} variant="body2" whiteSpace="nowrap" underline="hover">{children}</Link>
);

function Stats({ data }: { data?: Dashboard }) {
  const format = useFormat();
  const loading = !data;
  const versus = data?.compared_with.partial ? "vs same days before" : "vs previous";
  const caption = (text: string) => <Typography variant="caption" color="text.secondary">{text}</Typography>;
  return (
    <Box sx={{ display: "grid", gap: 2, mb: 2, gridTemplateColumns: { xs: "1fr 1fr", md: "repeat(3, 1fr)", xl: "repeat(6, 1fr)" } }}>
      <StatTile label="Total balance" loading={loading} value={data && format.money(data.total_balance)}>{caption("Cash, bank and savings")}</StatTile>
      <StatTile label="Income" loading={loading} value={data && format.money(data.totals.income)}>
        {data && <Delta change={data.comparison.income} versus={versus} goodWhen="up" />}
      </StatTile>
      <StatTile label="Expenses" loading={loading} value={data && format.money(data.totals.expense)}>
        {data && <Delta change={data.comparison.expense} versus={versus} goodWhen="down" />}
      </StatTile>
      <StatTile label="Net savings" loading={loading} value={data && format.money(data.totals.net)}>
        {data && <Delta change={{ ...data.comparison.net, percent: null }} versus={versus} goodWhen="up" />}
      </StatTile>
      <StatTile label="Savings rate" loading={loading} value={data && (data.totals.savings_rate === null ? "–" : format.percent(data.totals.savings_rate))}>
        {data && caption(data.totals.savings_rate === null ? "Needs income in this period"
          : data.comparison.savings_rate === null ? "Of income kept" : `${format.percent(data.comparison.savings_rate)} before`)}
      </StatTile>
      <StatTile label="Net worth" loading={loading} value={data && format.money(data.net_worth)}>
        {data && caption(`${format.compact(data.assets)} owned, ${format.compact(data.liabilities)} owed`)}
      </StatTile>
    </Box>
  );
}

function Insights() {
  const query = useGet<Insight[]>("/analytics/insights/");
  return (
    <Section title="This month's insights">
      <Loaded query={query} loading={<Lines count={3} />}>
        {(all) => {
          // Budgets have a card of their own on this page
          const insights = all.filter((insight) => !insight.key.startsWith("budget-"));
          return insights.length === 0 ? (
          <Typography variant="body2" color="text.secondary">Nothing stands out this month.</Typography>
        ) : (
          <Stack component="ul" spacing={2} sx={{ listStyle: "none", p: 0, m: 0 }}>
            {insights.slice(0, 4).map((insight) => (
              <Stack component="li" key={insight.key} direction="row" spacing={1.5}>
                <Box sx={{ color: TONES[insight.tone].color, "& svg": { fontSize: 20 } }} role="img" aria-label={TONES[insight.tone].label}>
                  {TONES[insight.tone].icon}
                </Box>
                <div>
                  <Link component={RouterLink} to={insight.link} variant="body2" fontWeight={600} color="text.primary" underline="hover">{insight.title}</Link>
                  <Typography variant="body2" color="text.secondary">{insight.body}</Typography>
                </div>
              </Stack>
            ))}
          </Stack>
          );
        }}
      </Loaded>
    </Section>
  );
}

function Health({ indicators }: { indicators: HealthIndicator[] }) {
  const format = useFormat();
  return (
    <Section title="Financial health" subtitle="Based on your last three complete months">
      <Stack spacing={2}>
        {indicators.map((i) => (
          <Tooltip key={i.key} title={i.explanation} placement="top-start">
            <Stack direction="row" justifyContent="space-between" alignItems="center" spacing={2} tabIndex={0}>
              <div>
                <Typography variant="body2">{i.label}</Typography>
                <StatusLabel color={HEALTH[i.status].color} icon={HEALTH[i.status].icon}>{HEALTH[i.status].label}</StatusLabel>
              </div>
              <Typography fontWeight={600}>
                {i.value === null ? "–" : i.unit === "percent" ? format.percent(i.value) : `${Number(i.value)} months`}
              </Typography>
            </Stack>
          </Tooltip>
        ))}
      </Stack>
    </Section>
  );
}

function Welcome() {
  const { open } = useTransactionDialog();
  return (
    <Section sx={{ mb: 2 }}>
      <EmptyState title="Let's set things up" action={
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap justifyContent="center">
          <Button variant="contained" onClick={() => open()}>Add a transaction</Button>
          <Button variant="outlined" component={RouterLink} to="/transactions">Import from your bank</Button>
          <Button variant="outlined" component={RouterLink} to="/settings?tab=accounts">Set account balances</Button>
        </Stack>
      }>Add or import some transactions, and this page will show where your money goes.</EmptyState>
    </Section>
  );
}

function Details({ data }: { data: Dashboard }) {
  const format = useFormat();
  const { start, end } = data.period;
  const recent = useGet<Page<Transaction>>("/transactions/", { page_size: 6 });
  return (
    <Stack spacing={2}>
      {data.needs_review > 0 && (
        <Alert severity="info" action={<Button component={RouterLink} to="/transactions?needs_review=true" color="inherit" size="small">Review</Button>}>
          {data.needs_review} imported {data.needs_review === 1 ? "transaction needs" : "transactions need"} a title and category.
        </Alert>
      )}
      <Columns min={420}><IncomeExpenseChart flow={data.cash_flow} /><NetChart flow={data.cash_flow} /></Columns>
      <Columns min={340}>
        <Section title="Where it went" subtitle="Expenses by category" action={<More to="/reports">Report</More>}>
          {data.categories.length ? <CategorySummary categories={data.categories} start={start} end={end} />
            : <EmptyState title="No expenses in this period" />}
        </Section>
        <Section title="Recent transactions" action={<More to="/transactions" />}>
          <Loaded query={recent} loading={<Lines count={5} />}>
            {(page) => page.results.length ? <TransactionList brief transactions={page.results} /> : <EmptyState title="No transactions yet" />}
          </Loaded>
        </Section>
      </Columns>
      <Columns min={300}>
        <Insights />
        <Section title="Budgets" action={<More to="/budgets" />}>
          {data.budgets.length ? (
            <Stack spacing={2}>
              {data.budgets.slice(0, 4).map((b) => (
                <div key={b.id}>
                  <Stack direction="row" justifyContent="space-between" mb={0.5} spacing={1}>
                    <Typography variant="body2" sx={{ display: "flex", alignItems: "center", gap: 1 }}><Dot color={b.color} />{b.name}</Typography>
                    <StatusLabel {...BUDGET_STATES[b.state]}>{BUDGET_STATES[b.state].label}</StatusLabel>
                  </Stack>
                  <Meter percent={Number(b.percent)} color={BUDGET_STATES[b.state].color} label={`${b.name} budget used`} />
                  <Typography variant="caption" color="text.secondary">{format.money(b.spent)} of {format.money(b.limit)}</Typography>
                </div>
              ))}
            </Stack>
          ) : <EmptyState title="No budgets yet" action={<Button component={RouterLink} to="/budgets" size="small">Create one</Button>} />}
        </Section>
        <Section title="Savings goals" action={<More to="/goals" />}>
          {data.goals.length ? (
            <Stack spacing={2}>
              {data.goals.map((g) => (
                <div key={g.id}>
                  <Stack direction="row" justifyContent="space-between" mb={0.5}>
                    <Typography variant="body2">{g.name}</Typography>
                    <Typography variant="body2" fontWeight={600}>{format.percent(g.percent)}</Typography>
                  </Stack>
                  <Meter percent={Number(g.percent)} label={`${g.name} progress`} />
                  <Typography variant="caption" color="text.secondary">
                    {format.money(g.saved)} of {format.money(g.target_amount)}{g.estimated_date && ` · around ${format.month(g.estimated_date)}`}
                  </Typography>
                </div>
              ))}
            </Stack>
          ) : <EmptyState title="No goals in progress" action={<Button component={RouterLink} to="/goals" size="small">Set a goal</Button>} />}
        </Section>
        <Section title="Coming up" subtitle="Next 30 days" action={<More to="/recurring" />}>
          {data.upcoming.length ? (
            <Stack component="ul" spacing={1.5} sx={{ listStyle: "none", p: 0, m: 0 }}>
              {data.upcoming.map((item) => (
                <Stack component="li" key={`${item.recurring_id}-${item.date}`} direction="row" justifyContent="space-between" spacing={2}>
                  <div>
                    <Typography variant="body2">{item.title}</Typography>
                    <Typography variant="caption" color="text.secondary">
                      {format.dayMonth(item.date)} · {item.days_left === 0 ? "today" : item.days_left === 1 ? "tomorrow" : `in ${item.days_left} days`}
                    </Typography>
                  </div>
                  <Typography variant="body2" fontWeight={600}>{item.type === "EARNING" && "+"}{format.money(item.amount)}</Typography>
                </Stack>
              ))}
            </Stack>
          ) : <EmptyState title="Nothing scheduled" action={<Button component={RouterLink} to="/recurring" size="small">Add a recurring payment</Button>} />}
        </Section>
        <Health indicators={data.health} />
      </Columns>
    </Stack>
  );
}

export default function Overview() {
  const user = useUser();
  const { params } = usePeriod();
  const query = useGet<Dashboard>("/dashboard/", params);
  const { data } = query;
  return (
    <>
      <PageHeader title="Overview" subtitle={user.first_name && `Hello, ${user.first_name}.`} actions={<PeriodPicker shown={data?.period} />} />
      {query.isError && !data ? <Section><ErrorState error={query.error} onRetry={() => void query.refetch()} /></Section> : (
        <Box sx={{ opacity: query.isPlaceholderData ? 0.6 : 1, transition: "opacity .15s" }} aria-busy={query.isFetching}>
          {data && !data.has_data && <Welcome />}
          <Stats data={data} />
          {data ? <Details data={data} /> : <Columns min={420}><Skeleton variant="rounded" height={340} /><Skeleton variant="rounded" height={340} /></Columns>}
        </Box>
      )}
    </>
  );
}
