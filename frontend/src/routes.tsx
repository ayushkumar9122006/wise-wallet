import { Navigate, RouteObject } from "react-router-dom";
import AppShell from "./shell/AppShell";
import AuthLayout from "./shell/AuthLayout";
import Restoring from "./shell/Restoring";
import RouteError, { NotFound } from "./shell/RouteError";

/** Each page is its own file, downloaded when it is first opened. */
const page = (load: () => Promise<{ default: React.ComponentType }>) => async () => ({ Component: (await load()).default });

export const routes: RouteObject[] = [
  {
    path: "/auth",
    element: <AuthLayout />,
    errorElement: <RouteError />,
    hydrateFallbackElement: <Restoring />,
    children: [
      { index: true, element: <Navigate to="sign-in" replace /> },
      { path: "sign-in", lazy: page(() => import("./pages/SignIn")) },
      { path: "sign-up", lazy: page(() => import("./pages/SignUp")) },
    ],
  },
  {
    path: "/",
    element: <AppShell />,
    errorElement: <RouteError />,
    hydrateFallbackElement: <Restoring />,
    children: [
      {
        errorElement: <RouteError />,
        children: [
          { index: true, lazy: page(() => import("./pages/Overview")) },
          { path: "transactions", lazy: page(() => import("./pages/Transactions")) },
          { path: "budgets", lazy: page(() => import("./pages/Budgets")) },
          { path: "goals", lazy: page(() => import("./pages/Goals")) },
          { path: "analytics", lazy: page(() => import("./pages/Analytics")) },
          { path: "assistant", lazy: page(() => import("./pages/Assistant")) },
          { path: "recurring", lazy: page(() => import("./pages/Recurring")) },
          { path: "reports", lazy: page(() => import("./pages/Reports")) },
          { path: "notifications", lazy: page(() => import("./pages/Notifications")) },
          { path: "settings", lazy: page(() => import("./pages/Settings")) },
          { path: "*", element: <NotFound /> },
        ],
      },
    ],
  },
];
