export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...init,
      credentials: "same-origin",
      cache: "no-store",
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError(
      "Cannot reach the backend. Check that FastAPI is running on port 8000.",
      0,
    );
  }
  const body = await response.json().catch(() => null);
  // Chat provider errors carry useful, persisted guardrail analysis along with the 503 status.
  if (
    !response.ok &&
    !(path === "/chat" && body?.analysis && body?.request_id)
  ) {
    throw new ApiError(
      typeof body?.detail === "string"
        ? body.detail
        : "The request could not be completed. Check the backend connection.",
      response.status,
    );
  }
  return body as T;
}
