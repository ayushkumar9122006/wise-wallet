import { Stack } from "@mui/material";
import { Account, Category, TransactionType } from "../api/types";
import { useGet } from "../api/hooks";
import { Dot } from "../components/data";

export const useAccounts = () => useGet<Account[]>("/accounts/");
export const useCategories = () => useGet<Category[]>("/categories/");

const NONE = { value: "", label: <em>None</em> };

/** Accounts still in use, plus the current choice even if it has been archived since. */
export const accountOptions = (accounts: Account[] = [], current?: number | null) =>
  accounts.filter((a) => !a.archived || a.id === current).map((a) => ({ value: a.id, label: a.name }));

/** Subcategories follow their parent. */
export function categoryOptions(categories: Category[] = [], type?: TransactionType, current?: number | null) {
  const usable = categories.filter(
    (c) => (!c.archived && (!type || c.kind === "ANY" || c.kind === type)) || c.id === current);
  const roots = usable.filter((c) => !usable.some((p) => p.id === c.parent));
  const option = (c: Category, child: boolean) => ({
    value: c.id,
    label: (
      <Stack component="span" direction="row" alignItems="center" spacing={1} pl={child ? 2 : 0}>
        <Dot color={c.color} /><span>{c.name}</span>
      </Stack>
    ),
  });
  return [NONE, ...roots.flatMap((root) => [
    option(root, false), ...usable.filter((c) => c.parent === root.id).map((c) => option(c, true)),
  ])];
}
