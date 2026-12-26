import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSnackbar } from "notistack";
import { api, errorMessage } from "./client";

/** GET a path. The path and params are the cache key, so equal requests are shared. */
export function useGet<T>(path: string, params?: object, options: { enabled?: boolean; refetchInterval?: number } = {}) {
  return useQuery({
    queryKey: [path, params ?? null],
    queryFn: async ({ signal }) => (await api.get<T>(path, { params, signal })).data,
    // Changing a filter or period keeps the old content on screen until the new arrives
    placeholderData: keepPreviousData,
    ...options,
  });
}

interface ActionOptions<R> {
  success?: string | ((result: R) => string | undefined);
  /** Leave the error to the caller, typically a form that shows it in place. */
  handlesError?: boolean;
}

/**
 * A change on the server. Nearly every screen is derived from the same ledger, so
 * instead of tracking which queries a change touches, everything visible is refetched.
 */
export function useAction<V = void, R = unknown>(run: (variables: V) => Promise<R>, options: ActionOptions<R> = {}) {
  const client = useQueryClient();
  const { enqueueSnackbar } = useSnackbar();
  return useMutation({
    mutationFn: async (variables: V) => {
      const result = await run(variables);
      // Creates anything now due and any alerts this change caused. Not worth failing over.
      await api.post("/sync/").catch(() => {});
      return result;
    },
    onSuccess: (result) => {
      void client.invalidateQueries();
      const text = typeof options.success === "function" ? options.success(result) : options.success;
      if (text) enqueueSnackbar(text, { variant: "success" });
    },
    onError: (error) => {
      if (!options.handlesError) enqueueSnackbar(errorMessage(error), { variant: "error" });
    },
  });
}

/** Create or update, depending on whether there is an id. */
export async function save<T>(path: string, id: number | undefined, body: object): Promise<T> {
  return (id ? await api.patch<T>(`${path}${id}/`, body) : await api.post<T>(path, body)).data;
}
