// API service for VPN creation operations on POS accounts.
import { apiClient } from './client';
import type { VPNRequest, OperationResponse } from '../types';

export const vpnApi = {
  // Provision VPN access for the account described in the request body.
  create: async (data: VPNRequest): Promise<OperationResponse> => {
    const response = await apiClient.post<OperationResponse>('/api/accounts/vpn/', data);
    return response.data;
  },
};