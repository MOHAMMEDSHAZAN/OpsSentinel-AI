const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function getStoredTokens() {
  return {
    accessToken: localStorage.getItem("opssentinel_access_token"),
    refreshToken: localStorage.getItem("opssentinel_refresh_token"),
  };
}

export function setStoredTokens(accessToken: string, refreshToken: string) {
  localStorage.setItem("opssentinel_access_token", accessToken);
  localStorage.setItem("opssentinel_refresh_token", refreshToken);
}

export function clearStoredTokens() {
  localStorage.removeItem("opssentinel_access_token");
  localStorage.removeItem("opssentinel_refresh_token");
  localStorage.removeItem("opssentinel_org_id");
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const { accessToken } = getStoredTokens();
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 204) {
    return undefined as T;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const message =
      typeof data?.detail === "string"
        ? data.detail
        : `Request failed with status ${res.status}`;
    throw new ApiError(res.status, message);
  }
  return data as T;
}
