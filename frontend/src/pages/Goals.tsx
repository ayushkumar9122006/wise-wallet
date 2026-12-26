import { zodResolver } from "@hookform/resolvers/zod";
import AddIcon from "@mui/icons-material/Add";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import DeleteIcon from "@mui/icons-material/Delete";
import EditIcon from "@mui/icons-material/Edit";
import FlagIcon from "@mui/icons-material/Flag";
import WarningIcon from "@mui/icons-material/Warning";
import { Box, Button, Chip, IconButton, Stack, Typography } from "@mui/material";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { api } from "../api/client";
import { save, useAction, useGet } from "../api/hooks";
import { Contribution, EmergencyFund, Goal } from "../api/types";
import { useUser } from "../auth/context";
import { Meter, StatusLabel } from "../components/data";
import { ConfirmDialog, FormDialog } from "../components/dialogs";
import { EmptyState, Loaded } from "../components/feedback";
import { MoneyInput, TextInput } from "../components/fields";
import { PageHeader, Section } from "../components/layout";
import { optionalDate, optionalMoney, positiveMoney, required, requiredDate, signedMoney, useServerErrors } from "../forms";
import { todayIn, useFormat } from "../format";
import { GOAL_KINDS, options, PRIORITIES } from "../labels";

const schema = z.object({
  name: required(50),
  description: z.string().max(200),
  kind: z.enum(["EMERGENCY", "VACATION", "EDUCATION", "CUSTOM"]),
  priority: z.coerce.number<number | string>(),
  target_amount: positiveMoney,
  target_date: optionalDate,
  monthly_contribution: optionalMoney,
});

function GoalForm({ goal, onClose }: { goal: Partial<Goal>; onClose: () => void }) {
  const user = useUser();
  const format = useFormat();
  const form = useForm({
    resolver: zodResolver(schema),
    defaultValues: {
      name: goal.name ?? "", description: goal.description ?? "", kind: goal.kind ?? "CUSTOM", priority: goal.priority ?? 2,
      target_amount: goal.target_amount ?? "", target_date: goal.target_date ?? "", monthly_contribution: goal.monthly_contribution ?? "",
    } as z.input<typeof schema>,
  });
  const { control } = form;
  const server = useServerErrors(form);
  const kind = useWatch({ control, name: "kind" });
  const fund = useGet<EmergencyFund>("/goals/emergency-fund/", undefined, { enabled: kind === "EMERGENCY" }).data;
  const { mutateAsync, isPending } = useAction((values: z.output<typeof schema>) => save("/goals/", goal.id, values),
    { success: "Goal saved.", handlesError: true });
  return (
    <FormDialog title={goal.id ? "Edit goal" : "New savings goal"} onClose={onClose} busy={isPending} error={server.error}
      onSubmit={form.handleSubmit((values) => mutateAsync(values).then(onClose, server.show))}>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextInput control={control} name="kind" label="Saving for" options={options(GOAL_KINDS)} />
        <TextInput control={control} name="priority" label="Priority" options={options(PRIORITIES)} />
      </Stack>
      <TextInput control={control} name="name" label="Name" autoFocus />
      {kind === "EMERGENCY" && fund && (fund.targets.length ? (
        <Box>
          <Typography variant="body2" mb={1}>
            Your expenses average {format.money(fund.monthly_expenses!)} a month. A common aim is three to six months of them:
          </Typography>
          <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
            {fund.targets.map((t) => (
              <Chip key={t.months} label={`${t.months} months · ${format.money(t.amount)}`} variant="outlined"
                onClick={() => form.setValue("target_amount", t.amount, { shouldValidate: true })} />
            ))}
          </Stack>
        </Box>
      ) : <Typography variant="body2" color="text.secondary">After a complete month of transactions, a target based on your spending appears here.</Typography>)}
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <MoneyInput control={control} name="target_amount" label="Target" currency={user.currency} />
        <TextInput control={control} name="target_date" label="Target date (optional)" type="date" />
      </Stack>
      <MoneyInput control={control} name="monthly_contribution" label="Planned per month (optional)" currency={user.currency}
        helperText="Only used to estimate a finish date. Record what you actually set aside with “Add money”." />
      <TextInput control={control} name="description" label="Description (optional)" multiline />
    </FormDialog>
  );
}

