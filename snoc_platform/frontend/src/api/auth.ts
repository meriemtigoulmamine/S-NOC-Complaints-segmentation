// API service for authentication: login and current-user lookup.
import { apiClient } from './client';

// Shape returned by POST /api/auth/login.
export interface LoginResponse {
  token: string;
  email: string;
  name: string;
  role: 'admin' | 'animateur';
}

// Shape returned by GET /api/auth/me (current session user).
export interface MeResponse {
  email: string;
  name: string;
  role: 'admin' | 'animateur';
}

export const authApi = {
  // Authenticate with email/password and receive a JWT.
  login: async (email: string, password: string): Promise<LoginResponse> => {
    const res = await apiClient.post<LoginResponse>('/api/auth/login', { email, password });
    return res.data;
  },

  // Resolve the user behind the current JWT.
  me: async (): Promise<MeResponse> => {
    const res = await apiClient.get<MeResponse>('/api/auth/me');
    return res.data;
  },
};
