import { zodResolver } from "@hookform/resolvers/zod";
import AddIcon from "@mui/icons-material/Add";
import DeleteIcon from "@mui/icons-material/Delete";
import EditIcon from "@mui/icons-material/Edit";
import EventRepeatIcon from "@mui/icons-material/EventRepeat";
import PauseIcon from "@mui/icons-material/Pause";
import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import { Box, Button, Chip, IconButton, Stack, Tooltip, Typography } from "@mui/material";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { api } from "../api/client";
import { save, useAction, useGet } from "../api/hooks";
import { Recurring as Schedule, TransactionType, UpcomingItem } from "../api/types";
import { useUser } from "../auth/context";
import { Dot, StatTile } from "../components/data";
import { ConfirmDialog, FormDialog } from "../components/dialogs";
import { EmptyState, Loaded } from "../components/feedback";
import { MoneyInput, TextInput } from "../components/fields";
import { Columns, PageHeader, Section } from "../components/layout";
import { accountOptions, categoryOptions, useAccounts, useCategories } from "../features/choices";
import { optionalDate, optionalId, positiveMoney, required, requiredDate, useServerErrors } from "../forms";
import { todayIn, useFormat } from "../format";
import { describeFrequency, FREQUENCIES, options, TYPE_LABELS } from "../labels";

const whole = (min: number, max: number) =>
  z.coerce.number<number | string>().int("Enter a whole number.").min(min, `At least ${min}.`).max(max, `At most ${max}.`);

const schema = z.object({
  title: required(200),
  type: z.enum(["EXPENSE", "EARNING", "TRANSFER"]),
  amount: positiveMoney,
  account: optionalId,
  transfer_account: optionalId,
  category: optionalId,
  frequency: z.enum(["DAILY", "WEEKLY", "MONTHLY", "QUARTERLY", "YEARLY"]),
  interval: whole(1, 365),
  start_date: requiredDate,
  end_date: optionalDate,
  remind_days_before: whole(0, 30),
}).superRefine((v, context) => {
  if (v.end_date && v.end_date < v.start_date) context.addIssue({ code: "custom", path: ["end_date"], message: "This is before the start." });
  if (v.type === "TRANSFER" && (!v.transfer_account || v.transfer_account === v.account)) {
    context.addIssue({ code: "custom", path: ["transfer_account"], message: "Choose a different account for the money to go to." });
  }
});

function ScheduleForm({ schedule, onClose }: { schedule?: Schedule; onClose: () => void }) {
  const user = useUser();
  const accounts = useAccounts().data;
  const categories = useCategories().data;
  const form = useForm({
    resolver: zodResolver(schema),
    defaultValues: {
      title: schedule?.title ?? "", type: schedule?.type ?? "EXPENSE", amount: schedule?.amount ?? "", account: schedule?.account ?? "",
      transfer_account: schedule?.transfer_account ?? "", category: schedule?.category ?? "", frequency: schedule?.frequency ?? "MONTHLY",
      interval: schedule?.interval ?? 1, start_date: schedule?.start_date ?? todayIn(user.timezone), end_date: schedule?.end_date ?? "",
      remind_days_before: schedule?.remind_days_before ?? 2,
    } as z.input<typeof schema>,
  });
  const { control } = form;
  const server = useServerErrors(form);
  const type = useWatch({ control, name: "type" }) as TransactionType;
  const { mutateAsync, isPending } = useAction(
    ({ account, ...values }: z.output<typeof schema>) => save("/recurring/", schedule?.id, { ...values, account: account ?? undefined,
      category: values.type === "TRANSFER" ? null : values.category }),
    { success: "Recurring payment saved.", handlesError: true });
  return (
    <FormDialog title={schedule ? "Edit recurring payment" : "New recurring payment"} onClose={onClose} busy={isPending} error={server.error}
      onSubmit={form.handleSubmit((values) => mutateAsync(values).then(onClose, server.show))}>
      <TextInput control={control} name="title" label="Title" autoFocus />
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextInput control={control} name="type" label="Type" options={options(TYPE_LABELS)} />
        <MoneyInput control={control} name="amount" label="Amount" currency={user.currency} />
      </Stack>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextInput control={control} name="account" label={type === "TRANSFER" ? "From account" : "Account"} SelectProps={{ displayEmpty: true }}
          InputLabelProps={{ shrink: true }}
          options={[...(schedule ? [] : [{ value: "", label: "Default account" }]), ...accountOptions(accounts, schedule?.account)]} />
        {type === "TRANSFER"
          ? <TextInput control={control} name="transfer_account" label="To account" options={accountOptions(accounts, schedule?.transfer_account)} />
          : <TextInput control={control} name="category" label="Category" SelectProps={{ displayEmpty: true }} InputLabelProps={{ shrink: true }}
              options={categoryOptions(categories, type, schedule?.category)} />}
      </Stack>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextInput control={control} name="frequency" label="Repeats" options={options(FREQUENCIES)} />
        <TextInput control={control} name="interval" label="Every" type="number" helperText="2 with “Weekly” means every other week." />
      </Stack>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextInput control={control} name="start_date" label="First date" type="date" helperText="Dates before today are not added." />
        <TextInput control={control} name="end_date" label="Last date (optional)" type="date" />
      </Stack>
      <TextInput control={control} name="remind_days_before" label="Remind me this many days before" type="number" helperText="0 for no reminder." />
    </FormDialog>
  );
}

