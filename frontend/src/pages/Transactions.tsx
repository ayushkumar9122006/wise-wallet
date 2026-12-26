import ArrowDropDownIcon from "@mui/icons-material/ArrowDropDown";
import DownloadIcon from "@mui/icons-material/Download";
import FilterListIcon from "@mui/icons-material/FilterList";
import ReceiptLongIcon from "@mui/icons-material/ReceiptLong";
import SearchIcon from "@mui/icons-material/Search";
import UploadIcon from "@mui/icons-material/Upload";
import {
  Badge, Box, Button, Collapse, InputAdornment, Menu, MenuItem, Stack, TablePagination, TextField,
} from "@mui/material";
import { useSnackbar } from "notistack";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { download, errorMessage } from "../api/client";
import { useGet } from "../api/hooks";
import { Page, Transaction } from "../api/types";
import { EmptyState, Lines, Loaded } from "../components/feedback";
import { PageHeader, Section } from "../components/layout";
import { accountOptions, categoryOptions, useAccounts, useCategories } from "../features/choices";
import ImportDialog from "../features/ImportDialog";
import { useTransactionDialog } from "../features/transactionDialogContext";
import TransactionList from "../features/TransactionList";
import { options, PAYMENT_METHODS, TYPE_LABELS } from "../labels";

const FILTERS = ["type", "category", "account", "payment_method", "start", "end", "min_amount", "max_amount", "needs_review"];
const SORTS = { "-date": "Newest first", date: "Oldest first", "-amount": "Largest first", amount: "Smallest first" };

