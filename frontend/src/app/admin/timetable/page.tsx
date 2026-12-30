"use client";

import { useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile, sageApiFetch } from "@/lib/api";
import { CalendarDays, Clock3, Plus, RefreshCw, Send, Trash2 } from "lucide-react";

type Session = { id: string; name: string; starts_on: string; ends_on: string; is_current: boolean };
type SchoolClass = { id: string; academic_session_id: string; name: string; grade_level: string; section: string | null };
type Assignment = { id: string; teacher_user_id: string; teacher_name: string; subject: string };
type Timetable = { id: string; class_id: string; academic_session_id: string; title: string; status: string; slot_count: number; published_at: string | null };
type Slot = { id: string; teaching_assignment_id: string; subject: string; teacher_name: string; day_of_week: number; starts_at: string; ends_at: string; room: string | null; lesson_topic: string | null };

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const panel = { background: "#fff", border: "1px solid #e8e2ef", borderRadius: 16, padding: 20, marginBottom: 18 };
const field = { display: "grid", gap: 6, fontSize: 13, fontWeight: 600 } as const;
const input = { padding: "11px 12px", border: "1px solid #d9d2e2", borderRadius: 9, width: "100%", minWidth: 0, background: "#fff" } as const;
const primary = { border: 0, borderRadius: 9, padding: "11px 16px", background: "#4b267d", color: "#fff", fontWeight: 700, cursor: "pointer" } as const;
const secondary = { border: "1px solid #d9d2e2", borderRadius: 9, padding: "9px 12px", background: "#fff", color: "#40334e", fontWeight: 600, cursor: "pointer" } as const;
const cell = { padding: 10, borderBottom: "1px solid #f0ecf4", fontSize: 13, color: "#342a40", verticalAlign: "middle" } as const;

