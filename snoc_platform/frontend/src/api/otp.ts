// API service for OTP update operations on POS accounts.
import { apiClient } from './client';
import type { OTPRequest, OperationResponse } from '../types';

export const otpApi = {
  // Update the OTP number of the account referenced in the request body.
  update: async (data: OTPRequest): Promise<OperationResponse> => {
    const response = await apiClient.post<OperationResponse>('/api/accounts/otp/', data);
    return response.data;
  },
};