import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { expect, it } from "vitest";
import { open } from "./render";
import { page, server, url } from "./server";

const conversation = { id: 4, title: "How much?", created_at: "", updated_at: "" };
const messages = [
  { id: 1, role: "USER", content: "How much?", payload: {} },
  { id: 2, role: "ASSISTANT", content: "You spent $120.00.", payload: {
    source: "AI", suggestions: ["Cook at home."], follow_ups: ["And last month?"],
    facts: [{ title: "This month", subtitle: "", note: "", rows: [{ label: "Expenses", value: "120.00", kind: "money", hint: "" }] }] } },
];

it("answers with facts from the ledger and marks what came from AI", async () => {
  server.use(
    http.get(url("/assistant/status/"), () => HttpResponse.json({ ai_enabled: true, provider: "Anthropic", suggested_questions: ["How much?"] })),
    http.get(url("/assistant/"), () => HttpResponse.json(page([]))),
    http.post(url("/assistant/ask/"), () => HttpResponse.json({ conversation, messages })),
    http.get(url("/assistant/4/"), () => HttpResponse.json({ ...conversation, messages })));
  const { person } = open("/assistant");
  expect(await screen.findByText(/are sent to Anthropic/)).toBeVisible();
  await person.click(screen.getByRole("button", { name: "How much?" }));
  expect(await screen.findByText("You spent $120.00.")).toBeVisible();
  expect(screen.getByText("$120.00")).toBeVisible();
  expect(screen.getByText("AI suggestions")).toBeVisible();
  expect(screen.getByRole("button", { name: "And last month?" })).toBeVisible();
});

it("keeps the question when it could not be answered", async () => {
  server.use(
    http.get(url("/assistant/status/"), () => HttpResponse.json({ ai_enabled: false, provider: null, suggested_questions: [] })),
    http.get(url("/assistant/"), () => HttpResponse.json(page([]))),
    http.post(url("/assistant/ask/"), () => HttpResponse.json({ detail: "x" }, { status: 429 })));
  const { person } = open("/assistant");
  await person.type(await screen.findByLabelText("Your question"), "Why?{Enter}");
  expect(await screen.findByText(/Too many attempts/)).toBeVisible();
  expect(screen.getByLabelText("Your question")).toHaveValue("Why?");
});
