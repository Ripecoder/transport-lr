/// <reference types="vite/client" />
import axios, { AxiosError } from "axios";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

const api = axios.create({
  baseURL: API_BASE,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

api.interceptors.response.use(
  (res) => res,
  (error: AxiosError<{ detail?: string }>) => {
    const url = error.config?.url || "";
    const isPublicRequest = url.startsWith("/track/") || url.startsWith("/auth/login") || url === "/auth/me";
    if (error.response?.status === 401 && !isPublicRequest && typeof window !== "undefined") {
      window.location.assign("/login");
    }
    return Promise.reject(error);
  },
);

export default api;

export type { AxiosError };
