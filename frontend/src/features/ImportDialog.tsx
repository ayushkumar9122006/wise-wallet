import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import UploadFileIcon from "@mui/icons-material/UploadFile";
import {
  Alert, Button, Chip, FormControlLabel, MenuItem, Stack, Switch, Tab, Table, TableBody, TableCell, TableContainer, TableHead,
  TableRow, Tabs, TextField, Typography,
} from "@mui/material";
import { useState } from "react";
import { api, errorMessage } from "../api/client";
import { useAction } from "../api/hooks";
import { ImportResult } from "../api/types";
import { FormDialog } from "../components/dialogs";
import { useFormat } from "../format";
import { TYPE_LABELS } from "../labels";
import { accountOptions, useAccounts } from "./choices";

function FileButton({ files, multiple, accept, onChange }: {
  files: File[];
  multiple?: boolean;
  accept: string;
  onChange: (files: File[]) => void;
}) {
  return (
    <Button component="label" variant="outlined" startIcon={<UploadFileIcon />} sx={{ justifyContent: "flex-start" }}>
      {files.length ? files.map((f) => f.name).join(", ") : multiple ? "Choose files" : "Choose a file"}
      <input hidden type="file" multiple={multiple} accept={accept} onChange={(event) => {
        onChange([...(event.target.files ?? [])]);
        event.target.value = "";
      }} />
    </Button>
  );
}

