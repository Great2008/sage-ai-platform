"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile } from "@/lib/api";
import { getAcademicSessions, getInstitutionClasses, type AcademicSession, type InstitutionClass } from "@/lib/institution-academics";
import { getInstitutionLearningReport, type InstitutionLearningReport } from "@/lib/institution-reports";
import { Download, RefreshCw } from "lucide-react";

export default function InstitutionReportsPage() {
  const [role, setRole] = useState<string | null>(null);
  const [sessions, setSessions] = useState<AcademicSession[]>([]);
  const [classes, setClasses] = useState<InstitutionClass[]>([]);
  const [sessionId, setSessionId] = useState("");
  const [classId, setClassId] = useState("");
  const [subject, setSubject] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [report, setReport] = useState<InstitutionLearningReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadOptions = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const profile = await getAuthenticatedProfile();
      setRole(profile.role);
      if (profile.role !== "institution_admin" && profile.role !== "teacher") {
        setError("Institution reports are available to institution administrators and teachers.");
        return;
      }
      const [sessionResult, classResult] = await Promise.all([getAcademicSessions(), getInstitutionClasses()]);
      setSessions(sessionResult.sessions);
      setClasses(classResult.classes);
      const current = sessionResult.sessions.find((item) => item.is_current);
      if (current) setSessionId(current.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load report filters.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadOptions(); }, [loadOptions]);

  async function runReport(event?: FormEvent) {
    event?.preventDefault();
    setLoading(true);
    setError("");
    try {
      const result = await getInstitutionLearningReport({
        ...(sessionId ? { academic_session_id: sessionId } : {}),
        ...(classId ? { class_id: classId } : {}),
        ...(subject.trim() ? { subject: subject.trim() } : {}),
        ...(fromDate ? { from_date: fromDate } : {}),
        ...(toDate ? { to_date: toDate } : {}),
      });
      setReport(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate the learning report.");
    } finally {
      setLoading(false);
    }
  }

  function exportCsv() {
    if (!report || typeof window === "undefined") return;
    const columns = ["Class", "Grade / level", "Active students", "Assigned teachers", "Lesson activities", "Completed activities", "Active learners"];
    const values = report.classes.map((item) => [
      item.class_name, item.grade_level, item.active_students, item.assigned_teachers,
      item.lesson_activities, item.completed_activities, item.active_learners,
    ]);
    const quote = (value: string | number) => `"${String(value).replaceAll('"', '""')}"`;
    const csv = [columns, ...values].map((row) => row.map(quote).join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "reads-institution-learning-report.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <AppShell title="Institution Reports">
      <main style={{ maxWidth: 1100, margin: "0 auto", padding: "12px 0 44px" }}>
        <header style={{ marginBottom: 22 }}>
          <span style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>INSTITUTION MANAGEMENT</span>
          <h1 style={{ color: "#2b2035", fontSize: 29, margin: "7px 0" }}>Learning reports</h1>
          <p style={{ color: "#6b6472", margin: 0, lineHeight: 1.6 }}>Review class participation in published institutional lessons. Reports are read-only and do not change learner mastery.</p>
        </header>
        {error && <p role="alert" style={{ background: "#fff0f0", color: "#a23b3b", padding: 13, borderRadius: 10 }}>{error}</p>}
        <form onSubmit={runReport} style={panel}>
          <div style={filters}>
            <label style={field}>Academic session
              <select value={sessionId} onChange={(event) => setSessionId(event.target.value)} style={input}>
                <option value="">All sessions</option>
                {sessions.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>
            </label>
            <label style={field}>Class
              <select value={classId} onChange={(event) => setClassId(event.target.value)} style={input}>
                <option value="">All authorised classes</option>
                {classes.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.grade_level}</option>)}
              </select>
            </label>
            <label style={field}>Subject<input value={subject} onChange={(event) => setSubject(event.target.value)} placeholder="e.g. Mathematics" style={input} /></label>
            <label style={field}>From<input type="date" value={fromDate} onChange={(event) => setFromDate(event.target.value)} style={input} /></label>
            <label style={field}>To<input type="date" min={fromDate || undefined} value={toDate} onChange={(event) => setToDate(event.target.value)} style={input} /></label>
          </div>
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <button type="submit" disabled={loading} style={primary}><RefreshCw size={16} /> {loading ? "Loading…" : "Generate report"}</button>
            <button type="button" disabled={!report || report.classes.length === 0} onClick={exportCsv} style={secondary}><Download size={16} /> Export CSV</button>
          </div>
        </form>
        {report && <>
          <section style={metrics}>
            {[
              ["Active students", report.totals.active_students],
              ["Assigned teachers", report.totals.assigned_teachers],
              ["Lesson activities", report.totals.lesson_activities],
              ["Completed activities", report.totals.completed_activities],
              ["Active learners", report.totals.active_learners],
            ].map(([label, value]) => <article key={label} style={metric}><span>{label}</span><strong>{value}</strong></article>)}
          </section>
          <section style={{ ...panel, marginTop: 18, overflowX: "auto" }}>
            <h2 style={{ color: "#2b2035", fontSize: 18, margin: "0 0 14px" }}>Class breakdown</h2>
            <table style={{ width: "100%", borderCollapse: "collapse", minWidth: 760 }}>
              <thead><tr>{["Class", "Students", "Teachers", "Activities", "Completed", "Active learners"].map((label) => <th key={label} style={th}>{label}</th>)}</tr></thead>
              <tbody>
                {report.classes.map((item) => <tr key={item.class_id}>
                  <td style={td}><b>{item.class_name}</b><small style={{ display: "block", color: "#777" }}>{item.grade_level}{item.section ? ` · ${item.section}` : ""}</small></td>
                  <td style={td}>{item.active_students}</td><td style={td}>{item.assigned_teachers}</td>
                  <td style={td}>{item.lesson_activities}</td><td style={td}>{item.completed_activities}</td><td style={td}>{item.active_learners}</td>
                </tr>)}
                {report.classes.length === 0 && <tr><td colSpan={6} style={td}>No classes match these filters.</td></tr>}
              </tbody>
            </table>
          </section>
          <p style={{ color: "#777", fontSize: 12, lineHeight: 1.6 }}>{report.note}</p>
        </>}
        {loading && !report && <p style={{ color: "#777" }}>Loading institution report options…</p>}
      </main>
    </AppShell>
  );
}

