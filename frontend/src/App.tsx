import { QueryClientProvider } from "@tanstack/react-query";
import { SnackbarProvider } from "notistack";
import { StrictMode, useState } from "react";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import { createQueryClient } from "./api/queryClient";
import AuthProvider from "./auth/AuthProvider";
import ColorMode from "./ColorMode";
import { routes } from "./routes";

export default function App() {
  const [client] = useState(createQueryClient);
  const [router] = useState(() => createBrowserRouter(routes));
  return (
    <StrictMode>
      <ColorMode>
        <QueryClientProvider client={client}>
          <SnackbarProvider maxSnack={3} anchorOrigin={{ vertical: "bottom", horizontal: "right" }}>
            <AuthProvider>
              <RouterProvider router={router} />
            </AuthProvider>
          </SnackbarProvider>
        </QueryClientProvider>
      </ColorMode>
    </StrictMode>
  );
}
