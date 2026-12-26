import { zodResolver } from "@hookform/resolvers/zod";
import { Alert, Button, Link, Stack, Typography } from "@mui/material";
import { useForm } from "react-hook-form";
import { Link as RouterLink, useLocation } from "react-router-dom";
import { z } from "zod";
import { useAuth } from "../auth/context";
import { SearchableInput, TextInput } from "../components/fields";
import { required, useServerErrors } from "../forms";
import { allCurrencies, allTimezones, COMMON_CURRENCIES } from "../labels";

const schema = z.object({
  first_name: required(30),
  last_name: z.string().trim().max(30),
  email: z.email("Enter a valid email address."),
  password: z.string().min(8, "Use at least 8 characters."),
  currency: z.string(),
  timezone: z.string(),
});

export default function SignUp() {
  const { signUp } = useAuth();
  const { state } = useLocation();
  const form = useForm({
    resolver: zodResolver(schema),
    defaultValues: {
      first_name: "", last_name: "", email: "", password: "", currency: "USD",
      timezone: Intl.DateTimeFormat().resolvedOptions().timeZone ?? "UTC",
    },
  });
  const server = useServerErrors(form);
  const submit = form.handleSubmit((values) => signUp(values).catch(server.show));
  const { control } = form;
  return (
    <Stack component="form" noValidate spacing={2.5} onSubmit={submit}>
      <div>
        <Typography variant="h1">Create your account</Typography>
        <Typography variant="body2" color="text.secondary" mt={0.5}>It takes less than a minute.</Typography>
      </div>
      {server.error && <Alert severity="error">{server.error}</Alert>}
      <Stack direction="row" spacing={2}>
        <TextInput control={control} name="first_name" label="First name" autoComplete="given-name" autoFocus />
        <TextInput control={control} name="last_name" label="Last name" autoComplete="family-name" />
      </Stack>
      <TextInput control={control} name="email" label="Email" type="email" autoComplete="email" />
      <TextInput control={control} name="password" label="Password" type="password" autoComplete="new-password"
        helperText="At least 8 characters. Avoid common passwords." />
      <SearchableInput control={control} name="currency" label="Currency"
        values={[...new Set([...COMMON_CURRENCIES, ...allCurrencies()])]} helperText="All amounts are in this currency." />
      <SearchableInput control={control} name="timezone" label="Timezone" values={allTimezones()}
        helperText="Decides when a day or month starts." />
      <Button type="submit" variant="contained" size="large" disabled={form.formState.isSubmitting}>Create account</Button>
      <Typography variant="body2" color="text.secondary">
        Already have an account? <Link component={RouterLink} to="/auth/sign-in" state={state}>Sign in</Link>
      </Typography>
    </Stack>
  );
}
