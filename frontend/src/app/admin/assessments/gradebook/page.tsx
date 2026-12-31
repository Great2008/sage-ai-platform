"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile, sageApiFetch } from "@/lib/api";

type SchoolClass = { id: string; name: string; grade_level?: string };
type GradeRow = {
  assessment_id: string; assessment_title: string; subject: string; due_at: string;
  class_id: string; class_name: string; student_user_id: string; student_name: string;
  attempts_count: number; best_score: number | null; latest_submitted_at: string | null;
};
type GradebookResponse = { rows: GradeRow[]; truncated: boolean };

const field: React.CSSProperties = { width: "100%", padding: "10px 12px", border: "1px solid #d8d1df", borderRadius: 9, background: "#fff", color: "#282230", boxSizing: "border-box" };
const panel: React.CSSProperties = { background: "#fff", border: "1px solid #e8e1ef", borderRadius: 14, padding: 18, marginBottom: 16 };
const muted: React.CSSProperties = { color: "#6b6472", lineHeight: 1.55 };

function csvCell(value: unknown): string {
  let text = value == null ? "" : String(value);
  if (/^[=+@-]/.test(text) || text.startsWith("\\t") || text.startsWith("\\r")) text = "'" + text;
  return '"' + text.replace(/"/g, '""') + '"';
}

export default function InstitutionGradebookPage() {
  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [rows, setRows] = useState<GradeRow[]>([]);
  const [classId, setClassId] = useState("");
  const [subject, setSubject] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [truncated, setTruncated] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const profile = await getAuthenticatedProfile();
      if (!["institution_admin", "teacher"].includes(profile.role ?? "")) {
        throw new Error("The gradebook is available to authorised school staff.");
      }
      const classData = await sageApiFetch<{ classes: SchoolClass[] }>("/api/v1/institutions/academic/classes");
      setClasses(classData.classes);
      const params = new URLSearchParams();
      if (classId) params.set("class_id", classId);
      if (subject.trim()) params.set("subject", subject.trim());
      const suffix = params.size ? "?" + params.toString() : "";
      const data = await sageApiFetch<GradebookResponse>("/api/v1/institution-assessments/gradebook" + suffix);
      setRows(data.rows); setTruncated(data.truncated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load the gradebook.");
    } finally { setLoading(false); }
  }, [classId, subject]);

  useEffect(() => { void load(); }, [load]);

  const subjects = useMemo(() => Array.from(new Set(rows.map(row => row.subject))).sort(), [rows]);
  const stats = useMemo(() => {
    const scored = rows.filter(row => row.best_score !== null);
    return {
      learners: new Set(rows.map(row => row.student_user_id)).size,
      assessments: new Set(rows.map(row => row.assessment_id)).size,
      submitted: scored.length,
      average: scored.length ? scored.reduce((sum, row) => sum + (row.best_score ?? 0), 0) / scored.length : null,
    };
  }, [rows]);

  function exportCsv() {
    const header = ["Class", "Student", "Subject", "Assessment", "Best score (%)", "Attempts", "Due date", "Latest submission"];
    const lines = [header, ...rows.map(row => [
      row.class_name, row.student_name, row.subject, row.assessment_title,
      row.best_score === null ? "Not submitted" : row.best_score,
      row.attempts_count, row.due_at, row.latest_submitted_at ?? "",
    ])].map(line => line.map(csvCell).join(","));
    const blob = new Blob(["\\uFEFF" + lines.join("\\r\\n")], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url; anchor.download = "reads-school-gradebook.csv"; anchor.click();
    URL.revokeObjectURL(url);
  }

  return <AppShell title="School Gradebook"><main style={{ maxWidth: 1180, margin: "0 auto", padding: "16px 0 48px" }}>
    <header style={{ marginBottom: 20 }}>
      <p style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>SCHOOL LEARNING</p>
      <h1 style={{ color: "#2b2035", fontSize: 29, margin: "7px 0" }}>School gradebook</h1>
      <p style={muted}>Review learners' results across published class assessments. Scores are assessment outcomes, not verified mastery records.</p>
    </header>
    {error && <p role="alert" style={{ background: "#fff0f0", color: "#a23b3b", padding: 12, borderRadius: 9 }}>{error}</p>}
    <section style={panel}>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(190px,1fr))", gap: 12 }}>
        <label style={{ display: "grid", gap: 6, fontSize: 13, fontWeight: 700 }}>Class
          <select value={classId} onChange={e => setClassId(e.target.value)} style={field}>
            <option value="">All authorised classes</option>
            {classes.map(item => <option key={item.id} value={item.id}>{item.name}{item.grade_level ? " · " + item.grade_level : ""}</option>)}
          </select>
        </label>
        <label style={{ display: "grid", gap: 6, fontSize: 13, fontWeight: 700 }}>Subject
          <input value={subject} onChange={e => setSubject(e.target.value)} placeholder="Filter by subject" style={field} />
        </label>
      </div>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 12 }}>
        <button type="button" onClick={() => void load()} disabled={loading} style={{ border: 0, borderRadius: 9, padding: "10px 14px", background: "#4b267d", color: "#fff", fontWeight: 700 }}>Apply filters</button>
        <button type="button" onClick={exportCsv} disabled={!rows.length} style={{ border: "1px solid #d8d1df", borderRadius: 9, padding: "10px 14px", background: "#fff", color: "#4b267d", fontWeight: 700 }}>Export CSV</button>
      </div>
    </section>
    <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(150px,1fr))", gap: 12, marginBottom: 16 }}>
      {[
        ["Learners", stats.learners.toLocaleString()],
        ["Assessments", stats.assessments.toLocaleString()],
        ["Submitted results", stats.submitted.toLocaleString()],
        ["Average best score", stats.average === null ? "—" : stats.average.toFixed(1) + "%"],
      ].map(([label, value]) => <article key={label} style={panel}><p style={{ ...muted, margin: 0, fontSize: 12 }}>{label}</p><strong style={{ display: "block", fontSize: 25, color: "#30243b", marginTop: 6 }}>{value}</strong></article>)}
    </section>
    {truncated && <p role="status" style={{ ...muted, background: "#fff8e8", padding: 12, borderRadius: 9 }}>The result list reached its display limit. Narrow the class or subject filters to see a complete subset.</p>}
    <section style={{ ...panel, overflowX: "auto" }}>
      <h2 style={{ color: "#30243b", marginTop: 0 }}>Assessment results</h2>
      {loading ? <p style={muted}>Loading gradebook…</p> : rows.length === 0 ? <p style={muted}>No published class assessment results match these filters yet.</p> :
        <table style={{ width: "100%", borderCollapse: "collapse", minWidth: 850, textAlign: "left" }}>
          <thead><tr>{["Class", "Learner", "Subject", "Assessment", "Best score", "Attempts", "Latest submission"].map(label => <th key={label} style={{ padding: 10, borderBottom: "1px solid #e8e1ef", color: "#6b6472", fontSize: 12 }}>{label}</th>)}</tr></thead>
          <tbody>{rows.map(row => <tr key={row.assessment_id + row.student_user_id}>
            <td style={{ padding: 10, borderBottom: "1px solid #f0edf3" }}>{row.class_name}</td>
            <td style={{ padding: 10, borderBottom: "1px solid #f0edf3", fontWeight: 700 }}>{row.student_name}</td>
            <td style={{ padding: 10, borderBottom: "1px solid #f0edf3" }}>{row.subject}</td>
            <td style={{ padding: 10, borderBottom: "1px solid #f0edf3" }}>{row.assessment_title}</td>
            <td style={{ padding: 10, borderBottom: "1px solid #f0edf3" }}>{row.best_score === null ? "Not submitted" : row.best_score.toFixed(1) + "%"}</td>
            <td style={{ padding: 10, borderBottom: "1px solid #f0edf3" }}>{row.attempts_count}</td>
            <td style={{ padding: 10, borderBottom: "1px solid #f0edf3" }}>{row.latest_submitted_at ? new Date(row.latest_submitted_at).toLocaleString() : "—"}</td>
          </tr>)}</tbody>
        </table>}
    </section>
  </main></AppShell>;
}
