"use client";

import { useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile, sageApiFetch } from "@/lib/api";

type StudentRow = {
  auth_user_id: string; full_name: string; email: string;
  arrival_count: number; departure_count: number;
  last_event_at: string | null; last_event_type: "arrived" | "departed" | null;
};
type EventRow = {
  id: string; student_auth_user_id: string; student_name: string;
  event_type: "arrived" | "departed"; event_at: string;
  source: string; recorded_by_name: string | null;
};
type Report = {
  timezone_name: string; start_date: string; end_date: string;
  summary: { total_students: number; students_with_events: number; students_without_events: number; arrival_events: number; departure_events: number };
  students: StudentRow[]; events: EventRow[]; events_truncated: boolean;
};

function todayLocal() {
  const now = new Date();
  const offset = now.getTimezoneOffset();
  return new Date(now.getTime() - offset * 60_000).toISOString().slice(0, 10);
}
function formatDateTime(value: string, timezone: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short", timeZone: timezone }).format(new Date(value));
}
function csvCell(value: unknown) {
  const raw = String(value ?? "");
  const dangerous = ["=", "+", "-", "@", "\t", "\r"].some(prefix => raw.startsWith(prefix));
  const safe = dangerous ? "'" + raw : raw;
  return '"' + safe.replace(/"/g, '""') + '"';
}

export default function AttendanceReportsPage() {
  const [role, setRole] = useState<string | null>(null);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [query, setQuery] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setBusy(true); setError("");
    try {
      const params = new URLSearchParams({ start_date: startDate, end_date: endDate });
      if (query.trim()) params.set("q", query.trim());
      const data = await sageApiFetch<Report>("/api/v1/attendance/reports?" + params.toString());
      setReport(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load attendance report.");
    } finally { setBusy(false); }
  }, [startDate, endDate, query]);

  useEffect(() => {
    const today = todayLocal();
    setStartDate(today);
    setEndDate(today);
  }, []);
  useEffect(() => {
    getAuthenticatedProfile().then(profile => setRole(profile.role)).catch(() => setRole(null));
  }, []);
  useEffect(() => {
    if ((role === "institution_admin" || role === "teacher") && startDate && endDate) void load();
  }, [role, load]);

  function exportCsv() {
    if (!report) return;
    const rows = [
      ["Student", "Email", "Arrival events", "Departure events", "Latest event", "Latest event time"],
      ...report.students.map(s => [s.full_name, s.email, s.arrival_count, s.departure_count, s.last_event_type ?? "No event", s.last_event_at ?? ""]),
    ];
    const csv = rows.map(row => row.map(csvCell).join(",")).join("\r\n");
    const blob = new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url; link.download = "sage-attendance-register-" + report.start_date + "-to-" + report.end_date + ".csv";
    link.click(); URL.revokeObjectURL(url);
  }

  return <AppShell title="Attendance reports">
    <main style={{ maxWidth: 1120, margin: "0 auto", padding: "12px 0 48px" }}>
      <header style={{ marginBottom: 20 }}>
        <p style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>SCHOOL OPERATIONS</p>
        <h1 style={{ color: "#2b2035", fontSize: 29, margin: "7px 0" }}>Attendance register & reports</h1>
        <p style={{ color: "#746b7c" }}>Review arrival and departure records for your school. Dates follow the school's configured timezone.</p>
      </header>
      {role !== null && role !== "institution_admin" && role !== "teacher" && <p role="alert">Only authorised school staff can view attendance reports.</p>}
      {error && <p role="alert" style={{ padding: 12, borderRadius: 10, background: "#fff0f0", color: "#9b2424" }}>{error}</p>}
      <section style={panel}>
        <div style={filters}>
          <label style={field}>From<input type="date" value={startDate} onChange={e => setStartDate(e.target.value)} style={input}/></label>
          <label style={field}>To<input type="date" value={endDate} onChange={e => setEndDate(e.target.value)} style={input}/></label>
          <label style={{ ...field, flex: "1 1 220px" }}>Find a student<input value={query} onChange={e => setQuery(e.target.value)} placeholder="Name or email" style={input}/></label>
          <button type="button" disabled={busy || !startDate || !endDate} onClick={() => void load()} style={button}>Refresh report</button>
        </div>
        <p style={hint}>Choose up to 31 days per report. {report ? "School timezone: " + report.timezone_name : ""}</p>
      </section>
      {report && <>
        <section style={cards}>
          <Metric label="Active linked students" value={report.summary.total_students}/>
          <Metric label="With attendance events" value={report.summary.students_with_events}/>
          <Metric label="No events in range" value={report.summary.students_without_events}/>
          <Metric label="Arrival events" value={report.summary.arrival_events}/>
          <Metric label="Departure events" value={report.summary.departure_events}/>
        </section>
        <section style={panel}>
          <div style={sectionHead}>
            <div><h2 style={heading}>Student register</h2><p style={hint}>{report.students.length} student record(s) {query.trim() ? "matching your search" : "in this school"}.</p></div>
            <button type="button" onClick={exportCsv} style={button}>Export CSV</button>
          </div>
          <div style={{ overflowX: "auto" }}>
            <table style={table}>
              <thead><tr><th style={th}>Student</th><th style={th}>Arrivals</th><th style={th}>Departures</th><th style={th}>Latest event</th><th style={th}>Recorded at</th></tr></thead>
              <tbody>{report.students.map(student => <tr key={student.auth_user_id}>
                <td style={td}><strong>{student.full_name}</strong><small style={small}>{student.email}</small></td>
                <td style={td}>{student.arrival_count}</td><td style={td}>{student.departure_count}</td>
                <td style={td}>{student.last_event_type === "arrived" ? "Arrived" : student.last_event_type === "departed" ? "Departed" : "No record"}</td>
                <td style={td}>{student.last_event_at ? formatDateTime(student.last_event_at, report.timezone_name) : "—"}</td>
              </tr>)}</tbody>
            </table>
          </div>
          {report.students.length === 0 && <p style={hint}>No matching students found.</p>}
        </section>
        <section style={panel}>
          <h2 style={heading}>Attendance event history</h2>
          <p style={hint}>Latest 1,000 events, newest first. Staff names are shown where available.</p>
          {report.events_truncated && <p style={hint}>This list is limited to the latest 1,000 events. Narrow the date range or search for a student to see fewer records.</p>}
          <div style={{ overflowX: "auto" }}>
            <table style={table}>
              <thead><tr><th style={th}>Student</th><th style={th}>Event</th><th style={th}>Time</th><th style={th}>Recorded by</th><th style={th}>Source</th></tr></thead>
              <tbody>{report.events.map(event => <tr key={event.id}>
                <td style={td}>{event.student_name}</td>
                <td style={td}>{event.event_type === "arrived" ? "Arrived" : "Departed"}</td>
                <td style={td}>{formatDateTime(event.event_at, report.timezone_name)}</td>
                <td style={td}>{event.recorded_by_name || "School staff"}</td>
                <td style={td}>{event.source.replace("_", " ")}</td>
              </tr>)}</tbody>
            </table>
          </div>
          {report.events.length === 0 && <p style={hint}>No attendance events were recorded in this period.</p>}
        </section>
      </>}
    </main>
  </AppShell>;
}

