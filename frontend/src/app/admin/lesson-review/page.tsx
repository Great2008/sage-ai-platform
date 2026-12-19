"use client";

import { useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getSageLessonReviewQueue, reviewSageLesson, type SageLesson } from "@/lib/api";
import { CheckCircle2, RefreshCw, ShieldCheck, XCircle } from "lucide-react";

export default function LessonReviewPage() {
  const [items, setItems] = useState<SageLesson[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState("");
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const result = await getSageLessonReviewQueue();
      setItems(result.lessons);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the lesson review queue.");
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { void Promise.resolve().then(load); }, [load]);

  async function decide(lesson: SageLesson, decision: "approved" | "rejected" | "changes_requested") {
    if (!lesson.version) return;
    setBusyId(lesson.version.id); setError(""); setNotice("");
    try {
      await reviewSageLesson(lesson.version.id, decision, notes[lesson.version.id] || undefined);
      setItems((current) => current.filter((item) => item.id !== lesson.id));
      setNotice(decision === "approved" ? "Lesson approved and published." : decision === "rejected" ? "Lesson rejected." : "Lesson returned to the author for revision.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit the lesson review.");
    } finally { setBusyId(""); }
  }

  return (
    <AppShell title="Lesson Review">
      <main style={{ maxWidth: 1050, margin: "0 auto", padding: "12px 0 44px" }}>
        <header style={{ marginBottom: 22 }}>
          <span style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>ACADEMIC GOVERNANCE</span>
          <h1 style={{ color: "#2b2035", fontSize: 29, margin: "7px 0" }}>Lesson approval queue</h1>
          <p style={{ color: "#6b6472", margin: 0, lineHeight: 1.6 }}>Review lesson structure, accuracy and suitability before publication. Your authority is restricted to the content scope assigned to your role.</p>
        </header>
        {notice && <p role="status" style={{ background: "#edf7f0", color: "#176b40", padding: 13, borderRadius: 10 }}>{notice}</p>}
        {error && <p role="alert" style={{ background: "#fff0f0", color: "#a23b3b", padding: 13, borderRadius: 10 }}>{error}</p>}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 13 }}>
          <strong style={{ color: "#4c4058" }}>{items.length} awaiting review</strong>
          <button type="button" onClick={() => void load()} style={button}><RefreshCw size={15} /> Refresh queue</button>
        </div>
        {loading ? <p>Loading submitted lessons…</p> : items.length === 0 ? (
          <section style={{ textAlign: "center", padding: 30, background: "#fff", border: "1px solid #e8e1ef", borderRadius: 14 }}>
            <ShieldCheck size={30} color="#4b267d" />
            <h2 style={{ color: "#30243b", fontSize: 18 }}>No lessons awaiting review</h2>
            <p style={{ color: "#6b6472" }}>Submitted lessons within your review scope will appear here.</p>
          </section>
        ) : items.map((lesson) => {
          const version = lesson.version;
          return <article key={lesson.id} style={{ background: "#fff", border: "1px solid #e8e1ef", borderRadius: 15, padding: 20, marginBottom: 16 }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 14, flexWrap: "wrap" }}>
              <div>
                <span style={{ color: "#80639b", fontSize: 11, fontWeight: 800, letterSpacing: 1 }}>{lesson.subject} · {lesson.topic}</span>
                <h2 style={{ color: "#30243b", fontSize: 20, margin: "6px 0" }}>{lesson.title}</h2>
                <p style={{ color: "#6b6472", fontSize: 13, margin: "0 0 8px" }}>{lesson.summary}</p>
                <small style={{ color: "#766b80" }}>{lesson.curriculum} · {lesson.education_level} · Version {version?.version_number} · {version?.requested_publication_scope} publication</small>
              </div>
              <span style={{ alignSelf: "flex-start", background: "#f4eff8", color: "#4b267d", padding: "6px 9px", borderRadius: 8, fontSize: 12, fontWeight: 700 }}>{lesson.content_source === "ai" ? "AI-generated" : "Teacher-created"}</span>
            </div>
            <div style={{ marginTop: 15, display: "grid", gap: 10 }}>
              {(version?.content.sections || []).map((section) => <section key={section.key} style={{ borderTop: "1px solid #eee9f2", paddingTop: 10 }}>
                <strong style={{ color: "#40334d", fontSize: 14 }}>{section.title}</strong>
                <p style={{ color: "#61576b", fontSize: 13, lineHeight: 1.6, margin: "5px 0" }}>{section.body}</p>
              </section>)}
            </div>
            <label style={{ display: "grid", gap: 6, color: "#4c4058", fontSize: 13, fontWeight: 700, marginTop: 15 }}>
              Review notes
              <textarea rows={3} maxLength={2000} value={version ? notes[version.id] || "" : ""} onChange={(event) => version && setNotes((current) => ({ ...current, [version.id]: event.target.value }))} placeholder="Explain the decision or suggest improvements…" style={{ width: "100%", boxSizing: "border-box", padding: 10, border: "1px solid #ded6e7", borderRadius: 9, font: "inherit" }} />
            </label>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 9, marginTop: 14 }}>
              <button type="button" disabled={!version || busyId === version.id} onClick={() => void decide(lesson, "approved")} style={{ ...button, background: "#176b40", color: "#fff", borderColor: "#176b40" }}><CheckCircle2 size={15} /> Approve & publish</button>
              <button type="button" disabled={!version || busyId === version.id} onClick={() => void decide(lesson, "changes_requested")} style={button}>Request changes</button>
              <button type="button" disabled={!version || busyId === version.id} onClick={() => void decide(lesson, "rejected")} style={{ ...button, color: "#a23b3b", borderColor: "#e6cccc" }}><XCircle size={15} /> Reject</button>
              {busyId === version?.id && <span style={{ alignSelf: "center", color: "#6b6472", fontSize: 12 }}>Saving review…</span>}
            </div>
          </article>;
        })}
      </main>
    </AppShell>
  );
}

const button: React.CSSProperties = { display: "inline-flex", alignItems: "center", gap: 7, border: "1px solid #d8cde3", borderRadius: 9, padding: "9px 12px", background: "#fff", color: "#4b267d", fontWeight: 700, cursor: "pointer" };
