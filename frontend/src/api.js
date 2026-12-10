export const API = (import.meta.env.VITE_API_BASE_URL || import.meta.env.VITE_API_URL || "http://localhost:5000").replace(/\/$/, "");

export function getToken() {
  return localStorage.getItem("educheck_token") || "";
}

export async function api(path, { method = "GET", body, form } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload;
  if (form) {
    payload = form;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const response = await fetch(`${API}${path}`, { method, headers, body: payload });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || "Something went wrong.");
  }
  return data;
}

export function fileUrl(name) {
  if (!name) return "";
  return `${API}/api/files/${encodeURIComponent(name)}?token=${encodeURIComponent(getToken())}`;
}

export function formatDate(value) {
  if (!value) return "";
  const date = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export function homeFor(role) {
  if (role === "teacher") return "/teacher";
  if (role === "parent") return "/parent";
  return "/student";
}

export function statusMeta(status) {
  if (status === "approved") return { label: "Approved", tone: "ok" };
  if (status === "evaluated") return { label: "Awaiting approval", tone: "wait" };
  if (status === "submitted") return { label: "Submitted", tone: "info" };
  if (status === "missing") return { label: "Not submitted", tone: "ink" };
  return { label: "Assigned", tone: "ink" };
}