const contributionSchema = z.object({
  amount: signedMoney.refine((v) => Number(v) !== 0, "Enter an amount other than zero."),
  date: requiredDate,
  note: z.string().max(100),
});

function ContributionsDialog({ goal, onClose }: { goal: Goal; onClose: () => void }) {
  const user = useUser();
  const format = useFormat();
  const history = useGet<Contribution[]>(`/goals/${goal.id}/contributions/`);
  const form = useForm({ resolver: zodResolver(contributionSchema), defaultValues: { amount: "", date: todayIn(user.timezone), note: "" } });
  const server = useServerErrors(form);
  const add = useAction((values: z.output<typeof contributionSchema>) => api.post(`/goals/${goal.id}/contributions/`, values),
    { success: "Recorded.", handlesError: true });
  const remove = useAction((id: number) => api.delete(`/goals/${goal.id}/contributions/${id}/`), { success: "Entry removed." });
  return (
    <FormDialog title={goal.name} onClose={onClose} busy={add.isPending} error={server.error} submitLabel="Record"
      onSubmit={form.handleSubmit((values) => add.mutateAsync(values).then(() => { server.clear(); form.reset(); }, server.show))}>
      <Typography variant="body2" color="text.secondary">
        Record money you have set aside. Use a minus sign for money taken out. Your account balances do not change.
      </Typography>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <MoneyInput control={form.control} name="amount" label="Amount" currency={user.currency} autoFocus />
        <TextInput control={form.control} name="date" label="Date" type="date" />
      </Stack>
      <TextInput control={form.control} name="note" label="Note (optional)" />
      <Typography variant="h3" pt={1}>History</Typography>
      <Loaded query={history}>
        {(rows) => rows.length === 0 ? <Typography variant="body2" color="text.secondary">Nothing recorded yet.</Typography> : (
          <Stack component="ul" sx={{ listStyle: "none", p: 0, m: 0, maxHeight: 260, overflowY: "auto" }}>
            {rows.map((row) => (
              <Stack component="li" key={row.id} direction="row" alignItems="center" spacing={2}>
                <Typography variant="body2" color="text.secondary" minWidth={100}>{format.date(row.date)}</Typography>
                <Typography variant="body2" flex={1} noWrap>{row.note}</Typography>
                <Typography variant="body2" fontWeight={600}>{format.signed(row.amount)}</Typography>
                <IconButton size="small" disabled={remove.isPending} onClick={() => remove.mutate(row.id)}
                  aria-label={`Remove the entry of ${format.money(row.amount)} on ${format.date(row.date)}`}><DeleteIcon fontSize="small" /></IconButton>
              </Stack>
            ))}
          </Stack>
        )}
      </Loaded>
    </FormDialog>
  );
}

