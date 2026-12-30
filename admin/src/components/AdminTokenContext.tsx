"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

interface AdminTokenContextValue {
  token: string;
  setToken: (value: string) => void;
  clearToken: () => void;
}

const STORAGE_KEY = "barber_admin_mfa_token";

const AdminTokenContext = createContext<AdminTokenContextValue | undefined>(
  undefined,
);

export function AdminTokenProvider({ children }: { children: ReactNode }) {
  const [token, setTokenState] = useState("");

  useEffect(() => {
    try {
      const saved = window.sessionStorage.getItem(STORAGE_KEY);
      if (saved) {
        setTokenState(saved);
      }
    } catch {
      // sessionStorage erişimi kısıtlıysa sessizce yoksay
    }
  }, []);

  const setToken = useCallback((value: string) => {
    setTokenState(value);
    try {
      if (value) {
        window.sessionStorage.setItem(STORAGE_KEY, value);
      } else {
        window.sessionStorage.removeItem(STORAGE_KEY);
      }
    } catch {
      // sessionStorage erişimi kısıtlıysa sessizce yoksay
    }
  }, []);

  const clearToken = useCallback(() => {
    setToken("");
  }, [setToken]);

  return (
    <AdminTokenContext.Provider value={{ token, setToken, clearToken }}>
      {children}
    </AdminTokenContext.Provider>
  );
}

export function useAdminToken(): AdminTokenContextValue {
  const ctx = useContext(AdminTokenContext);
  if (!ctx) {
    throw new Error("useAdminToken must be used within AdminTokenProvider");
  }
  return ctx;
}
