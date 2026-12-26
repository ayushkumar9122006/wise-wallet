import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { expect, it } from "vitest";
import { open } from "./render";
import { dashboard, failing, server, url } from "./server";

it("shows the figures from the server", async () => {
  open("/");
  for (const text of ["$1,234.56", "$900.00", "$780.00", "86.7%", "$1,034.56"]) expect(await screen.findByText(text)).toBeVisible();
  expect(await screen.findByText("chart: Income, Expenses")).toBeVisible();
  expect(await screen.findByText("Market")).toBeVisible();
});

it("asks for the chosen period", async () => {
  const asked: string[] = [];
  server.use(http.get(url("/dashboard/"), ({ request }) => {
    asked.push(new URL(request.url).search);
    return HttpResponse.json(dashboard);
  }));
  const { person } = open("/");
  await screen.findByText("$1,234.56");
  await person.click(screen.getByRole("combobox", { name: "Period" }));
  await person.click(screen.getByRole("option", { name: "Year" }));
  await screen.findByText("$1,234.56");
  expect(asked.at(-1)).toContain("period=year");
});

it("offers the chart as a table", async () => {
  const { person } = open("/");
  await person.click((await screen.findAllByRole("button", { name: "Show as table" }))[0]);
  expect(screen.getByRole("table", { name: "Income and expenses" })).toHaveTextContent("Mar 1$900.00$120.00");
});

it("helps new people start", async () => {
  server.use(http.get(url("/dashboard/"), () => HttpResponse.json({ ...dashboard, has_data: false })));
  open("/");
  expect(await screen.findByText("Let's set things up")).toBeVisible();
});

it("explains a failure without internals, and can try again", async () => {
  server.use(failing("/dashboard/"));
  const { person } = open("/");
  expect(await screen.findByText("This could not be loaded")).toBeVisible();
  expect(screen.queryByText("secret stack")).not.toBeInTheDocument();
  server.resetHandlers();
  await person.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("$1,234.56")).toBeVisible();
});
