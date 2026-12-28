/**
 * The frontend's single door to the FastAPI backend.
 *
 * Pages never call `fetch` with raw URLs themselves: they call typed functions from here.
 * If the backend address or a response shape changes, only this file changes.
 */

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

/** Mirrors `DbCheckResponse` in backend/app/schemas/db_check.py. */
export type DbCheck = {
  status: "ok";
  server_time: string; // ISO 8601 timestamp, e.g. "2026-12-28T12:23:05.056839Z"
  postgres_version: string;
  pgvector_enabled: boolean;
};

/** Error with the HTTP status, so pages can show a helpful message. */
export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number | null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function getJson<T>(path: string): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { cache: "no-store" });
  } catch {
    // Network failure: backend not running, wrong address, etc.
    throw new ApiError(`Cannot reach the backend at ${API_URL}`, null);
  }
  if (!response.ok) {
    throw new ApiError(`Backend returned ${response.status} for ${path}`, response.status);
  }
  return (await response.json()) as T;
}

export function getDbCheck(): Promise<DbCheck> {
  return getJson<DbCheck>("/api/db-check");
}
