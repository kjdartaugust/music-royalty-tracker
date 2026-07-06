// Minimal typed API client for the royalty backend.
// Accepts NEXT_PUBLIC_API_URL (preferred) or NEXT_PUBLIC_API_BASE_URL.
export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ||
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  "http://localhost:8000";
const PREFIX = "/api/v1";

const TOKEN_KEY = "royalty_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  window.localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  window.localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string>),
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(`${API_BASE}${PREFIX}${path}`, { ...init, headers });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status}: ${detail}`);
  }
  const ct = res.headers.get("content-type") || "";
  return (ct.includes("application/json") ? res.json() : res.text()) as Promise<T>;
}

export async function login(email: string, password: string): Promise<string> {
  const body = new URLSearchParams({ username: email, password });
  const res = await fetch(`${API_BASE}${PREFIX}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
  if (!res.ok) throw new Error("Invalid credentials");
  const data = await res.json();
  setToken(data.access_token);
  return data.access_token;
}

// --- Types ---
export interface DashboardSummary {
  total_plays: number;
  matched_plays: number;
  unmatched_plays: number;
  review_queue_size: number;
  distinct_stations: number;
  estimated_royalties: number;
  currency: string;
}
export interface RoyaltyByTrack {
  track_id: string;
  title: string;
  plays: number;
  estimated_royalties: number;
}
export interface TrendPoint {
  date: string;
  plays: number;
  royalties: number;
}
export interface ReviewItem {
  id: string;
  play_id: string | null;
  track_id: string | null;
  reason: string;
  detail: string | null;
  status: string;
  resolved_at: string | null;
}
export interface MatchCandidate {
  id: string;
  track_id: string;
  confidence: number;
  fingerprint_distance: number | null;
  title_similarity: number | null;
  artist_similarity: number | null;
  method: string;
}
export interface Me {
  id: string;
  email: string;
  full_name: string | null;
  role: string;
  artist_id: string | null;
}

export const api = {
  me: () => request<Me>("/auth/me"),
  summary: () => request<DashboardSummary>("/dashboard/summary"),
  topTracks: () => request<RoyaltyByTrack[]>("/dashboard/top-tracks"),
  trends: () => request<TrendPoint[]>("/dashboard/trends"),
  reviews: () => request<ReviewItem[]>("/reviews"),
  candidates: (id: string) =>
    request<MatchCandidate[]>(`/reviews/${id}/candidates`),
  resolve: (id: string, resolved_track_id: string | null, dismiss: boolean) =>
    request<ReviewItem>(`/reviews/${id}/resolve`, {
      method: "POST",
      body: JSON.stringify({ resolved_track_id, dismiss }),
    }),
  statementUrl: () => `${API_BASE}${PREFIX}/royalties/statement.csv`,
};