function GoalCard({ goal, onEdit, onDelete, onContribute }: { goal: Goal; onEdit: () => void; onDelete: () => void; onContribute: () => void }) {
  const format = useFormat();
  const { status } = goal;
  const pace = status.estimate_basis === "ACTUAL" ? `at your recent pace of ${format.money(status.monthly_pace!)} a month` : "if you keep to your plan";
  return (
    <Section title={goal.name} subtitle={`${GOAL_KINDS[goal.kind]} · ${PRIORITIES[goal.priority]} priority`} action={
      <Stack direction="row">
        <IconButton size="small" onClick={onEdit} aria-label={`Edit ${goal.name}`}><EditIcon fontSize="small" /></IconButton>
        <IconButton size="small" onClick={onDelete} aria-label={`Delete ${goal.name}`}><DeleteIcon fontSize="small" /></IconButton>
      </Stack>
    }>
      {goal.description && <Typography variant="body2" color="text.secondary" mb={1.5}>{goal.description}</Typography>}
      <Stack direction="row" justifyContent="space-between" alignItems="baseline" mb={1}>
        <Typography><Box component="span" sx={{ fontSize: "1.25rem", fontWeight: 650 }}>{format.money(status.saved)}</Box>
          <Box component="span" color="text.secondary"> of {format.money(goal.target_amount)}</Box></Typography>
        <Typography variant="body2" fontWeight={600}>{format.percent(status.percent)}</Typography>
      </Stack>
      <Meter percent={Number(status.percent)} label={`${goal.name} progress`} />
      <Stack spacing={0.5} my={1.5}>
        {status.completed ? <StatusLabel color="chart.good" icon={<CheckCircleIcon />}>Goal reached</StatusLabel> : (
          <>
            {status.overdue && <StatusLabel color="chart.critical" icon={<WarningIcon />}>Target date has passed</StatusLabel>}
            {status.on_track === true && <StatusLabel color="chart.good" icon={<CheckCircleIcon />}>On track for {format.date(goal.target_date!)}</StatusLabel>}
            {status.on_track === false && !status.overdue && <StatusLabel color="chart.warning" icon={<WarningIcon />}>Behind for {format.date(goal.target_date!)}</StatusLabel>}
            <Typography variant="caption" color="text.secondary">
              {status.estimated_date ? `Around ${format.longMonth(status.estimated_date)} ${pace}.` : "Add money or a monthly plan to see an estimated date."}
              {status.on_track === false && status.required_monthly && ` It takes ${format.money(status.required_monthly)} a month to make the date.`}
            </Typography>
          </>
        )}
      </Stack>
      <Button size="small" variant="outlined" onClick={onContribute}>Add money</Button>
    </Section>
  );
}

export default function Goals() {
  const goals = useGet<Goal[]>("/goals/");
  const [editing, setEditing] = useState<Partial<Goal>>();
  const [contributing, setContributing] = useState<Goal>();
  const [deleting, setDeleting] = useState<Goal>();
  const remove = useAction((id: number) => api.delete(`/goals/${id}/`), { success: "Goal deleted." });
  return (
    <>
      <PageHeader title="Savings goals" actions={<Button variant="contained" startIcon={<AddIcon />} onClick={() => setEditing({})}>New goal</Button>} />
      <Loaded query={goals}>
        {(all) => all.length === 0 ? (
          <Section><EmptyState icon={<FlagIcon />} title="No goals yet" action={
            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap justifyContent="center">
              <Button variant="contained" onClick={() => setEditing({ kind: "EMERGENCY", name: "Emergency fund", priority: 1 })}>Plan an emergency fund</Button>
              <Button variant="outlined" onClick={() => setEditing({})}>Something else</Button>
            </Stack>
          }>Choose what you are saving for and record what you set aside. You will see when you are likely to get there.</EmptyState></Section>
        ) : (
          <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: "repeat(auto-fill, minmax(min(340px, 100%), 1fr))" }}>
            {all.map((g) => <GoalCard key={g.id} goal={g} onEdit={() => setEditing(g)} onDelete={() => setDeleting(g)} onContribute={() => setContributing(g)} />)}
          </Box>
        )}
      </Loaded>
      {editing && <GoalForm goal={editing} onClose={() => setEditing(undefined)} />}
      {contributing && <ContributionsDialog goal={contributing} onClose={() => setContributing(undefined)} />}
      {deleting && (
        <ConfirmDialog title={`Delete “${deleting.name}”?`} busy={remove.isPending} onClose={() => setDeleting(undefined)}
          onConfirm={() => remove.mutate(deleting.id, { onSettled: () => setDeleting(undefined) })}>Its history of contributions is deleted too. This cannot be undone.</ConfirmDialog>
      )}
    </>
  );
}
