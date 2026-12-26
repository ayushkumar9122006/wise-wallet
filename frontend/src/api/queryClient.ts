import { QueryClient } from "@tanstack/react-query";
import { statusOf } from "./client";

export const createQueryClient = () =>
  new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 60_000,
        // Only problems that may go away by themselves are worth repeating
        retry: (count, error) => count < 2 && (statusOf(error) ?? 500) >= 500,
      },
    },
  });
