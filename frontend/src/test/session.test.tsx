import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { expect, it } from "vitest";
import { api, setAccessToken } from "../api/client";
import { open } from "./render";
import { dashboard, failing, server, signedOut, url, user } from "./server";

it("sends visitors to sign in and then to the page they wanted", async () => {
  server.use(signedOut, http.post(url("/auth/login/"), () => HttpResponse.json({ access: "new", user })));
  const { person, router } = open("/budgets?x=1");
  await person.type(await screen.findByLabelText("Email"), "ana@example.com");
  await person.type(screen.getByLabelText("Password"), "a-long-password");
  await person.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByRole("heading", { name: "Budgets" })).toBeVisible();
  expect(router.state.location.search).toBe("?x=1");
});

it("checks the form before sending it", async () => {
  server.use(signedOut);
  const { person } = open("/auth/sign-in");
  await person.type(await screen.findByLabelText("Email"), "not-an-email");
  await person.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByText("Enter a valid email address.")).toBeVisible();
  expect(screen.getByText("Enter your password.")).toBeVisible();
});

it("shows why signing in failed", async () => {
  server.use(signedOut, http.post(url("/auth/login/"), () => HttpResponse.json({ detail: "Wrong email or password." }, { status: 401 })));
  const { person } = open("/auth/sign-in");
  await person.type(await screen.findByLabelText("Email"), "ana@example.com");
  await person.type(screen.getByLabelText("Password"), "wrong");
  await person.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByText("Wrong email or password.")).toBeVisible();
});

it("puts errors from the server next to their field when signing up", async () => {
  server.use(signedOut, http.post(url("/auth/register/"), () =>
    HttpResponse.json({ detail: "Invalid.", errors: { email: ["This email is taken."] } }, { status: 400 })));
  const { person } = open("/auth/sign-up");
  await person.type(await screen.findByLabelText("First name"), "Ana");
  await person.type(screen.getByLabelText("Email"), "ana@example.com");
  await person.type(screen.getByLabelText("Password"), "a-long-password");
  await person.click(screen.getByRole("button", { name: "Create account" }));
  expect(await screen.findByText("This email is taken.")).toBeVisible();
  expect(screen.getByLabelText("Email")).toBeInvalid();
});

it("does not sign people out because the server is unreachable", async () => {
  server.use(http.post(url("/auth/refresh/"), () => HttpResponse.error()));
  const { person } = open("/");
  expect(await screen.findByText("WiseWallet cannot be reached")).toBeVisible();
  server.resetHandlers();
  await person.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("$1,234.56")).toBeVisible();
});

it("renews an expired token once for all waiting requests", async () => {
  let refreshes = 0;
  setAccessToken("expired");
  server.use(
    http.post(url("/auth/refresh/"), () => { refreshes += 1; return HttpResponse.json({ access: "fresh" }); }),
    http.get(url("/dashboard/"), ({ request }) => request.headers.get("Authorization") === "Bearer fresh"
      ? HttpResponse.json(dashboard) : HttpResponse.json({}, { status: 401 })));
  const answers = await Promise.all([api.get("/dashboard/"), api.get("/dashboard/"), api.get("/dashboard/")]);
  expect(answers.map((a) => a.status)).toEqual([200, 200, 200]);
  expect(refreshes).toBe(1);
});

it("returns to sign in when the session has ended", async () => {
  open("/");
  await screen.findByText("$1,234.56");
  server.use(signedOut, failing("/dashboard/", 401));
  await api.get("/dashboard/").catch(() => {});
  await waitFor(() => expect(screen.getByText("Welcome back")).toBeVisible());
  expect(screen.queryByText("$1,234.56")).not.toBeInTheDocument();
});

it("shows and hides the password without losing it", async () => {
  server.use(signedOut);
  const { person } = open("/auth/sign-in");
  const input = await screen.findByLabelText("Password");
  await person.type(input, "a-long-password");
  expect(input).toHaveAttribute("type", "password");
  await person.click(screen.getByRole("button", { name: "Show password" }));
  expect(input).toHaveAttribute("type", "text");
  expect(input).toHaveValue("a-long-password");
  await person.click(screen.getByRole("button", { name: "Hide password" }));
  expect(input).toHaveAttribute("type", "password");
});
