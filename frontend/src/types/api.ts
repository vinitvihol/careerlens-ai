export interface HealthCheckResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  database: string;
}

export type ConnectionStatus = "loading" | "connected" | "disconnected";

export interface BackendHealthState {
  status: ConnectionStatus;
  data: HealthCheckResponse | null;
  error: string | null;
  lastCheckedAt: string | null;
}
