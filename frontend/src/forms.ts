import { useState } from "react";
import { FieldPath, FieldValues, UseFormReturn } from "react-hook-form";
import { z } from "zod";
import { errorMessage, fieldErrors } from "./api/client";

// Otherwise zod probes whether it may compile code from strings, which the security policy forbids
z.config({ jitless: true });

/** "1,234.50" and "12,50" are both how people write amounts. */
export function normaliseAmount(text: string): string {
  const value = text.trim().replace(/\s/g, "");
  if (/^-?\d{1,3}(,\d{3})+(\.\d+)?$/.test(value)) return value.replace(/,/g, "");
  if (/^-?\d{1,3}(\.\d{3})+,\d+$/.test(value)) return value.replace(/\./g, "").replace(",", ".");
  return value.replace(",", ".");
}

const amount = (pattern: RegExp, message: string) =>
  z.string().transform(normaliseAmount).pipe(z.string().min(1, "Enter an amount.").regex(pattern, message));

const FORMAT = "Enter an amount such as 12.50.";
export const signedMoney = amount(/^-?\d{1,13}(\.\d{1,2})?$/, FORMAT);
export const positiveMoney = amount(/^\d{1,13}(\.\d{1,2})?$/, FORMAT)
  .refine((value) => Number(value) > 0, "Enter an amount above zero.");
export const optionalMoney = z.union([z.literal("").transform(() => null), positiveMoney]);

export const requiredDate = z.string().min(1, "Choose a date.");
export const optionalDate = z.string().transform((value) => value || null);
/** The value of a select whose empty choice means "none" */
export const optionalId = z.union([z.literal(""), z.number()]).transform((value) => value || null);
export const required = (max: number) => z.string().trim().min(1, "This is required.").max(max, `Use at most ${max} characters.`);

/**
 * Shows errors from the API next to the fields they belong to. Those about anything
 * else are returned as text for the top of the form.
 */
export function useServerErrors<T extends FieldValues, C, O>(form: UseFormReturn<T, C, O>) {
  const [error, setError] = useState<string>();
  return {
    error,
    clear: () => setError(undefined),
    show: (problem: unknown) => {
      const known = Object.entries(fieldErrors(problem)).filter(([name]) => name in form.getValues());
      known.forEach(([name, message], index) =>
        form.setError(name as FieldPath<T>, { message }, { shouldFocus: index === 0 }));
      setError(known.length ? undefined : errorMessage(problem));
    },
  };
}
