// API service for the LangGraph workflow logs: paginated listing, available
// node names, workflow IDs, per-workflow path reconstruction, export URL
// generation and clearing logs (System Logs page).
import { apiClient } from './client';
import type { WorkflowLogEntry, PaginatedResponse } from '../types';

// Server-side filters/pagination accepted by the workflow logs list endpoint.
export interface LogsListParams {
  limit?: number;
  offset?: number;
  status?: string;
  node?: string;
  search?: string;
  workflow_id?: string;
  start_date?: string;
  end_date?: string;
  sort_by?: string;
  sort_order?: 'asc' | 'desc';
}

// Summary entry returned by the workflow-IDs endpoint (used for search
// dropdowns when inspecting a specific workflow run).
export interface WorkflowIdEntry {
  workflow_id: string;
  email_id: string;
  timestamp: string;
  status: string;
}

// Full reconstruction of one workflow execution: the ordered node path and
// the output of every node along that path.
export interface WorkflowPathResponse {
  workflow_id: string;
  path: string[];
  outputs: {
    node: string;
    status: string;
    duration_ms?: number;
    action: string;
    message: string;
    timestamp: string;
  }[];
}

export const logsApi = {
  // Fetch a paginated, filterable page of workflow log entries.
  list: async (params?: LogsListParams): Promise<PaginatedResponse<WorkflowLogEntry>> => {
    const response = await apiClient.get<PaginatedResponse<WorkflowLogEntry>>('/api/logs/workflow', { params });
    return response.data;
  },

  // All distinct node names present in the logs (for the node filter).
  nodes: async (): Promise<string[]> => {
    const response = await apiClient.get<string[]>('/api/logs/workflow/nodes');
    return response.data;
  },

  // List workflow runs, optionally narrowed by status or a search string.
  workflowIds: async (params?: { limit?: number; status?: string; search?: string }): Promise<WorkflowIdEntry[]> => {
    const response = await apiClient.get<WorkflowIdEntry[]>('/api/logs/workflow/ids', { params });
    return response.data;
  },

  // Reconstruct the ordered node path of a single workflow execution.
  workflowPath: async (workflowId: string): Promise<WorkflowPathResponse> => {
    const response = await apiClient.get<WorkflowPathResponse>(`/api/logs/workflow/path/${workflowId}`);
    return response.data;
  },

  // Build the direct download URL for exporting logs as JSON or CSV.
  // Returns a URL string (not an axios call) so the browser can navigate
  // to it and stream the export file.
  exportUrl: (format: 'json' | 'csv' = 'json', params?: LogsListParams): string => {
    const base = apiClient.defaults.baseURL || '';
    const query = new URLSearchParams();
    query.set('format', format);
    if (params?.status) query.set('status', params.status);
    if (params?.node) query.set('node', params.node);
    if (params?.search) query.set('search', params.search);
    if (params?.start_date) query.set('start_date', params.start_date);
    if (params?.end_date) query.set('end_date', params.end_date);
    return `${base}/api/logs/workflow/export?${query.toString()}`;
  },

  // Delete all workflow logs (destructive, no confirmation at API level).
  clear: async (): Promise<void> => {
    await apiClient.delete('/api/logs/workflow');
  },
};
