"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import Nav from "@/components/Nav";
import {
  api,
  getToken,
  DashboardSummary,
  RoyaltyByTrack,
  TrendPoint,
  Me,
} from "@/lib/api";

export default function DashboardPage() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [tracks, setTracks] = useState<RoyaltyByTrack[]>([]);
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    Promise.all([api.me(), api.summary(), api.topTracks(), api.trends()])
      .then(([m, s, t, tr]) => {
        setMe(m);
        setSummary(s);
        setTracks(t);
        setTrends(tr);
      })
      .catch((e) => setError(String(e)));
  }, [router]);

  const cur = summary?.currency || "GHS";

  return (
    <>
      <Nav />
      <div className="container">
        <h1>
          Dashboard{" "}
          {me && (
            <span className="badge gray" style={{ fontSize: 12, marginLeft: 8 }}>
              {me.role}
            </span>
          )}
        </h1>
        {error && <div className="error">{error}</div>}

        <div className="grid cols-4">
          <Stat label="Total plays" value={summary?.total_plays ?? "—"} />
          <Stat
            label="Matched"
            value={summary?.matched_plays ?? "—"}
            cls="green"
          />
          <Stat label="Review queue" value={summary?.review_queue_size ?? "—"} />
          <Stat
            label={`Est. royalties (${cur})`}
            value={
              summary ? summary.estimated_royalties.toLocaleString() : "—"
            }
            cls="gold"
          />
        </div>

        <div className="grid cols-2" style={{ marginTop: 16 }}>
          <div className="card">
            <h2>Royalties trend</h2>
            <ResponsiveContainer width="100%" height={240}>
              <AreaChart data={trends}>
                <defs>
                  <linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#ffd166" stopOpacity={0.5} />
                    <stop offset="100%" stopColor="#ffd166" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="#24313f" vertical={false} />
                <XAxis dataKey="date" stroke="#8a99a8" fontSize={11} />
                <YAxis stroke="#8a99a8" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    background: "#131a22",
                    border: "1px solid #24313f",
                    borderRadius: 8,
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="royalties"
                  stroke="#ffd166"
                  fill="url(#g)"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>

          <div className="card">
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <h2>Top tracks by royalties</h2>
              <a className="btn secondary" href={api.statementUrl()}>
                Export CSV
              </a>
            </div>
            <table>
              <thead>
                <tr>
                  <th>Track</th>
                  <th>Plays</th>
                  <th>Royalties ({cur})</th>
                </tr>
              </thead>
              <tbody>
                {tracks.map((t) => (
                  <tr key={t.track_id}>
                    <td>{t.title}</td>
                    <td>{t.plays}</td>
                    <td className="gold" style={{ color: "var(--accent)" }}>
                      {t.estimated_royalties.toLocaleString()}
                    </td>
                  </tr>
                ))}
                {tracks.length === 0 && (
                  <tr>
                    <td colSpan={3} className="muted center">
                      No royalties yet — ingest some plays.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </>
  );
}

function Stat({
  label,
  value,
  cls,
}: {
  label: string;
  value: React.ReactNode;
  cls?: string;
}) {
  return (
    <div className="card stat">
      <div className="label">{label}</div>
      <div className={`value ${cls || ""}`}>{value}</div>
    </div>
  );
}
