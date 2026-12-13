// API service for the Dashboard page: KPIs, workflow health, email trends,
// operations breakdown, recent activity, insights, system status, notifications.
import { apiClient } from './client';
import type { KpiData, WorkflowHealthItem, WorkflowStage, EmailTrendItem, HourlyTrendItem, OperationTypeCount, OperationLog, InsightItem, DashboardData, SystemStatus, Notification } from '../types';

export const dashboardApi = {
  // Top-line daily metrics (emails, success rate, operations, escalations).
  getKpis: async (): Promise<KpiData> => {
    const response = await apiClient.get<KpiData>('/api/dashboard/kpis');
    return response.data;
  },

  // Success rate per workflow stage (donut chart data).
  getWorkflowHealth: async (): Promise<WorkflowHealthItem[]> => {
    const response = await apiClient.get<WorkflowHealthItem[]>('/api/dashboard/workflow-health');
    return response.data;
  },

  // Percentage of emails passing each workflow stage.
  getWorkflowTimeline: async (): Promise<WorkflowStage[]> => {
    const response = await apiClient.get<WorkflowStage[]>('/api/dashboard/workflow-timeline');
    return response.data;
  },

  // Emails received per day (line chart data).
  getEmailTrend: async (): Promise<EmailTrendItem[]> => {
    const response = await apiClient.get<EmailTrendItem[]>('/api/dashboard/email-trend');
    return response.data;
  },

  // Emails received per hour (hourly distribution).
  getEmailTrendHourly: async (): Promise<HourlyTrendItem[]> => {
    const response = await apiClient.get<HourlyTrendItem[]>('/api/dashboard/email-trend-hourly');
    return response.data;
  },

  // Operations grouped by request type.
  getOperationsByType: async (): Promise<OperationTypeCount[]> => {
    const response = await apiClient.get<OperationTypeCount[]>('/api/dashboard/operations-by-type');
    return response.data;
  },

  // Operations grouped by region.
  getOperationsByRegion: async (): Promise<OperationTypeCount[]> => {
    const response = await apiClient.get<OperationTypeCount[]>('/api/dashboard/operations-by-region');
    return response.data;
  },

  // Latest executed operations for the activity table.
  getRecentActivity: async (): Promise<OperationLog[]> => {
    const response = await apiClient.get<OperationLog[]>('/api/dashboard/recent-activity');
    return response.data;
  },

  // AI-generated insight items.
  getInsights: async (): Promise<InsightItem[]> => {
    const response = await apiClient.get<InsightItem[]>('/api/dashboard/insights');
    return response.data;
  },

  // One-shot payload of the whole dashboard (kpis + charts + activity).
  getFull: async (): Promise<DashboardData> => {
    const response = await apiClient.get<DashboardData>('/api/dashboard/full');
    return response.data;
  },

  // Health of backend, database, agent, and ingestion components.
  getSystemStatus: async (): Promise<SystemStatus> => {
    const response = await apiClient.get<SystemStatus>('/api/dashboard/system-status');
    return response.data;
  },

  // Notification list for the top bar.
  getNotifications: async (): Promise<Notification[]> => {
    const response = await apiClient.get<Notification[]>('/api/dashboard/notifications');
    return response.data;
  },

  // Mark one or more notifications (or all, when no ids are passed) as read.
  markNotificationsRead: async (notificationIds?: string[]): Promise<{ success: boolean }> => {
    const response = await apiClient.post<{ success: boolean }>('/api/dashboard/notifications/mark-read', {
      notification_ids: notificationIds,
    });
    return response.data;
  },

  // Programmatically create a dashboard notification.
  createNotification: async (notification: {
    title: string;
    message: string;
    type?: string;
    severity?: string;
    operation_id?: string;
  }): Promise<Notification> => {
    const response = await apiClient.post<Notification>('/api/dashboard/notifications', notification);
    return response.data;
  },
};
