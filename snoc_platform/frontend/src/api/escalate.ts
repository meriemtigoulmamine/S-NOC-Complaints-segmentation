// API service for human escalation tickets: creating escalations from the
// AI pipeline, listing them, and assigning/resolving them (Escalations page).
import { apiClient } from './client';
import type { EscalationRequest, OperationResponse } from '../types';

// Shape of an escalation item returned by the backend list endpoint.
export interface EscalationItem {
  id: string;
  account_id: string | null;
  operation_type: string;
  details: Record<string, unknown> | null;
  performed_by: string | null;
  status: string;
  created_at: string;
  pos_code: string | null;
  reason: string | null;
  email_id: string | null;
}

export const escalateApi = {
  // Create a new escalation (used when automation cannot continue).
  create: async (data: EscalationRequest): Promise<OperationResponse> => {
    const response = await apiClient.post<OperationResponse>('/api/accounts/escalate/', data);
    return response.data;
  },
  // List escalations, optionally filtered by one or more statuses (only
  // sends the status query param when a non-empty list is provided).
  getList: async (status?: string[]): Promise<EscalationItem[]> => {
    const params = status?.length ? { status } : {};
    const response = await apiClient.get<EscalationItem[]>('/api/accounts/escalate/', { params });
    return response.data;
  },
  // Assign an escalation to the current user for review.
  assign: async (escalationId: string): Promise<{ success: boolean; message: string }> => {
    const response = await apiClient.post(`/api/accounts/escalate/${escalationId}/assign`);
    return response.data;
  },
  // Mark an escalation as resolved after human intervention.
  resolve: async (escalationId: string): Promise<{ success: boolean; message: string }> => {
    const response = await apiClient.post(`/api/accounts/escalate/${escalationId}/resolve`);
    return response.data;
  },
};