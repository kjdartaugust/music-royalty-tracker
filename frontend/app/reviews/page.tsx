"use client";
import { Fragment, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Nav from "@/components/Nav";
import { api, getToken, ReviewItem, MatchCandidate } from "@/lib/api";

export default function ReviewsPage() {
  const router = useRouter();
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [candidates, setCandidates] = useState<Record<string, MatchCandidate[]>>({});
  const [error, setError] = useState("");

  const load = useCallback(() => {
    api.reviews().then(setItems).catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    load();
  }, [router, load]);

  async function toggle(id: string) {
    if (expanded === id) {
      setExpanded(null);
      return;
    }
    setExpanded(id);
    if (!candidates[id]) {
      try {
        const c = await api.candidates(id);
        setCandidates((prev) => ({ ...prev, [id]: c }));
      } catch {
        setCandidates((prev) => ({ ...prev, [id]: [] }));
      }
    }
  }

  async function resolve(id: string, trackId: string | null, dismiss: boolean) {
    await api.resolve(id, trackId, dismiss);
    load();
    setExpanded(null);
  }

  return (
    <>
      <Nav />
      <div className="container">
        <h1>
          Review Queue{" "}
          <span className="badge gold" style={{ fontSize: 12 }}>
            {items.length} open
          </span>
        </h1>
        {error && <div className="error">{error}</div>}

        <div className="card">
          <table>
            <thead>
              <tr>
                <th>Reason</th>
                <th>Detail</th>
                <th>Play</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <Fragment key={item.id}>
                  <tr>
                    <td>
                      <span className="badge red">{item.reason}</span>
                    </td>
                    <td className="muted">{item.detail}</td>
                    <td className="muted">{item.play_id?.slice(0, 8)}</td>
                    <td style={{ textAlign: "right" }}>
                      <button className="btn secondary" onClick={() => toggle(item.id)}>
                        {expanded === item.id ? "Hide" : "Resolve"}
                      </button>
                    </td>
                  </tr>
                  {expanded === item.id && (
                    <tr>
                      <td colSpan={4} style={{ background: "var(--panel-2)" }}>
                        <div style={{ padding: "6px 4px" }}>
                          <div className="muted" style={{ marginBottom: 8 }}>
                            Candidate matches — pick the correct track:
                          </div>
                          {(candidates[item.id] || []).map((c) => (
                            <div
                              key={c.id}
                              style={{
                                display: "flex",
                                alignItems: "center",
                                gap: 12,
                                padding: "6px 0",
                              }}
                            >
                              <span className="badge gold">
                                {(c.confidence * 100).toFixed(0)}%
                              </span>
                              <span className="muted">{c.method}</span>
                              <code style={{ fontSize: 12 }}>
                                {c.track_id.slice(0, 8)}
                              </code>
                              <button
                                className="btn"
                                onClick={() => resolve(item.id, c.track_id, false)}
                              >
                                Confirm this
                              </button>
                            </div>
                          ))}
                          {(candidates[item.id] || []).length === 0 && (
                            <div className="muted">No stored candidates.</div>
                          )}
                          <button
                            className="btn ghost"
                            style={{ marginTop: 10 }}
                            onClick={() => resolve(item.id, null, true)}
                          >
                            Dismiss (no valid match)
                          </button>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
              {items.length === 0 && (
                <tr>
                  <td colSpan={4} className="muted center">
                    Queue is clear. Every play is matched. 🎉
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
