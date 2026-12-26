import AccountBalanceWalletIcon from "@mui/icons-material/AccountBalanceWallet";
import AssessmentIcon from "@mui/icons-material/Assessment";
import DeleteIcon from "@mui/icons-material/Delete";
import EventIcon from "@mui/icons-material/Event";
import FlagIcon from "@mui/icons-material/Flag";
import MarkEmailReadIcon from "@mui/icons-material/MarkEmailRead";
import MarkEmailUnreadIcon from "@mui/icons-material/MarkEmailUnread";
import NotificationsIcon from "@mui/icons-material/Notifications";
import WarningIcon from "@mui/icons-material/Warning";
import { Box, Button, IconButton, Link, Pagination, Stack, ToggleButton, ToggleButtonGroup, Tooltip, Typography } from "@mui/material";
import { ReactNode, useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import { api } from "../api/client";
import { useAction, useGet } from "../api/hooks";
import { Notification, Page } from "../api/types";
import { EmptyState, Loaded } from "../components/feedback";
import { PageHeader, Section } from "../components/layout";

const ICONS: Record<Notification["kind"], ReactNode> = {
  BUDGET: <AccountBalanceWalletIcon />, RECURRING: <EventIcon />, GOAL: <FlagIcon />, SUMMARY: <AssessmentIcon />, UNUSUAL: <WarningIcon />,
};
const COLORS: Record<Notification["level"], string> = {
  INFO: "text.secondary", SUCCESS: "chart.good", WARNING: "chart.warning", CRITICAL: "chart.critical",
};
const when = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export default function Notifications() {
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const [page, setPage] = useState(1);
  const query = useGet<Page<Notification>>("/notifications/", { page, ...(filter === "unread" && { read_at__isnull: true }) });
  const mark = useAction((n: Notification) => api.post(`/notifications/${n.id}/${n.is_read ? "unread" : "read"}/`));
  const remove = useAction((id: number) => api.delete(`/notifications/${id}/`));
  const readAll = useAction(() => api.post("/notifications/read-all/"));
  return (
    <>
      <PageHeader title="Notifications" subtitle={<>Email copies can be turned on in <Link component={RouterLink} to="/settings">Settings</Link>.</>} actions={
        <>
          <ToggleButtonGroup exclusive size="small" value={filter} aria-label="Show" onChange={(_, value) => { if (value) { setFilter(value); setPage(1); } }}>
            <ToggleButton value="all">All</ToggleButton><ToggleButton value="unread">Unread</ToggleButton>
          </ToggleButtonGroup>
          <Button onClick={() => readAll.mutate()} disabled={readAll.isPending}>Mark all as read</Button>
        </>
      } />
      <Section>
        <Loaded query={query}>
          {(data) => data.results.length === 0 ? (
            <EmptyState icon={<NotificationsIcon />} title={filter === "unread" ? "You are all caught up" : "Nothing yet"}>
              Budget warnings, upcoming payments, goal milestones, unusual spending and monthly summaries appear here.
            </EmptyState>
          ) : (
            <>
              <Stack component="ul" sx={{ listStyle: "none", p: 0, m: 0 }}>
                {data.results.map((n) => (
                  <Stack component="li" key={n.id} direction="row" spacing={2} alignItems="flex-start"
                    sx={{ py: 1.75, borderBottom: 1, borderColor: "divider", "&:last-of-type": { borderBottom: 0 } }}>
                    <Box sx={{ color: COLORS[n.level], pt: 0.25 }} aria-hidden>{ICONS[n.kind]}</Box>
                    <Box flex={1} minWidth={0}>
                      <Link component={RouterLink} to={n.link || "/"} variant="body2" color="text.primary" underline="hover"
                        fontWeight={n.is_read ? 400 : 650} onClick={() => { if (!n.is_read) mark.mutate(n); }}>
                        {n.title}{!n.is_read && <Box component="span" sx={{ position: "absolute", clip: "rect(0 0 0 0)" }}> (unread)</Box>}
                      </Link>
                      <Typography variant="body2" color="text.secondary">{n.body}</Typography>
                      <Typography variant="caption" color="text.secondary">{when.format(new Date(n.created_at))}</Typography>
                    </Box>
                    <Stack direction="row">
                      <Tooltip title={n.is_read ? "Mark as unread" : "Mark as read"}>
                        <IconButton size="small" onClick={() => mark.mutate(n)} aria-label={n.is_read ? "Mark as unread" : "Mark as read"}>
                          {n.is_read ? <MarkEmailUnreadIcon fontSize="small" /> : <MarkEmailReadIcon fontSize="small" />}
                        </IconButton>
                      </Tooltip>
                      <IconButton size="small" onClick={() => remove.mutate(n.id)} aria-label={`Delete ${n.title}`}><DeleteIcon fontSize="small" /></IconButton>
                    </Stack>
                  </Stack>
                ))}
              </Stack>
              {data.count > 25 && <Stack alignItems="center" pt={2}><Pagination count={Math.ceil(data.count / 25)} page={page} onChange={(_, value) => setPage(value)} /></Stack>}
            </>
          )}
        </Loaded>
      </Section>
    </>
  );
}
