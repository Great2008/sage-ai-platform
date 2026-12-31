"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile } from "@/lib/api";
import {
  AcademicSession,
  InstitutionClass,
  createAcademicSession,
  createInstitutionClass,
  getAcademicSessions,
  getInstitutionClasses,
  getInstitutionMembers,
  enrolStudent,
  getClassEnrolments,
  assignTeacher,
  getClassAssignments,
  removeTeacherAssignment,
  type InstitutionMember,
  type ClassEnrolment,
  type TeachingAssignment,
} from "@/lib/institution-academics";
import { CalendarDays, School, Plus, RefreshCw } from "lucide-react";

export default function AcademicOrganisationPage() {
  const [role, setRole] = useState<string | null>(null);
  const [sessions, setSessions] = useState<AcademicSession[]>([]);
  const [classes, setClasses] = useState<InstitutionClass[]>([]);
  const [name, setName] = useState("");
  const [startsOn, setStartsOn] = useState("");
  const [endsOn, setEndsOn] = useState("");
  const [isCurrent, setIsCurrent] = useState(true);
  const [sessionId, setSessionId] = useState("");
  const [className, setClassName] = useState("");
  const [gradeLevel, setGradeLevel] = useState("");
  const [section, setSection] = useState("");
  const [capacity, setCapacity] = useState("");
  const [students, setStudents] = useState<InstitutionMember[]>([]);
  const [teachers, setTeachers] = useState<InstitutionMember[]>([]);
  const [selectedClassId, setSelectedClassId] = useState("");
  const [selectedStudentId, setSelectedStudentId] = useState("");
  const [selectedTeacherId, setSelectedTeacherId] = useState("");
  const [assignmentSubject, setAssignmentSubject] = useState("");
  const [roster, setRoster] = useState<ClassEnrolment[]>([]);
  const [assignments, setAssignments] = useState<TeachingAssignment[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const profile = await getAuthenticatedProfile();
      setRole(profile.role);
      if (!["institution_admin", "teacher", "student"].includes(profile.role ?? "")) {
        setError("This page is available only to institution members.");
        return;
      }
      const [sessionResult, classResult] = await Promise.all([
        getAcademicSessions(),
        getInstitutionClasses(),
      ]);
      setSessions(sessionResult.sessions);
      setClasses(classResult.classes);
      setSessionId((current) => current || sessionResult.sessions.find((item) => item.is_current)?.id || sessionResult.sessions[0]?.id || "");
      setSelectedClassId((current) => current || classResult.classes[0]?.id || "");
      if (profile.role === "institution_admin") {
        const [studentResult, teacherResult] = await Promise.all([
          getInstitutionMembers("student"),
          getInstitutionMembers("teacher"),
        ]);
        setStudents(studentResult.members);
        setTeachers(teacherResult.members);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load academic organisation.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  useEffect(() => {
    if (!selectedClassId || (role !== "institution_admin" && role !== "teacher")) return;
    let cancelled = false;
    Promise.all([getClassEnrolments(selectedClassId), getClassAssignments(selectedClassId)])
      .then(([rosterResult, assignmentResult]) => {
        if (!cancelled) {
          setRoster(rosterResult.students);
          setAssignments(assignmentResult.assignments);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load class records.");
      });
    return () => { cancelled = true; };
  }, [selectedClassId, role]);

  async function addSession(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true); setError(""); setNotice("");
    try {
      const result = await createAcademicSession({ name, starts_on: startsOn, ends_on: endsOn, is_current: isCurrent });
      setSessions((current) => [result.session, ...current.map((item) => isCurrent ? { ...item, is_current: false } : item)]);
      setSessionId(result.session.id);
      setName("");
      setNotice("Academic session created.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create academic session.");
    } finally { setSaving(false); }
  }

  async function addClass(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true); setError(""); setNotice("");
    try {
      const result = await createInstitutionClass({
        academic_session_id: sessionId,
        name: className,
        grade_level: gradeLevel,
        ...(section.trim() ? { section: section.trim() } : {}),
        ...(capacity.trim() ? { capacity: Number(capacity) } : {}),
      });
      setClasses((current) => [...current, result.class]);
      setClassName(""); setGradeLevel(""); setSection(""); setCapacity("");
      setNotice("Class created.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create class.");
    } finally { setSaving(false); }
  }

  async function addStudentToClass(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedClassId || !selectedStudentId) return;
    setSaving(true); setError(""); setNotice("");
    try {
      await enrolStudent(selectedClassId, selectedStudentId);
      const result = await getClassEnrolments(selectedClassId);
      setRoster(result.students);
      setSelectedStudentId("");
      setNotice("Student enrolled in the selected class.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not enrol student.");
    } finally { setSaving(false); }
  }

  async function revokeAssignment(assignment: TeachingAssignment) {
    if (role !== "institution_admin" || !selectedClassId) return;
    if (!window.confirm(`Remove ${assignment.teacher_name} from ${assignment.subject} in this class? Historical academic records will remain.`)) return;
    setSaving(true); setError(""); setNotice("");
    try {
      await removeTeacherAssignment(selectedClassId, assignment.id);
      const result = await getClassAssignments(selectedClassId);
      setAssignments(result.assignments);
      setNotice("Teaching assignment removed. Existing results and historical records were preserved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove teaching assignment.");
    } finally { setSaving(false); }
  }

  async function addTeacherToClass(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedClassId || !selectedTeacherId || !assignmentSubject.trim()) return;
    setSaving(true); setError(""); setNotice("");
    try {
      await assignTeacher(selectedClassId, selectedTeacherId, assignmentSubject);
      const result = await getClassAssignments(selectedClassId);
      setAssignments(result.assignments);
      setSelectedTeacherId(""); setAssignmentSubject("");
      setNotice("Teacher assigned to the selected class and subject.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not assign teacher.");
    } finally { setSaving(false); }
  }

  return (
    <AppShell title="Academic Organisation">
      <main style={{ maxWidth: 1050, margin: "0 auto", padding: "12px 0 44px" }}>
        <header style={{ marginBottom: 22 }}>
          <span style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>INSTITUTION MANAGEMENT</span>
          <h1 style={{ color: "#2b2035", fontSize: 29, margin: "7px 0" }}>Academic Organisation</h1>
          <p style={{ color: "#6b6472", margin: 0, lineHeight: 1.6 }}>Manage academic sessions and organise classes within your institution.</p>
        </header>
        {notice && <p role="status" style={{ background: "#edf7f0", color: "#176b40", padding: 13, borderRadius: 10 }}>{notice}</p>}
        {error && <p role="alert" style={{ background: "#fff0f0", color: "#a23b3b", padding: 13, borderRadius: 10 }}>{error}</p>}

        {role === "institution_admin" && (
          <>
            <form onSubmit={addSession} style={panel}>
              <h2 style={heading}><CalendarDays size={19} /> Create academic session</h2>
              <div style={fields}>
                <label style={field}>Session name<input required minLength={2} maxLength={120} value={name} onChange={(event) => setName(event.target.value)} placeholder="2026/2027" style={input} /></label>
                <label style={field}>Start date<input required type="date" value={startsOn} onChange={(event) => setStartsOn(event.target.value)} style={input} /></label>
                <label style={field}>End date<input required type="date" min={startsOn || undefined} value={endsOn} onChange={(event) => setEndsOn(event.target.value)} style={input} /></label>
              </div>
              <label style={{ ...field, display: "flex", alignItems: "center", flexDirection: "row", marginBottom: 14 }}>
                <input type="checkbox" checked={isCurrent} onChange={(event) => setIsCurrent(event.target.checked)} /> Set as current session
              </label>
              <button type="submit" disabled={saving} style={primary}>{saving ? "Saving…" : "Create session"}</button>
            </form>

            <form onSubmit={addClass} style={{ ...panel, marginTop: 16 }}>
              <h2 style={heading}><Plus size={19} /> Add a class</h2>
              <div style={fields}>
                <label style={field}>Academic session<select required value={sessionId} onChange={(event) => setSessionId(event.target.value)} style={input}><option value="">Select session</option>{sessions.map((item) => <option key={item.id} value={item.id}>{item.name}{item.is_current ? " (Current)" : ""}</option>)}</select></label>
                <label style={field}>Class name<input required value={className} onChange={(event) => setClassName(event.target.value)} placeholder="JSS 2 Gold" style={input} /></label>
                <label style={field}>Grade / level<input required value={gradeLevel} onChange={(event) => setGradeLevel(event.target.value)} placeholder="JSS 2" style={input} /></label>
                <label style={field}>Section (optional)<input value={section} onChange={(event) => setSection(event.target.value)} placeholder="Gold" style={input} /></label>
                <label style={field}>Capacity (optional)<input type="number" min={1} value={capacity} onChange={(event) => setCapacity(event.target.value)} placeholder="40" style={input} /></label>
              </div>
              <button type="submit" disabled={saving || !sessionId} style={primary}>{saving ? "Saving…" : "Create class"}</button>
            </form>
          </>
        )}

        <section style={{ ...panel, marginTop: 16 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
            <h2 style={heading}><School size={19} /> Classes</h2>
            <button type="button" onClick={() => void load()} style={secondary}><RefreshCw size={15} /> Refresh</button>
          </div>
          {loading ? <p style={{ color: "#6b6472" }}>Loading classes…</p> : classes.length === 0 ? <p style={{ color: "#6b6472" }}>No classes have been created for your institution yet.</p> : classes.map((item) => (
            <article key={item.id} style={classRow}>
              <div><strong style={{ color: "#30243b" }}>{item.name}</strong><p style={{ color: "#6b6472", margin: "4px 0", fontSize: 13 }}>{item.grade_level}{item.section ? " · " + item.section : ""}</p></div>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span style={{ color: "#6b6472", fontSize: 12 }}>{sessions.find((session) => session.id === item.academic_session_id)?.name ?? "Academic session"}</span>
                {(role === "institution_admin" || role === "teacher") && <button type="button" onClick={() => setSelectedClassId(item.id)} style={selectedClassId === item.id ? primary : secondary}>{selectedClassId === item.id ? "Selected" : "Manage"}</button>}
              </div>
            </article>
          ))}
        </section>

        {(role === "institution_admin" || role === "teacher") && selectedClassId && (
          <section style={{ ...panel, marginTop: 16 }}>
            <h2 style={heading}>Class roster and teaching assignments</h2>
            {role === "institution_admin" && (
              <>
                <form onSubmit={addStudentToClass} style={{ ...fields, alignItems: "end" }}>
                  <label style={field}>Enrol an existing student
                    <select required value={selectedStudentId} onChange={(event) => setSelectedStudentId(event.target.value)} style={input}>
                      <option value="">Select student</option>
                      {students.map((student) => <option key={student.id} value={student.id}>{student.full_name} · {student.email}</option>)}
                    </select>
                  </label>
                  <button type="submit" disabled={saving || !selectedStudentId} style={primary}>Enrol student</button>
                </form>
                <form onSubmit={addTeacherToClass} style={{ ...fields, alignItems: "end" }}>
                  <label style={field}>Assign teacher
                    <select required value={selectedTeacherId} onChange={(event) => setSelectedTeacherId(event.target.value)} style={input}>
                      <option value="">Select teacher</option>
                      {teachers.map((teacher) => <option key={teacher.id} value={teacher.id}>{teacher.full_name} · {teacher.email}</option>)}
                    </select>
                  </label>
                  <label style={field}>Subject
                    <input required value={assignmentSubject} onChange={(event) => setAssignmentSubject(event.target.value)} placeholder="Mathematics" style={input} />
                  </label>
                  <button type="submit" disabled={saving || !selectedTeacherId || !assignmentSubject.trim()} style={primary}>Assign teacher</button>
                </form>
              </>
            )}
            <h3 style={{ color: "#30243b", fontSize: 15 }}>Enrolled students ({roster.length})</h3>
            {roster.length === 0 ? <p style={{ color: "#6b6472", fontSize: 13 }}>No active student enrolments.</p> : roster.map((student) => (
              <p key={student.enrolment_id} style={{ borderTop: "1px solid #eee9f2", padding: "9px 0", margin: 0, color: "#4c4058", fontSize: 13 }}>{student.full_name} · {student.email}</p>
            ))}
            <h3 style={{ color: "#30243b", fontSize: 15, marginTop: 18 }}>Assigned teachers</h3>
            {assignments.length === 0 ? <p style={{ color: "#6b6472", fontSize: 13 }}>No active teaching assignments.</p> : assignments.map((assignment) => (
              <div key={assignment.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, borderTop: "1px solid #eee9f2", padding: "9px 0", color: "#4c4058", fontSize: 13 }}>
                <span>{assignment.teacher_name} · {assignment.subject}</span>
                {role === "institution_admin" && <button type="button" disabled={saving} onClick={() => void revokeAssignment(assignment)} style={secondary}>Remove assignment</button>}
              </div>
            ))}
          </section>
        )}
      </main>
    </AppShell>
  );
}

const panel: React.CSSProperties = { background: "#fff", border: "1px solid #e8e1ef", borderRadius: 15, padding: 20 };
const heading: React.CSSProperties = { display: "flex", alignItems: "center", gap: 9, color: "#30243b", fontSize: 18, margin: "0 0 16px" };
const fields: React.CSSProperties = { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: 12, marginBottom: 16 };
const field: React.CSSProperties = { display: "grid", gap: 6, color: "#4c4058", fontSize: 13, fontWeight: 700 };
const input: React.CSSProperties = { width: "100%", boxSizing: "border-box", padding: "11px 12px", border: "1px solid #ded6e7", borderRadius: 9, font: "inherit", background: "#fff" };
const primary: React.CSSProperties = { border: 0, borderRadius: 9, padding: "11px 15px", background: "#4b267d", color: "#fff", fontWeight: 700, cursor: "pointer" };
const secondary: React.CSSProperties = { display: "inline-flex", alignItems: "center", gap: 7, border: "1px solid #d8cde3", borderRadius: 9, padding: "9px 12px", background: "#fff", color: "#4b267d", fontWeight: 700, cursor: "pointer" };
const classRow: React.CSSProperties = { display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, borderTop: "1px solid #eee9f2", padding: "14px 0" };
