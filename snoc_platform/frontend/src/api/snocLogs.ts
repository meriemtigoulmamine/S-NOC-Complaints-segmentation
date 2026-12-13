// API service for SNOC operation audit logs (SNOC Logs page).
import { apiClient } from './client';
import type { SnocLogEntry } from '../types';

export const snocLogsApi = {
  // Fetch the full audit trail of AI/human/system actions on the platform.
  getAll: async (): Promise<SnocLogEntry[]> => {
    const response = await apiClient.get<SnocLogEntry[]>('/api/operations/logs');
    return response.data;
  },
};
