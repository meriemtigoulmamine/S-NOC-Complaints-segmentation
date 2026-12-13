// API service for operation audit data (recent executions, counts by type,
// and per-account history) used by the dashboard and account pages.
import { apiClient } from './client';
import type { OperationLog, OperationTypeCount } from '../types';

export const operationsApi = {
  // Most recent operations across all accounts (Recent Activity card).
  getRecent: async (): Promise<OperationLog[]> => {
    const response = await apiClient.get<OperationLog[]>('/api/operations/recent');
    return response.data;
  },

  // Operation counts grouped by operation type (bar chart).
  getByType: async (): Promise<OperationTypeCount[]> => {
    const response = await apiClient.get<OperationTypeCount[]>('/api/operations/by-type');
    return response.data;
  },

  // Full operation history for one account, keyed by POS code.
  getForAccount: async (posCode: string): Promise<OperationLog[]> => {
    const response = await apiClient.get<OperationLog[]>(`/api/operations/${posCode}`);
    return response.data;
  },
};
