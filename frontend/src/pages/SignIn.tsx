import { zodResolver } from "@hookform/resolvers/zod";
import { Alert, Button, Link, Stack, Typography } from "@mui/material";
import { useForm } from "react-hook-form";
import { Link as RouterLink, useLocation } from "react-router-dom";
import { z } from "zod";
import { useAuth } from "../auth/context";
import { TextInput } from "../components/fields";
import { useServerErrors } from "../forms";

const schema = z.object({
  email: z.email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password."),
});

export default function SignIn() {
  const { signIn } = useAuth();
  const { state } = useLocation();
  const form = useForm({ resolver: zodResolver(schema), defaultValues: { email: "", password: "" } });
  const server = useServerErrors(form);
  const submit = form.handleSubmit((values) => signIn(values).catch(server.show));
  return (
    <Stack component="form" noValidate spacing={2.5} onSubmit={submit}>
      <div>
        <Typography variant="h1">Welcome back</Typography>
        <Typography variant="body2" color="text.secondary" mt={0.5}>Sign in to continue.</Typography>
      </div>
      {server.error && <Alert severity="error">{server.error}</Alert>}
      <TextInput control={form.control} name="email" label="Email" type="email" autoComplete="email" autoFocus />
      <TextInput control={form.control} name="password" label="Password" type="password" autoComplete="current-password" />
      <Button type="submit" variant="contained" size="large" disabled={form.formState.isSubmitting}>Sign in</Button>
      <Typography variant="body2" color="text.secondary">
        New here? <Link component={RouterLink} to="/auth/sign-up" state={state}>Create an account</Link>
      </Typography>
    </Stack>
  );
}
