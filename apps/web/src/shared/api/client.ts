/** Minimal JSON client. The SPA only calls relative /api URLs (same origin, docs/foundations.md §7). */
export class ApiError extends Error {
  readonly status: number;
  /** Stable identifier from the error body, when the API sent one. */
  readonly code: string | undefined;

  constructor(status: number, message: string, code?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

interface ErrorBody {
  detail?: { code: string; message: string } | { loc: (string | number)[]; msg: string }[];
}

async function toApiError(response: Response): Promise<ApiError> {
  const { status } = response;
  const body = (await response.json().catch(() => null)) as ErrorBody | null;
  const detail = body?.detail;
  if (Array.isArray(detail)) {
    const problems = detail.map((e) => `${String(e.loc.at(-1))}: ${e.msg}`);
    return new ApiError(status, `Check the form. ${problems.join('; ')}`, 'validation');
  }
  if (detail && typeof detail === 'object') {
    return new ApiError(status, detail.message, detail.code);
  }
  return new ApiError(status, `The server could not complete the request (${status}).`);
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...init,
      headers: { Accept: 'application/json', ...init?.headers },
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw new ApiError(0, 'The server did not answer. Check that the app is running.');
  }
  if (!response.ok) throw await toApiError(response);
  return response;
}

export async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
  return (await (await request(path, init)).json()) as T;
}

export async function postJson<T>(path: string, body?: unknown, init?: RequestInit): Promise<T> {
  const response = await request(path, {
    ...init,
    method: 'POST',
    ...(body === undefined
      ? {}
      : { body: JSON.stringify(body), headers: { 'Content-Type': 'application/json' } }),
  });
  return (await response.json()) as T;
}

export async function deleteResource(path: string): Promise<void> {
  await request(path, { method: 'DELETE' });
}
