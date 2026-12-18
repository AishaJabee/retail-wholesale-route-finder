import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { authApi } from "../api/authApi";
import { catalogApi } from "../api/catalogApi";
import {
  getStoredToken,
  setStoredToken,
  setUnauthorizedHandler,
} from "../api/client";
import type { LoginRequest, RegisterRequest, UserOut } from "../types/auth";
import type { StoreOut } from "../types/catalog";

const ACTIVE_STORE_STORAGE_KEY = "supply_twin_active_retail_store";

interface AuthContextValue {
  user: UserOut | null;
  token: string | null;
  isBootstrapping: boolean;
  isAuthenticated: boolean;
  isAdmin: boolean;
  retailStores: StoreOut[];
  activeRetailStoreId: number | null;
  activeRetailStore: StoreOut | null;
  setActiveRetailStoreId: (storeId: number) => void;
  login: (payload: LoginRequest) => Promise<UserOut>;
  register: (payload: RegisterRequest) => Promise<UserOut>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function resolveInitialStoreId(user: UserOut, stores: StoreOut[]): number | null {
  if (user.role === "RETAIL_MANAGER") {
    return user.assigned_store_id;
  }

  const savedRaw = localStorage.getItem(ACTIVE_STORE_STORAGE_KEY);
  const savedId = savedRaw ? Number(savedRaw) : NaN;
  if (!Number.isNaN(savedId) && stores.some((s) => s.id === savedId)) {
    return savedId;
  }
  return stores[0]?.id ?? null;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserOut | null>(null);
  const [token, setToken] = useState<string | null>(() => getStoredToken());
  const [retailStores, setRetailStores] = useState<StoreOut[]>([]);
  const [activeRetailStoreId, setActiveRetailStoreIdState] = useState<number | null>(null);
  const [isBootstrapping, setIsBootstrapping] = useState<boolean>(() => Boolean(getStoredToken()));

  const logout = useCallback(() => {
    setStoredToken(null);
    setToken(null);
    setUser(null);
    setRetailStores([]);
    setActiveRetailStoreIdState(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    return () => setUnauthorizedHandler(null);
  }, [logout]);

  const hydrateSession = useCallback(async (authenticatedUser?: UserOut) => {
    const [resolvedUser, stores] = await Promise.all([
      authenticatedUser ? Promise.resolve(authenticatedUser) : authApi.getMe(),
      catalogApi.getStores("RETAIL"),
    ]);
    setUser(resolvedUser);
    setRetailStores(stores);
    setActiveRetailStoreIdState(resolveInitialStoreId(resolvedUser, stores));
    return resolvedUser;
  }, []);

  useEffect(() => {
    const existingToken = getStoredToken();
    if (!existingToken) {
      setIsBootstrapping(false);
      return;
    }

    let cancelled = false;
    hydrateSession()
      .catch(() => {
        if (!cancelled) {
          logout();
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsBootstrapping(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [hydrateSession, logout]);

  const login = useCallback(
    async (payload: LoginRequest): Promise<UserOut> => {
      const response = await authApi.login(payload);
      setStoredToken(response.access_token);
      setToken(response.access_token);
      return hydrateSession(response.user);
    },
    [hydrateSession]
  );

  const register = useCallback(
    async (payload: RegisterRequest): Promise<UserOut> => {
      const response = await authApi.register(payload);
      setStoredToken(response.access_token);
      setToken(response.access_token);
      return hydrateSession(response.user);
    },
    [hydrateSession]
  );

  const setActiveRetailStoreId = useCallback(
    (storeId: number) => {
      if (user?.role !== "SUPPLY_ADMIN") {
        return;
      }
      localStorage.setItem(ACTIVE_STORE_STORAGE_KEY, String(storeId));
      setActiveRetailStoreIdState(storeId);
    },
    [user?.role]
  );

  const activeRetailStore = useMemo(
    () => retailStores.find((s) => s.id === activeRetailStoreId) ?? null,
    [retailStores, activeRetailStoreId]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isBootstrapping,
      isAuthenticated: Boolean(user && token),
      isAdmin: user?.role === "SUPPLY_ADMIN",
      retailStores,
      activeRetailStoreId,
      activeRetailStore,
      setActiveRetailStoreId,
      login,
      register,
      logout,
    }),
    [
      user,
      token,
      isBootstrapping,
      retailStores,
      activeRetailStoreId,
      activeRetailStore,
      setActiveRetailStoreId,
      login,
      register,
      logout,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
