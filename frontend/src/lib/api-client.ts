import { getApiBaseUrl } from "@/lib/env";
import type { HealthCheckResponse } from "@/types/api";
import type {
  AuthTokenResponse,
  LoginPayload,
  RegisterPayload,
  UserPublic,
} from "@/types/auth";
import type {
  JobListResponse,
  JobPublicResponse,
  JobQueryParams,
} from "@/types/jobs";
import type {
  MatchDetailResponse,
  MatchingEngineVersion,
  MatchingHealthResponse,
  MatchListResponse,
  MatchQueryParams,
} from "@/types/matching";
import type {
  ResumeAnalysisResponse,
  ResumeDetailResponse,
  ResumeListResponse,
} from "@/types/resumes";

export const MAX_RESUME_FILE_SIZE_BYTES = 5 * 1024 * 1024;

export type ApiErrorKind = "http" | "network" | "timeout";

export class ApiClientError extends Error {
  readonly statusCode: number | null;
  readonly kind: ApiErrorKind;

  constructor(
    message: string,
    statusCode: number | null = null,
    kind: ApiErrorKind = statusCode !== null ? "http" : "network"
  ) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = statusCode;
    this.kind = kind;
  }
}

interface RequestOptions extends RequestInit {
  timeoutMs?: number;
  token?: string | null;
}

/**
 * Reusable HTTP client for communicating with the FastAPI backend.
 */
