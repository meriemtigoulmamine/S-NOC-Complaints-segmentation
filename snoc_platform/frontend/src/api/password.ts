// API service for password reset operations on POS accounts.
import { apiClient } from './client';
import type { PasswordResetRequest, OperationResponse } from '../types';

export const passwordApi = {
  // Reset the password of the account referenced in the request body.
  reset: async (data: PasswordResetRequest): Promise<OperationResponse> => {
    const response = await apiClient.post<OperationResponse>('/api/accounts/password/', data);
    return response.data;
  },
};