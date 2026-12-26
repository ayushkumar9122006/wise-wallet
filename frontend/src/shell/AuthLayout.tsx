import InsightsIcon from "@mui/icons-material/Insights";
import LockIcon from "@mui/icons-material/Lock";
import SavingsIcon from "@mui/icons-material/Savings";
import { Box, Stack, Typography } from "@mui/material";
import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth/context";
import Logo from "./Logo";
import Restoring from "./Restoring";

const POINTS = [
  { icon: <InsightsIcon />, text: "See where your money goes, compared fairly with the period before." },
  { icon: <SavingsIcon />, text: "Plan budgets and goals, and hear about it before you overspend." },
  { icon: <LockIcon />, text: "Your records are visible only to you." },
];

export default function AuthLayout() {
  const { user, offline } = useAuth();
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/";
  if (user) return <Navigate to={from} replace />;
  if (user === undefined || offline) return <Restoring />;
  return (
    <Box sx={{ minHeight: "100vh", display: "grid", gridTemplateColumns: { md: "1fr 1fr" } }}>
      <Stack justifyContent="space-between" sx={{ display: { xs: "none", md: "flex" }, p: 6, bgcolor: "#062b17", color: "#eef6f0" }}>
        <Logo />
        <Box>
          <Typography component="p" sx={{ fontSize: "2.25rem", fontWeight: 650, lineHeight: 1.2, letterSpacing: "-0.03em", mb: 4 }}>
            A clear view of<br />your money.
          </Typography>
          <Stack spacing={2.5} maxWidth={400}>
            {POINTS.map(({ icon, text }) => (
              <Stack key={text} direction="row" spacing={2} alignItems="center" sx={{ "& svg": { color: "#3fcf7f" } }}>
                {icon}<Typography variant="body2">{text}</Typography>
              </Stack>
            ))}
          </Stack>
        </Box>
        <span />
      </Stack>
      <Stack component="main" justifyContent="center" alignItems="center" p={3}>
        <Box width="100%" maxWidth={400}>
          <Box mb={4} display={{ md: "none" }}><Logo /></Box>
          <Outlet />
        </Box>
      </Stack>
    </Box>
  );
}
