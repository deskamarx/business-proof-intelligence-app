export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

/**
 * Optional backend origin for split deployments (e.g. static frontend on
 * GitHub Pages + API elsewhere). Empty means same-origin, which is what the
 * desktop, Android and local web builds use.
 *
 * The value can also be set at runtime from the connection screen so a static
 * Pages build can talk to a backend that the user runs or deploys later.
 */
const ENV_API_BASE = (import.meta.env.VITE_API_BASE || "").replace(/\/+$/, "");
const API_BASE_STORAGE_KEY = "bpi.apiBase";

function normalizeApiBase(value: string): string {
  const trimmed = value.trim().replace(/\/+$/, "");
  if (!trimmed) return "";
  const candidate = /^[a-z][a-z0-9+.-]*:\/\//i.test(trimmed) ? trimmed : `http://${trimmed}`;
  const parsed = new URL(candidate);
  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new Error("Use an http:// or https:// backend URL");
  }
  return `${parsed.origin}${parsed.pathname.replace(/\/+$/, "")}`;
}

function storedApiBase(): string {
  try {
    return normalizeApiBase(window.localStorage.getItem(API_BASE_STORAGE_KEY) || "");
  } catch {
    return "";
  }
}

let apiBase = storedApiBase() || ENV_API_BASE;

export function getApiBase(): string {
  return apiBase;
}

export function setApiBase(value: string): string {
  const normalized = normalizeApiBase(value) || ENV_API_BASE;
  apiBase = normalized;
  try {
    if (normalized) window.localStorage.setItem(API_BASE_STORAGE_KEY, normalized);
    else window.localStorage.removeItem(API_BASE_STORAGE_KEY);
  } catch {
    // Private browsing can deny storage; the in-memory value still works.
  }
  return apiBase;
}

export function apiUrl(path: string): string {
  if (/^https?:\/\//i.test(path)) return path;
  return `${apiBase}${path}`;
}

async function parse(response: Response): Promise<any> {
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    // Static hosts (e.g. GitHub Pages) return HTML 404 pages for /api/*.
    return null;
  }
}

async function request<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(apiUrl(path), {
      ...options,
      headers: {
        ...(options.body && !(options.body instanceof FormData) ? { "Content-Type": "application/json" } : {}),
        ...(options.headers || {}),
      },
    });
  } catch {
    throw new ApiError("Could not reach the backend. Is the local engine running?", 0);
  }
  const data = await parse(response);
  if (!response.ok) {
    let detail: unknown = data && typeof data === "object" && "detail" in data ? (data as any).detail : data;
    if (Array.isArray(detail)) {
      detail = detail.map((item: any) => item?.msg || JSON.stringify(item)).join("; ");
    }
    const text = typeof detail === "string" && detail.trim() && detail.length <= 400 ? detail : null;
    throw new ApiError(text || `Request failed (HTTP ${response.status})`, response.status);
  }
  return data as T;
}

export const api = {
  get: <T = any>(path: string) => request<T>(path),
  post: <T = any>(path: string, body?: any) =>
    request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) }),
  patch: <T = any>(path: string, body: any) =>
    request<T>(path, { method: "PATCH", body: JSON.stringify(body) }),
  put: <T = any>(path: string, body: any) =>
    request<T>(path, { method: "PUT", body: JSON.stringify(body) }),
  del: <T = any>(path: string) => request<T>(path, { method: "DELETE" }),
};

export function uploadArchive(
  file: File,
  onProgress: (percent: number) => void,
): Promise<any> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", apiUrl("/api/imports/upload"));
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onload = () => {
      let data: any = null;
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        data = xhr.responseText;
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data);
      else reject(new ApiError(data?.detail || `Upload failed (${xhr.status})`, xhr.status));
    };
    xhr.onerror = () => reject(new ApiError("Upload failed: network error", 0));
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

export function queryString(params: Record<string, any>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}
