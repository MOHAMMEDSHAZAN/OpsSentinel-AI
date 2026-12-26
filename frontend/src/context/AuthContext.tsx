import React, { createContext, useContext, useEffect, useState } from "react";
import {
  apiRequest,
  clearStoredTokens,
  getStoredTokens,
  setStoredTokens,
} from "../lib/api";
import type { Organization, TokenPair, User } from "../types/api";

interface AuthContextValue {
  user: User | null;
  organizations: Organization[];
  activeOrg: Organization | null;
  isLoading: boolean;
  isPublicDemo: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  startDemoSession: () => Promise<void>;
  logout: () => Promise<void>;
  selectOrganization: (orgId: string) => void;
  refreshOrganizations: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [activeOrgId, setActiveOrgId] = useState<string | null>(
    localStorage.getItem("opssentinel_org_id")
  );
  const [isLoading, setIsLoading] = useState(true);
  const [isPublicDemo, setIsPublicDemo] = useState(false);

  const refreshOrganizations = async () => {
    const orgs = await apiRequest<Organization[]>("/organizations");
    setOrganizations(orgs);
    if (orgs.length > 0) {
      const currentExists = orgs.some((o) => o.id === activeOrgId);
      const nextId = currentExists && activeOrgId ? activeOrgId : orgs[0].id;
      setActiveOrgId(nextId);
      localStorage.setItem("opssentinel_org_id", nextId);
    } else {
      setActiveOrgId(null);
    }
  };

  useEffect(() => {
    const checkDemoMode = async () => {
      try {
        const health = await apiRequest<{ public_demo_mode?: boolean }>("/health");
        setIsPublicDemo(Boolean(health.public_demo_mode));
      } catch {
        setIsPublicDemo(false);
      }
    };
    void checkDemoMode();

    const init = async () => {
      const { accessToken } = getStoredTokens();
      if (!accessToken) {
        setIsLoading(false);
        return;
      }
      try {
        const me = await apiRequest<User>("/auth/me");
        setUser(me);
        await refreshOrganizations();
      } catch {
        clearStoredTokens();
        setUser(null);
      } finally {
        setIsLoading(false);
      }
    };
    void init();
  }, []);

  const login = async (email: string, password: string) => {
    const pair = await apiRequest<TokenPair>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredTokens(pair.access_token, pair.refresh_token);
    setUser(pair.user);
    await refreshOrganizations();
  };

  const register = async (email: string, fullName: string, password: string) => {
    const pair = await apiRequest<TokenPair>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name: fullName, password }),
    });
    setStoredTokens(pair.access_token, pair.refresh_token);
    setUser(pair.user);
    await refreshOrganizations();
  };

  const startDemoSession = async () => {
    const pair = await apiRequest<TokenPair>("/auth/demo-session", {
      method: "POST",
    });
    setStoredTokens(pair.access_token, pair.refresh_token);
    setUser(pair.user);
    await refreshOrganizations();
  };

  const logout = async () => {
    const { refreshToken } = getStoredTokens();
    if (refreshToken) {
      try {
        await apiRequest<void>("/auth/logout", {
          method: "POST",
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
      } catch {
        // Ignore network errors on logout
      }
    }
    clearStoredTokens();
    setUser(null);
    setOrganizations([]);
    setActiveOrgId(null);
  };

  const selectOrganization = (orgId: string) => {
    setActiveOrgId(orgId);
    localStorage.setItem("opssentinel_org_id", orgId);
  };

  const activeOrg = organizations.find((o) => o.id === activeOrgId) ?? null;

  return (
    <AuthContext.Provider
      value={{
        user,
        organizations,
        activeOrg,
        isLoading,
        isPublicDemo,
        login,
        register,
        startDemoSession,
        logout,
        selectOrganization,
        refreshOrganizations,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
