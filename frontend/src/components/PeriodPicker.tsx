import ChevronLeftIcon from "@mui/icons-material/ChevronLeft";
import ChevronRightIcon from "@mui/icons-material/ChevronRight";
import { Button, IconButton, MenuItem, Popover, Stack, TextField, Typography } from "@mui/material";
import { useState } from "react";
import { DateString } from "../api/types";
import { useFormat } from "../format";
import { CalendarPeriod, usePeriod } from "../period";

const LABELS: Record<CalendarPeriod | "custom", string> = {
  week: "Week", month: "Month", quarter: "Quarter", year: "Year", custom: "Custom dates",
};

export default function PeriodPicker({ shown }: { shown?: { start: DateString; end: DateString } }) {
  const { params, setParams, custom, period, step, today } = usePeriod();
  const format = useFormat();
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const [range, setRange] = useState({ start: "", end: "" });
  const invalid = Boolean(range.start && range.end && range.end < range.start);
  const running = !shown || (shown.start <= today && today <= shown.end);

  const openCustom = (element: HTMLElement) => {
    setRange("start" in params ? params : { start: shown?.start ?? today, end: today });
    setAnchor(element);
  };

  return (
    <Stack direction="row" alignItems="center" spacing={1} flexWrap="wrap" useFlexGap>
      <TextField select size="small" value={custom ? "custom" : period} sx={{ width: 150 }}
        inputProps={{ "aria-label": "Period" }}
        onChange={(event) => {
          const next = event.target.value as CalendarPeriod | "custom";
          if (next === "custom") openCustom(document.getElementById("period-range")!);
          else setParams({ period: next });
        }}>
        {Object.entries(LABELS).map(([value, label]) => <MenuItem key={value} value={value}>{label}</MenuItem>)}
      </TextField>
      <Stack direction="row" alignItems="center" id="period-range">
        {!custom && <IconButton size="small" onClick={() => step(-1)} aria-label={`Previous ${period}`}><ChevronLeftIcon /></IconButton>}
        <Typography variant="body2" fontWeight={500} sx={{ minWidth: { sm: 190 }, textAlign: "center", px: 0.5 }} aria-live="polite">
          {shown ? format.range(shown.start, shown.end) : " "}
        </Typography>
        {!custom && (
          <IconButton size="small" onClick={() => step(1)} disabled={running} aria-label={`Next ${period}`}><ChevronRightIcon /></IconButton>
        )}
        {custom && <Button size="small" onClick={(event) => openCustom(event.currentTarget)}>Change</Button>}
      </Stack>
      <Popover open={Boolean(anchor)} anchorEl={anchor} onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "left" }}>
        <Stack component="form" spacing={2} p={2.5} width={260} onSubmit={(event) => {
          event.preventDefault();
          setParams(range);
          setAnchor(null);
        }}>
          <TextField type="date" label="From" value={range.start} InputLabelProps={{ shrink: true }}
            onChange={(event) => setRange({ ...range, start: event.target.value })} />
          <TextField type="date" label="To" value={range.end} InputLabelProps={{ shrink: true }} error={invalid}
            helperText={invalid ? "This is before the start." : undefined}
            onChange={(event) => setRange({ ...range, end: event.target.value })} />
          <Button type="submit" variant="contained" disabled={invalid || !range.start || !range.end}>Show</Button>
        </Stack>
      </Popover>
    </Stack>
  );
}
