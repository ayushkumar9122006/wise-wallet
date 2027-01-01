import { zodResolver } from "@hookform/resolvers/zod";
import AddIcon from "@mui/icons-material/Add";
import DeleteIcon from "@mui/icons-material/Delete";
import EditIcon from "@mui/icons-material/Edit";
import {
  Alert, Box, Button, Chip, FormControlLabel, IconButton, MenuItem, Stack, Switch, Tab, Tabs, TextField, Typography,
} from "@mui/material";
import { useSnackbar } from "notistack";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useSearchParams } from "react-router-dom";
import { z } from "zod";
import { api, errorMessage } from "../api/client";
import { save, useAction } from "../api/hooks";
import { Account, Category, User } from "../api/types";
import { useAuth, useUser } from "../auth/context";
import { ColorPreference, useColorMode } from "../colorModeContext";
import { Dot } from "../components/data";
import { ConfirmDialog, FormDialog } from "../components/dialogs";
import { Loaded } from "../components/feedback";
import { CheckboxInput, MoneyInput, SearchableInput, TextInput, PasswordField } from "../components/fields";
import { PageHeader, Section } from "../components/layout";
import { useAccounts, useCategories } from "../features/choices";
import { optionalId, required, signedMoney, useServerErrors } from "../forms";
import { useFormat } from "../format";
import { ACCOUNT_KINDS, allCurrencies, allTimezones, COMMON_CURRENCIES, options } from "../labels";

// --- Profile ----------------------------------------------------------------

const profileSchema = z.object({
  first_name: required(30), last_name: z.string().trim().max(30), currency: z.string(), timezone: z.string(), email_notifications: z.boolean(),
});

function Profile() {
  const user = useUser();
  const { setUser } = useAuth();
  const { preference, setPreference } = useColorMode();
  const form = useForm({ resolver: zodResolver(profileSchema), values: user as z.input<typeof profileSchema> });
  const server = useServerErrors(form);
  const { mutateAsync, isPending } = useAction(async (values: z.output<typeof profileSchema>) => {
    const { first_name, last_name, currency, timezone, email_notifications } = values;
    const { data } = await api.patch<User>("/auth/me/", { first_name, last_name, currency, timezone, email_notifications });
    setUser(data);
  }, { success: "Settings saved.", handlesError: true });
  const { control } = form;
  return (
    <Stack spacing={2}>
      <Section title="Appearance">
        <TextField select label="Theme" value={preference} sx={{ maxWidth: 260 }} onChange={(e) => setPreference(e.target.value as ColorPreference)}>
          <MenuItem value="system">Same as this device</MenuItem><MenuItem value="light">Light</MenuItem><MenuItem value="dark">Dark</MenuItem>
        </TextField>
      </Section>
      <Section title="Profile">
        <Stack component="form" noValidate spacing={2} maxWidth={520} onSubmit={form.handleSubmit((v) => mutateAsync(v).then(server.clear, server.show))}>
          {server.error && <Alert severity="error">{server.error}</Alert>}
          <TextField label="Email" value={user.email} disabled />
          <Stack direction="row" spacing={2}>
            <TextInput control={control} name="first_name" label="First name" /><TextInput control={control} name="last_name" label="Last name" />
          </Stack>
          <SearchableInput control={control} name="currency" label="Currency" values={[...new Set([...COMMON_CURRENCIES, ...allCurrencies()])]}
            helperText="Changes the symbol only. Existing amounts are not converted." />
          <SearchableInput control={control} name="timezone" label="Timezone" values={[...new Set([user.timezone, ...allTimezones()])]}
            helperText="Decides when a day or month starts, and when recurring payments are added." />
          <CheckboxInput control={control} name="email_notifications" label="Email me new notifications" helperText="At most one message each time the server checks." />
          <Button type="submit" variant="contained" disabled={isPending} sx={{ alignSelf: "flex-start" }}>Save</Button>
        </Stack>
      </Section>
    </Stack>
  );
}

// --- Accounts ---------------------------------------------------------------

const accountSchema = z.object({
  name: required(60), kind: z.enum(Object.keys(ACCOUNT_KINDS) as [Account["kind"], ...Account["kind"][]]), balance: signedMoney, is_default: z.boolean(), archived: z.boolean(),
});