function Metric({ label, value }: { label: string; value: number }) {
  return <div style={metric}><span style={metricLabel}>{label}</span><strong style={metricValue}>{value.toLocaleString()}</strong></div>;
}
const panel: React.CSSProperties = { background: "#fff", border: "1px solid #e9e4ee", borderRadius: 14, padding: 18, marginBottom: 16 };
const filters: React.CSSProperties = { display: "flex", flexWrap: "wrap", alignItems: "end", gap: 12 };
const field: React.CSSProperties = { display: "grid", gap: 6, color: "#50465a", fontSize: 13, fontWeight: 650 };
const input: React.CSSProperties = { minHeight: 42, border: "1px solid #dcd5e3", borderRadius: 8, padding: "8px 10px", background: "#fff", color: "#30243b" };
const button: React.CSSProperties = { minHeight: 42, border: 0, borderRadius: 8, padding: "0 16px", background: "#5a367d", color: "#fff", fontWeight: 700, cursor: "pointer" };
const hint: React.CSSProperties = { color: "#746b7c", fontSize: 13, margin: "8px 0 0" };
const cards: React.CSSProperties = { display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(150px,1fr))", gap: 10, marginBottom: 16 };
const metric: React.CSSProperties = { background: "#fff", border: "1px solid #e9e4ee", borderRadius: 12, padding: 14, display: "grid", gap: 7 };
const metricLabel: React.CSSProperties = { color: "#746b7c", fontSize: 12 };
const metricValue: React.CSSProperties = { color: "#30243b", fontSize: 25 };
const sectionHead: React.CSSProperties = { display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" };
const heading: React.CSSProperties = { color: "#30243b", fontSize: 18, margin: "0 0 4px" };
const table: React.CSSProperties = { width: "100%", borderCollapse: "collapse", minWidth: 650, marginTop: 10 };
const th: React.CSSProperties = { textAlign: "left", padding: "10px 8px", borderBottom: "1px solid #e9e4ee", color: "#746b7c", fontSize: 12 };
const td: React.CSSProperties = { padding: "11px 8px", borderBottom: "1px solid #f0edf3", color: "#30243b", fontSize: 13, verticalAlign: "top" };
const small: React.CSSProperties = { display: "block", color: "#746b7c", fontSize: 11, marginTop: 3 };
