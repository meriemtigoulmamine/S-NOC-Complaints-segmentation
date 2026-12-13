// API service for locking a POS account by its POS code.
import { apiClient } from './client';
import type { OperationResponse } from '../types';

export const lockApi = {
  // Lock the account identified by posCode via the backend lock endpoint.
  lock: async (posCode: string): Promise<OperationResponse> => {
    const response = await apiClient.post<OperationResponse>(`/api/accounts/${posCode}/lock/`);
    return response.data;
  },
};