export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const {
    timeoutMs = 8000,
    headers,
    signal: externalSignal,
    token,
    ...fetchOptions
  } = options;
  const controller = new AbortController();
  let timedOut = false;

  const onExternalAbort = () => {
    controller.abort();
  };

  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }

  const timeoutId = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${getApiBaseUrl()}${normalizedPath}`;

  const mergedHeaders = new Headers(headers);
  if (!mergedHeaders.has("Accept")) {
    mergedHeaders.set("Accept", "application/json");
  }
  if (token) {
    mergedHeaders.set("Authorization", `Bearer ${token}`);
  }

  try {
    const response = await fetch(url, {
      ...fetchOptions,
      headers: mergedHeaders,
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
      throw new ApiClientError(detail, response.status, "http");
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }
    if (externalSignal?.aborted) {
      throw error;
    }
    if (timedOut || (error instanceof DOMException && error.name === "AbortError")) {
      throw new ApiClientError(
        "Request timed out while contacting the backend API.",
        null,
        "timeout"
      );
    }
    throw new ApiClientError(
      error instanceof Error ? error.message : "Unable to reach backend API.",
      null,
      "network"
    );
  } finally {
    clearTimeout(timeoutId);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onExternalAbort);
    }
  }
}

/**
 * Calls the FastAPI GET /api/health endpoint to verify backend connectivity.
 */
export async function fetchBackendHealth(): Promise<HealthCheckResponse> {
  return apiRequest<HealthCheckResponse>("/api/health", { timeoutMs: 5000 });
}

/**
 * Builds a URL query string for GET /api/jobs from structured filter parameters.
 */
export function buildJobsQueryString(params: JobQueryParams): string {
  const search = new URLSearchParams();

  const stringFields: Array<[keyof JobQueryParams, string | undefined]> = [
    ["q", params.q],
    ["title", params.title],
    ["company", params.company],
    ["location", params.location],
    ["experience_level", params.experience_level],
    ["employment_type", params.employment_type],
    ["sort_by", params.sort_by],
    ["sort_order", params.sort_order],
  ];

  for (const [key, rawValue] of stringFields) {
    const trimmed = rawValue?.trim();
    if (trimmed) {
      search.set(key, trimmed);
    }
  }

  if (params.skills && params.skills.length > 0) {
    const cleanedSkills = params.skills
      .map((skill) => skill.trim())
      .filter((skill) => skill.length > 0);
    if (cleanedSkills.length > 0) {
      search.set("skills", cleanedSkills.join(","));
    }
  }

  if (typeof params.limit === "number" && Number.isFinite(params.limit)) {
    search.set("limit", String(params.limit));
  }
  if (typeof params.offset === "number" && Number.isFinite(params.offset)) {
    search.set("offset", String(params.offset));
  }

  return search.toString();
}

/**
 * Fetches paginated and filtered job listings from GET /api/jobs.
 */
export async function fetchJobs(
  params: JobQueryParams = {},
  options?: { signal?: AbortSignal }
): Promise<JobListResponse> {
  const qs = buildJobsQueryString(params);
  const path = qs ? `/api/jobs?${qs}` : "/api/jobs";
  return apiRequest<JobListResponse>(path, {
    signal: options?.signal,
    timeoutMs: 10000,
  });
}

/**
 * Fetches a single job listing by UUID from GET /api/jobs/{job_id}.
 */
export async function fetchJobById(
  jobId: string,
  options?: { signal?: AbortSignal }
): Promise<JobPublicResponse> {
  return apiRequest<JobPublicResponse>(`/api/jobs/${encodeURIComponent(jobId)}`, {
    signal: options?.signal,
    timeoutMs: 10000,
  });
}

/**
 * Authenticates an existing user via POST /api/auth/login.
 */
export async function loginUser(payload: LoginPayload): Promise<AuthTokenResponse> {
  return apiRequest<AuthTokenResponse>("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    timeoutMs: 10000,
  });
}

/**
 * Registers a new user account via POST /api/auth/register.
 */
export async function registerUser(
  payload: RegisterPayload
): Promise<AuthTokenResponse> {
  return apiRequest<AuthTokenResponse>("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    timeoutMs: 10000,
  });
}

/**
 * Validates the current Bearer access token and retrieves the user profile.
 */
export async function fetchCurrentUser(
  token: string,
  options?: { signal?: AbortSignal }
): Promise<UserPublic> {
  return apiRequest<UserPublic>("/api/auth/me", {
    token,
    signal: options?.signal,
    timeoutMs: 8000,
  });
}

export interface UploadResumeOptions {
  onUploadProgress?: (percent: number) => void;
  onStageChange?: (stage: "uploading" | "processing") => void;
  signal?: AbortSignal;
  timeoutMs?: number;
}

/**
 * Uploads a PDF resume using XMLHttpRequest so callers receive real byte-level
 * upload progress before the backend performs PyMuPDF extraction & analysis.
 */
export function uploadResumeFile(
  file: File,
  token: string,
  options: UploadResumeOptions = {}
): Promise<ResumeDetailResponse> {
  const {
    onUploadProgress,
    onStageChange,
    signal: externalSignal,
    timeoutMs = 60000,
  } = options;

  return new Promise<ResumeDetailResponse>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const url = `${getApiBaseUrl()}/api/resumes/upload`;
    let settled = false;

    const cleanup = () => {
      if (externalSignal) {
        externalSignal.removeEventListener("abort", handleAbort);
      }
    };

    const handleAbort = () => {
      if (settled) return;
      settled = true;
      xhr.abort();
      cleanup();
      reject(new DOMException("Upload aborted.", "AbortError"));
    };

    if (externalSignal) {
      if (externalSignal.aborted) {
        handleAbort();
        return;
      }
      externalSignal.addEventListener("abort", handleAbort, { once: true });
    }

    xhr.open("POST", url, true);
    xhr.timeout = timeoutMs;
    xhr.setRequestHeader("Accept", "application/json");
    xhr.setRequestHeader("Authorization", `Bearer ${token}`);

    onStageChange?.("uploading");

    xhr.upload.onprogress = (event: ProgressEvent) => {
      if (event.lengthComputable && event.total > 0) {
        const percent = Math.min(100, Math.round((event.loaded / event.total) * 100));
        onUploadProgress?.(percent);
      }
    };

    xhr.upload.onload = () => {
      onUploadProgress?.(100);
      onStageChange?.("processing");
    };

    xhr.onload = () => {
      if (settled) return;
      settled = true;
      cleanup();

      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          const parsed = JSON.parse(xhr.responseText) as ResumeDetailResponse;
          resolve(parsed);
        } catch {
          reject(
            new ApiClientError("Received invalid JSON from server.", xhr.status, "http")
          );
        }
        return;
      }

      let detail = `Backend returned HTTP ${xhr.status}`;
      try {
        const errorBody = JSON.parse(xhr.responseText) as { detail?: string };
        if (errorBody?.detail) {
          detail = errorBody.detail;
        }
      } catch {
        // Ignore non-JSON error body
      }
      reject(new ApiClientError(detail, xhr.status, "http"));
    };

    xhr.onerror = () => {
      if (settled) return;
      settled = true;
      cleanup();
      reject(new ApiClientError("Unable to reach backend API during upload.", null, "network"));
    };

    xhr.ontimeout = () => {
      if (settled) return;
      settled = true;
      cleanup();
      reject(
        new ApiClientError(
          "Resume upload and extraction timed out.",
          null,
          "timeout"
        )
      );
    };

    const formData = new FormData();
    formData.append("file", file);
    xhr.send(formData);
  });
}

/**
 * Lists all resumes owned by the authenticated user via GET /api/resumes.
 */
export async function fetchResumes(
  token: string,
  options?: { signal?: AbortSignal }
): Promise<ResumeListResponse> {
  return apiRequest<ResumeListResponse>("/api/resumes", {
    token,
    signal: options?.signal,
    timeoutMs: 10000,
  });
}

/**
 * Fetches full details (including extracted_text) for an owned resume.
 */
export async function fetchResumeById(
  resumeId: string,
  token: string,
  options?: { signal?: AbortSignal }
): Promise<ResumeDetailResponse> {
  return apiRequest<ResumeDetailResponse>(
    `/api/resumes/${encodeURIComponent(resumeId)}`,
    {
      token,
      signal: options?.signal,
      timeoutMs: 10000,
    }
  );
}

/**
 * Fetches structured analysis for an owned resume via GET /api/resumes/{id}/analysis.
 */
export async function fetchResumeAnalysis(
  resumeId: string,
  token: string,
  options?: { signal?: AbortSignal }
): Promise<ResumeAnalysisResponse> {
  return apiRequest<ResumeAnalysisResponse>(
    `/api/resumes/${encodeURIComponent(resumeId)}/analysis`,
    {
      token,
      signal: options?.signal,
      timeoutMs: 10000,
    }
  );
}

/**
 * Deletes an owned resume and its stored PDF file via DELETE /api/resumes/{id}.
 */
export async function deleteResumeById(
  resumeId: string,
  token: string
): Promise<void> {
  return apiRequest<void>(`/api/resumes/${encodeURIComponent(resumeId)}`, {
    method: "DELETE",
    token,
    timeoutMs: 10000,
  });
}

/**
 * Fetches matching engine readiness telemetry from GET /api/matching/health.
 */
export async function fetchMatchingHealth(options?: {
  engineVersion?: MatchingEngineVersion;
  signal?: AbortSignal;
}): Promise<MatchingHealthResponse> {
  const path = options?.engineVersion
    ? `/api/matching/health?engine_version=${encodeURIComponent(options.engineVersion)}`
    : "/api/matching/health";
  return apiRequest<MatchingHealthResponse>(path, {
    signal: options?.signal,
    timeoutMs: 8000,
  });
}

/**
 * Builds a URL query string for GET /api/matches.
 */
export function buildMatchesQueryString(params: MatchQueryParams): string {
  const search = new URLSearchParams();
  search.set("resume_id", params.resume_id);

  const stringFields: Array<[keyof MatchQueryParams, string | undefined]> = [
    ["q", params.q],
    ["location", params.location],
    ["employment_type", params.employment_type],
    ["experience_level", params.experience_level],
  ];

  for (const [key, rawValue] of stringFields) {
    const trimmed = rawValue?.trim();
    if (trimmed) {
      search.set(key, trimmed);
    }
  }

  if (typeof params.min_score === "number" && Number.isFinite(params.min_score)) {
    search.set("min_score", String(params.min_score));
  }
  if (typeof params.limit === "number" && Number.isFinite(params.limit)) {
    search.set("limit", String(params.limit));
  }
  if (typeof params.offset === "number" && Number.isFinite(params.offset)) {
    search.set("offset", String(params.offset));
  }
  if (typeof params.include_semantic === "boolean") {
    search.set("include_semantic", String(params.include_semantic));
  }
  if (params.engine_version === "jm1" || params.engine_version === "jm3") {
    search.set("engine_version", params.engine_version);
  }

  return search.toString();
}

/**
 * Fetches ranked hybrid job matches for an owned resume via GET /api/matches.
 * Uses a 120s timeout so initial CPU JM-3 catalog + MiniLM lazy loading
 * completes reliably without false client timeouts.
 */
export async function fetchMatches(
  params: MatchQueryParams,
  token: string,
  options?: { signal?: AbortSignal }
): Promise<MatchListResponse> {
  const qs = buildMatchesQueryString(params);
  return apiRequest<MatchListResponse>(`/api/matches?${qs}`, {
    token,
    signal: options?.signal,
    timeoutMs: 120000,
  });
}

/**
 * Fetches detailed hybrid match breakdown for one job and one owned resume
 * via GET /api/matches/{job_id}.
 */
export async function fetchMatchDetail(
  jobId: string,
  resumeId: string,
  token: string,
  options?: {
    includeSemantic?: boolean;
    engineVersion?: MatchingEngineVersion;
    signal?: AbortSignal;
  }
): Promise<MatchDetailResponse> {
  const search = new URLSearchParams();
  search.set("resume_id", resumeId);
  if (typeof options?.includeSemantic === "boolean") {
    search.set("include_semantic", String(options.includeSemantic));
  }
  if (options?.engineVersion === "jm1" || options?.engineVersion === "jm3") {
    search.set("engine_version", options.engineVersion);
  }
  return apiRequest<MatchDetailResponse>(
    `/api/matches/${encodeURIComponent(jobId)}?${search.toString()}`,
    {
      token,
      signal: options?.signal,
      timeoutMs: 90000,
    }
  );
}
