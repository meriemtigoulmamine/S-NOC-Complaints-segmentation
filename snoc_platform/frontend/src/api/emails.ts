// API service for inbound email requests (Email Requests page).
import { apiClient } from './client';
import type { EmailRequestItem } from '../types';

export const emailsApi = {
  // Fetch all emails ingested by the AI pipeline.
  getAll: async (): Promise<EmailRequestItem[]> => {
    const response = await apiClient.get<EmailRequestItem[]>('/api/emails/');
    return response.data;
  },
};
