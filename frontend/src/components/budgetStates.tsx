import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import ErrorIcon from "@mui/icons-material/Error";
import EventIcon from "@mui/icons-material/Event";
import WarningIcon from "@mui/icons-material/Warning";
import { ReactNode } from "react";
import { BudgetState } from "../api/types";

export const BUDGET_STATES: Record<BudgetState, { label: string; color: string; icon: ReactNode }> = {
  OK: { label: "On track", color: "chart.good", icon: <CheckCircleIcon /> },
  WARNING: { label: "Over 70% used", color: "chart.warning", icon: <WarningIcon /> },
  CRITICAL: { label: "Nearly used up", color: "chart.serious", icon: <WarningIcon /> },
  EXCEEDED: { label: "Over budget", color: "chart.critical", icon: <ErrorIcon /> },
  UPCOMING: { label: "Not started", color: "chart.neutral", icon: <EventIcon /> },
  ENDED: { label: "Ended", color: "chart.neutral", icon: <EventIcon /> },
};
