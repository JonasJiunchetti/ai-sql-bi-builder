import { ApiError, getJson, postJson, postNoContent } from '../../shared/api/client.ts';

export type Role = 'viewer' | 'builder' | 'admin';

export interface Me {
  id: number;
  email: string;
  name: string;
  role: Role;
  /** A temporary password: the user must choose a new one before anything else. */
  must_change_password: boolean;
}

/** Limits from foundations Part B ("Password hashing"); the api checks them too. */
export const PASSWORD_MIN = 12;
export const PASSWORD_MAX = 128;

/** The signed-in user, or null when nobody is signed in. */
export async function getMe(): Promise<Me | null> {
  try {
    return await getJson<Me>('/auth/me');
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

export const signIn = (email: string, password: string) =>
  postJson<Me>('/auth/login', { email, password });

export const signOut = () => postNoContent('/auth/logout');

export const changePassword = (currentPassword: string, newPassword: string) =>
  postNoContent('/auth/password', {
    current_password: currentPassword,
    new_password: newPassword,
  });