function AccountForm({ account, onClose }: { account?: Account; onClose: () => void }) {
  const user = useUser();
  const form = useForm({
    resolver: zodResolver(accountSchema),
    defaultValues: { name: account?.name ?? "", kind: account?.kind ?? "BANK", balance: account?.balance ?? "0",
      is_default: account?.is_default ?? false, archived: account?.archived ?? false } as z.input<typeof accountSchema>,
  });
  const server = useServerErrors(form);
  const { control } = form;
  const { mutateAsync, isPending } = useAction(async ({ balance, ...values }: z.output<typeof accountSchema>) => {
    if (!account) return save("/accounts/", undefined, { ...values, opening_balance: balance });
    await save("/accounts/", account.id, values);
    if (Number(balance) !== Number(account.balance)) await api.post(`/accounts/${account.id}/set-balance/`, { balance });
  }, { success: "Account saved.", handlesError: true });
  return (
    <FormDialog title={account ? "Edit account" : "New account"} onClose={onClose} busy={isPending} error={server.error}
      onSubmit={form.handleSubmit((v) => mutateAsync(v).then(onClose, server.show))}>
      <TextInput control={control} name="name" label="Name" autoFocus />
      <TextInput control={control} name="kind" label="Kind" options={options(ACCOUNT_KINDS)} />
      <MoneyInput control={control} name="balance" label="Balance now" currency={user.currency}
        helperText="Use a minus sign for money you owe, such as -500 on a credit card. A correction is not counted as income or spending." />
      <CheckboxInput control={control} name="is_default" label="Use for new transactions unless I choose another" />
      {account && !account.is_default && <CheckboxInput control={control} name="archived" label="Archived" helperText="Hidden from forms. Still part of your net worth." />}
    </FormDialog>
  );
}

function Accounts() {
  const format = useFormat();
  const accounts = useAccounts();
  const [editing, setEditing] = useState<{ account?: Account }>();
  const [deleting, setDeleting] = useState<Account>();
  const remove = useAction((id: number) => api.delete(`/accounts/${id}/`), { success: "Account deleted." });
  return (
    <Section title="Accounts" subtitle="What you own and owe. Together they make up your net worth."
      action={<Button size="small" startIcon={<AddIcon />} onClick={() => setEditing({})}>Add account</Button>}>
      <Loaded query={accounts}>
        {(all) => all.map((a) => (
          <Stack key={a.id} direction="row" alignItems="center" spacing={1} py={1}>
            <Box flex={1} minWidth={0}>
              <Stack direction="row" spacing={1}><Typography variant="body2" fontWeight={500}>{a.name}</Typography>
                {a.is_default && <Chip size="small" label="Default" />}{a.archived && <Chip size="small" label="Archived" />}</Stack>
              <Typography variant="caption" color="text.secondary">{ACCOUNT_KINDS[a.kind]}</Typography>
            </Box>
            <Typography variant="body2" fontWeight={600}>{format.money(a.balance)}</Typography>
            <IconButton size="small" onClick={() => setEditing({ account: a })} aria-label={`Edit ${a.name}`}><EditIcon fontSize="small" /></IconButton>
            <IconButton size="small" disabled={a.is_default} onClick={() => setDeleting(a)} aria-label={`Delete ${a.name}`}><DeleteIcon fontSize="small" /></IconButton>
          </Stack>
        ))}
      </Loaded>
      {editing && <AccountForm account={editing.account} onClose={() => setEditing(undefined)} />}
      {deleting && (
        <ConfirmDialog title={`Delete “${deleting.name}”?`} busy={remove.isPending} onClose={() => setDeleting(undefined)}
          onConfirm={() => remove.mutate(deleting.id, { onSettled: () => setDeleting(undefined) })}>
          An account with transactions cannot be deleted. Archive it instead.
        </ConfirmDialog>
      )}
    </Section>
  );
}

// --- Categories -------------------------------------------------------------

