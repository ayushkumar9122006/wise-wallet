import BarChartIcon from "@mui/icons-material/BarChart";
import TableRowsIcon from "@mui/icons-material/TableRows";
import {
  alpha, Box, IconButton, Skeleton, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Tooltip,
  Typography, useMediaQuery, useTheme,
} from "@mui/material";
import type { ApexOptions } from "apexcharts";
import type Component from "react-apexcharts";
import { lazy, ReactNode, Suspense, useMemo, useState } from "react";
import { Section } from "../components/layout";
import { useFormat } from "../format";

const ApexChart = lazy(async () => {
  // A CommonJS package: depending on the bundler, its default export arrives wrapped once more
  const { default: chart } = await import("react-apexcharts") as { default: typeof Component | { default: typeof Component } };
  return { default: "default" in chart ? chart.default : chart };
});

export interface Series {
  name: string;
  color: string;
  values: (number | null)[];
  type?: "bar" | "line" | "rangeArea";
  /** Low and high for "rangeArea" */
  ranges?: ([number, number] | null)[];
  dashed?: boolean;
}

interface Props {
  title: string;
  subtitle?: ReactNode;
  /** Read out in place of the picture */
  description: string;
  categories: string[];
  series: Series[];
  kind: "bar" | "line";
  height?: number;
  /** Colour for bars below zero */
  negativeColor?: string;
  footer?: ReactNode;
}

