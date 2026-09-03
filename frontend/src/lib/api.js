import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const API = `${BACKEND_URL}/api`;

// Auth rides on httpOnly cookies (access_token / refresh_token / session_token) — never localStorage.
export const http = axios.create({ baseURL: API, withCredentials: true });

// On expired access token, silently refresh via refresh_token cookie and retry once
const NO_REFRESH_PATHS = ["/auth/refresh", "/auth/login", "/auth/register", "/auth/logout", "/auth/google"];
http.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config;
    const skipRefresh = !original || NO_REFRESH_PATHS.some((p) => original.url?.includes(p));
    if (error.response?.status === 401 && !skipRefresh && !original._retry) {
      original._retry = true;
      try {
        await http.post("/auth/refresh");
        return http(original);
      } catch (refreshErr) {
        console.warn("Token refresh failed:", refreshErr?.response?.status || refreshErr.message);
      }
    }
    return Promise.reject(error);
  }
);

// FastAPI 422 validation returns an array of {msg,...} objects — map to string before rendering
export function formatApiErrorDetail(detail) {
  if (detail == null) return "Something went wrong. Please try again.";
  const friendly = (msg) => {
    if (typeof msg !== "string") return JSON.stringify(msg);
    if (msg.includes("at least 8 characters")) return "Password must be at least 8 characters";
    return msg.replace(/^Value error,\s*/i, "");
  };
  if (typeof detail === "string") return friendly(detail);
  if (Array.isArray(detail)) return detail.map((e) => friendly(e?.msg)).filter(Boolean).join(" ");
  if (detail && typeof detail.msg === "string") return friendly(detail.msg);
  return String(detail);
}

let rzpPromise = null;
export function loadRazorpay() {
  if (window.Razorpay) return Promise.resolve(window.Razorpay);
  if (!rzpPromise) {
    rzpPromise = new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = "https://checkout.razorpay.com/v1/checkout.js";
      s.onload = () => resolve(window.Razorpay);
      s.onerror = () => reject(new Error("Failed to load payment checkout"));
      document.body.appendChild(s);
    });
  }
  return rzpPromise;
}
