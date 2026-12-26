import AccountBalanceWalletIcon from "@mui/icons-material/AccountBalanceWallet";
import AddIcon from "@mui/icons-material/Add";
import AssessmentIcon from "@mui/icons-material/Assessment";
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import DarkModeIcon from "@mui/icons-material/DarkMode";
import DashboardIcon from "@mui/icons-material/Dashboard";
import EventRepeatIcon from "@mui/icons-material/EventRepeat";
import FlagIcon from "@mui/icons-material/Flag";
import InsightsIcon from "@mui/icons-material/Insights";
import LightModeIcon from "@mui/icons-material/LightMode";
import LogoutIcon from "@mui/icons-material/Logout";
import MenuIcon from "@mui/icons-material/Menu";
import NotificationsIcon from "@mui/icons-material/Notifications";
import ReceiptLongIcon from "@mui/icons-material/ReceiptLong";
import SettingsIcon from "@mui/icons-material/Settings";
import {
  AppBar, Avatar, Badge, Box, Button, Divider, Drawer, IconButton, LinearProgress, Link as MuiLink, List, ListItem,
  ListItemButton, ListItemIcon, ListItemText, Menu, MenuItem, Stack, Toolbar, Tooltip, Typography,
} from "@mui/material";
import { useQueryClient } from "@tanstack/react-query";
import { useSnackbar } from "notistack";
import { useEffect, useState } from "react";
import { Link, Navigate, NavLink, Outlet, ScrollRestoration, useLocation, useNavigation } from "react-router-dom";
import { api, errorMessage } from "../api/client";
import { useGet } from "../api/hooks";
import { useAuth, useUser } from "../auth/context";
import { useColorMode } from "../colorModeContext";
import { TransactionDialogProvider } from "../features/TransactionDialogProvider";
import { useTransactionDialog } from "../features/transactionDialogContext";
import Logo from "./Logo";
import Restoring from "./Restoring";

const WIDTH = 248;
const NAVIGATION = [
  { to: "/", label: "Overview", icon: <DashboardIcon /> },
  { to: "/transactions", label: "Transactions", icon: <ReceiptLongIcon /> },
  { to: "/budgets", label: "Budgets", icon: <AccountBalanceWalletIcon /> },
  { to: "/goals", label: "Savings goals", icon: <FlagIcon /> },
  { to: "/analytics", label: "Analytics", icon: <InsightsIcon /> },
  { to: "/assistant", label: "Assistant", icon: <AutoAwesomeIcon /> },
  { to: "/recurring", label: "Recurring payments", icon: <EventRepeatIcon /> },
  { to: "/reports", label: "Reports", icon: <AssessmentIcon /> },
  { to: "/notifications", label: "Notifications", icon: <NotificationsIcon /> },
  { to: "/settings", label: "Settings", icon: <SettingsIcon /> },
];

/** Posts due recurring payments when the app opens and every half hour while it stays open. */
function useSync() {
  const client = useQueryClient();
  useEffect(() => {
    const sync = () => api.post<{ posted: number; notified: number }>("/sync/").then(({ data }) => {
      if (data.posted || data.notified) void client.invalidateQueries();
    }).catch(() => {}); // The next run catches up
    void sync();
    const timer = setInterval(sync, 30 * 60_000);
    return () => clearInterval(timer);
  }, [client]);
}

function useUnread() {
  return useGet<{ count: number }>("/notifications/unread-count/", undefined, { refetchInterval: 5 * 60_000 }).data?.count ?? 0;
}

function Navigation({ onNavigate }: { onNavigate?: () => void }) {
  const unread = useUnread();
  return (
    <Stack sx={{ height: "100%", p: 1.5 }}>
      <Box px={1.5} py={1.5} mb={1}><Logo /></Box>
      <List component="nav" aria-label="Main" disablePadding>
        {NAVIGATION.map(({ to, label, icon }) => (
          <ListItem key={to} disablePadding sx={{ mb: 0.25 }}>
            <ListItemButton component={NavLink} to={to} end={to === "/"} onClick={onNavigate} sx={{
              borderRadius: 2, py: 0.875, color: "text.secondary", "& .MuiListItemIcon-root": { color: "inherit", minWidth: 36 },
              "&.active": { color: "primary.main", bgcolor: "action.selected" },
            }}>
              <ListItemIcon sx={{ "& svg": { fontSize: 20 } }}>{icon}</ListItemIcon>
              <ListItemText primary={label} primaryTypographyProps={{ fontSize: "0.875rem", fontWeight: 500 }} />
              {to === "/notifications" && unread > 0 && (
                <Badge badgeContent={unread} color="error" sx={{ mr: 1.5 }} aria-label={`${unread} unread`} />
              )}
            </ListItemButton>
          </ListItem>
        ))}
      </List>
    </Stack>
  );
}

