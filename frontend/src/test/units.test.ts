import { describe, expect, it } from "vitest";
import { normaliseAmount, optionalMoney, positiveMoney, signedMoney } from "../forms";
import { buildFormat, todayIn } from "../format";

describe("amounts", () => {
  it.each([
    ["12.50", "12.50"], ["12,50", "12.50"], ["1,234.50", "1234.50"], ["1.234,50", "1234.50"], ["1 234,50", "1234.50"],
    ["1,234", "1234"], ["-5", "-5"],
  ])("reads %s", (typed, expected) => expect(normaliseAmount(typed)).toBe(expected));

  it.each(["", "abc", "0", "-5", "1.234", "1e5", "12345678901234"])("refuses %j as a positive amount", (typed) =>
    expect(positiveMoney.safeParse(typed).success).toBe(false));

  it("allows negative balances and empty optional amounts", () => {
    expect(signedMoney.parse("-500.25")).toBe("-500.25");
    expect(optionalMoney.parse("")).toBeNull();
  });
});

describe("formatting", () => {
  const format = buildFormat("USD", "en-US");

  it("writes money with a real minus sign", () => {
    expect(format.money("-1234.5")).toBe("\u2212$1,234.50");
    expect(format.signed("20")).toBe("+$20.00");
  });

  it("uses the decimals of the currency", () => expect(buildFormat("JPY", "en-US").money("1234")).toBe("¥1,234"));

  it("does not shift dates between timezones", () => expect(format.date("2026-01-01")).toBe("Jan 1, 2026"));

  it("knows the date elsewhere", () => {
    expect(todayIn("Pacific/Kiritimati") > todayIn("Pacific/Pago_Pago")).toBe(true);
  });
});
