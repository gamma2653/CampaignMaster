import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

const AUTH_TOKEN_KEY = 'cm_auth_token';

export function getAuthToken(): string | null {
  return localStorage.getItem(AUTH_TOKEN_KEY);
}

export function setAuthToken(token: string): void {
  localStorage.setItem(AUTH_TOKEN_KEY, token);
}

export function clearAuthToken(): void {
  localStorage.removeItem(AUTH_TOKEN_KEY);
}

/**
 * The server's reason for a failed request, or the fallback. FastAPI's
 * "detail" is a text, or for a refused request body a list with the place and
 * the message of each problem.
 */
export async function errorDetail(
  response: Response,
  fallback: string,
): Promise<string> {
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    // No JSON body: the fallback is all there is to say.
  }
  if (!body || typeof body !== 'object' || !('detail' in body)) return fallback;
  const { detail } = body as { detail: unknown };
  if (typeof detail === 'string') return detail || fallback;
  if (!Array.isArray(detail)) return fallback;
  const problems = (detail as Array<{ loc?: unknown[]; msg?: string }>)
    .filter((problem) => problem?.msg)
    .map(({ loc, msg }) => {
      const place = (loc ?? []).filter((part) => part !== 'body').join('.');
      return place ? `${place}: ${msg}` : msg;
    });
  return problems.join('; ') || fallback;
}

export function useAuthenticatedImage(
  url: string | null | undefined,
): string | null {
  const [blobUrl, setBlobUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!url || !url.startsWith('/api/auth/uploads/')) {
      setBlobUrl(url ?? null);
      return;
    }

    let revoked = false;
    const token = getAuthToken();
    if (!token) {
      setBlobUrl(null);
      return;
    }

    fetch(url, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((res) => {
        if (!res.ok) throw new Error('Failed to fetch image');
        return res.blob();
      })
      .then((blob) => {
        if (!revoked) {
          setBlobUrl(URL.createObjectURL(blob));
        }
      })
      .catch(() => {
        if (!revoked) setBlobUrl(null);
      });

    return () => {
      revoked = true;
      if (blobUrl && blobUrl.startsWith('blob:')) {
        URL.revokeObjectURL(blobUrl);
      }
    };
  }, [url]);

  return blobUrl;
}

export interface UserResponse {
  username: string;
  email: string;
  full_name: string | null;
  proto_user_id: number;
  profile_picture: string | null;
}

interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserResponse;
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: {
      username: string;
      password: string;
    }): Promise<AuthResponse> => {
      const response = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });
      if (!response.ok)
        throw new Error(await errorDetail(response, 'Login failed'));
      return await response.json();
    },
    onSuccess: (data) => {
      queryClient.clear();
      setAuthToken(data.access_token);
    },
  });
}

export function useRegister() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: {
      username: string;
      email: string;
      password: string;
      full_name?: string;
    }): Promise<AuthResponse> => {
      const response = await fetch('/api/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      });
      if (!response.ok)
        throw new Error(await errorDetail(response, 'Registration failed'));
      return await response.json();
    },
    onSuccess: (data) => {
      queryClient.clear();
      setAuthToken(data.access_token);
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (): Promise<{ message: string }> => {
      const token = getAuthToken();
      const response = await fetch('/api/auth/logout', {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) throw new Error('Logout failed');
      return await response.json();
    },
    onSuccess: () => {
      clearAuthToken();
      queryClient.clear();
    },
  });
}

export function useCurrentUser() {
  return useQuery({
    queryKey: ['auth', 'me'],
    queryFn: async (): Promise<UserResponse> => {
      const token = getAuthToken();
      const response = await fetch('/api/auth/me', {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) throw new Error('Not authenticated');
      return await response.json();
    },
    enabled: !!getAuthToken(),
  });
}

export function useUpdateProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: {
      username?: string;
      email?: string;
      full_name?: string | null;
    }): Promise<UserResponse> => {
      const token = getAuthToken();
      const response = await fetch('/api/auth/profile', {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(data),
      });
      if (!response.ok)
        throw new Error(
          await errorDetail(response, 'Failed to update profile'),
        );
      return await response.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['auth', 'me'] });
    },
  });
}

export function useChangePassword() {
  return useMutation({
    mutationFn: async (data: {
      current_password: string;
      new_password: string;
    }): Promise<{ message: string }> => {
      const token = getAuthToken();
      const response = await fetch('/api/auth/password', {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(data),
      });
      if (!response.ok)
        throw new Error(
          await errorDetail(response, 'Failed to change password'),
        );
      return await response.json();
    },
  });
}

export function useUploadProfilePicture() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (
      file: File,
    ): Promise<{ profile_picture_url: string }> => {
      const token = getAuthToken();
      const formData = new FormData();
      formData.append('file', file);
      const response = await fetch('/api/auth/profile/picture', {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });
      if (!response.ok)
        throw new Error(
          await errorDetail(response, 'Failed to upload picture'),
        );
      return await response.json();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['auth', 'me'] });
    },
  });
}
