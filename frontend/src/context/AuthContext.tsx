import { createContext, useCallback, useContext, useEffect, useState, ReactNode } from "react";
import api from "@/services/api";
import type { TrialStatus, User } from "@/types";

interface AuthContextType {
  user: User | null;
  trial: TrialStatus | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshTrial: () => Promise<TrialStatus | null>;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [trial, setTrial] = useState<TrialStatus | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshTrial = useCallback(async () => {
    try {
      const res = await api.get("/subscription/status");
      setTrial(res.data);
      return res.data as TrialStatus;
    } catch {
      setTrial(null);
      return null;
    }
  }, []);

  useEffect(() => {
    api.get("/auth/me")
      .then(async (res: any) => {
        setUser(res.data);
        await refreshTrial();
      })
      .catch(() => {
        setUser(null);
        setTrial(null);
      })
      .finally(() => setLoading(false));
  }, [refreshTrial]);

  const login = async (email: string, password: string) => {
    const res = await api.post("/auth/login", { email, password });
    setUser(res.data.user);
    await refreshTrial();
  };

  const logout = async () => {
    try { await api.post("/auth/logout"); } catch {}
    setUser(null);
    setTrial(null);
  };

  return (
    <AuthContext.Provider value={{ user, trial, loading, login, logout, refreshTrial, isAuthenticated: !!user }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
};

export type { User };
