import { useQueryClient } from "@tanstack/react-query";
import { ReactNode, useCallback, useEffect, useMemo, useState } from "react";
import { api, publicApi, refreshSession, setAccessToken, setSignedOutHandler, statusOf } from "../api/client";
import { User } from "../api/types";
import { Auth, AuthContext } from "./context";

export default function AuthProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const [user, setUser] = useState<User | null>();
  const [offline, setOffline] = useState(false);

  const end = useCallback(() => {
    setAccessToken(null);
    client.clear(); // The next person on this computer must not see cached data
    setUser(null);
  }, [client]);

  const restore = useCallback(async () => {
    setOffline(false);
    try {
      await refreshSession();
      setUser((await api.get<User>("/auth/me/")).data);
    } catch (error) {
      if (statusOf(error) === 401) setUser(null);
      else setOffline(true);
    }
  }, []);

  useEffect(() => {
    setSignedOutHandler(end);
    void Promise.resolve().then(restore);
    // Signing out in one tab signs out all of them
    const channel = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel("wisewallet-session");
    if (channel) channel.onmessage = end;
    return () => channel?.close();
  }, [end, restore]);

  const auth = useMemo<Auth>(() => {
    const setSession = (session: { access: string; user: User }) => {
      setAccessToken(session.access);
      setUser(session.user);
    };
    return {
      user,
      offline,
      restore,
      setUser,
      setSession,
      signIn: async (credentials) => {
        client.clear();
        setSession((await publicApi.post("/auth/login/", credentials)).data);
      },
      signUp: async (registration) => {
        client.clear();
        setSession((await publicApi.post("/auth/register/", registration)).data);
      },
      signOut: async () => {
        await publicApi.post("/auth/logout/");
        end();
        const channel = typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel("wisewallet-session");
        channel?.postMessage("signed-out");
        channel?.close();
      },
    };
  }, [user, offline, restore, client, end]);

  return <AuthContext.Provider value={auth}>{children}</AuthContext.Provider>;
}
