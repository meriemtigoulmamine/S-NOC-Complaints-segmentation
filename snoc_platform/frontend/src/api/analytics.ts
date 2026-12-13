// API service for the Analytics page: aggregated metrics, regional breakdown,
// escalation analysis, AI-vs-human comparison, top POS, and hourly volume.
import { apiClient } from './client';
import type {
  AnalyticsData, RegionalData, EscalationAnalytics,
  SuccessFailureData, AiVsHumanData, TopPosData, EmailAnalytics,
  HourlyVolumeData
} from '../types';

export const analyticsApi = {
  // Main analytics snapshot; timeRange is one of 'day'|'week'|'month'|'year'.
  get: async (timeRange: string = 'month', year: number = 2026): Promise<AnalyticsData> => {
    const response = await apiClient.get<AnalyticsData>('/api/analytics/', {
      params: { time_range: timeRange, year },
    });
    return response.data;
  },

  // Per-region success/failure totals.
  getRegional: async (): Promise<RegionalData[]> => {
    const response = await apiClient.get<RegionalData[]>('/api/analytics/regional');
    return response.data;
  },

  // Escalation trend, reasons, resolution stats.
  getEscalations: async (): Promise<EscalationAnalytics> => {
    const response = await apiClient.get<EscalationAnalytics>('/api/analytics/escalations');
    return response.data;
  },

  // Success/failure/escalation counts per operation type.
  getSuccessFailure: async (): Promise<SuccessFailureData[]> => {
    const response = await apiClient.get<SuccessFailureData[]>('/api/analytics/success-failure');
    return response.data;
  },

  // AI vs human resolution comparison.
  getAiVsHuman: async (): Promise<AiVsHumanData> => {
    const response = await apiClient.get<AiVsHumanData>('/api/analytics/ai-vs-human');
    return response.data;
  },

  // Ranking of the most complaint-heavy POS terminals.
  getTopPos: async (): Promise<TopPosData[]> => {
    const response = await apiClient.get<TopPosData[]>('/api/analytics/top-pos');
    return response.data;
  },

  // Email volume and request-type distribution.
  getEmails: async (): Promise<EmailAnalytics> => {
    const response = await apiClient.get<EmailAnalytics>('/api/analytics/emails');
    return response.data;
  },

  // Email volume by period bucket (e.g. per hour for 'day').
  getHourlyVolume: async (period: string = 'day'): Promise<HourlyVolumeData> => {
    const response = await apiClient.get<HourlyVolumeData>('/api/analytics/hourly-volume', {
      params: { period },
    });
    return response.data;
  },
};
