const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

/**
 * Returns the configured FastAPI backend base URL without a trailing slash.
 */
export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  const baseUrl = configured && configured.length > 0 ? configured : DEFAULT_API_BASE_URL;
  return baseUrl.replace(/\/+$/, "");
}
