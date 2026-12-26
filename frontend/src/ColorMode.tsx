import { CssBaseline, ThemeProvider, useMediaQuery } from "@mui/material";
import { ReactNode, useMemo, useState } from "react";
import { ColorModeContext, ColorPreference } from "./colorModeContext";
import { buildTheme } from "./theme";

const KEY = "wisewallet-theme";

function stored(): ColorPreference {
  const value = localStorage.getItem(KEY);
  return value === "light" || value === "dark" ? value : "system";
}

export default function ColorMode({ children }: { children: ReactNode }) {
  const [preference, setPreference] = useState(stored);
  const prefersDark = useMediaQuery("(prefers-color-scheme: dark)", { noSsr: true });
  const mode = preference === "system" ? (prefersDark ? "dark" : "light") : preference;
  const theme = useMemo(() => buildTheme(mode), [mode]);
  const value = useMemo(
    () => ({
      preference,
      mode,
      setPreference: (next: ColorPreference) => {
        localStorage.setItem(KEY, next);
        setPreference(next);
      },
    }),
    [preference, mode]
  );
  return (
    <ColorModeContext.Provider value={value}>
      <ThemeProvider theme={theme}>
        <CssBaseline enableColorScheme />
        {children}
      </ThemeProvider>
    </ColorModeContext.Provider>
  );
}
