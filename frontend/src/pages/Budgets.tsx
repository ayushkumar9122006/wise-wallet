import { zodResolver } from "@hookform/resolvers/zod";
import AccountBalanceWalletIcon from "@mui/icons-material/AccountBalanceWallet";
import AddIcon from "@mui/icons-material/Add";
import DeleteIcon from "@mui/icons-material/Delete";
import EditIcon from "@mui/icons-material/Edit";
import { Box, Button, IconButton, Stack, Typography } from "@mui/material";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { api } from "../api/client";
import { save, useAction, useGet } from "../api/hooks";
import { Budget, BudgetRecommendations } from "../api/types";
import { useUser } from "../auth/context";
import { BUDGET_STATES } from "../components/budgetStates";
import { Dot, Meter, StatTile, StatusLabel } from "../components/data";
import { ConfirmDialog, FormDialog } from "../components/dialogs";
import { EmptyState, Loaded } from "../components/feedback";
import { CheckboxInput, MoneyInput, TextInput } from "../components/fields";
import { Columns, PageHeader, Section } from "../components/layout";
import { categoryOptions, useCategories } from "../features/choices";
import { optionalDate, optionalId, positiveMoney, required, requiredDate, useServerErrors } from "../forms";
import { todayIn, useFormat } from "../format";

const PERIODS = { WEEKLY: "Weekly", MONTHLY: "Monthly", CUSTOM: "Custom dates" };

const schema = z.object({
  name: required(60),
  category: optionalId,
  amount: positiveMoney,
  period: z.enum(["WEEKLY", "MONTHLY", "CUSTOM"]),
  start_date: requiredDate,
  end_date: optionalDate,
  rollover: z.boolean(),
}).superRefine((v, context) => {
  if (v.period === "CUSTOM" && !v.end_date) context.addIssue({ code: "custom", path: ["end_date"], message: "A custom period needs an end date." });
  else if (v.end_date && v.end_date < v.start_date) context.addIssue({ code: "custom", path: ["end_date"], message: "This is before the start." });
});

type Draft = Partial<Budget>;

function BudgetForm({ budget, onClose }: { budget: Draft; onClose: () => void }) {
  const user = useUser();
  const categories = useCategories().data;
  const form = useForm({
    resolver: zodResolver(schema),
    defaultValues: {
      name: budget.name ?? "", category: budget.category ?? "", amount: budget.amount ?? "", period: budget.period ?? "MONTHLY",
      start_date: budget.start_date ?? `${todayIn(user.timezone).slice(0, 8)}01`, end_date: budget.end_date ?? "", rollover: budget.rollover ?? false,
    } as z.input<typeof schema>,
  });
  const server = useServerErrors(form);
  const { control } = form;
  const period = useWatch({ control, name: "period" });
  const { mutateAsync, isPending } = useAction(
    (values: z.output<typeof schema>) => save("/budgets/", budget.id, { ...values, rollover: values.period !== "CUSTOM" && values.rollover }),
    { success: "Budget saved.", handlesError: true });
  return (
    <FormDialog title={budget.id ? "Edit budget" : "New budget"} onClose={onClose} busy={isPending} error={server.error}
      onSubmit={form.handleSubmit((values) => mutateAsync(values).then(onClose, server.show))}>
      <TextInput control={control} name="name" label="Name" autoFocus />
      <TextInput control={control} name="category" label="Category" SelectProps={{ displayEmpty: true }} InputLabelProps={{ shrink: true }}
        options={[{ value: "", label: "All spending" }, ...categoryOptions(categories, "EXPENSE", budget.category).slice(1)]}
        helperText="Subcategories count towards it too." />
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <MoneyInput control={control} name="amount" label="Limit" currency={user.currency} />
        <TextInput control={control} name="period" label="Repeats" options={Object.entries(PERIODS).map(([value, label]) => ({ value, label }))} />
      </Stack>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={2}>
        <TextInput control={control} name="start_date" label="Starts" type="date" />
        <TextInput control={control} name="end_date" label={period === "CUSTOM" ? "Ends" : "Ends (optional)"} type="date" />
      </Stack>
      {period !== "CUSTOM" && (
        <CheckboxInput control={control} name="rollover" label="Carry over what is left"
          helperText="Unspent money is added to the next period. Overspending is not taken from it." />
      )}
    </FormDialog>
  );
}

