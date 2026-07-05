"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { login } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("admin@royalty.local");
  const [password, setPassword] = useState("admin-pass-123");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(email, password);
      router.push("/dashboard");
    } catch {
      setError("Invalid email or password.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-wrap">
      <div className="card login-card">
        <div className="brand" style={{ fontSize: 22, marginBottom: 4 }}>
          Ghana<span style={{ color: "var(--accent)" }}>Royalty</span>
        </div>
        <p className="muted" style={{ marginTop: 0, fontSize: 13 }}>
          Airplay & royalty tracking for Ghanaian music
        </p>
        <form onSubmit={submit}>
          <div className="field">
            <label>Email</label>
            <input
              className="input"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoFocus
            />
          </div>
          <div className="field">
            <label>Password</label>
            <input
              className="input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <button className="btn" style={{ width: "100%" }} disabled={loading}>
            {loading ? "Signing in…" : "Sign in"}
          </button>
          {error && <div className="error">{error}</div>}
        </form>
        <p className="muted" style={{ fontSize: 12, marginBottom: 0 }}>
          Demo: admin@royalty.local / admin-pass-123 (run <code>python -m app.seed</code>)
        </p>
      </div>
    </div>
  );
}
