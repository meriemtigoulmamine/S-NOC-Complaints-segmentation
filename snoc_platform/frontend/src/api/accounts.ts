// API service for SNOC account management: listing, creation, stats, lock/unlock.
import { apiClient } from './client';
import type { Account, AccountCreate, AccountStats, OperationResponse } from '../types';

export const accountsApi = {
  // Fetch all POS accounts.
  getAll: async (): Promise<Account[]> => {
    const response = await apiClient.get<Account[]>('/api/accounts/');
    return response.data;
  },

  // Fetch a single account by its 8-digit POS code.
  getByPosCode: async (posCode: string): Promise<Account> => {
    const response = await apiClient.get<Account>(`/api/accounts/${posCode}`);
    return response.data;
  },

  // Create a new POS account.
  create: async (data: AccountCreate): Promise<Account> => {
    const response = await apiClient.post<Account>('/api/accounts/', data);
    return response.data;
  },

  // Fetch aggregate account statistics (total / unlocked / locked).
  getStats: async (): Promise<AccountStats> => {
    const response = await apiClient.get<AccountStats>('/api/accounts/stats');
    return response.data;
  },

  // Lock an account by POS code.
  lock: async (posCode: string): Promise<OperationResponse> => {
    const response = await apiClient.post<OperationResponse>(`/api/accounts/${posCode}/lock`);
    return response.data;
  },

  // Unlock an account by POS code.
  unlock: async (posCode: string): Promise<OperationResponse> => {
    const response = await apiClient.post<OperationResponse>(`/api/accounts/${posCode}/unlock`);
    return response.data;
  },
};