function BudgetCard({ budget, onEdit, onDelete }: { budget: Budget; onEdit: () => void; onDelete: () => void }) {
  const format = useFormat();
  const { status } = budget;
  const state = BUDGET_STATES[status.state];
  const left = Number(status.remaining);
  return (
    <Section title={<Stack component="span" direction="row" alignItems="center" spacing={1}><Dot color={budget.category_color} /><span>{budget.name}</span></Stack>}
      subtitle={`${budget.category_name ?? "All spending"} · ${format.range(status.period_start, status.period_end)}`}
      action={
        <Stack direction="row">
          <IconButton size="small" onClick={onEdit} aria-label={`Edit ${budget.name}`}><EditIcon fontSize="small" /></IconButton>
          <IconButton size="small" onClick={onDelete} aria-label={`Delete ${budget.name}`}><DeleteIcon fontSize="small" /></IconButton>
        </Stack>
      }>
      <Stack direction="row" justifyContent="space-between" alignItems="baseline" mb={1}>
        <Typography><Box component="span" sx={{ fontSize: "1.25rem", fontWeight: 650 }}>{format.money(status.spent)}</Box>
          <Box component="span" color="text.secondary"> of {format.money(status.limit)}</Box></Typography>
        <Typography variant="body2" fontWeight={600}>{format.percent(status.percent)}</Typography>
      </Stack>
      <Meter percent={Number(status.percent)} color={state.color} label={`${budget.name} used`} />
      <Stack direction="row" justifyContent="space-between" mt={1} spacing={1}>
        <StatusLabel color={state.color} icon={state.icon}>{state.label}</StatusLabel>
        <Typography variant="caption" color="text.secondary" textAlign="right">
          {left < 0 ? `${format.money(-left)} over` : status.state === "ENDED" ? `${format.money(left)} left at the end`
            : `${format.money(left)} left${status.days_left > 1 ? `, ${format.money(status.per_day_left)} a day` : ""}`}
        </Typography>
      </Stack>
      {Number(status.carried_over) > 0 && (
        <Typography variant="caption" color="text.secondary">Includes {format.money(status.carried_over)} carried over.</Typography>
      )}
    </Section>
  );
}

const REASONS = {
  NEW: () => "No budget yet",
  RAISE_OR_CUT: (current: string) => `Usually above your ${current} budget. Raise it, or cut back`,
  LOWER: (current: string) => `Usually well below your ${current} budget`,
};

export default function Budgets() {
  const format = useFormat();
  const budgets = useGet<Budget[]>("/budgets/");
  const advice = useGet<BudgetRecommendations>("/budgets/recommendations/").data;
  const [editing, setEditing] = useState<Draft>();
  const [deleting, setDeleting] = useState<Budget>();
  const remove = useAction((id: number) => api.delete(`/budgets/${id}/`), { success: "Budget deleted." });
  return (
    <>
      <PageHeader title="Budgets" actions={<Button variant="contained" startIcon={<AddIcon />} onClick={() => setEditing({})}>New budget</Button>} />
      <Loaded query={budgets}>
        {(all) => {
          const running = all.filter((b) => !["ENDED", "UPCOMING"].includes(b.status.state));
          const over = running.filter((b) => b.status.state === "EXCEEDED");
          return (
            <Stack spacing={2}>
              {running.length > 0 && (
                <Columns min={200}>
                  <StatTile label="Active budgets" value={running.length} />
                  <StatTile label="On track" value={running.length - over.length}><Typography variant="caption" color="text.secondary">Within their limit</Typography></StatTile>
                  <StatTile label="Overspent by" value={format.money(over.reduce((sum, b) => sum - Number(b.status.remaining), 0))}>
                    <Typography variant="caption" color="text.secondary">{over.length ? over.map((b) => b.name).join(", ") : "Nothing over budget"}</Typography>
                  </StatTile>
                </Columns>
              )}
              {all.length === 0 ? (
                <Section><EmptyState icon={<AccountBalanceWalletIcon />} title="No budgets yet" action={<Button variant="contained" onClick={() => setEditing({})}>Create a budget</Button>}>
                  Set a limit for a category or for everything, and get a warning at 70%, 90% and 100%.
                </EmptyState></Section>
              ) : (
                <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: "repeat(auto-fill, minmax(min(340px, 100%), 1fr))" }}>
                  {all.map((b) => <BudgetCard key={b.id} budget={b} onEdit={() => setEditing(b)} onDelete={() => setDeleting(b)} />)}
                </Box>
              )}
              {advice && (
                <Section title="Suggestions" subtitle={advice.items.length ? `From your average over the last ${advice.months} complete months` : undefined}>
                  {advice.items.length === 0 ? (
                    <Typography variant="body2" color="text.secondary">
                      {advice.months < 2 ? "Suggestions appear after two complete months of transactions." : "Your budgets match how you spend."}
                    </Typography>
                  ) : (
                    <Stack component="ul" spacing={1.5} sx={{ listStyle: "none", p: 0, m: 0 }}>
                      {advice.items.map((item) => (
                        <Stack component="li" key={item.category_id} direction="row" alignItems="center" spacing={2}>
                          <Box flex={1} minWidth={0}>
                            <Typography variant="body2" sx={{ display: "flex", alignItems: "center", gap: 1 }}><Dot color={item.color} />{item.category_name}</Typography>
                            <Typography variant="caption" color="text.secondary">
                              {REASONS[item.reason](item.current_amount ? format.money(item.current_amount) : "")} · you spend about {format.money(item.average)} a month
                            </Typography>
                          </Box>
                          <Button size="small" variant="outlined" sx={{ whiteSpace: "nowrap" }} onClick={() => setEditing({
                            ...all.find((b) => b.id === item.budget_id) ?? { name: item.category_name, category: item.category_id }, amount: item.suggested,
                          })}>Use {format.money(item.suggested)}</Button>
                        </Stack>
                      ))}
                    </Stack>
                  )}
                </Section>
              )}
            </Stack>
          );
        }}
      </Loaded>
      {editing && <BudgetForm budget={editing} onClose={() => setEditing(undefined)} />}
      {deleting && (
        <ConfirmDialog title={`Delete “${deleting.name}”?`} busy={remove.isPending} onClose={() => setDeleting(undefined)}
          onConfirm={() => remove.mutate(deleting.id, { onSettled: () => setDeleting(undefined) })}>Your transactions are kept.</ConfirmDialog>
      )}
    </>
  );
}
