// API service for account unlock/lock operations on POS accounts.
import { apiClient } from './client';
import type { UnlockRequest, OperationResponse } from '../types';

export const unlockApi = {
  // Unlock the account referenced in the request body.
  unlock: async (data: UnlockRequest): Promise<OperationResponse> => {
    const response = await apiClient.post<OperationResponse>('/api/accounts/unlock/', data);
    return response.data;
  },

  // Lock the account identified by posCode (takes a code, not a body).
  lock: async (posCode: string): Promise<OperationResponse> => {
    const response = await apiClient.post<OperationResponse>(`/api/accounts/${posCode}/lock/`);
    return response.data;
  },
};