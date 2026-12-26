import { useTheme } from "@mui/material";
import { CashFlow } from "../api/types";
import Chart from "../charts/Chart";
import { useFormat } from "../format";

function useBucketLabels(flow: CashFlow) {
  const format = useFormat();
  return flow.points.map((p) => (flow.unit === "month" ? format.month : format.dayMonth)(p.date));
}

const PER = { day: "Per day", week: "Per week", month: "Per month" };

export function IncomeExpenseChart({ flow }: { flow: CashFlow }) {
  const { chart } = useTheme().palette;
  return (
    <Chart title="Income and expenses" subtitle={PER[flow.unit]} kind="bar" categories={useBucketLabels(flow)}
      description={`Income and expenses ${PER[flow.unit].toLowerCase()}. Use “Show as table” for the figures.`}
      series={[
        { name: "Income", color: chart.income, values: flow.points.map((p) => Number(p.income)) },
        { name: "Expenses", color: chart.expense, values: flow.points.map((p) => Number(p.expense)) },
      ]} />
  );
}

export function NetChart({ flow }: { flow: CashFlow }) {
  const { chart } = useTheme().palette;
  return (
    <Chart title="Cash flow" subtitle={`${PER[flow.unit]}, income minus expenses`} kind="bar" categories={useBucketLabels(flow)}
      description={`Income minus expenses ${PER[flow.unit].toLowerCase()}. Use “Show as table” for the figures.`}
      negativeColor={chart.negative}
      series={[{ name: "Net", color: chart.positive, values: flow.points.map((p) => Number(p.net)) }]} />
  );
}
