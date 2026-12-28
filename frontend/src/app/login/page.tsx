"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getSupabaseBrowserClient } from "@/lib/supabase/client";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    void getSupabaseBrowserClient().auth.getSession().then(({ data }) => {
      if (active && data.session) router.replace("/");
    });
    return () => { active = false; };
  }, [router]);

  async function forgotPassword() {
    setError("");
    setMessage("");
    if (!email.trim()) {
      setError("Enter your email address first.");
      return;
    }
    setBusy(true);
    try {
      const { error: resetError } = await getSupabaseBrowserClient().auth.resetPasswordForEmail(email.trim(), {
        redirectTo: `${window.location.origin}/reset-password`,
      });
      if (resetError) throw resetError;
      setMessage("If an account exists for that email, a password reset link has been sent.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send a reset email. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");

    try {
      const supabase = getSupabaseBrowserClient();
      if (mode === "signin") {
        const { error: authError } = await supabase.auth.signInWithPassword({ email, password });
        if (authError) throw authError;
        router.replace("/");
        router.refresh();
      } else {
        const { data, error: authError } = await supabase.auth.signUp({
          email,
          password,
          options: { data: { full_name: fullName } },
        });
        if (authError) throw authError;
        if (data.session) {
          router.replace("/");
          router.refresh();
        } else {
          setMessage("Your account has been created. Check your email to confirm your address, then sign in.");
          setMode("signin");
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24, background: "linear-gradient(135deg,#f7f3fc,#eef8f2)" }}>
      <section style={{ width: "100%", maxWidth: 460, background: "#fff", border: "1px solid #ebe5f2", borderRadius: 24, padding: 32, boxShadow: "0 18px 60px rgba(45,25,72,.09)" }}>
        <div style={{ color: "#4b267d", fontSize: 13, fontWeight: 900, letterSpacing: 3 }}>SAGE</div>
        <h1 style={{ color: "#252033", fontSize: 30, fontWeight: 850, margin: "12px 0 8px" }}>{mode === "signin" ? "Welcome back" : "Create your account"}</h1>
        <p style={{ color: "#777184", margin: "0 0 24px", lineHeight: 1.6 }}>Your personal space to learn, grow and excel.</p>
        <form onSubmit={submit} style={{ display: "grid", gap: 15 }}>
          {mode === "signup" && <label style={{ display: "grid", gap: 7, color: "#514b5e", fontSize: 13, fontWeight: 700 }}>Full name<input required value={fullName} onChange={e => setFullName(e.target.value)} autoComplete="name" style={fieldStyle} placeholder="Your full name" /></label>}
          <label style={{ display: "grid", gap: 7, color: "#514b5e", fontSize: 13, fontWeight: 700 }}>Email address<input required type="email" value={email} onChange={e => setEmail(e.target.value)} autoComplete="email" style={fieldStyle} placeholder="you@example.com" /></label>
          <label style={{ display: "grid", gap: 7, color: "#514b5e", fontSize: 13, fontWeight: 700 }}>Password<input required type="password" minLength={8} value={password} onChange={e => setPassword(e.target.value)} autoComplete={mode === "signin" ? "current-password" : "new-password"} style={fieldStyle} placeholder="At least 8 characters" /></label>
          {error && <p role="alert" style={{ color: "#b42318", fontSize: 13, margin: 0 }}>{error}</p>}
          {message && <p role="status" style={{ color: "#16834b", fontSize: 13, margin: 0 }}>{message}</p>}
          <button disabled={busy} type="submit" style={{ marginTop: 5, background: "#4b267d", color: "#fff", border: 0, borderRadius: 12, padding: 15, fontWeight: 800, opacity: busy ? .7 : 1 }}>{busy ? "Please wait…" : mode === "signin" ? "Sign in" : "Create account"}</button>
        </form>
        {mode === "signin" && (
          <p style={{ textAlign: "right", margin: "12px 0 0" }}>
            <button type="button" disabled={busy} onClick={forgotPassword} style={{ color: "#4b267d", border: 0, background: "none", fontWeight: 700, fontSize: 13 }}>Forgot password?</button>
          </p>
        )}
        <p style={{ color: "#777184", fontSize: 14, textAlign: "center", margin: "22px 0 0" }}>
          {mode === "signin" ? "New to SAGE?" : "Already have an account?"}{" "}
          <button type="button" onClick={() => { setMode(mode === "signin" ? "signup" : "signin"); setError(""); setMessage(""); }} style={{ color: "#4b267d", border: 0, background: "none", fontWeight: 800 }}>{mode === "signin" ? "Create an account" : "Sign in"}</button>
        </p>
      </section>
    </main>
  );
}

const fieldStyle: React.CSSProperties = {
  width: "100%", boxSizing: "border-box", border: "1px solid #ded8e8",
  borderRadius: 11, padding: "13px 14px", color: "#252033",
  background: "#fff", outlineColor: "#4b267d", fontSize: 15,
};
