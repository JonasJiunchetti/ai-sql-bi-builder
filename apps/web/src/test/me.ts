import type { Me, Role } from '../features/auth/api.ts';

/** The signed-in user that page tests answer `GET /api/auth/me` with. */
export function me(role: Role = 'admin', extra: Partial<Me> = {}): Me {
  return {
    id: 1,
    email: `${role}@example.test`,
    name: `Test ${role}`,
    role,
    must_change_password: false,
    ...extra,
  };
}

/** The answer to `GET /api/auth/me` for that user, or null for any other URL. */
export function meResponse(url: string, role: Role = 'admin'): Response | null {
  return url === '/api/auth/me' ? Response.json(me(role)) : null;
}
