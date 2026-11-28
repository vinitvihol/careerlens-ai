"use client";

import { useCallback, useEffect, useState } from "react";

import { fetchBackendHealth } from "@/lib/api-client";
import type { BackendHealthState } from "@/types/api";

const INITIAL_STATE: BackendHealthState = {
  status: "loading",
  data: null,
  error: null,
  lastCheckedAt: null,
};

/**
 * Queries the FastAPI health endpoint on mount and exposes manual refresh.
 */
export function useBackendHealth() {
  const [state, setState] = useState<BackendHealthState>(INITIAL_STATE);

  const runHealthCheck = useCallback(async () => {
    try {
      const data = await fetchBackendHealth();
      setState({
        status: data.status === "ok" ? "connected" : "disconnected",
        data,
        error: null,
        lastCheckedAt: new Date().toLocaleTimeString(),
      });
    } catch (err) {
      setState({
        status: "disconnected",
        data: null,
        error: err instanceof Error ? err.message : "Backend unavailable.",
        lastCheckedAt: new Date().toLocaleTimeString(),
      });
    }
  }, []);

  const refresh = useCallback(async () => {
    setState((prev) => ({
      ...prev,
      status: "loading",
      error: null,
    }));
    await runHealthCheck();
  }, [runHealthCheck]);

  useEffect(() => {
    let active = true;

    fetchBackendHealth()
      .then((data) => {
        if (!active) return;
        setState({
          status: data.status === "ok" ? "connected" : "disconnected",
          data,
          error: null,
          lastCheckedAt: new Date().toLocaleTimeString(),
        });
      })
      .catch((err) => {
        if (!active) return;
        setState({
          status: "disconnected",
          data: null,
          error: err instanceof Error ? err.message : "Backend unavailable.",
          lastCheckedAt: new Date().toLocaleTimeString(),
        });
      });

    return () => {
      active = false;
    };
  }, []);

  return {
    ...state,
    refresh,
  };
}
