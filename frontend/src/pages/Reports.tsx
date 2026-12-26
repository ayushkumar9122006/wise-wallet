import DownloadIcon from "@mui/icons-material/Download";
import { Box, Button, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography } from "@mui/material";
import { useSnackbar } from "notistack";
import { useState } from "react";
import { download, errorMessage } from "../api/client";
import { useGet } from "../api/hooks";
import { Report } from "../api/types";
import { Delta, Dot, StatTile } from "../components/data";
import { EmptyState, Loaded } from "../components/feedback";
import { Columns, PageHeader, Section } from "../components/layout";
import PeriodPicker from "../components/PeriodPicker";
import { useFormat } from "../format";
import { usePeriod } from "../period";

function ReportBody({ report }: { report: Report }) {
  const format = useFormat();
  const versus = report.compared_with.partial ? "vs same days before" : "vs previous";
  if (!report.transaction_count) return <Section><EmptyState title="No transactions in this period">Choose other dates above.</EmptyState></Section>;
  return (
    <Stack spacing={2}>
      <Columns min={200}>
        <StatTile label="Income" value={format.money(report.totals.income)}><Delta change={report.comparison.income} versus={versus} goodWhen="up" /></StatTile>
        <StatTile label="Expenses" value={format.money(report.totals.expense)}><Delta change={report.comparison.expense} versus={versus} goodWhen="down" /></StatTile>
        <StatTile label="Net savings" value={format.money(report.totals.net)}><Delta change={{ ...report.comparison.net, percent: null }} versus={versus} goodWhen="up" /></StatTile>
        <StatTile label="Average spent per day" value={report.daily_average === null ? "–" : format.money(report.daily_average)}>
          <Typography variant="caption" color="text.secondary">{report.transaction_count} transactions</Typography></StatTile>
      </Columns>
      <Section title="Expenses by category" subtitle={`Compared with ${format.range(report.compared_with.start, report.compared_with.end)}`}>
        {report.categories.length ? (
          <TableContainer>
            <Table size="small">
              <TableHead><TableRow><TableCell>Category</TableCell><TableCell align="right">Spent</TableCell><TableCell align="right">Share</TableCell>
                <TableCell align="right">Before</TableCell><TableCell align="right">Difference</TableCell></TableRow></TableHead>
              <TableBody>
                {report.categories.map((c) => (
                  <TableRow key={c.category_id ?? "none"}>
                    <TableCell>
                      <Stack direction="row" alignItems="center" spacing={1}><Dot color={c.color} /><span>{c.name}</span></Stack>
                      {c.children.map((child) => (
                        <Typography key={child.category_id} variant="caption" color="text.secondary" component="div" pl={2.25}>
                          {child.name} {format.money(child.total)}
                        </Typography>
                      ))}
                    </TableCell>
                    <TableCell align="right"><strong>{format.money(c.total)}</strong></TableCell>
                    <TableCell align="right">{c.share !== null && format.percent(c.share)}</TableCell>
                    <TableCell align="right">{format.money(c.previous)}</TableCell>
                    <TableCell align="right">{format.signed(c.difference)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        ) : <EmptyState title="No expenses in this period" />}
      </Section>
      <Columns min={340}>
        {report.months.length > 1 && (
          <Section title="By month">
            <TableContainer><Table size="small">
              <TableHead><TableRow><TableCell>Month</TableCell><TableCell align="right">Income</TableCell><TableCell align="right">Expenses</TableCell>
                <TableCell align="right">Net</TableCell></TableRow></TableHead>
              <TableBody>{report.months.map((m) => (
                <TableRow key={m.month}><TableCell>{format.month(m.month)}</TableCell><TableCell align="right">{format.money(m.income)}</TableCell>
                  <TableCell align="right">{format.money(m.expense)}</TableCell><TableCell align="right">{format.money(m.net)}</TableCell></TableRow>
              ))}</TableBody>
            </Table></TableContainer>
          </Section>
        )}
        <Section title="Largest expenses">
          {report.largest_expenses.length ? report.largest_expenses.map((e) => (
            <Stack key={e.id} direction="row" justifyContent="space-between" spacing={2} py={0.75}>
              <Box minWidth={0}>
                <Typography variant="body2" noWrap>{e.title}</Typography>
                <Typography variant="caption" color="text.secondary">{format.date(e.date)} · {e.category ?? "Uncategorised"}</Typography>
              </Box>
              <Typography variant="body2" fontWeight={600}>{format.money(e.amount)}</Typography>
            </Stack>
          )) : <EmptyState title="No expenses" />}
        </Section>
        <Section title="Income sources">
          {report.income_sources.length ? report.income_sources.map((s) => (
            <Stack key={s.category_id ?? "none"} direction="row" justifyContent="space-between" py={0.75}>
              <Typography variant="body2" sx={{ display: "flex", alignItems: "center", gap: 1 }}><Dot color={s.color} />{s.name}</Typography>
              <Typography variant="body2" fontWeight={600}>{format.money(s.total)}</Typography>
            </Stack>
          )) : <EmptyState title="No income in this period" />}
        </Section>
      </Columns>
    </Stack>
  );
}

export default function Reports() {
  const { params } = usePeriod();
  const query = useGet<Report>("/reports/", params);
  const { enqueueSnackbar } = useSnackbar();
  const [busy, setBusy] = useState(false);
  const exportReport = () => {
    setBusy(true);
    download("/reports/export/", params, "report.xlsx")
      .catch((error) => enqueueSnackbar(errorMessage(error), { variant: "error" })).finally(() => setBusy(false));
  };
  return (
    <>
      <PageHeader title="Reports" actions={
        <><PeriodPicker shown={query.data?.period} />
          <Button variant="outlined" startIcon={<DownloadIcon />} onClick={exportReport} disabled={busy}>Excel</Button></>
      } />
      <Loaded query={query}>{(report) => <Box sx={{ opacity: query.isPlaceholderData ? 0.6 : 1 }}><ReportBody report={report} /></Box>}</Loaded>
    </>
  );
}
