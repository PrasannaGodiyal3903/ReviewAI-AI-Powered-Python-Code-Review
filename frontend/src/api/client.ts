/** Shared typed API fetch helpers for ReviewAI. */

export const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

export interface HealthResponse {
  status: "ok" | "error";
  database: "connected" | "disconnected";
  detail?: string;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** Parse JSON response and normalize FastAPI HTTP/validation errors. */
export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init);

  let payload: unknown = null;
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    payload = await response.json();
  }

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    if (payload && typeof payload === "object" && "detail" in payload) {
      const detail = (payload as { detail: unknown }).detail;
      if (typeof detail === "string") {
        message = detail;
      } else if (Array.isArray(detail) && detail.length > 0) {
        const first = detail[0] as { msg?: string };
        if (first?.msg) message = first.msg;
      }
    }
    throw new ApiError(response.status, message);
  }

  return payload as T;
}

/** Query GET /api/health to verify FastAPI and PostgreSQL connectivity. */
export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE}/api/health`);
  return (await response.json()) as HealthResponse;
}
