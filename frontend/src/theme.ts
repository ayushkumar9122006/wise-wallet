import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import { createTheme } from "@mui/material/styles";

/** Colours for data. Chosen to stay distinguishable with colour-blind vision in both modes. */
export interface ChartColors {
  income: string;
  expense: string;
  positive: string;
  negative: string;
  neutral: string;
  grid: string;
  good: string;
  warning: string;
  serious: string;
  critical: string;
}

declare module "@mui/material/styles" {
  interface Palette {
    chart: ChartColors;
  }
  interface PaletteOptions {
    chart: ChartColors;
  }
}

const status = { good: "#0aac23", warning: "#fbb315", serious: "#f18a59", critical: "#dc3c3d" };

const palettes = {
  light: {
    primary: { main: "#00863A", contrastText: "#ffffff" },
    error: { main: "#c62f30" },
    background: { default: "#f7f8f7", paper: "#ffffff" },
    text: { primary: "#191919", secondary: "#5f6360" },
    divider: "rgba(25,25,25,0.10)",
    chart: {
      income: "#257de0", expense: "#f47230", positive: "#257de0", negative: "#ec4647", neutral: "#8a8f8b",
      grid: "#e7e7e7", ...status,
    },
  },
  dark: {
    primary: { main: "#3fcf7f", contrastText: "#062012" },
    error: { main: "#f07a7b" },
    background: { default: "#0d0e0d", paper: "#191919" },
    text: { primary: "#efefef", secondary: "#a3a7a4" },
    divider: "rgba(239,239,239,0.10)",
    chart: {
      income: "#338ced", expense: "#e76624", positive: "#338ced", negative: "#eb6263", neutral: "#8a8f8b",
      grid: "#303030", ...status,
    },
  },
};

export const buildTheme = (mode: "light" | "dark") =>
  createTheme({
    palette: { mode, ...palettes[mode] },
    shape: { borderRadius: 10 },
    typography: {
      fontFamily: "Inter, system-ui, sans-serif",
      h1: { fontSize: "1.625rem", fontWeight: 650, letterSpacing: "-0.02em" },
      h2: { fontSize: "1rem", fontWeight: 600 },
      h3: { fontSize: "0.9375rem", fontWeight: 600 },
      button: { textTransform: "none", fontWeight: 600 },
      body2: { fontSize: "0.875rem" },
      caption: { fontSize: "0.78125rem" },
    },
    components: {
      MuiCssBaseline: {
        styleOverrides: {
          body: { fontVariantNumeric: "tabular-nums" },
          "@media (prefers-reduced-motion: reduce)": {
            "*, *::before, *::after": { animationDuration: "0.01ms !important", transitionDuration: "0.01ms !important" },
          },
        },
      },
      MuiPaper: { styleOverrides: { root: { backgroundImage: "none" } } },
      MuiCard: {
        defaultProps: { variant: "outlined" },
        styleOverrides: { root: { borderRadius: 14 } },
      },
      MuiButton: { defaultProps: { disableElevation: true }, styleOverrides: { root: { borderRadius: 9 } } },
      MuiDialog: { styleOverrides: { paper: { borderRadius: 16 } } },
      MuiTextField: { defaultProps: { size: "small", fullWidth: true } },
      MuiTableCell: {
        styleOverrides: {
          head: ({ theme }) => ({ color: theme.palette.text.secondary, fontWeight: 500, fontSize: "0.8125rem" }),
          root: ({ theme }) => ({ borderColor: theme.palette.divider }),
        },
      },
      MuiTooltip: { defaultProps: { arrow: true } },
    },
  });
