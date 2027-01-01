import "@testing-library/jest-dom/vitest";
import { cleanup, configure } from "@testing-library/react";
import { afterAll, afterEach, beforeAll, vi } from "vitest";
import { setAccessToken } from "../api/client";
import { server } from "./server";

// The first render of a lazily loaded page can take over a second on a busy machine
configure({ asyncUtilTimeout: 5000 });

// jsdom has no layout, so charts are replaced by their data
vi.mock("react-apexcharts", () => ({
  default: ({ series }: { series: { name: string }[] }) => `chart: ${series.map((s) => s.name).join(", ")}`,
}));
window.scrollTo = () => {};
Element.prototype.scrollIntoView = () => {};
window.matchMedia = (query: string) => ({
  matches: false, media: query, onchange: null, addListener: () => {}, removeListener: () => {},
  addEventListener: () => {}, removeEventListener: () => {}, dispatchEvent: () => false,
});

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  cleanup();
  server.resetHandlers();
  setAccessToken(null);
});
afterAll(() => server.close());
