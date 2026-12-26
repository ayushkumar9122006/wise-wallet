import { createContext, useContext } from "react";

export type ColorPreference = "light" | "dark" | "system";

export const ColorModeContext = createContext<{
  preference: ColorPreference;
  mode: "light" | "dark";
  setPreference: (preference: ColorPreference) => void;
}>({ preference: "system", mode: "light", setPreference: () => {} });

export const useColorMode = () => useContext(ColorModeContext);
