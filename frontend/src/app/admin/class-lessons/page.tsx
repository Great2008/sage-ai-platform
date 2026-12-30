"use client";

import { Fragment, useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile } from "@/lib/api";
import { getInstitutionClasses, type InstitutionClass } from "@/lib/institution-academics";
import { assignLessonToClass, getClassAssignedLessons, getClassLearningActivity, getAvailableClassLessons, updateClassLessonDueDate, removeClassLesson, type ClassAssignedLesson, type ClassLearningActivity } from "@/lib/class-lessons";
import { BookOpen, RefreshCw, Users } from "lucide-react";

type AssignableLesson = { id: string; title: string; subject: string; topic: string; institution_id: string; version: { status: string } };

export default function ClassLessonsPage() {
  const [role, setRole] = useState("");
  const [classes, setClasses] = useState<InstitutionClass[]>([]);
  const [classId, setClassId] = useState("");
  const [library, setLibrary] = useState<AssignableLesson[]>([]);
  const [assigned, setAssigned] = useState<ClassAssignedLesson[]>([]);
  const [activity, setActivity] = useState<ClassLearningActivity | null>(null);
  const [lessonId, setLessonId] = useState("");
  const [dueAt, setDueAt] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [expandedStudentId, setExpandedStudentId] = useState<string | null>(null);
  const [editingAssignmentId, setEditingAssignmentId] = useState<string | null>(null);
  const [dueDateDraft, setDueDateDraft] = useState("");
  const [removingAssignmentId, setRemovingAssignmentId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [profile, classResult] = await Promise.all([getAuthenticatedProfile(), getInstitutionClasses()]);
      if (profile.role !== "institution_admin" && profile.role !== "teacher") throw new Error("Class lesson management is available to institution administrators and teachers.");
      setRole(profile.role ?? "");
      setClasses(classResult.classes);
      setClassId((current) => current || classResult.classes[0]?.id || "");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not load class lessons."); }
    finally { setLoading(false); }
  }, []);

  const loadClass = useCallback(async (id: string) => {
    if (!id) { setAssigned([]); setActivity(null); return; }
    try {
      const [lessonResult, activityResult, availableResult] = await Promise.all([getClassAssignedLessons(id), getClassLearningActivity(id), getAvailableClassLessons(id)]);
      setAssigned(lessonResult.lessons); setActivity(activityResult); setLibrary(availableResult.lessons);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not load class activity."); }
  }, []);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => { if (classId) void loadClass(classId); }, [classId, loadClass]);

  async function assign(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!classId || !lessonId) return;
    setSaving(true); setError(""); setNotice("");
    try {
      await assignLessonToClass(classId, lessonId, dueAt ? new Date(dueAt).toISOString() : undefined);
      setLessonId(""); setDueAt(""); await loadClass(classId); setNotice("Published lesson assigned to the class.");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not assign this lesson."); }
    finally { setSaving(false); }
  }

  function toLocalDateTime(value: string | null) {
    if (!value) return "";
    const date = new Date(value);
    const offset = date.getTimezoneOffset() * 60000;
    return new Date(date.getTime() - offset).toISOString().slice(0, 16);
  }

  async function saveDueDate(assignmentId: string) {
    if (!classId) return;
    setSaving(true); setError(""); setNotice("");
    try {
      await updateClassLessonDueDate(classId, assignmentId, dueDateDraft ? new Date(dueDateDraft).toISOString() : null);
      setEditingAssignmentId(null); setDueDateDraft("");
      await loadClass(classId);
      setNotice("Assignment due date updated.");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not update the due date."); }
    finally { setSaving(false); }
  }

  async function confirmRemoveAssignment(assignmentId: string) {
    if (!classId) return;
    setSaving(true); setError(""); setNotice("");
    try {
      await removeClassLesson(classId, assignmentId);
      setRemovingAssignmentId(null);
      await loadClass(classId);
      setNotice("Lesson removed from this class. Existing learner progress has been retained.");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not remove this assignment."); }
    finally { setSaving(false); }
  }

  const assignedIds = new Set(assigned.map((item) => item.lesson_id));
  const available = library.filter((item) => !assignedIds.has(item.id));

  return (
    <AppShell title="Class Lessons">
      <main style={{ maxWidth: 1100, margin: "0 auto", padding: "12px 0 44px" }}>
        <header style={{ marginBottom: 22 }}>
          <span style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>INSTITUTION LEARNING</span>
          <h1 style={{ color: "#2b2035", fontSize: 29, margin: "7px 0" }}>Class lessons and activity</h1>
          <p style={{ color: "#6b6472", margin: 0, lineHeight: 1.6 }}>Assign approved institutional lessons and review class participation. Activity is descriptive and does not change learner mastery.</p>
        </header>
        {error && <p role="alert" style={alert}>{error}</p>}
        {notice && <p role="status" style={noticeStyle}>{notice}</p>}
        <section style={panel}>
          <label style={field}>Class
            <select value={classId} onChange={(event) => setClassId(event.target.value)} style={input}>
              <option value="">Select a class</option>
              {classes.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.grade_level}{item.section ? " · " + item.section : ""}</option>)}
            </select>
          </label>
          <button type="button" onClick={() => { void load(); if (classId) void loadClass(classId); }} style={secondary}><RefreshCw size={15} /> Refresh</button>
        </section>
        {(role === "institution_admin" || role === "teacher") && classId && (
          <form onSubmit={assign} style={{ ...panel, marginTop: 16 }}>
            <h2 style={heading}><BookOpen size={19} /> Assign a published lesson for this class</h2>
            <div style={fields}>
              <label style={field}>Institution lesson
                <select required value={lessonId} onChange={(event) => setLessonId(event.target.value)} style={input}>
                  <option value="">Select a lesson</option>
                  {available.map((item) => <option key={item.id} value={item.id}>{item.title} · {item.subject}</option>)}
                </select>
              </label>
              <label style={field}>Due date (optional)<input type="datetime-local" value={dueAt} onChange={(event) => setDueAt(event.target.value)} style={input} /></label>
            </div>
            <button type="submit" disabled={saving || !lessonId} style={primary}>{saving ? "Assigning…" : "Assign lesson"}</button>
          </form>
        )}
        {classId && <>
          <section style={{ ...panel, marginTop: 16 }}>
            <h2 style={heading}>Assigned lessons ({assigned.length})</h2>
            {loading ? <p>Loading…</p> : assigned.length === 0 ? <p style={muted}>No lessons have been assigned to this class.</p> : assigned.map((item) => (
              <article key={item.id} style={{ ...lessonRow, alignItems: "flex-start", flexWrap: "wrap" }}>
                <div style={{ minWidth: 180, flex: "1 1 220px" }}><b style={{ color: "#30243b" }}>{item.title}</b><p style={muted}>{item.subject} · {item.topic} · {item.estimated_minutes} min</p><small style={{ color: "#6b6472" }}>{item.due_at ? `Due ${new Date(item.due_at).toLocaleString()}` : "No due date"}</small></div>
                {editingAssignmentId === item.id ? <div style={{ display: "flex", gap: 7, flexWrap: "wrap", alignItems: "center" }}>
                  <label style={field}>New due date<input aria-label={`Due date for ${item.title}`} type="datetime-local" value={dueDateDraft} onChange={(event) => setDueDateDraft(event.target.value)} style={input} /></label>
                  <button type="button" disabled={saving} onClick={() => void saveDueDate(item.id)} style={secondary}>{saving ? "Saving…" : "Save"}</button>
                  <button type="button" disabled={saving} onClick={() => { setEditingAssignmentId(null); setDueDateDraft(""); }} style={secondary}>Cancel</button>
                </div> : removingAssignmentId === item.id ? <div style={{ display: "flex", gap: 7, alignItems: "center", flexWrap: "wrap" }}>
                  <span style={{ color: "#9a3b3b", fontSize: 12 }}>Remove from class?</span>
                  <button type="button" disabled={saving} onClick={() => void confirmRemoveAssignment(item.id)} style={danger}>{saving ? "Removing…" : "Confirm remove"}</button>
                  <button type="button" disabled={saving} onClick={() => setRemovingAssignmentId(null)} style={secondary}>Keep</button>
                </div> : <div style={{ display: "flex", gap: 7, flexWrap: "wrap" }}>
                  <button type="button" disabled={saving} onClick={() => { setEditingAssignmentId(item.id); setRemovingAssignmentId(null); setDueDateDraft(toLocalDateTime(item.due_at)); }} style={secondary}>Edit due date</button>
                  <button type="button" disabled={saving} onClick={() => { setRemovingAssignmentId(item.id); setEditingAssignmentId(null); }} style={danger}>Remove</button>
                </div>}
              </article>
            ))}
          </section>
          {activity && <section style={{ ...panel, marginTop: 16 }}>
            <h2 style={heading}><Users size={19} /> Learning activity</h2>
            <div style={metrics}>
              <Metric label="Active students" value={activity.totals.active_students} />
              <Metric label="Assigned lessons" value={activity.totals.assigned_lessons} />
              <Metric label="Started activities" value={activity.totals.started_activities} />
              <Metric label="Completed activities" value={activity.totals.completed_activities} />
              <Metric label="Not started" value={activity.totals.not_started_activities} />
            </div>
            <div style={{ overflowX: "auto", marginTop: 18 }}>
              <table style={{ width: "100%", borderCollapse: "collapse", minWidth: 650 }}>
                <thead><tr>{["Student", "Assigned", "Started", "Completed", "Last activity"].map((label) => <th key={label} style={th}>{label}</th>)}</tr></thead>
                <tbody>{activity.students.map((student) => <Fragment key={student.student_id}>
                  <tr key={student.student_id}>
                    <td style={td}><button type="button" aria-expanded={expandedStudentId === student.student_id} aria-controls={`student-lessons-${student.student_id}`} onClick={() => setExpandedStudentId((current) => current === student.student_id ? null : student.student_id)} style={studentButton}>{expandedStudentId === student.student_id ? "Hide" : "View"} · <b>{student.student_name}</b></button></td>
                    <td style={td}>{student.assigned_lessons}</td>
                    <td style={td}>{student.started_lessons}</td>
                    <td style={td}>{student.completed_lessons}</td>
                    <td style={td}>{student.last_activity_at ? new Date(student.last_activity_at).toLocaleString() : "—"}</td>
                  </tr>
                  <tr id={`student-lessons-${student.student_id}`} hidden={expandedStudentId !== student.student_id}><td colSpan={5} style={{ ...td, background: "#faf8fc" }}>
                    <strong style={{ color: "#30243b" }}>Assigned lesson progress</strong>
                    {student.lessons.length ? <div style={{ display: "grid", gap: 8, marginTop: 10 }}>{student.lessons.map((lesson) => <div key={lesson.assignment_id} style={studentLessonRow}>
                      <span style={{ color: "#342a3d", fontWeight: 600 }}>{lesson.title}</span>
                      <span style={{ color: lesson.status === "completed" ? "#176b40" : lesson.status === "in_progress" ? "#805b19" : "#6b6472", fontWeight: 700, fontSize: 12 }}>{lesson.status === "not_started" ? "Not started" : lesson.status === "in_progress" ? "In progress" : "Completed"}</span>
                      <small style={{ color: "#6b6472" }}>{lesson.last_activity_at ? new Date(lesson.last_activity_at).toLocaleString() : "No activity yet"}</small>
                    </div>)}</div> : <p style={muted}>No lessons are currently assigned.</p>}
                  </td></tr>
                </Fragment>)}
                {activity.students.length === 0 && <tr><td colSpan={5} style={td}>No active students are enrolled in this class.</td></tr>}</tbody>
              </table>
            </div>
            <p style={{ ...muted, marginTop: 12 }}>Progress is based on recorded lesson activity only. It is not an assessment of mastery.</p>
          </section>}
        </>}
        {!loading && classes.length === 0 && <p style={muted}>No authorised classes are available.</p>}
      </main>
    </AppShell>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return <article style={metric}><span>{label}</span><strong>{value}</strong></article>;
}