const KINDS = { EXPENSE: "Expenses", EARNING: "Income", ANY: "Both" };
const COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
const categorySchema = z.object({
  name: required(30), kind: z.enum(["EXPENSE", "EARNING", "ANY"]), parent: optionalId, color: z.string().regex(/^#[0-9a-f]{6}$/i), archived: z.boolean(),
});

function CategoryForm({ category, all, onClose }: { category?: Category; all: Category[]; onClose: () => void }) {
  const form = useForm({
    resolver: zodResolver(categorySchema),
    defaultValues: { name: category?.name ?? "", kind: category?.kind ?? "EXPENSE", parent: category?.parent ?? "",
      color: category?.color ?? COLORS[all.length % COLORS.length], archived: category?.archived ?? false } as z.input<typeof categorySchema>,
  });
  const server = useServerErrors(form);
  const { control } = form;
  const { mutateAsync, isPending } = useAction((v: z.output<typeof categorySchema>) => save("/categories/", category?.id, v),
    { success: "Category saved.", handlesError: true });
  const hasChildren = all.some((c) => c.parent === category?.id);
  return (
    <FormDialog title={category ? "Edit category" : "New category"} onClose={onClose} busy={isPending} error={server.error}
      onSubmit={form.handleSubmit((v) => mutateAsync(v).then(onClose, server.show))}>
      <TextInput control={control} name="name" label="Name" autoFocus />
      <Stack direction="row" spacing={2}>
        <TextInput control={control} name="kind" label="Used for" options={options(KINDS)} />
        <TextInput control={control} name="color" label="Colour" type="color" />
      </Stack>
      <TextInput control={control} name="parent" label="Part of" SelectProps={{ displayEmpty: true }} InputLabelProps={{ shrink: true }} disabled={hasChildren}
        helperText={hasChildren ? "It has subcategories, so it cannot be one itself." : "Choose a category to make this a subcategory."}
        options={[{ value: "", label: "None" }, ...all.filter((c) => !c.parent && c.id !== category?.id).map((c) => ({ value: c.id, label: c.name }))]} />
      {category && <CheckboxInput control={control} name="archived" label="Archived" helperText="Hidden from forms. Past transactions keep it." />}
    </FormDialog>
  );
}

function Categories() {
  const categories = useCategories();
  const [archived, setArchived] = useState(false);
  const [editing, setEditing] = useState<{ category?: Category }>();
  const [deleting, setDeleting] = useState<Category>();
  const remove = useAction((id: number) => api.delete(`/categories/${id}/`), { success: "Category deleted." });
  const row = (c: Category) => (
    <Stack key={c.id} direction="row" alignItems="center" spacing={1} py={0.5} pl={c.parent ? 3 : 0}>
      <Dot color={c.color} /><Typography variant="body2" flex={1}>{c.name}</Typography>
      {c.archived && <Chip size="small" label="Archived" />}
      <IconButton size="small" onClick={() => setEditing({ category: c })} aria-label={`Edit ${c.name}`}><EditIcon fontSize="small" /></IconButton>
      <IconButton size="small" onClick={() => setDeleting(c)} aria-label={`Delete ${c.name}`}><DeleteIcon fontSize="small" /></IconButton>
    </Stack>
  );
  return (
    <Section title="Categories" action={<Button size="small" startIcon={<AddIcon />} onClick={() => setEditing({})}>Add category</Button>}>
      <Loaded query={categories}>
        {(all) => {
          const shown = all.filter((c) => archived || !c.archived);
          return (
            <>
              <Box sx={{ display: "grid", gap: 3, gridTemplateColumns: "repeat(auto-fit, minmax(min(260px, 100%), 1fr))" }}>
                {(Object.keys(KINDS) as (keyof typeof KINDS)[]).map((kind) => {
                  const roots = shown.filter((c) => c.kind === kind && !shown.some((p) => p.id === c.parent));
                  return roots.length > 0 && (
                    <div key={kind}>
                      <Typography variant="h3" mb={1}>{KINDS[kind]}</Typography>
                      {roots.flatMap((root) => [row(root), ...shown.filter((c) => c.parent === root.id).map(row)])}
                    </div>
                  );
                })}
              </Box>
              {all.some((c) => c.archived) && <FormControlLabel label="Show archived" control={<Switch size="small" checked={archived} onChange={(e) => setArchived(e.target.checked)} />} />}
              {editing && <CategoryForm category={editing.category} all={all} onClose={() => setEditing(undefined)} />}
            </>
          );
        }}
      </Loaded>
      {deleting && (
        <ConfirmDialog title={`Delete “${deleting.name}”?`} busy={remove.isPending} onClose={() => setDeleting(undefined)}
          onConfirm={() => remove.mutate(deleting.id, { onSettled: () => setDeleting(undefined) })}>
          Its transactions are kept without a category. Its subcategories and budgets are deleted. To keep it for old transactions, archive it instead.
        </ConfirmDialog>
      )}
    </Section>
  );
}

// --- Security ---------------------------------------------------------------

const passwordSchema = z.object({
  current_password: z.string().min(1, "Enter your current password."),
  new_password: z.string().min(8, "Use at least 8 characters."),
  repeat: z.string(),
}).refine((v) => v.new_password === v.repeat, { path: ["repeat"], message: "The passwords are different." });

function Security() {
  const { setSession, signOut } = useAuth();
  const { enqueueSnackbar } = useSnackbar();
  const form = useForm({ resolver: zodResolver(passwordSchema), defaultValues: { current_password: "", new_password: "", repeat: "" } });
  const server = useServerErrors(form);
  const [deleting, setDeleting] = useState(false);
  const [password, setPassword] = useState("");
  const [deleteError, setDeleteError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const submit = form.handleSubmit(async ({ current_password, new_password }) => {
    try {
      setSession((await api.post("/auth/password/", { current_password, new_password })).data);
      form.reset();
      server.clear();
      enqueueSnackbar("Password changed. Other devices were signed out.", { variant: "success" });
    } catch (error) {
      server.show(error);
    }
  });
  return (
    <Stack spacing={2}>
      <Section title="Change password">
        <Stack component="form" noValidate spacing={2} maxWidth={420} onSubmit={submit}>
          {server.error && <Alert severity="error">{server.error}</Alert>}
          <TextInput control={form.control} name="current_password" label="Current password" type="password" autoComplete="current-password" />
          <TextInput control={form.control} name="new_password" label="New password" type="password" autoComplete="new-password" />
          <TextInput control={form.control} name="repeat" label="New password again" type="password" autoComplete="new-password" />
          <Button type="submit" variant="contained" disabled={form.formState.isSubmitting} sx={{ alignSelf: "flex-start" }}>Change password</Button>
        </Stack>
      </Section>
      <Section title="Delete account">
        <Typography variant="body2" color="text.secondary" mb={2}>
          Deletes your profile, transactions, receipts and everything else. Export your transactions first if you want to keep them.
        </Typography>
        <Button color="error" variant="outlined" onClick={() => setDeleting(true)}>Delete my account</Button>
      </Section>
      {deleting && (
        <FormDialog title="Delete your account?" onClose={() => setDeleting(false)} busy={busy} error={deleteError} submitLabel="Delete everything" onSubmit={(event) => {
          event.preventDefault();
          setBusy(true);
          api.delete("/auth/me/", { data: { password } }).then(signOut).catch((error) => { setDeleteError(errorMessage(error)); setBusy(false); });
        }}>
          <Typography variant="body2">This cannot be undone. Enter your password to confirm.</Typography>
          <PasswordField label="Password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" autoFocus />
        </FormDialog>
      )}
    </Stack>
  );
}

const TABS = { profile: ["Profile", <Profile key="p" />], accounts: ["Accounts", <Accounts key="a" />], categories: ["Categories", <Categories key="c" />], security: ["Security", <Security key="s" />] } as const;

export default function Settings() {
  const [search, setSearch] = useSearchParams();
  const tab = (search.get("tab") ?? "profile") as keyof typeof TABS;
  const current = tab in TABS ? tab : "profile";
  return (
    <>
      <PageHeader title="Settings" />
      <Tabs value={current} onChange={(_, value) => setSearch({ tab: value }, { replace: true })} variant="scrollable" sx={{ mb: 2 }} aria-label="Settings">
        {Object.entries(TABS).map(([key, [label]]) => <Tab key={key} value={key} label={label} />)}
      </Tabs>
      {TABS[current][1]}
    </>
  );
}
