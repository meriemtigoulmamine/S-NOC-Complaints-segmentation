// API service for the Settings page: profile, password, email pipeline
// configuration, preferences, and security (API key, 2FA, session timeout).
import { apiClient } from './client';

// Current user profile shown at the top of the Settings page.
interface Profile {
  username: string;
  email: string;
  role: string;
}

// Email ingestion pipeline configuration (Gmail credentials, SMTP, polling).
interface EmailConfig {
  gmail_email: string;
  gmail_app_password: string;
  smtp_host: string;
  smtp_port: number;
  mail_from: string;
  poll_interval: number;
}

// Automation preferences (logging verbosity, reply limit, LLM provider).
interface Preferences {
  log_level: string;
  max_replies_per_thread: number;
  llm_provider: string;
  theme: string;
}

// Security-related settings of the platform.
interface SecurityInfo {
  api_key: string;
  two_factor_enabled: boolean;
  session_timeout_minutes: number;
}

// Generic envelope used by the update endpoints of this module.
interface ApiResponse<T> {
  success: boolean;
  message?: string;
  profile?: T;
  email_config?: T;
  preferences?: T;
  api_key?: string;
}

export const settingsApi = {
  // ── Profile ──
  getProfile: async (): Promise<Profile> => {
    const response = await apiClient.get<Profile>('/api/settings/profile');
    return response.data;
  },

  // Update the logged-in user's profile fields (username/email).
  updateProfile: async (data: { username?: string; email?: string }): Promise<ApiResponse<Profile>> => {
    const response = await apiClient.put<ApiResponse<Profile>>('/api/settings/profile', data);
    return response.data;
  },

  // Change the current password (requires the current password to confirm).
  changePassword: async (data: { current_password: string; new_password: string; confirm_password: string }): Promise<{ success: boolean; message: string }> => {
    const response = await apiClient.put<{ success: boolean; message: string }>('/api/settings/password', data);
    return response.data;
  },

  // ── Email pipeline configuration ──
  getEmailConfig: async (): Promise<EmailConfig> => {
    const response = await apiClient.get<EmailConfig>('/api/settings/email-config');
    return response.data;
  },

  // Update parts of the email pipeline configuration.
  updateEmailConfig: async (data: Partial<EmailConfig>): Promise<ApiResponse<EmailConfig>> => {
    const response = await apiClient.put<ApiResponse<EmailConfig>>('/api/settings/email-config', data);
    return response.data;
  },

  // ── Preferences ──
  getPreferences: async (): Promise<Preferences> => {
    const response = await apiClient.get<Preferences>('/api/settings/preferences');
    return response.data;
  },

  // Update parts of the automation preferences.
  updatePreferences: async (data: Partial<Preferences>): Promise<ApiResponse<Preferences>> => {
    const response = await apiClient.put<ApiResponse<Preferences>>('/api/settings/preferences', data);
    return response.data;
  },

  // ── Security ──
  getSecurity: async (): Promise<SecurityInfo> => {
    const response = await apiClient.get<SecurityInfo>('/api/settings/security');
    return response.data;
  },

  // Generate a new API key, invalidating the previous one.
  regenerateApiKey: async (): Promise<{ success: boolean; api_key: string }> => {
    const response = await apiClient.post<{ success: boolean; api_key: string }>('/api/settings/security/regenerate-key');
    return response.data;
  },
};