function UserMenu() {
  const user = useUser();
  const { signOut } = useAuth();
  const { enqueueSnackbar } = useSnackbar();
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const close = () => setAnchor(null);
  return (
    <>
      <IconButton onClick={(event) => setAnchor(event.currentTarget)} aria-label="Your account" aria-haspopup="menu">
        <Avatar sx={{ width: 32, height: 32, fontSize: "0.875rem", bgcolor: "primary.main", color: "primary.contrastText" }}>
          {(user.first_name || user.email)[0].toUpperCase()}
        </Avatar>
      </IconButton>
      <Menu open={Boolean(anchor)} anchorEl={anchor} onClose={close}>
        <Box px={2} py={1}>
          <Typography variant="body2" fontWeight={600}>{`${user.first_name} ${user.last_name}`.trim()}</Typography>
          <Typography variant="caption" color="text.secondary">{user.email}</Typography>
        </Box>
        <Divider />
        <MenuItem component={Link} to="/settings" onClick={close}>
          <ListItemIcon><SettingsIcon fontSize="small" /></ListItemIcon>Settings
        </MenuItem>
        <MenuItem onClick={() => {
          close();
          signOut().catch((error) => enqueueSnackbar(errorMessage(error), { variant: "error" }));
        }}>
          <ListItemIcon><LogoutIcon fontSize="small" /></ListItemIcon>Sign out
        </MenuItem>
      </Menu>
    </>
  );
}

function TopBar({ onMenu }: { onMenu: () => void }) {
  const { mode, setPreference } = useColorMode();
  const unread = useUnread();
  const { open } = useTransactionDialog();
  return (
    <AppBar position="sticky" color="inherit" elevation={0} sx={{ bgcolor: "background.default", borderBottom: 1, borderColor: "divider" }}>
      <Toolbar variant="dense" sx={{ gap: 0.5, minHeight: 60, px: { xs: 1.5, md: 4 } }}>
        <IconButton onClick={onMenu} aria-label="Open menu" sx={{ display: { md: "none" } }}><MenuIcon /></IconButton>
        <Box flex={1} />
        <Button variant="contained" size="small" startIcon={<AddIcon />} onClick={() => open()} sx={{ mr: 1, whiteSpace: "nowrap" }}>
          Add transaction
        </Button>
        <Tooltip title={mode === "dark" ? "Light mode" : "Dark mode"}>
          <IconButton onClick={() => setPreference(mode === "dark" ? "light" : "dark")}
            aria-label={mode === "dark" ? "Switch to light mode" : "Switch to dark mode"}>
            {mode === "dark" ? <LightModeIcon fontSize="small" /> : <DarkModeIcon fontSize="small" />}
          </IconButton>
        </Tooltip>
        <Tooltip title="Notifications">
          <IconButton component={Link} to="/notifications" aria-label={`Notifications, ${unread} unread`}>
            <Badge badgeContent={unread} color="error"><NotificationsIcon fontSize="small" /></Badge>
          </IconButton>
        </Tooltip>
        <UserMenu />
      </Toolbar>
    </AppBar>
  );
}

function SignedIn() {
  useSync();
  const [menu, setMenu] = useState(false);
  const navigating = useNavigation().state !== "idle";
  const border = { borderRight: 1, borderColor: "divider" };
  return (
    <Box sx={{ display: "flex", minHeight: "100vh" }}>
      <MuiLink href="#content" sx={{ position: "absolute", left: -9999, zIndex: 2000, p: 1, bgcolor: "background.paper",
        "&:focus": { left: 8, top: 8 } }}>Skip to content</MuiLink>
      <Box sx={{ width: WIDTH, flexShrink: 0, display: { xs: "none", md: "block" } }}>
        <Box sx={{ position: "fixed", width: WIDTH, height: "100vh", overflowY: "auto", bgcolor: "background.paper", ...border }}>
          <Navigation />
        </Box>
      </Box>
      <Drawer open={menu} onClose={() => setMenu(false)} sx={{ display: { md: "none" } }} PaperProps={{ sx: { width: WIDTH + 20 } }}>
        <Navigation onNavigate={() => setMenu(false)} />
      </Drawer>
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <TopBar onMenu={() => setMenu(true)} />
        {navigating && <LinearProgress sx={{ position: "fixed", top: 0, left: 0, right: 0, height: 2, zIndex: 1300 }} />}
        <Box component="main" id="content" tabIndex={-1} sx={{ p: { xs: 2, md: 4 }, maxWidth: 1360, mx: "auto", outline: "none" }}>
          <Outlet />
        </Box>
      </Box>
      <ScrollRestoration />
    </Box>
  );
}

export default function AppShell() {
  const { user, offline } = useAuth();
  const location = useLocation();
  if (user === undefined || offline) return <Restoring />;
  if (user === null) return <Navigate to="/auth/sign-in" replace state={{ from: location.pathname + location.search }} />;
  return <TransactionDialogProvider><SignedIn /></TransactionDialogProvider>;
}
