// Shared axios instance for all API calls. Base URL comes from VITE_API_URL
// (defaults to the same origin), and a static API key can be injected via
// VITE_API_KEY. Two interceptors handle JWT auth and session expiry.
import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';
const API_KEY = import.meta.env.VITE_API_KEY || '';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
    ...(API_KEY ? { Authorization: `Bearer ${API_KEY}` } : {}),
  },
});

// Request interceptor: attach the JWT stored in localStorage (snoc_token)
// as a Bearer token on every outgoing request.
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('snoc_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Response interceptor: on 401 (expired/invalid token) clear the session
// and reload the app so the user lands back on the login page.
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('snoc_token');
      localStorage.removeItem('snoc_user');
      window.location.reload();
    }
    console.error('API Error:', error.response?.data || error.message);
    return Promise.reject(error);
  }
);
