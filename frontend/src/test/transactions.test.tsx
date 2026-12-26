import { screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { open } from "./render";
import { failing, page, server, transaction, url } from "./server";

afterEach(() => vi.restoreAllMocks());

async function openForm(address = "/transactions") {
  const { person } = open(address);
  await person.click(await screen.findByRole("button", { name: "Add transaction" }));
  return { person, dialog: within(await screen.findByRole("dialog")) };
}

it("validates a new transaction", async () => {
  const { person, dialog } = await openForm();
  await person.type(dialog.getByLabelText("Amount"), "-3");
  await person.click(dialog.getByRole("button", { name: "Save" }));
  expect(await dialog.findByText("This is required.")).toBeVisible();
  expect(dialog.getByText("Enter an amount such as 12.50.")).toBeVisible();
});

it("saves the amount as an exact decimal string", async () => {
  let sent: unknown;
  server.use(http.post(url("/transactions/"), async ({ request }) => {
    sent = await request.json();
    return HttpResponse.json(transaction, { status: 201 });
  }));
  const { person, dialog } = await openForm();
  await person.type(dialog.getByLabelText("Title"), "Sofa");
  await person.type(dialog.getByLabelText("Amount"), "1.234,10");
  await person.click(dialog.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(sent).toMatchObject({ title: "Sofa", amount: "1234.10", type: "EXPENSE", category: null });
  expect(sent).not.toHaveProperty("account"); // The server picks the default account
});

it("asks before saving a duplicate", async () => {
  const queries: string[] = [];
  server.use(http.post(url("/transactions/"), ({ request }) => {
    const { search } = new URL(request.url);
    queries.push(search);
    return search ? HttpResponse.json(transaction, { status: 201 }) : HttpResponse.json({ code: "duplicate", duplicates: [7] }, { status: 409 });
  }));
  const { person, dialog } = await openForm();
  await person.type(dialog.getByLabelText("Title"), "Market");
  await person.type(dialog.getByLabelText("Amount"), "12.50");
  await person.click(dialog.getByRole("button", { name: "Save" }));
  await person.click(await dialog.findByRole("button", { name: "Save anyway" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(queries).toEqual(["", "?allow_duplicate=true"]);
});

it("needs a second account for a transfer", async () => {
  const { person, dialog } = await openForm();
  await person.type(dialog.getByLabelText("Title"), "Move");
  await person.type(dialog.getByLabelText("Amount"), "5");
  await person.click(dialog.getByRole("button", { name: "Transfer" }));
  expect(dialog.queryByLabelText("Category")).not.toBeInTheDocument();
  await person.click(dialog.getByRole("button", { name: "Save" }));
  expect(await dialog.findByText("Choose the account the money went to.")).toBeVisible();
});

it("keeps what was typed when saving fails", async () => {
  server.use(http.post(url("/transactions/"), () => HttpResponse.error()));
  const { person, dialog } = await openForm();
  await person.type(dialog.getByLabelText("Title"), "Market");
  await person.type(dialog.getByLabelText("Amount"), "5");
  await person.click(dialog.getByRole("button", { name: "Save" }));
  expect(await dialog.findByText(/Could not reach the server/)).toBeVisible();
  expect(dialog.getByLabelText("Title")).toHaveValue("Market");
});

it("reads filters from the address and explains an empty result", async () => {
  let search = "";
  server.use(http.get(url("/transactions/"), ({ request }) => { search = new URL(request.url).search; return HttpResponse.json(page([])); }));
  open("/transactions?type=EXPENSE&min_amount=5&max_amount=abc");
  expect(await screen.findByText("Nothing matches")).toBeVisible();
  expect(search).toBe("?type=EXPENSE&min_amount=5");
});

it("asks before deleting", async () => {
  let deleted = false;
  server.use(http.delete(url("/transactions/7/"), () => { deleted = true; return new HttpResponse(null, { status: 204 }); }));
  const { person } = open("/transactions");
  await person.click(await screen.findByRole("button", { name: "Delete Market" }));
  expect(deleted).toBe(false);
  await person.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Delete" }));
  await waitFor(() => expect(deleted).toBe(true));
});

it("saves a scanned receipt only after it is confirmed", async () => {
  let confirmed: unknown;
  server.use(
    http.get(url("/receipts/capabilities/"), () => HttpResponse.json({ ocr: true })),
    http.post(url("/receipts/3/confirm/"), async ({ request }) => { confirmed = await request.json(); return HttpResponse.json(transaction, { status: 201 }); }));
  // Vitest cannot pass jsdom files to or from the mocked server, so these two calls are replaced
  const get = api.get;
  vi.spyOn(api, "get").mockImplementation((path, ...rest) => path.endsWith("/image/") ? Promise.reject(new Error("No image")) : get(path, ...rest));
  const post = api.post;
  vi.spyOn(api, "post").mockImplementation((path, ...rest) => path !== "/receipts/scan/" ? post(path, ...rest) : Promise.resolve({
    data: { id: 3, status: "SCANNED", extracted: {
      merchant: "Corner Shop", total: "9.80", date: "2026-03-02", category_id: 1, warnings: ["Check the total."] } } }));
  const { person, dialog } = await openForm();
  await person.click(dialog.getByRole("button", { name: "Scan receipt" }));
  const input = (await screen.findByText("Choose a photo")).querySelector("input")!;
  await person.upload(input, new File(["x"], "r.png", { type: "image/png" }));
  expect(await screen.findByText("Check the total.")).toBeVisible();
  expect(screen.getByLabelText("Title")).toHaveValue("Corner Shop");
  expect(confirmed).toBeUndefined();
  await person.clear(screen.getByLabelText("Amount"));
  await person.type(screen.getByLabelText("Amount"), "9.90");
  await person.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(confirmed).toMatchObject({ title: "Corner Shop", amount: "9.90", date: "2026-03-02", category: 1 }));
});

it("shows an error in place of the list", async () => {
  server.use(failing("/transactions/"));
  open("/transactions");
  expect(await screen.findByText("This could not be loaded")).toBeVisible();
});
