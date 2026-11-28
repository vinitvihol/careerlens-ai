import { getApiBaseUrl } from "@/lib/env";
import type { HealthCheckResponse } from "@/types/api";

export class ApiClientError extends Error {
  readonly statusCode: number | null;

  constructor(message: string, statusCode: number | null = null) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = statusCode;
  }
}

interface RequestOptions extends RequestInit {
  timeoutMs?: number;
}

/**
 * Reusable HTTP client for communicating with the FastAPI backend.
 */
export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const { timeoutMs = 5000, headers, ...fetchOptions } = options;
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${getApiBaseUrl()}${normalizedPath}`;

  try {
    const response = await fetch(url, {
      ...fetchOptions,
      headers: {
        Accept: "application/json",
        ...headers,
      },
      signal: controller.signal,
      cache: "no-store",
    });

    if (!response.ok) {
      let detail = `Backend returned HTTP ${response.status}`;
      try {
        const errorBody = (await response.json()) as { detail?: string };
        if (errorBody?.detail) {
          detail = errorBody.detail;
        }
      } catch {
        // Ignore non-JSON error responses and fall back to status text.
      }
      throw new ApiClientError(detail, response.status);
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiClientError("Backend health check timed out.");
    }
    throw new ApiClientError(
      error instanceof Error ? error.message : "Unable to reach backend API."
    );
  } finally {
    clearTimeout(timeoutId);
  }
}

/**
 * Calls the FastAPI GET /api/health endpoint to verify backend connectivity.
 */
export async function fetchBackendHealth(): Promise<HealthCheckResponse> {
  return apiRequest<HealthCheckResponse>("/api/health");
}
