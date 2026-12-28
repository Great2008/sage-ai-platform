"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getSupabaseBrowserClient } from "@/lib/supabase/client";

export default function ResetPasswordPage() {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    void getSupabaseBrowserClient().auth.getSession().then(({ data, error: sessionError }) => {
      if (!active) return;
      if (sessionError || !data.session) {
        setError("This password setup link is invalid or has expired. Request a new password reset email.");
      }
      setReady(true);
    });
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setMessage("");
    if (password.length < 8) {
      setError("Use at least 8 characters.");
      return;
    }
    if (password !== confirm) {
      setError("The passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const { error: updateError } = await getSupabaseBrowserClient().auth.updateUser({ password });
      if (updateError) throw updateError;
      setMessage("Your shared password is ready. You can now sign in to SAGE and KNOVA with the same email and password.");
      setTimeout(() => router.replace("/login"), 1800);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update your password. Request a new reset link.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24, background: "linear-gradient(135deg,#f7f3fc,#eef8f2)" }}>
      <section style={{ width: "100%", maxWidth: 460, background: "#fff", border: "1px solid #ebe5f2", borderRadius: 24, padding: 32, boxShadow: "0 18px 60px rgba(45,25,72,.09)" }}>
        <div style={{ color: "#4b267d", fontSize: 13, fontWeight: 900, letterSpacing: 3 }}>SAGE</div>
        <h1 style={{ color: "#252033", fontSize: 28, fontWeight: 850, margin: "12px 0 8px" }}>Set your shared password</h1>
        <p style={{ color: "#777184", lineHeight: 1.6 }}>This password will work on both SAGE and KNOVA.</p>
        {!ready ? <p>Checking your recovery link…</p> : (
          <form onSubmit={submit} style={{ display: "grid", gap: 15 }}>
            <label style={{ display: "grid", gap: 7, color: "#514b5e", fontSize: 13, fontWeight: 700 }}>
              New password
              <input required type="password" minLength={8} autoComplete="new-password" value={password} onChange={e => setPassword(e.target.value)} style={fieldStyle} />
            </label>
            <label style={{ display: "grid", gap: 7, color: "#514b5e", fontSize: 13, fontWeight: 700 }}>
              Confirm password
              <input required type="password" minLength={8} autoComplete="new-password" value={confirm} onChange={e => setConfirm(e.target.value)} style={fieldStyle} />
            </label>
            {error && <p role="alert" style={{ color: "#b42318", fontSize: 13, margin: 0 }}>{error}</p>}
            {message && <p role="status" style={{ color: "#16834b", fontSize: 13, margin: 0 }}>{message}</p>}
            <button disabled={busy || !ready || Boolean(error)} type="submit" style={{ background: "#4b267d", color: "#fff", border: 0, borderRadius: 12, padding: 15, fontWeight: 800, opacity: busy ? .7 : 1 }}>
              {busy ? "Saving…" : "Set shared password"}
            </button>
          </form>
        )}
      </section>
    </main>
  );
}

const fieldStyle: React.CSSProperties = {
  width: "100%", boxSizing: "border-box", border: "1px solid #ded8e8",
  borderRadius: 11, padding: "13px 14px", color: "#252033",
  background: "#fff", outlineColor: "#4b267d", fontSize: 15,
};
