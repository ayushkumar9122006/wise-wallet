import { Typography } from "@mui/material";
import { useNavigate } from "react-router-dom";
import { CategoryTotal } from "../api/types";
import { BarList } from "../charts/Chart";
import { Dot } from "../components/data";
import { useFormat } from "../format";

/** Spending per category. Choosing one opens its transactions for the same dates. */
export default function CategorySummary({ categories, start, end, limit = 7, linked = true }: {
  categories: CategoryTotal[];
  start: string;
  end: string;
  limit?: number;
  linked?: boolean;
}) {
  const format = useFormat();
  const navigate = useNavigate();
  const shown = categories.slice(0, limit);
  const rest = categories.slice(limit);
  return (
    <>
      <BarList
        items={shown.map((c) => ({
          key: c.category_id ?? "none", name: <><Dot color={c.color} />{c.name}</>, value: Number(c.total),
          text: format.money(c.total), hint: c.share !== null ? format.percent(c.share) : undefined,
        }))}
        onSelect={linked ? (key) => navigate(`/transactions?start=${start}&end=${end}&${key === "none" ? "uncategorised=true&type=EXPENSE" : `category=${key}`}`) : undefined}
      />
      {rest.length > 0 && (
        <Typography variant="caption" color="text.secondary" component="p" mt={2}>
          And {format.money(rest.reduce((sum, c) => sum + Number(c.total), 0))} in {rest.length} other
          {rest.length === 1 ? " category" : " categories"}.
        </Typography>
      )}
    </>
  );
}
