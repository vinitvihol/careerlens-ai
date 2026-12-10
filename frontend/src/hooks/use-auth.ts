"use client";

import { useCallback, useEffect, useState, useSyncExternalStore } from "react";

import {
  ApiClientError,
  fetchCurrentUser,
  loginUser,
  registerUser,
} from "@/lib/api-client";
import type { LoginPayload, RegisterPayload, UserPublic } from "@/types/auth";

const TOKEN_STORAGE_KEY = "careerlens_access_token";
const AUTH_CHANGE_EVENT = "careerlens-auth-storage-change";

/**
 * Note: sessionStorage is used for initial development authentication.
 * Production hardening plans to migrate session management to HttpOnly cookies.
 */
function readStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

function writeStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (token) {
      window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    }
    window.dispatchEvent(new Event(AUTH_CHANGE_EVENT));
  } catch {
    // Ignore storage access errors in restricted browser contexts.
  }
}

function subscribeToTokenStore(callback: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  const handler = () => callback();
  window.addEventListener(AUTH_CHANGE_EVENT, handler);
  window.addEventListener("storage", handler);
  return () => {
    window.removeEventListener(AUTH_CHANGE_EVENT, handler);
    window.removeEventListener("storage", handler);
  };
}

export type AuthStatus = "checking" | "authenticated" | "unauthenticated";

export function useAuth() {
  const token = useSyncExternalStore(
    subscribeToTokenStore,
    readStoredToken,
    () => null
  );

  const [sessionState, setSessionState] = useState<{
    validatedToken: string | null;
    user: UserPublic | null;
    error: string | null;
  }>({
    validatedToken: null,
    user: null,
    error: null,
  });

  const [sessionMessage, setSessionMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    if (sessionState.validatedToken === token && sessionState.user) return;

    const controller = new AbortController();
    let active = true;

    fetchCurrentUser(token, { signal: controller.signal })
      .then((user) => {
        if (!active) return;
        setSessionState({
          validatedToken: token,
          user,
          error: null,
        });
        setSessionMessage(null);
      })
      .catch((err) => {
        if (!active || controller.signal.aborted) return;
        if (err instanceof ApiClientError && err.statusCode === 401) {
          writeStoredToken(null);
          setSessionState({
            validatedToken: null,
            user: null,
            error: null,
          });
          setSessionMessage("Your session expired or is invalid. Please sign in again.");
          return;
        }
        setSessionState({
          validatedToken: token,
          user: null,
          error:
            err instanceof ApiClientError
              ? err.message
              : "Unable to verify session with backend API.",
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [token, sessionState.validatedToken, sessionState.user]);

  const login = useCallback(async (payload: LoginPayload): Promise<UserPublic> => {
    const auth = await loginUser(payload);
    writeStoredToken(auth.access_token);
    setSessionState({
      validatedToken: auth.access_token,
      user: auth.user,
      error: null,
    });
    setSessionMessage(null);
    return auth.user;
  }, []);

  const register = useCallback(async (payload: RegisterPayload): Promise<UserPublic> => {
    const auth = await registerUser(payload);
    writeStoredToken(auth.access_token);
    setSessionState({
      validatedToken: auth.access_token,
      user: auth.user,
      error: null,
    });
    setSessionMessage(null);
    return auth.user;
  }, []);

  const logout = useCallback((notice?: string) => {
    writeStoredToken(null);
    setSessionState({
      validatedToken: null,
      user: null,
      error: null,
    });
    setSessionMessage(notice ?? null);
  }, []);

  const handleUnauthorized = useCallback(() => {
    logout("Your session expired. Please sign in again.");
  }, [logout]);

  let status: AuthStatus = "unauthenticated";
  if (token) {
    if (sessionState.validatedToken === token && sessionState.user) {
      status = "authenticated";
    } else if (sessionState.validatedToken === token && sessionState.error) {
      status = "unauthenticated";
    } else {
      status = "checking";
    }
  }

  return {
    token,
    user: status === "authenticated" ? sessionState.user : null,
    status,
    sessionMessage: sessionState.error ?? sessionMessage,
    login,
    register,
    logout,
    handleUnauthorized,
  };
}
