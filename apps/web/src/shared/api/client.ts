/** Minimal JSON client. The SPA only calls relative /api URLs (same origin, docs/foundations.md §7). */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: { Accept: 'application/json', ...init?.headers },
  });
  if (!response.ok) {
    throw new ApiError(response.status, `GET /api${path} failed with ${response.status}`);
  }
  return (await response.json()) as T;
}