export default function TimetablePage() {
  const [role, setRole] = useState<string | null>(null);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [classes, setClasses] = useState<SchoolClass[]>([]);
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [timetables, setTimetables] = useState<Timetable[]>([]);
  const [slots, setSlots] = useState<Slot[]>([]);
  const [sessionId, setSessionId] = useState("");
  const [classId, setClassId] = useState("");
  const [timetable, setTimetable] = useState<Timetable | null>(null);
  const [title, setTitle] = useState("Weekly class timetable");
  const [assignmentId, setAssignmentId] = useState("");
  const [day, setDay] = useState("1");
  const [startsAt, setStartsAt] = useState("08:00");
  const [endsAt, setEndsAt] = useState("08:40");
  const [room, setRoom] = useState("");
  const [topic, setTopic] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadBase = useCallback(async () => {
    setError("");
    try {
      const [profile, sessionResult, classResult] = await Promise.all([
        getAuthenticatedProfile(),
        sageApiFetch<{ sessions: Session[] }>("/api/v1/institutions/academic/sessions"),
        sageApiFetch<{ classes: SchoolClass[] }>("/api/v1/institutions/academic/classes"),
      ]);
      setRole(profile.role);
      setSessions(sessionResult.sessions);
      setClasses(classResult.classes);
      const current = sessionResult.sessions.find(item => item.is_current) || sessionResult.sessions[0];
      if (current) setSessionId(current.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load school timetable data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void loadBase(); }, [loadBase]);

  const loadSessionTimetables = useCallback(async () => {
    if (!sessionId) { setTimetables([]); return; }
    try {
      const result = await sageApiFetch<{ timetables: Timetable[] }>(
        "/api/v1/institutions/academic/timetables?academic_session_id=" + encodeURIComponent(sessionId)
      );
      setTimetables(result.timetables);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load timetables.");
    }
  }, [sessionId]);

  useEffect(() => { void loadSessionTimetables(); }, [loadSessionTimetables]);

  const loadClassTimetable = useCallback(async () => {
    if (!classId) {
      setTimetable(null); setSlots([]); setAssignments([]);
      return;
    }
    setError("");
    try {
      if (role === "student") {
        setAssignments([]);
      } else {
        const assignmentResult = await sageApiFetch<{ assignments: Assignment[] }>(
          "/api/v1/institutions/academic/classes/" + classId + "/assignments"
        );
        setAssignments(assignmentResult.assignments);
      }
      const existing = timetables.find(item => item.class_id === classId) || null;
      setTimetable(existing);
      setSlots([]);
      if (existing) {
        const result = await sageApiFetch<{ timetable: Timetable; slots: Slot[] }>(
          "/api/v1/institutions/academic/timetables/" + existing.id
        );
        setTimetable(result.timetable);
        setSlots(result.slots);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load this class timetable.");
    }
  }, [classId, timetables, role]);

  useEffect(() => { void loadClassTimetable(); }, [loadClassTimetable]);

  const visibleClasses = classes.filter(item => item.academic_session_id === sessionId);

  async function createTimetable() {
    if (!classId || !sessionId) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await sageApiFetch<{ timetable: Timetable }>("/api/v1/institutions/academic/timetables", {
        method: "POST",
        body: JSON.stringify({ academic_session_id: sessionId, class_id: classId, title: title.trim() }),
      });
      setTimetable(result.timetable);
      setNotice("Draft timetable created.");
      await loadSessionTimetables();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not create timetable.");
    } finally { setBusy(false); }
  }

  async function addSlot() {
    if (!timetable || !assignmentId) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await sageApiFetch("/api/v1/institutions/academic/timetables/" + timetable.id + "/slots", {
        method: "POST",
        body: JSON.stringify({
          teaching_assignment_id: assignmentId,
          day_of_week: Number(day),
          starts_at: startsAt,
          ends_at: endsAt,
          room: room.trim() || null,
          lesson_topic: topic.trim() || null,
        }),
      });
      setNotice("Lesson added to the timetable.");
      setAssignmentId(""); setTopic("");
      await loadClassTimetable();
      await loadSessionTimetables();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not add lesson.");
    } finally { setBusy(false); }
  }

  async function removeSlot(slotId: string) {
    if (!window.confirm("Remove this lesson from the draft timetable?")) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await sageApiFetch("/api/v1/institutions/academic/timetable-slots/" + slotId, { method: "DELETE" });
      setNotice("Lesson removed.");
      await loadClassTimetable();
      await loadSessionTimetables();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not remove lesson.");
    } finally { setBusy(false); }
  }

  async function changeTimetableState(action: "publish" | "archive") {
    if (!timetable) return;
    if (action === "archive" && !window.confirm("Archive this timetable? It will no longer be visible as the current timetable.")) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await sageApiFetch<{ timetable: Timetable }>(
        "/api/v1/institutions/academic/timetables/" + timetable.id + "/" + action,
        { method: "POST" }
      );
      if (action === "archive") {
        setTimetable(null);
        setSlots([]);
      } else {
        setTimetable(result.timetable);
      }
      setNotice(action === "publish" ? "Timetable published to the class." : "Timetable archived.");
      await loadSessionTimetables();
      if (action === "publish") await loadClassTimetable();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not update timetable.");
    } finally { setBusy(false); }
  }

  const canManage = role === "institution_admin";
  const selectedClass = visibleClasses.find(item => item.id === classId);

  return <AppShell title="School Timetable">
    <main style={{ maxWidth: 1100, margin: "0 auto", padding: "12px 0 48px" }}>
      <header style={{ marginBottom: 22 }}>
        <p style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>ACADEMIC OPERATIONS</p>
        <h1 style={{ color: "#2b2035", fontSize: 29, margin: "7px 0", display: "flex", alignItems: "center", gap: 10 }}><CalendarDays/> School Timetable</h1>
        <p style={{ color: "#6b6472", lineHeight: 1.6 }}>Build weekly class schedules with automatic class, teacher and room clash checks. Published timetables are visible to assigned teachers and enrolled students.</p>
      </header>
      {notice && <p role="status" style={{ background: "#edf7f0", color: "#176b40", padding: 13, borderRadius: 10 }}>{notice}</p>}
      {error && <p role="alert" style={{ background: "#fff0f0", color: "#a23b3b", padding: 13, borderRadius: 10 }}>{error}</p>}
      {loading ? <p>Loading timetable data…</p> : <>
        <section style={panel}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(220px,1fr))", gap: 12 }}>
            <label style={field}>Academic session
              <select style={input} value={sessionId} onChange={e => { setSessionId(e.target.value); setClassId(""); setTimetable(null); setSlots([]); }}>
                <option value="">Choose session…</option>
                {sessions.map(item => <option key={item.id} value={item.id}>{item.name}{item.is_current ? " · Current" : ""}</option>)}
              </select>
            </label>
            <label style={field}>Class
              <select style={input} value={classId} onChange={e => setClassId(e.target.value)} disabled={!sessionId}>
                <option value="">Choose class…</option>
                {visibleClasses.map(item => <option key={item.id} value={item.id}>{item.name} · {item.grade_level}{item.section ? " · " + item.section : ""}</option>)}
              </select>
            </label>
          </div>
        </section>

        {canManage && classId && !timetable && <section style={panel}>
          <h2 style={{ marginTop: 0 }}>Create timetable</h2>
          <label style={field}>Timetable title<input style={input} value={title} onChange={e => setTitle(e.target.value)} maxLength={160}/></label>
          <button type="button" disabled={busy || !title.trim()} style={{ ...primary, marginTop: 12 }} onClick={() => void createTimetable()}>{busy ? "Creating…" : "Create draft timetable"}</button>
        </section>}

        {timetable && <>
          <section style={panel}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
              <div><h2 style={{ margin: "0 0 5px" }}>{timetable.title}</h2><p style={{ margin: 0, color: "#6b6472" }}>{selectedClass?.name || "Class"} · {slots.length} lessons · Status: <strong>{timetable.status}</strong></p></div>
              {canManage && timetable.status === "draft" && <button type="button" disabled={busy || slots.length === 0} style={primary} onClick={() => void changeTimetableState("publish")}><Send size={15} style={{ verticalAlign: "middle", marginRight: 6 }}/>Publish timetable</button>}
              {canManage && timetable.status === "published" && <button type="button" disabled={busy} style={secondary} onClick={() => void changeTimetableState("archive")}>Archive timetable</button>}
            </div>
          </section>

          {canManage && timetable.status === "draft" && <section style={panel}>
            <h2 style={{ marginTop: 0 }}>Add a lesson period</h2>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(180px,1fr))", gap: 12 }}>
              <label style={field}>Subject and teacher<select style={input} value={assignmentId} onChange={e => setAssignmentId(e.target.value)}><option value="">Choose assignment…</option>{assignments.map(item => <option key={item.id} value={item.id}>{item.subject} · {item.teacher_name}</option>)}</select></label>
              <label style={field}>Day<select style={input} value={day} onChange={e => setDay(e.target.value)}>{DAYS.map((item,index)=><option key={item} value={index+1}>{item}</option>)}</select></label>
              <label style={field}>Starts<input style={input} type="time" value={startsAt} onChange={e => setStartsAt(e.target.value)}/></label>
              <label style={field}>Ends<input style={input} type="time" value={endsAt} onChange={e => setEndsAt(e.target.value)}/></label>
              <label style={field}>Room (optional)<input style={input} value={room} onChange={e => setRoom(e.target.value)} maxLength={100}/></label>
              <label style={field}>Lesson topic (optional)<input style={input} value={topic} onChange={e => setTopic(e.target.value)} maxLength={250}/></label>
            </div>
            <button type="button" disabled={busy || !assignmentId} style={{ ...primary, marginTop: 14 }} onClick={() => void addSlot()}><Plus size={15} style={{ verticalAlign: "middle", marginRight: 6 }}/>Add lesson</button>
            <p style={{ color: "#6b6472", fontSize: 12, marginBottom: 0 }}>The system rejects overlapping periods for the same class, teacher or room.</p>
          </section>}

          <section style={panel}>
            <h2 style={{ marginTop: 0 }}>Weekly schedule</h2>
            {slots.length === 0 ? <p style={{ color: "#6b6472" }}>No lessons have been added yet.</p> : <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", minWidth: 680 }}>
                <thead><tr>{["Day","Time","Subject","Teacher","Room","Topic",...(canManage && timetable.status === "draft" ? [""] : [])].map((item,index)=><th key={index} style={{ textAlign: "left", padding: 10, borderBottom: "1px solid #e8e2ef", color: "#6b6472", fontSize: 12 }}>{item}</th>)}</tr></thead>
                <tbody>{slots.map(slot=><tr key={slot.id}>
                  <td style={cell}>{DAYS[slot.day_of_week-1]}</td><td style={cell}><Clock3 size={13} style={{ verticalAlign: "middle", marginRight: 5 }}/>{slot.starts_at}–{slot.ends_at}</td><td style={cell}>{slot.subject}</td><td style={cell}>{slot.teacher_name}</td><td style={cell}>{slot.room || "—"}</td><td style={cell}>{slot.lesson_topic || "—"}</td>
                  {canManage && timetable.status === "draft" && <td style={cell}><button aria-label="Remove lesson" title="Remove lesson" disabled={busy} onClick={() => void removeSlot(slot.id)} style={{ ...secondary, padding: 7 }}><Trash2 size={14}/></button></td>}
                </tr>)}</tbody>
              </table>
            </div>}
          </section>
        </>}
        <button type="button" onClick={() => { void loadBase(); void loadSessionTimetables(); }} style={secondary}><RefreshCw size={14} style={{ verticalAlign: "middle", marginRight: 6 }}/>Refresh</button>
      </>}
    </main>
  </AppShell>;
}
