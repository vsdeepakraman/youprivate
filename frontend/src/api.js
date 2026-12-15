const API_BASE = import.meta.env.VITE_API_BASE || "";

const TOKEN_KEYS = {
  child: "aegis_child_token",
  parent: "aegis_parent_token",
};

export function getToken(role) {
  return sessionStorage.getItem(TOKEN_KEYS[role]);
}

export function setToken(role, token) {
  sessionStorage.setItem(TOKEN_KEYS[role], token);
}

export function clearToken(role) {
  sessionStorage.removeItem(TOKEN_KEYS[role]);
}

export function savePlayToken(videoId, playToken) {
  sessionStorage.setItem(`aegis_play_token_${videoId}`, playToken);
}

export function getPlayToken(videoId) {
  return sessionStorage.getItem(`aegis_play_token_${videoId}`);
}

export function setScreentimeExpiresAt(expiresAt) {
  if (expiresAt) {
    sessionStorage.setItem("aegis_screentime_expires_at", String(expiresAt));
  } else {
    sessionStorage.removeItem("aegis_screentime_expires_at");
  }
}

export function getScreentimeExpiresAt() {
  const raw = sessionStorage.getItem("aegis_screentime_expires_at");
  return raw ? Number(raw) : null;
}

export async function apiFetch(path, { method = "GET", body, role } = {}) {
  const headers = {};
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (role) {
    const token = getToken(role);
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
  }

  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }

  if (!res.ok) {
    const err = new Error(data?.detail || `Request failed (${res.status})`);
    err.status = res.status;
    err.data = data;
    throw err;
  }

  return data;
}

export const authApi = {
  childSession: () => apiFetch("/api/auth/child-session", { method: "POST" }),
  parentLogin: (pin) =>
    apiFetch("/api/auth/parent-login", { method: "POST", body: { pin } }),
};

export const childApi = {
  getScreentime: () => apiFetch("/api/child/screentime", { role: "child" }),
  getFeed: () => apiFetch("/api/child/feed", { role: "child" }),
  search: (q) =>
    apiFetch(`/api/child/search?q=${encodeURIComponent(q)}`, { role: "child" }),
  upNext: (videoId) =>
    apiFetch(`/api/child/up-next?video_id=${encodeURIComponent(videoId)}`, {
      role: "child",
    }),
  requestPlayToken: (videoId) =>
    apiFetch("/api/child/play-token", {
      method: "POST",
      role: "child",
      body: { video_id: videoId },
    }),
  verifyPlayToken: (videoId, playToken) =>
    apiFetch("/api/child/play-verify", {
      method: "POST",
      role: "child",
      body: { video_id: videoId, play_token: playToken },
    }),
  shareVideo: (videoId) =>
    apiFetch("/api/child/share", {
      method: "POST",
      role: "child",
      body: { video_id: videoId },
    }),
};

export const parentApi = {
  getPolicy: () => apiFetch("/api/parent/policy", { role: "parent" }),
  updatePolicy: (policy) =>
    apiFetch("/api/parent/policy", {
      method: "PUT",
      role: "parent",
      body: policy,
    }),
  getPolicyVersion: (version) =>
    apiFetch(`/api/parent/policies/${version}`, { role: "parent" }),
  parseIntent: (text) =>
    apiFetch("/api/parent/intent/parse", {
      method: "POST",
      role: "parent",
      body: { text },
    }),
  confirmIntent: (payload) =>
    apiFetch("/api/parent/intent/confirm", {
      method: "POST",
      role: "parent",
      body: payload,
    }),
  listApprovals: (status = "pending") =>
    apiFetch(`/api/parent/approvals?status=${encodeURIComponent(status)}`, {
      role: "parent",
    }),
  decideApproval: (id, decision) =>
    apiFetch(`/api/parent/approvals/${id}/decide`, {
      method: "POST",
      role: "parent",
      body: { decision },
    }),
  listDecisions: (outcome = "") => {
    const qs = outcome ? `?outcome=${encodeURIComponent(outcome)}` : "";
    return apiFetch(`/api/parent/decisions${qs}`, { role: "parent" });
  },
  refreshFeed: () =>
    apiFetch("/api/parent/feed/refresh", { method: "POST", role: "parent" }),
  listShared: () => apiFetch("/api/parent/shared", { role: "parent" }),
  getScreentime: () => apiFetch("/api/parent/screentime", { role: "parent" }),
  handover: (minutes) =>
    apiFetch("/api/parent/handover", {
      method: "POST",
      role: "parent",
      body: { minutes },
    }),
  unlockChild: () =>
    apiFetch("/api/parent/unlock-child", { method: "POST", role: "parent" }),
};