const panel: React.CSSProperties = { background: "#fff", border: "1px solid #e8e1ef", borderRadius: 15, padding: 20 };
const heading: React.CSSProperties = { display: "flex", alignItems: "center", gap: 9, color: "#30243b", fontSize: 18, margin: "0 0 16px" };
const field: React.CSSProperties = { display: "grid", gap: 6, color: "#4c4058", fontSize: 13, fontWeight: 700 };
const fields: React.CSSProperties = { display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(220px,1fr))", gap: 12, marginBottom: 14 };
const input: React.CSSProperties = { width: "100%", boxSizing: "border-box", padding: "11px 12px", border: "1px solid #ded6e7", borderRadius: 9, font: "inherit", background: "#fff" };
const primary: React.CSSProperties = { border: 0, borderRadius: 9, padding: "11px 15px", background: "#4b267d", color: "#fff", fontWeight: 700, cursor: "pointer" };
const secondary: React.CSSProperties = { display: "inline-flex", alignItems: "center", gap: 7, border: "1px solid #d8cde3", borderRadius: 9, padding: "9px 12px", background: "#fff", color: "#4b267d", fontWeight: 700, cursor: "pointer" };
const lessonRow: React.CSSProperties = { display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, borderTop: "1px solid #eee9f2", padding: "13px 0" };
const muted: React.CSSProperties = { color: "#6b6472", margin: "4px 0", fontSize: 13 };
const alert: React.CSSProperties = { background: "#fff0f0", color: "#a23b3b", padding: 13, borderRadius: 10 };
const noticeStyle: React.CSSProperties = { background: "#edf7f0", color: "#176b40", padding: 13, borderRadius: 10 };
const danger: React.CSSProperties = { border: "1px solid #edcaca", borderRadius: 9, padding: "9px 12px", background: "#fff5f5", color: "#9a3b3b", fontWeight: 700, cursor: "pointer" };
const metrics: React.CSSProperties = { display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(140px,1fr))", gap: 10 };
const metric: React.CSSProperties = { background: "#faf8fc", border: "1px solid #eee9f2", borderRadius: 10, padding: 13, display: "flex", flexDirection: "column", gap: 7, color: "#6b6472", fontSize: 12 };
const th: React.CSSProperties = { textAlign: "left", borderBottom: "1px solid #e8e2ee", padding: "10px 8px", color: "#655b70", fontSize: 12 };
const studentButton: React.CSSProperties = { border: 0, padding: 0, background: "transparent", color: "#4b267d", cursor: "pointer", textAlign: "left", font: "inherit" };
const studentLessonRow: React.CSSProperties = { display: "grid", gridTemplateColumns: "minmax(140px,1fr) auto minmax(120px,auto)", gap: 12, alignItems: "center", borderTop: "1px solid #e8e2ee", padding: "9px 0" };
const td: React.CSSProperties = { borderBottom: "1px solid #eeeaf1", padding: "12px 8px", color: "#342a3d", fontSize: 13 };
