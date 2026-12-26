import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SnackbarProvider } from "notistack";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { createQueryClient } from "../api/queryClient";
import AuthProvider from "../auth/AuthProvider";
import ColorMode from "../ColorMode";
import { routes } from "../routes";

/** The whole app at an address, exactly as a person would reach it. */
export function open(address: string) {
  const client = createQueryClient();
  client.setDefaultOptions({ queries: { retry: false } });
  const router = createMemoryRouter(routes, { initialEntries: [address] });
  render(
    <ColorMode>
      <QueryClientProvider client={client}>
        <SnackbarProvider>
          <AuthProvider><RouterProvider router={router} /></AuthProvider>
        </SnackbarProvider>
      </QueryClientProvider>
    </ColorMode>
  );
  return { person: userEvent.setup({ delay: null }), router };
}