function Preview({ result }: { result: ImportResult }) {
  const format = useFormat();
  return (
    <>
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        <Chip size="small" icon={<CheckCircleIcon />} label={`${result.valid} readable`} />
        {result.duplicates > 0 && <Chip size="small" color="warning" variant="outlined" label={`${result.duplicates} already saved`} />}
        {result.invalid > 0 && <Chip size="small" color="error" variant="outlined" label={`${result.invalid} with problems`} />}
      </Stack>
      <TableContainer sx={{ maxHeight: 320 }}>
        <Table size="small" stickyHeader aria-label="Import preview">
          <TableHead>
            <TableRow><TableCell>Line</TableCell><TableCell>Date</TableCell><TableCell>Title</TableCell><TableCell>Type</TableCell>
              <TableCell>Category</TableCell><TableCell align="right">Amount</TableCell></TableRow>
          </TableHead>
          <TableBody>
            {result.rows.map((row) => (
              <TableRow key={row.line}>
                <TableCell>{row.line}</TableCell>
                {row.error ? <TableCell colSpan={5} sx={{ color: "error.main" }}>{row.title} — {row.error}</TableCell> : (
                  <>
                    <TableCell sx={{ whiteSpace: "nowrap" }}>{row.date && format.date(row.date)}</TableCell>
                    <TableCell>{row.title} {row.duplicate && <Chip size="small" label="Already saved" variant="outlined" />}</TableCell>
                    <TableCell>{row.type && TYPE_LABELS[row.type]}</TableCell>
                    <TableCell>{row.category}</TableCell>
                    <TableCell align="right">{row.amount && format.money(row.amount)}</TableCell>
                  </>
                )}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
      {result.total > result.rows.length && (
        <Typography variant="caption" color="text.secondary">Showing the first {result.rows.length} of {result.total} lines.</Typography>
      )}
    </>
  );
}

function CsvImport({ onClose, tabs }: { onClose: () => void; tabs: React.ReactNode }) {
  const accounts = useAccounts().data;
  const [files, setFiles] = useState<File[]>([]);
  const [settings, setSettings] = useState({ account: "", date_format: "YMD", decimal_separator: ".", skip_duplicates: true });
  const [preview, setPreview] = useState<ImportResult>();
  const send = async (dryRun: boolean) => {
    const body = new FormData();
    body.append("file", files[0]);
    if (settings.account) body.append("account", settings.account);
    body.append("date_format", settings.date_format);
    body.append("decimal_separator", settings.decimal_separator);
    body.append("skip_duplicates", String(settings.skip_duplicates));
    body.append("dry_run", String(dryRun));
    return (await api.post<ImportResult>("/transactions/import/", body)).data;
  };
  const check = useAction(() => send(true), { handlesError: true });
  const run = useAction(() => send(false), { handlesError: true, success: (r) => `${r.created} transactions imported.` });
  // Changing anything makes the preview out of date
  const set = (change: Partial<typeof settings>) => { setSettings({ ...settings, ...change }); setPreview(undefined); };
  const count = preview ? preview.valid - (settings.skip_duplicates ? preview.duplicates : 0) : 0;
  const error = check.error ?? run.error;

  return (
    <FormDialog title="Import transactions" wide onClose={onClose} busy={check.isPending || run.isPending}
      error={error ? errorMessage(error) : undefined} submitLabel={preview ? `Import ${count}` : "Preview"}
      onSubmit={(event) => {
        event.preventDefault();
        if (!files.length) return;
        if (!preview) check.mutate(undefined, { onSuccess: setPreview });
        else if (count) run.mutate(undefined, { onSuccess: onClose });
      }}>
      {tabs}
      <Typography variant="body2" color="text.secondary">
        A CSV file with columns for the date, title and amount. Category, type, account and notes are used if present. Without a
        type, negative amounts are expenses and positive ones income.
      </Typography>
      <FileButton files={files} accept=".csv,.txt,text/csv" onChange={(next) => { setFiles(next); setPreview(undefined); }} />
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextField select label="Account" value={settings.account} onChange={(e) => set({ account: e.target.value })}
          SelectProps={{ displayEmpty: true }} InputLabelProps={{ shrink: true }}>
          <MenuItem value="">Default account</MenuItem>
          {accountOptions(accounts).map((o) => <MenuItem key={o.value} value={String(o.value)}>{o.label}</MenuItem>)}
        </TextField>
        <TextField select label="Dates look like" value={settings.date_format} onChange={(e) => set({ date_format: e.target.value })}>
          <MenuItem value="YMD">2026-12-31</MenuItem><MenuItem value="DMY">31/12/2026</MenuItem><MenuItem value="MDY">12/31/2026</MenuItem>
        </TextField>
        <TextField select label="Amounts look like" value={settings.decimal_separator} onChange={(e) => set({ decimal_separator: e.target.value })}>
          <MenuItem value=".">1,234.56</MenuItem><MenuItem value=",">1.234,56</MenuItem>
        </TextField>
      </Stack>
      <FormControlLabel label="Skip transactions I already have" control={
        <Switch checked={settings.skip_duplicates} onChange={(e) => setSettings({ ...settings, skip_duplicates: e.target.checked })} />} />
      {preview && <Preview result={preview} />}
    </FormDialog>
  );
}

function InvoiceImport({ onClose, tabs }: { onClose: () => void; tabs: React.ReactNode }) {
  const [files, setFiles] = useState<File[]>([]);
  const [institution, setInstitution] = useState("Santander");
  const [type, setType] = useState("EXPENSE");
  const run = useAction(async () => {
    const body = new FormData();
    files.forEach((file) => body.append("files", file));
    body.append("institution", institution);
    body.append("type", type);
    return (await api.post<{ detail: string }>("/transactions/import-invoices/", body)).data;
  }, { handlesError: true, success: (r) => r.detail });
  return (
    <FormDialog title="Import transactions" wide onClose={onClose} busy={run.isPending} submitLabel="Import"
      error={run.error ? errorMessage(run.error) : undefined}
      onSubmit={(event) => { event.preventDefault(); if (files.length) run.mutate(undefined, { onSuccess: onClose }); }}>
      {tabs}
      <Typography variant="body2" color="text.secondary">
        PDF receipts for PIX payments. The date and amount are read from each file; you add the title and category when you review them.
      </Typography>
      <FileButton files={files} multiple accept="application/pdf" onChange={setFiles} />
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextField select label="Bank" value={institution} onChange={(e) => setInstitution(e.target.value)}>
          <MenuItem value="Santander">Santander</MenuItem><MenuItem value="Banco do Brasil">Banco do Brasil</MenuItem>
        </TextField>
        <TextField select label="These are" value={type} onChange={(e) => setType(e.target.value)}>
          <MenuItem value="EXPENSE">Expenses</MenuItem><MenuItem value="EARNING">Income</MenuItem>
        </TextField>
      </Stack>
      <Alert severity="info">Imported payments are marked “Needs review” in your transactions.</Alert>
    </FormDialog>
  );
}

export default function ImportDialog({ onClose }: { onClose: () => void }) {
  const [tab, setTab] = useState(0);
  const tabs = (
    <Tabs value={tab} onChange={(_, value) => setTab(value)} aria-label="What to import">
      <Tab label="CSV file" /><Tab label="PIX receipts (PDF)" />
    </Tabs>
  );
  return tab === 0 ? <CsvImport onClose={onClose} tabs={tabs} /> : <InvoiceImport onClose={onClose} tabs={tabs} />;
}