export default function Transactions() {
  const [params, setParams] = useSearchParams();
  const accounts = useAccounts().data;
  const categories = useCategories().data;
  const { open } = useTransactionDialog();
  const { enqueueSnackbar } = useSnackbar();
  const active = FILTERS.filter((key) => params.get(key)).length;
  const [showFilters, setShowFilters] = useState(active > 0);
  const [importing, setImporting] = useState(false);
  const [exportMenu, setExportMenu] = useState<HTMLElement | null>(null);
  const [text, setText] = useState(params.get("search") ?? "");

  const set = (changes: Record<string, string>) => setParams((current) => {
    for (const [key, value] of Object.entries(changes)) {
      if (value) current.set(key, value); else current.delete(key);
    }
    if (!("page" in changes)) current.delete("page"); // The old page may not exist any more
    return current;
  }, { replace: true });

  // Wait for a pause in typing before asking the server
  useEffect(() => {
    if (text === (params.get("search") ?? "")) return;
    const timer = setTimeout(() => set({ search: text }), 300);
    return () => clearTimeout(timer);
  // eslint-disable-next-line react-hooks/exhaustive-deps -- only typing should start the timer
  }, [text]);

  const query = useMemo(() => {
    const values = Object.fromEntries(params);
    // Amounts are only sent once they are numbers
    for (const key of ["min_amount", "max_amount"]) if (values[key] && !/^\d+(\.\d+)?$/.test(values[key])) delete values[key];
    return values;
  }, [params]);
  const transactions = useGet<Page<Transaction>>("/transactions/", query);
  const page = Number(params.get("page") ?? 1);
  const pageSize = Number(params.get("page_size") ?? 25);

  const exportAs = async (format: "csv" | "xlsx") => {
    setExportMenu(null);
    const filters = Object.fromEntries(Object.entries(query).filter(([key]) => !key.startsWith("page")));
    try {
      await download("/transactions/export/", { ...filters, file_format: format }, `transactions.${format}`);
    } catch (error) {
      enqueueSnackbar(errorMessage(error), { variant: "error" });
    }
  };

  const filter = (name: string, label: string, choices: { value: string | number; label: React.ReactNode }[]) => (
    <TextField select label={label} value={params.get(name) ?? ""} onChange={(event) => set({ [name]: event.target.value })}
      SelectProps={{ displayEmpty: true }} InputLabelProps={{ shrink: true }}>
      <MenuItem value="">All</MenuItem>
      {choices.filter((c) => c.value !== "").map((c) => <MenuItem key={c.value} value={String(c.value)}>{c.label}</MenuItem>)}
    </TextField>
  );
  const input = (name: string, label: string, type: "date" | "text") => (
    <TextField type={type} label={label} value={params.get(name) ?? ""} InputLabelProps={{ shrink: true }}
      inputProps={type === "text" ? { inputMode: "decimal" } : undefined} onChange={(event) => set({ [name]: event.target.value })} />
  );
  const clear = () => { setText(""); set(Object.fromEntries([...FILTERS, "search"].map((key) => [key, ""]))); };

  return (
    <>
      <PageHeader title="Transactions" actions={
        <>
          <Button variant="outlined" startIcon={<UploadIcon />} onClick={() => setImporting(true)}>Import</Button>
          <Button variant="outlined" startIcon={<DownloadIcon />} endIcon={<ArrowDropDownIcon />} aria-haspopup="menu"
            onClick={(event) => setExportMenu(event.currentTarget)}>Export</Button>
          <Menu open={Boolean(exportMenu)} anchorEl={exportMenu} onClose={() => setExportMenu(null)}>
            <MenuItem onClick={() => void exportAs("csv")}>CSV</MenuItem>
            <MenuItem onClick={() => void exportAs("xlsx")}>Excel</MenuItem>
          </Menu>
        </>
      } />
      <Section>
        <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5} mb={2}>
          <TextField placeholder="Search title, notes or category" value={text} onChange={(event) => setText(event.target.value)}
            type="search" inputProps={{ "aria-label": "Search transactions" }}
            InputProps={{ startAdornment: <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment> }} />
          <Stack direction="row" spacing={1.5}>
            <TextField select value={params.get("ordering") ?? "-date"} sx={{ minWidth: 150 }} inputProps={{ "aria-label": "Sort by" }}
              onChange={(event) => set({ ordering: event.target.value === "-date" ? "" : event.target.value })}>
              {options(SORTS).map((o) => <MenuItem key={o.value} value={o.value}>{o.label}</MenuItem>)}
            </TextField>
            <Badge badgeContent={active} color="primary">
              <Button variant="outlined" color="inherit" startIcon={<FilterListIcon />} aria-expanded={showFilters}
                onClick={() => setShowFilters(!showFilters)}>Filters</Button>
            </Badge>
          </Stack>
        </Stack>
        <Collapse in={showFilters} unmountOnExit>
          <Box sx={{ display: "grid", gap: 1.5, gridTemplateColumns: "repeat(auto-fill, minmax(165px, 1fr))", pt: 1, pb: 2 }}>
            {filter("type", "Type", options(TYPE_LABELS))}
            {filter("category", "Category", categoryOptions(categories))}
            {filter("account", "Account", accountOptions(accounts))}
            {filter("payment_method", "Payment method", options(PAYMENT_METHODS))}
            {input("start", "From", "date")}
            {input("end", "To", "date")}
            {input("min_amount", "Minimum amount", "text")}
            {input("max_amount", "Maximum amount", "text")}
            {filter("needs_review", "Review", [{ value: "true", label: "Needs review" }])}
            <Button onClick={clear} disabled={!active && !text}>Clear filters</Button>
          </Box>
        </Collapse>
        <Loaded query={transactions} loading={<Lines count={8} />}>
          {(data) => data.count === 0 ? (
            active || params.get("search") ? (
              <EmptyState icon={<SearchIcon />} title="Nothing matches" action={<Button onClick={clear}>Clear filters</Button>}>
                Try a different search or fewer filters.
              </EmptyState>
            ) : (
              <EmptyState icon={<ReceiptLongIcon />} title="No transactions yet" action={
                <Stack direction="row" spacing={1}>
                  <Button variant="contained" onClick={() => open()}>Add transaction</Button>
                  <Button variant="outlined" onClick={() => setImporting(true)}>Import a file</Button>
                </Stack>
              }>Add your first one by hand, or import a CSV file from your bank.</EmptyState>
            )
          ) : (
            <Box sx={{ opacity: transactions.isPlaceholderData ? 0.6 : 1, transition: "opacity .15s" }}>
              <TransactionList transactions={data.results} />
              <TablePagination component="div" count={data.count} page={page - 1} rowsPerPage={pageSize} rowsPerPageOptions={[10, 25, 50, 100]}
                labelRowsPerPage="Per page" sx={{ "& .MuiTablePagination-toolbar": { px: 0 }, "& .MuiTablePagination-selectLabel": { display: { xs: "none", sm: "block" } },
                  "& .MuiTablePagination-actions": { ml: { xs: 1, sm: 2.5 } } }}
                onPageChange={(_, next) => { set({ page: next ? String(next + 1) : "" }); window.scrollTo(0, 0); }}
                onRowsPerPageChange={(event) => set({ page_size: event.target.value })} />
            </Box>
          )}
        </Loaded>
      </Section>
      {importing && <ImportDialog onClose={() => setImporting(false)} />}
    </>
  );
}
