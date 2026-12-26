import ArrowDownwardIcon from "@mui/icons-material/ArrowDownward";
import ArrowUpwardIcon from "@mui/icons-material/ArrowUpward";
import RemoveIcon from "@mui/icons-material/Remove";
import { Box, Card, Skeleton, Stack, Typography } from "@mui/material";
import { ReactNode } from "react";
import { Change } from "../api/types";
import { useFormat } from "../format";

export function Dot({ color, size = 10 }: { color: string | null | undefined; size?: number }) {
  return (
    <Box component="span" aria-hidden sx={{
      display: "inline-block", flexShrink: 0, width: size, height: size, borderRadius: "50%",
      bgcolor: color ?? "chart.neutral",
    }} />
  );
}

export function StatTile({ label, value, loading, children }: {
  label: string;
  value?: ReactNode;
  loading?: boolean;
  children?: ReactNode;
}) {
  return (
    <Card sx={{ p: 2, minWidth: 0 }}>
      <Typography variant="body2" color="text.secondary">{label}</Typography>
      <Typography component="p" sx={{ fontSize: "1.375rem", fontWeight: 650, letterSpacing: "-0.02em", my: 0.25,
        overflowWrap: "anywhere" }}>
        {loading ? <Skeleton width="70%" /> : value}
      </Typography>
      <Box sx={{ minHeight: 20 }}>{loading ? <Skeleton width="50%" /> : children}</Box>
    </Card>
  );
}

/** The arrow shows the direction; its colour whether that is good. The text says it in words. */
export function Delta({ change, versus, goodWhen }: { change: Change; versus: string; goodWhen: "up" | "down" }) {
  const format = useFormat();
  const difference = Number(change.difference);
  const Icon = difference > 0 ? ArrowUpwardIcon : difference < 0 ? ArrowDownwardIcon : RemoveIcon;
  const good = difference > 0 === (goodWhen === "up");
  return (
    <Stack direction="row" alignItems="center" spacing={0.5}>
      <Icon sx={{ fontSize: 15, color: difference === 0 ? "text.secondary" : good ? "chart.good" : "chart.critical" }}
        titleAccess={difference > 0 ? "Up" : difference < 0 ? "Down" : "Unchanged"} />
      <Typography variant="caption" color="text.secondary">
        {change.percent !== null ? format.percent(Math.abs(Number(change.percent))) : format.money(Math.abs(difference))}{" "}
        {versus}
      </Typography>
    </Stack>
  );
}

export function StatusLabel({ color, icon, children }: { color: string; icon: ReactNode; children: ReactNode }) {
  return (
    <Stack component="span" direction="row" alignItems="center" spacing={0.5} sx={{ whiteSpace: "nowrap" }}>
      <Box component="span" aria-hidden sx={{ display: "flex", color, "& svg": { fontSize: 16 } }}>{icon}</Box>
      <Typography component="span" variant="caption" fontWeight={500}>{children}</Typography>
    </Stack>
  );
}

export function Meter({ percent, color = "primary.main", label, height = 8 }: {
  percent: number;
  color?: string;
  label: string;
  height?: number;
}) {
  const shown = Math.min(Math.max(percent, 0), 100);
  return (
    <Box role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(shown)}
      aria-valuetext={`${Math.round(percent)}%`}
      sx={{ height, borderRadius: height, bgcolor: "action.hover", overflow: "hidden" }}>
      <Box sx={{ width: `${shown}%`, height: "100%", borderRadius: "inherit", bgcolor: color, transition: "width .3s" }} />
    </Box>
  );
}
