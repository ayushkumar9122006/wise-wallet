import { zodResolver } from "@hookform/resolvers/zod";
import DocumentScannerIcon from "@mui/icons-material/DocumentScanner";
import { Alert, Button, Stack, ToggleButton, ToggleButtonGroup, Typography } from "@mui/material";
import { useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { api, statusOf } from "../api/client";
import { save, useAction } from "../api/hooks";
import { Receipt, Transaction, TransactionType } from "../api/types";
import { useUser } from "../auth/context";
import { FormDialog } from "../components/dialogs";
import { CheckboxInput, MoneyInput, TextInput } from "../components/fields";
import { optionalId, positiveMoney, required, requiredDate, useServerErrors } from "../forms";
import { todayIn, useFormat } from "../format";
import { options, PAYMENT_METHODS, TYPE_LABELS } from "../labels";
import Attachments from "./Attachments";
import { accountOptions, categoryOptions, useAccounts, useCategories } from "./choices";
import ReceiptScan from "./ReceiptScan";
import ReceiptImage from "./ReceiptImage";

const schema = z.object({
  type: z.enum(["EXPENSE", "EARNING", "TRANSFER"]),
  title: required(200),
  amount: positiveMoney,
  date: requiredDate,
  account: optionalId,
  transfer_account: optionalId,
  category: optionalId,
  payment_method: z.string(),
  notes: z.string().max(2000),
  is_refund: z.boolean(),
  affects_balance: z.boolean(),
}).superRefine((values, context) => {
  if (values.type !== "TRANSFER") return;
  if (!values.transfer_account) {
    context.addIssue({ code: "custom", path: ["transfer_account"], message: "Choose the account the money went to." });
  } else if (values.transfer_account === values.account) {
    context.addIssue({ code: "custom", path: ["transfer_account"], message: "Choose two different accounts." });
  }
});

function initialValues(transaction: Transaction | undefined, receipt: Receipt | undefined, today: string): z.input<typeof schema> {
  const read = receipt?.extracted;
  return {
    type: transaction?.type ?? "EXPENSE",
    title: transaction?.title ?? read?.merchant ?? "",
    amount: transaction?.amount ?? read?.total ?? "",
    date: transaction?.date ?? read?.date ?? today,
    account: transaction?.account ?? "",
    transfer_account: transaction?.transfer_account ?? "",
    category: transaction?.category ?? read?.category_id ?? "",
    payment_method: transaction?.payment_method ?? "",
    notes: transaction?.notes ?? "",
    is_refund: transaction?.is_refund ?? false,
    affects_balance: transaction?.affects_balance ?? true,
  };
}

function ReceiptNotes({ receipt }: { receipt: Receipt }) {
  const { warnings = [], items = [] } = receipt.extracted;
  const { money } = useFormat();
  return (
    <Alert severity={warnings.length ? "warning" : "info"}>
      Check the details against the receipt before saving.
      {warnings.length > 0 && <ul style={{ margin: "4px 0", paddingLeft: 18 }}>{warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
      {items.length > 0 && (
        <details>
          <summary>{items.length} items read</summary>
          {items.map((item, i) => (
            <Typography key={i} variant="caption" component="div">{item.name} · {money(item.amount)}</Typography>
          ))}
        </details>
      )}
    </Alert>
  );
}

function TransactionForm({ transaction, receipt, onClose, onScan }: {
  transaction?: Transaction;
  receipt?: Receipt;
  onClose: () => void;
  onScan: () => void;
}) {
  const user = useUser();
  const accounts = useAccounts().data;
  const categories = useCategories().data;
  const [duplicate, setDuplicate] = useState(false);
  const form = useForm({
    resolver: zodResolver(schema),
    defaultValues: initialValues(transaction, receipt, todayIn(user.timezone)),
  });
  const server = useServerErrors(form);
  const { control } = form;
  const type = useWatch({ control, name: "type" }) as TransactionType;

  const action = useAction(async (values: z.output<typeof schema>) => {
    const body = { ...values, account: values.account ?? undefined };
    if (receipt) return (await api.post<Transaction>(`/receipts/${receipt.id}/confirm/`, body)).data;
    return save<Transaction>(`/transactions/${duplicate ? "?allow_duplicate=true" : ""}`, undefined, body);
  }, { success: "Transaction saved.", handlesError: true });
  const update = useAction((values: z.output<typeof schema>) =>
    save<Transaction>("/transactions/", transaction!.id, { ...values, account: values.account ?? undefined }),
  { success: "Transaction updated.", handlesError: true });
  const { mutateAsync, isPending } = transaction ? update : action;

  const submit = form.handleSubmit(async (values) => {
    server.clear();
    try {
      await mutateAsync(values);
      onClose();
    } catch (error) {
      if (statusOf(error) === 409) setDuplicate(true);
      else server.show(error);
    }
  });

  const defaultAccount = accounts?.find((a) => a.is_default);
  const accountChoices = [
    ...(transaction ? [] : [{ value: "", label: defaultAccount ? `${defaultAccount.name} (default)` : "Default account" }]),
    ...accountOptions(accounts, transaction?.account).filter((o) => transaction || o.value !== defaultAccount?.id),
  ];

  return (
    <FormDialog title={transaction ? (transaction.needs_review ? "Review transaction" : "Edit transaction") : receipt ? "Check receipt" : "Add transaction"}
      onClose={onClose} onSubmit={submit} busy={isPending} error={server.error}
      submitLabel={duplicate ? "Save anyway" : "Save"}
      extra={!transaction && !receipt && (
        <Button startIcon={<DocumentScannerIcon />} onClick={onScan} disabled={isPending}>Scan receipt</Button>
      )}>
      {duplicate && (
        <Alert severity="warning">
          You already have a transaction with this title, amount and date. If this is a second one, save it anyway.
        </Alert>
      )}
      {receipt && <><ReceiptNotes receipt={receipt} /><ReceiptImage id={receipt.id} height={180} /></>}
      <Controller control={control} name="type" render={({ field }) => (
        <ToggleButtonGroup exclusive fullWidth size="small" color="primary" value={field.value} aria-label="Type"
          onChange={(_, value) => {
            if (!value) return;
            field.onChange(value);
            // A category for spending does not apply to income
            const chosen = categories?.find((c) => c.id === form.getValues("category"));
            if (value === "TRANSFER" || (chosen && chosen.kind !== "ANY" && chosen.kind !== value)) form.setValue("category", "");
            if (value === "TRANSFER") form.setValue("is_refund", false);
          }}>
          {options(TYPE_LABELS).map((o) => <ToggleButton key={o.value} value={o.value}>{o.label}</ToggleButton>)}
        </ToggleButtonGroup>
      )} />
      <TextInput control={control} name="title" label="Title" autoFocus={!receipt} />
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <MoneyInput control={control} name="amount" label="Amount" currency={user.currency} />
        <TextInput control={control} name="date" label="Date" type="date" />
      </Stack>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextInput control={control} name="account" label={type === "TRANSFER" ? "From account" : "Account"} options={accountChoices}
          SelectProps={{ displayEmpty: true }} InputLabelProps={{ shrink: true }} />
        {type === "TRANSFER" ? (
          <TextInput control={control} name="transfer_account" label="To account"
            options={accountOptions(accounts, transaction?.transfer_account)}
            helperText={accounts?.length === 1 ? "Add a second account in Settings first." : undefined} />
        ) : (
          <TextInput control={control} name="category" label="Category" SelectProps={{ displayEmpty: true }}
            InputLabelProps={{ shrink: true }} options={categoryOptions(categories, type, transaction?.category)} />
        )}
      </Stack>
      <TextInput control={control} name="payment_method" label="Payment method" SelectProps={{ displayEmpty: true }}
        InputLabelProps={{ shrink: true }} options={[{ value: "", label: <em>Not set</em> as unknown as string }, ...options(PAYMENT_METHODS)]} />
      <TextInput control={control} name="notes" label="Notes" multiline minRows={2} />
      <div>
        {type !== "TRANSFER" && (
          <CheckboxInput control={control} name="is_refund" label={type === "EARNING" ? "This is income I gave back" : "This is a refund"}
            helperText={type === "EARNING" ? "It lowers your income." : "It lowers your spending and is not counted as income."} />
        )}
        <CheckboxInput control={control} name="affects_balance" label="Update the account balance"
          helperText="Turn this off for something your balance already includes." />
      </div>
      {transaction && <Attachments transactionId={transaction.id} />}
    </FormDialog>
  );
}

export default function TransactionDialog({ transaction, receipt: given, onClose }: {
  transaction?: Transaction;
  receipt?: Receipt;
  onClose: () => void;
}) {
  const [scanning, setScanning] = useState(false);
  const [receipt, setReceipt] = useState(given);
  if (scanning) {
    return <ReceiptScan onClose={onClose} onScanned={(scanned) => { setReceipt(scanned); setScanning(false); }} />;
  }
  return <TransactionForm transaction={transaction} receipt={receipt} onClose={onClose} onScan={() => setScanning(true)} />;
}
