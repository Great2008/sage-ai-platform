"use client";

import { useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getSageHealth, getSageReadiness, SageApiError, type SageHealth, type SageReadiness } from "@/lib/api";

type ConnectionState = "checking" | "connected" | "error";

export default function ApiStatusPage() {
  const [state, setState] = useState<ConnectionState>("checking");
  const [health, setHealth] = useState<SageHealth | null>(null);
  const [readiness, setReadiness] = useState<SageReadiness | null>(null);
  const [error, setError] = useState("");

  async function checkConnection() {
    setState("checking");
    setError("");
    try {
      const [healthResult, readinessResult] = await Promise.all([
        getSageHealth(),
        getSageReadiness(),
      ]);
      setHealth(healthResult);
      setReadiness(readinessResult);
      setState("connected");
    } catch (err) {
      setState("error");
      setError(
        err instanceof SageApiError
          ? `${err.message} (HTTP ${err.status})`
          : "Could not reach the SAGE API. Check the API deployment and browser connection settings.",
      );
    }
  }

  useEffect(() => {
    void checkConnection();
  }, []);

  const checks = [
    ["Supabase authentication", readiness?.checks.supabase_auth_configured],
    ["Database configuration", readiness?.checks.database_configured],
    ["Gemini configuration", readiness?.checks.gemini_configured],
  ] as const;

  return (
    <AppShell title="API Connection">
      <div style={{ maxWidth: 820, margin: "0 auto", padding: "28px 20px" }}>
        <div style={{ marginBottom: 24 }}>
          <span style={{ color: "#6b4aa1", fontSize: 12, fontWeight: 800, letterSpacing: 1.4 }}>DEVELOPER CHECK</span>
          <h1 style={{ color: "#242033", fontSize: 28, fontWeight: 800, margin: "8px 0" }}>SAGE backend connection</h1>
          <p style={{ color: "#6b6877", margin: 0 }}>A live check of the deployed SAGE API from this frontend.</p>
        </div>

        <section style={{ background: "#fff", border: "1px solid #e8e4ef", borderRadius: 18, padding: 22, marginBottom: 16 }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
            <div>
              <div style={{ color: "#777184", fontSize: 12, fontWeight: 700 }}>CONNECTION STATUS</div>
              <div style={{ color: state === "connected" ? "#16834b" : state === "error" ? "#bd3434" : "#6b6877", fontSize: 21, fontWeight: 800, marginTop: 6 }}>
                {state === "connected" ? "Connected" : state === "error" ? "Connection failed" : "Checking…"}
              </div>
            </div>
            <button onClick={() => void checkConnection()} disabled={state === "checking"} style={{ background: "#4b267d", color: "#fff", border: 0, borderRadius: 10, padding: "11px 16px", fontWeight: 700, opacity: state === "checking" ? 0.65 : 1 }}>
              {state === "checking" ? "Checking…" : "Check again"}
            </button>
          </div>
          {error && <p role="alert" style={{ color: "#bd3434", margin: "16px 0 0" }}>{error}</p>}
          {health && <div style={{ borderTop: "1px solid #eeeaf3", marginTop: 18, paddingTop: 16, color: "#514b5e", fontSize: 14, lineHeight: 1.9 }}>
            <div><strong>Application:</strong> {health.application}</div>
            <div><strong>Version:</strong> {health.version}</div>
            <div><strong>API status:</strong> {health.status}</div>
          </div>}
        </section>

        <section style={{ background: "#fff", border: "1px solid #e8e4ef", borderRadius: 18, padding: 22 }}>
          <h2 style={{ color: "#242033", fontSize: 17, fontWeight: 800, margin: "0 0 14px" }}>Service configuration</h2>
          {checks.map(([label, configured]) => (
            <div key={label} style={{ display: "flex", justifyContent: "space-between", gap: 12, padding: "12px 0", borderTop: "1px solid #f0edf4", color: "#514b5e", fontSize: 14 }}>
              <span>{label}</span>
              <strong style={{ color: configured ? "#16834b" : configured === false ? "#bd3434" : "#8a8494" }}>
                {configured === undefined ? "Not checked" : configured ? "Configured" : "Not configured"}
              </strong>
            </div>
          ))}
          <p style={{ color: "#817b8c", fontSize: 12, lineHeight: 1.6, margin: "14px 0 0" }}>
            These checks confirm service configuration, not successful database queries or live AI generation.
          </p>
        </section>
      </div>
    </AppShell>
  );
}
