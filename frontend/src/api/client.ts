import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";

// The access token lives in memory only: anything in localStorage can be read by injected scripts.
let accessToken: string | null = null;
let onSignedOut = () => {};

export const setAccessToken = (token: string | null) => void (accessToken = token);
export const setSignedOutHandler = (handler: () => void) => void (onSignedOut = handler);

const baseURL = import.meta.env.VITE_API_URL ?? "/api/v1";

export const api = axios.create({ baseURL, withCredentials: true });
/** For session requests, which must not trigger another refresh. */
export const publicApi = axios.create({ baseURL, withCredentials: true });

let refreshing: Promise<string> | null = null;

/**
 * Every refresh token works once. Requests in this tab share one refresh, and a
 * lock makes other tabs wait their turn, so nobody presents a token already used.
 */
export function refreshSession(): Promise<string> {
  const refresh = async () => {
    const { data } = await publicApi.post<{ access: string }>("/auth/refresh/");
    setAccessToken(data.access);
    return data.access;
  };
  refreshing ??= Promise.resolve(
    navigator.locks ? navigator.locks.request("wisewallet-refresh", refresh) : refresh()
  ).finally(() => (refreshing = null));
  return refreshing;
}

api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`;
  return config;
});

api.interceptors.response.use(undefined, async (error: AxiosError) => {
  const request = error.config as (InternalAxiosRequestConfig & { retried?: boolean }) | undefined;
  if (error.response?.status !== 401 || !request || request.retried) throw error;
  request.retried = true;
  try {
    await refreshSession();
  } catch (refreshError) {
    // Being offline is not the same as being signed out
    if (statusOf(refreshError) === 401) onSignedOut();
    throw refreshError;
  }
  return api(request);
});

export const statusOf = (error: unknown) => (axios.isAxiosError(error) ? error.response?.status : undefined);

/** Field errors from the API, such as { amount: "Enter a valid number." }. */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!axios.isAxiosError(error)) return {};
  const errors = (error.response?.data as { errors?: Record<string, unknown> })?.errors ?? {};
  return Object.fromEntries(Object.entries(errors).map(([field, value]) => [field, String([value].flat(3)[0])]));
}

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (!error.response) return "Could not reach the server. Check your connection and try again.";
    if (error.response.status === 429) return "Too many attempts. Please wait a moment and try again.";
    const detail = (error.response.data as { detail?: unknown })?.detail;
    if (typeof detail === "string" && error.response.status < 500) return detail;
  }
  return "Something went wrong. Please try again.";
}

/** Downloads through the API client, because a plain link would not carry the access token. */
export async function download(path: string, params?: object, fallbackName = "download") {
  const response = await api.get<Blob>(path, { params, responseType: "blob" });
  const name = /filename="([^"]+)"/.exec(response.headers["content-disposition"] ?? "")?.[1] ?? fallbackName;
  const link = document.createElement("a");
  link.href = URL.createObjectURL(response.data);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