/** A chart with one money axis, a tooltip, and the same figures available as a table. */
export default function Chart({ title, subtitle, description, categories, series, kind, height = 270, negativeColor, footer }: Props) {
  const theme = useTheme();
  const format = useFormat();
  const [table, setTable] = useState(false);
  const small = useMediaQuery(theme.breakpoints.down("sm"));
  const { chart, text } = theme.palette;

  const options = useMemo<ApexOptions>(() => {
    const label = { style: { colors: text.secondary, fontSize: "12px", fontFamily: theme.typography.fontFamily } };
    // Only as many labels as fit, evenly spaced
    const most = small ? 4 : 8;
    const step = Math.ceil(categories.length / most);
    const every = step > 1 ? new Set(categories.filter((_, i) => i % step === 0)) : null;
    return {
      chart: {
        toolbar: { show: false }, zoom: { enabled: false }, background: "transparent", animations: { enabled: false },
        fontFamily: theme.typography.fontFamily, parentHeightOffset: 0,
      },
      theme: { mode: theme.palette.mode },
      colors: series.map((s) => s.color),
      plotOptions: {
        bar: {
          columnWidth: categories.length > 12 ? "70%" : `${Math.min(series.length * 28, 62)}%`, borderRadius: categories.length > 12 ? 2 : 4, borderRadiusApplication: "end",
          ...(negativeColor && { colors: { ranges: [{ from: -1e15, to: -0.001, color: negativeColor }] } }),
        },
      },
      dataLabels: { enabled: false },
      stroke: {
        // For bars the stroke is the gap between neighbours
        width: series.map((s) => (kind === "bar" ? (categories.length > 12 ? 1 : 2) : s.type === "rangeArea" ? 0 : 2)),
        colors: kind === "bar" ? ["transparent"] : undefined,
        dashArray: series.map((s) => (s.dashed ? 5 : 0)),
        curve: "straight",
      },
      fill: { type: "solid", opacity: series.map((s) => (s.type === "rangeArea" ? 0.14 : 1)) },
      markers: { size: 0, hover: { size: 5 } },
      grid: { borderColor: chart.grid, strokeDashArray: 0, padding: { left: 8, right: 8, top: -12 } },
      xaxis: {
        categories, axisBorder: { show: false }, axisTicks: { show: false },
        labels: { ...label, rotate: 0, hideOverlappingLabels: true,
          formatter: (value: string) => (every && !every.has(value) ? "" : value) }, tooltip: { enabled: false },
      },
      yaxis: { labels: { ...label, formatter: (value: number) => format.compact(value) }, forceNiceScale: true },
      legend: {
        show: series.length > 1, position: "top", horizontalAlign: "left", offsetX: -4, labels: { colors: text.primary },
        fontSize: "13px", itemMargin: { horizontal: 8 },
        markers: { size: 5, strokeWidth: 0, fillColors: series.map((s) => (s.type === "rangeArea" ? alpha(s.color, 0.3) : s.color)) },
        // Colour alone would not tell a dashed line from a solid one
        formatter: (name: string, point: { seriesIndex: number }) => (series[point.seriesIndex]?.dashed ? `${name} (dashed)` : name),
      },
      tooltip: {
        theme: theme.palette.mode, shared: true, intersect: false,
        x: { formatter: (_: unknown, point?: { dataPointIndex: number }) => categories[point?.dataPointIndex ?? -1] ?? "" },
        y: { formatter: (value: number | null) => (value === null || value === undefined ? "–" : format.money(value)) },
      },
      states: { hover: { filter: { type: "darken" } }, active: { filter: { type: "none" } } },
    } as ApexOptions;
  }, [series, categories, kind, negativeColor, theme, chart, text, format, small]);

  const data = useMemo(
    () => series.map((s) => ({
      name: s.name,
      type: s.type,
      data: s.ranges ? s.ranges.map((r, i) => ({ x: categories[i], y: r ?? [null, null] }))
        : s.type ? s.values.map((y, i) => ({ x: categories[i], y })) : s.values,
    })),
    [series, categories]
  );
  const mixed = series.some((s) => s.type === "rangeArea");

  return (
    <Section title={title} subtitle={subtitle} action={
      <Tooltip title={table ? "Show chart" : "Show as table"}>
        <IconButton size="small" onClick={() => setTable(!table)} aria-label={table ? "Show chart" : "Show as table"}>
          {table ? <BarChartIcon fontSize="small" /> : <TableRowsIcon fontSize="small" />}
        </IconButton>
      </Tooltip>
    }>
      {table ? (
        <TableContainer sx={{ maxHeight: height }}>
          <Table size="small" stickyHeader aria-label={title}>
            <TableHead>
              <TableRow>
                <TableCell>Date</TableCell>
                {series.map((s) => <TableCell key={s.name} align="right">{s.name}</TableCell>)}
              </TableRow>
            </TableHead>
            <TableBody>
              {categories.map((category, i) => (
                <TableRow key={category}>
                  <TableCell>{category}</TableCell>
                  {series.map((s) => (
                    <TableCell key={s.name} align="right">
                      {s.ranges ? (s.ranges[i] ? s.ranges[i]!.map(format.money).join(" – ") : "–")
                        : s.values[i] === null ? "–" : format.money(s.values[i]!)}
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      ) : (
        <Box role="img" aria-label={description} sx={{ minHeight: height, mx: -1 }}>
          <Suspense fallback={<Skeleton variant="rounded" height={height} />}>
            <ApexChart key={theme.palette.mode} options={options} series={data as ApexAxisChartSeries}
              type={mixed ? "rangeArea" : kind} height={height} width="100%" />
          </Suspense>
        </Box>
      )}
      {footer}
    </Section>
  );
}

/** Magnitudes side by side, with the name and value written on each row. */
export function BarList({ items, color, onSelect }: {
  items: { key: string | number; name: ReactNode; value: number; text: ReactNode; hint?: ReactNode }[];
  color?: string;
  onSelect?: (key: string | number) => void;
}) {
  const largest = Math.max(...items.map((i) => i.value), 0);
  return (
    <Stack component="ul" spacing={1.5} sx={{ listStyle: "none", p: 0, m: 0 }}>
      {items.map((item) => (
        <Box component="li" key={item.key}>
          <Stack direction="row" justifyContent="space-between" spacing={2} mb={0.5}>
            {onSelect ? (
              <Typography component="button" type="button" variant="body2" onClick={() => onSelect(item.key)} sx={{
                border: 0, background: "none", p: 0, font: "inherit", fontSize: "0.875rem", color: "inherit", cursor: "pointer",
                textAlign: "left", display: "flex", alignItems: "center", gap: 1, "&:hover": { textDecoration: "underline" },
              }}>{item.name}</Typography>
            ) : (
              <Typography component="span" variant="body2" sx={{ display: "flex", alignItems: "center", gap: 1, minWidth: 0 }}>
                {item.name}
              </Typography>
            )}
            <Typography component="span" variant="body2" whiteSpace="nowrap">
              <strong>{item.text}</strong>
              {item.hint && <Box component="span" color="text.secondary" ml={1}>{item.hint}</Box>}
            </Typography>
          </Stack>
          <Box aria-hidden sx={{ height: 8, borderRadius: "0 4px 4px 0", bgcolor: color ?? "chart.positive",
            width: largest > 0 ? `${Math.max((item.value / largest) * 100, item.value > 0 ? 0.5 : 0)}%` : 0 }} />
        </Box>
      ))}
    </Stack>
  );
}
