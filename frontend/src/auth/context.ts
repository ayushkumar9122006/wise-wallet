import { createContext, useContext } from "react";
import { User } from "../api/types";

export interface Credentials {
  email: string;
  password: string;
}

export interface Registration extends Credentials {
  first_name: string;
  last_name: string;
  currency: string;
  timezone: string;
}

export interface Auth {
  /** undefined while the session is being restored */
  user: User | null | undefined;
  /** Set when the session could not be restored because the server is unreachable */
  offline: boolean;
  restore: () => void;
  signIn: (credentials: Credentials) => Promise<void>;
  signUp: (registration: Registration) => Promise<void>;
  signOut: () => Promise<void>;
  setUser: (user: User) => void;
  /** After a password change, which replaces the session */
  setSession: (session: { access: string; user: User }) => void;
}

export const AuthContext = createContext<Auth | null>(null);

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth needs an AuthProvider");
  return auth;
}

/** For screens behind the sign-in wall. */
export function useUser(): User {
  const { user } = useAuth();
  if (!user) throw new Error("useUser needs a signed-in user");
  return user;
}