const panel = { background: "#fff", border: "1px solid #e8e2ee", borderRadius: 14, padding: 18 };
const filters = { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: 12, marginBottom: 16 };
const field = { display: "flex", flexDirection: "column" as const, gap: 6, color: "#51475b", fontSize: 13, fontWeight: 650 };
const input = { width: "100%", boxSizing: "border-box" as const, border: "1px solid #d9d1e0", borderRadius: 8, padding: "10px 11px", color: "#30243a", background: "#fff" };
const primary = { display: "inline-flex", alignItems: "center", gap: 8, border: 0, borderRadius: 8, background: "#593d72", color: "#fff", padding: "10px 14px", fontWeight: 700, cursor: "pointer" };
const secondary = { display: "inline-flex", alignItems: "center", gap: 8, border: "1px solid #d9d1e0", borderRadius: 8, background: "#fff", color: "#51475b", padding: "10px 14px", fontWeight: 700, cursor: "pointer" };
const metrics = { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 12, marginTop: 18 };
const metric = { ...panel, display: "flex", flexDirection: "column" as const, gap: 8, color: "#71687a" };
const th = { textAlign: "left" as const, borderBottom: "1px solid #e8e2ee", padding: "10px 8px", color: "#655b70", fontSize: 12 };
const td = { borderBottom: "1px solid #eeeaf1", padding: "12px 8px", color: "#342a3d", fontSize: 13 };