export default function Recurring() {
  const format = useFormat();
  const schedules = useGet<Schedule[]>("/recurring/");
  const upcoming = useGet<{ items: UpcomingItem[]; monthly_expense: string; monthly_income: string }>("/recurring/upcoming/");
  const [editing, setEditing] = useState<{ schedule?: Schedule }>();
  const [deleting, setDeleting] = useState<Schedule>();
  const remove = useAction((id: number) => api.delete(`/recurring/${id}/`), { success: "Recurring payment deleted." });
  const toggle = useAction((s: Schedule) => api.post(`/recurring/${s.id}/${s.is_active ? "pause" : "resume"}/`));
  return (
    <>
      <PageHeader title="Recurring payments" subtitle="Added to your transactions automatically on the day they are due."
        actions={<Button variant="contained" startIcon={<AddIcon />} onClick={() => setEditing({})}>New recurring payment</Button>} />
      <Stack spacing={2}>
        <Columns min={220}>
          <StatTile label="Going out per month" loading={!upcoming.data} value={upcoming.data && format.money(upcoming.data.monthly_expense)}>
            <Typography variant="caption" color="text.secondary">Average over a year</Typography></StatTile>
          <StatTile label="Coming in per month" loading={!upcoming.data} value={upcoming.data && format.money(upcoming.data.monthly_income)}>
            <Typography variant="caption" color="text.secondary">Average over a year</Typography></StatTile>
          <StatTile label="Due in the next 30 days" loading={!upcoming.data} value={upcoming.data && format.money(
            upcoming.data.items.filter((i) => i.type === "EXPENSE").reduce((sum, i) => sum + Number(i.amount), 0))}>
            <Typography variant="caption" color="text.secondary">{upcoming.data?.items.length} payments and receipts</Typography></StatTile>
        </Columns>
        <Section>
          <Loaded query={schedules}>
            {(all) => all.length === 0 ? (
              <EmptyState icon={<EventRepeatIcon />} title="No recurring payments" action={<Button variant="contained" onClick={() => setEditing({})}>Add one</Button>}>
                Rent, subscriptions, a salary: enter them once and they are recorded on time.
              </EmptyState>
            ) : (
              <Stack component="ul" sx={{ listStyle: "none", p: 0, m: 0 }}>
                {all.map((s) => (
                  <Stack component="li" key={s.id} direction="row" alignItems="center" spacing={{ xs: 1, sm: 2 }}
                    sx={{ py: 1.5, borderBottom: 1, borderColor: "divider", "&:last-of-type": { borderBottom: 0 } }}>
                    <Dot color={s.category_color} />
                    <Box flex={1} minWidth={0}>
                      <Stack direction="row" spacing={1} alignItems="center">
                        <Typography variant="body2" fontWeight={500} noWrap>{s.title}</Typography>
                        {!s.is_active && <Chip size="small" label="Paused" />}
                        {!s.next_date && <Chip size="small" label="Ended" />}
                      </Stack>
                      <Typography variant="caption" color="text.secondary">
                        {describeFrequency(s.frequency, s.interval)}{s.is_active && s.next_date && ` · next ${format.date(s.next_date)}`}
                        {s.end_date && ` · until ${format.date(s.end_date)}`}
                      </Typography>
                    </Box>
                    <Box textAlign="right">
                      <Typography variant="body2" fontWeight={600}>{s.type === "EARNING" && "+"}{format.money(s.amount)}</Typography>
                      {(s.frequency !== "MONTHLY" || s.interval !== 1) && (
                        <Typography variant="caption" color="text.secondary">{format.money(s.monthly_amount)} a month</Typography>
                      )}
                    </Box>
                    <Stack direction="row">
                      {(s.next_date || !s.is_active) && (
                        <Tooltip title={s.is_active ? "Pause" : "Resume from today"}>
                          <IconButton size="small" disabled={toggle.isPending} onClick={() => toggle.mutate(s)} aria-label={`${s.is_active ? "Pause" : "Resume"} ${s.title}`}>
                            {s.is_active ? <PauseIcon fontSize="small" /> : <PlayArrowIcon fontSize="small" />}
                          </IconButton>
                        </Tooltip>
                      )}
                      <IconButton size="small" onClick={() => setEditing({ schedule: s })} aria-label={`Edit ${s.title}`}><EditIcon fontSize="small" /></IconButton>
                      <IconButton size="small" onClick={() => setDeleting(s)} aria-label={`Delete ${s.title}`}><DeleteIcon fontSize="small" /></IconButton>
                    </Stack>
                  </Stack>
                ))}
              </Stack>
            )}
          </Loaded>
        </Section>
      </Stack>
      {editing && <ScheduleForm schedule={editing.schedule} onClose={() => setEditing(undefined)} />}
      {deleting && (
        <ConfirmDialog title={`Delete “${deleting.title}”?`} busy={remove.isPending} onClose={() => setDeleting(undefined)}
          onConfirm={() => remove.mutate(deleting.id, { onSettled: () => setDeleting(undefined) })}>
          Transactions it already created are kept. To stop it for a while, pause it instead.
        </ConfirmDialog>
      )}
    </>
  );
}
