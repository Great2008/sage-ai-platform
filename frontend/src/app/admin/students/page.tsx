"use client";

import { ChangeEvent, FormEvent, useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile } from "@/lib/api";
import { InstitutionClass, getInstitutionClasses } from "@/lib/institution-academics";
import {
  BulkResult,
  BulkRow,
  LinkRequest,
  RosterStudent,
  approveLinkRequest,
  bulkStudents,
  createStudent,
  getLinkRequests,
  getSchoolCode,
  getStudents,
  rejectLinkRequest,
  rotateSchoolCode,
  updateStudent,
} from "@/lib/school-roster";
import { Copy, KeyRound, RefreshCw, Upload, UserPlus } from "lucide-react";

const TEMPLATE = "admission_number,full_name,class_name,guardian_name,guardian_phone\nRC/2024/001,Ada Obi,JSS1 Emerald,Mrs Obi,08012345678\n";

// Reads a simple CSV file. Quoted fields and commas inside quotes are supported.
function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (ch === '"') quoted = false;
      else field += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === ",") { row.push(field); field = ""; }
    else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      row.push(field); field = "";
      if (row.some((cell) => cell.trim())) rows.push(row);
      row = [];
    } else field += ch;
  }
  row.push(field);
  if (row.some((cell) => cell.trim())) rows.push(row);
  return rows;
}

export default function StudentsPage() {
  const [role, setRole] = useState<string | null>(null);
  const [schoolCode, setSchoolCode] = useState("");
  const [classes, setClasses] = useState<InstitutionClass[]>([]);
  const [students, setStudents] = useState<RosterStudent[]>([]);
  const [allStudents, setAllStudents] = useState<RosterStudent[]>([]);
  const [requests, setRequests] = useState<LinkRequest[]>([]);
  const [picked, setPicked] = useState<Record<string, string>>({});
  const [newClass, setNewClass] = useState<Record<string, string>>({});
  const [newAdmission, setNewAdmission] = useState<Record<string, string>>({});
  const [search, setSearch] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [admission, setAdmission] = useState("");
  const [fullName, setFullName] = useState("");
  const [classId, setClassId] = useState("");
  const [guardianName, setGuardianName] = useState("");
  const [guardianPhone, setGuardianPhone] = useState("");
  const [importResult, setImportResult] = useState<BulkResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadStudents = useCallback(async () => {
    const result = await getStudents({ classId: classFilter || undefined, q: search });
    setStudents(result.students);
  }, [classFilter, search]);

  // The school code, classes, requests and the full list used for matching. Loaded once, and again after a change.
  const loadMeta = useCallback(async () => {
    setError("");
    try {
      const [code, classResult, requestResult, everyone] = await Promise.all([getSchoolCode(), getInstitutionClasses(), getLinkRequests(), getStudents()]);
      setSchoolCode(code.school_code);
      setClasses(classResult.classes.filter((item) => item.is_active));
      setRequests(requestResult.requests);
      setAllStudents(everyone.students);
      setPicked((current) => ({
        ...Object.fromEntries(requestResult.requests.filter((r) => r.suggested_id && !r.suggested_taken).map((r) => [r.link_ref, r.suggested_id as string])),
        ...current,
      }));
      setNewClass((current) => ({
        ...Object.fromEntries(requestResult.requests.filter((r) => r.requested_class_id).map((r) => [r.link_ref, r.requested_class_id as string])),
        ...current,
      }));
      setNewAdmission((current) => ({
        ...Object.fromEntries(requestResult.requests.filter((r) => r.claimed_admission_number).map((r) => [r.link_ref, r.claimed_admission_number as string])),
        ...current,
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load this page.");
    }
  }, []);

  useEffect(() => {
    getAuthenticatedProfile().then((profile) => setRole(profile.role)).catch(() => setRole(null));
  }, []);

  useEffect(() => {
    if (role === "institution_admin") void loadMeta();
  }, [role, loadMeta]);

  useEffect(() => {
    if (role !== "institution_admin") return;
    const timer = setTimeout(() => {
      loadStudents().catch((err) => setError(err instanceof Error ? err.message : "Could not load students."));
    }, 250);
    return () => clearTimeout(timer);
  }, [role, loadStudents]);

  async function run(action: () => Promise<unknown>, success: string) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await action();
      setNotice(success);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  async function copyCode() {
    try { await navigator.clipboard.writeText(schoolCode); setNotice("School code copied."); }
    catch { setNotice(`Your school code is ${schoolCode}.`); }
  }

  async function rotate() {
    if (!window.confirm("Make a new school code? The old code stops working for new requests. Students already linked stay linked.")) return;
    await run(async () => setSchoolCode((await rotateSchoolCode()).school_code), "New school code created.");
  }

  async function addStudent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await run(async () => {
      await createStudent({
        admission_number: admission, full_name: fullName,
        ...(classId ? { class_id: classId } : {}),
        ...(guardianName.trim() ? { guardian_name: guardianName } : {}),
        ...(guardianPhone.trim() ? { guardian_phone: guardianPhone } : {}),
      });
      setAdmission(""); setFullName(""); setGuardianName(""); setGuardianPhone("");
      await Promise.all([loadStudents(), loadMeta()]);
    }, "Student added.");
  }

  async function importFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setImportResult(null);
    await run(async () => {
      const rows = parseCsv(await file.text());
      const header = (rows.shift() ?? []).map((cell) => cell.trim().toLowerCase());
      const column = (name: string) => header.indexOf(name);
      if (column("admission_number") < 0 || column("full_name") < 0) {
        throw new Error("The file needs admission_number and full_name columns. Use the template.");
      }
      const items: BulkRow[] = rows.map((cells) => {
        const get = (name: string) => (column(name) >= 0 ? (cells[column(name)] ?? "").trim() : "");
        return {
          admission_number: get("admission_number"), full_name: get("full_name"),
          ...(get("class_name") ? { class_name: get("class_name") } : {}),
          ...(get("guardian_name") ? { guardian_name: get("guardian_name") } : {}),
          ...(get("guardian_phone") ? { guardian_phone: get("guardian_phone") } : {}),
        };
      });
      if (items.length === 0) throw new Error("The file has no students.");
      setImportResult(await bulkStudents(items));
      await Promise.all([loadStudents(), loadMeta()]);
    }, "Import finished.");
  }

  function downloadTemplate() {
    const url = URL.createObjectURL(new Blob([TEMPLATE], { type: "text/csv" }));
    const link = Object.assign(document.createElement("a"), { href: url, download: "students_template.csv" });
    link.click();
    URL.revokeObjectURL(url);
  }

  async function decide(request: LinkRequest, action: "approve" | "new" | "reject") {
    await run(async () => {
      if (action === "reject") await rejectLinkRequest(request.link_ref);
      else if (action === "new") await approveLinkRequest(request.link_ref, {
        create_student: true,
        admission_number: (newAdmission[request.link_ref] ?? request.claimed_admission_number ?? "").trim(),
        ...(newClass[request.link_ref] || request.requested_class_id ? { class_id: newClass[request.link_ref] || request.requested_class_id as string } : {}),
      });
      else await approveLinkRequest(request.link_ref, {
        school_student_id: picked[request.link_ref],
        ...(newClass[request.link_ref] || request.requested_class_id ? { class_id: newClass[request.link_ref] || request.requested_class_id as string } : {}),
      });
      await Promise.all([loadMeta(), loadStudents()]);
    }, action === "reject" ? "Request rejected." : "Request approved.");
  }

  async function changeClass(student: RosterStudent, value: string) {
    await run(async () => { await updateStudent(student.id, { class_id: value || null }); await Promise.all([loadStudents(), loadMeta()]); }, "Class updated.");
  }

  async function markLeft(student: RosterStudent) {
    if (!window.confirm(`Mark ${student.full_name} as having left the school?`)) return;
    await run(async () => { await updateStudent(student.id, { status: "left" }); await Promise.all([loadStudents(), loadMeta()]); }, "Student marked as left.");
  }

  return (
    <AppShell title="Students">
      <div className="sg-page">
        <header style={{ marginBottom: 22 }}>
          <p className="sg-eyebrow">INSTITUTION MANAGEMENT</p>
          <h1 className="sg-h1">Students</h1>
          <p className="sg-muted">Your school&apos;s own student list, and the requests from students who want to link their KNOVA account.</p>
        </header>
        {role !== null && role !== "institution_admin" && <p className="sg-muted">Only institution administrators can manage students.</p>}
        {notice && <p role="status" className="sg-notice sg-notice-ok">{notice}</p>}
        {error && <p role="alert" className="sg-notice sg-notice-err">{error}</p>}

        {role === "institution_admin" && (
          <>
            <section className="sg-card">
              <h2 className="sg-h2"><KeyRound size={19} /> Your school code</h2>
              <p className="sg-muted">Students enter this code in KNOVA, under My school. Each request waits here for your approval.</p>
              <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 14 }}>
                <strong className="sg-code">{schoolCode || "········"}</strong>
                <button type="button" onClick={copyCode} className="sg-btn sg-btn-ghost"><Copy size={15} /> Copy</button>
                <button type="button" disabled={busy} onClick={rotate} className="sg-btn sg-btn-ghost"><RefreshCw size={15} /> New code</button>
              </div>
            </section>

            <section className="sg-card">
              <h2 className="sg-h2">Requests to link ({requests.length})</h2>
              {requests.length === 0 && <p className="sg-muted">No requests waiting.</p>}
              {requests.map((request) => (
                <div key={request.link_ref} className="sg-row">
                  <div style={{ flex: "1 1 280px" }}>
                    <strong style={{ fontSize: 17 }}>{request.display_name}</strong>
                    <div className="sg-muted">
                      {request.requested_class ? `Requested class: ${request.requested_class} · ` : ""}
                      {request.claimed_admission_number ? `Admission number given: ${request.claimed_admission_number} · ` : ""}
                      {new Date(request.requested_at).toLocaleDateString()}
                    </div>
                    {request.suggested_id && !request.suggested_taken && <div className="sg-muted" style={{ color: "#176b40" }}>Matches {request.suggested_name}{request.suggested_class ? `, ${request.suggested_class}` : ""}</div>}
                    {request.suggested_taken && <div className="sg-muted" style={{ color: "#a23b3b" }}>{request.suggested_name} is already linked to another KNOVA account.</div>}
                    {!request.suggested_id && <div className="sg-muted">No exact name match was found. Select the correct student or add a new registry record.</div>}
                  </div>
                  <div style={{ display: "grid", gap: 8, flex: "1 1 280px" }}>
                    <select aria-label="Match to a student" value={picked[request.link_ref] ?? ""} onChange={(e) => setPicked({ ...picked, [request.link_ref]: e.target.value })} className="sg-input">
                      <option value="">Match to a student…</option>
                      {allStudents.map((student) => <option key={student.id} value={student.id}>{student.full_name} · {student.admission_number}{student.class_name ? ` · ${student.class_name}` : ""}</option>)}
                    </select>
                    <select aria-label="Approved class for this request" value={newClass[request.link_ref] ?? request.requested_class_id ?? ""} onChange={(e) => setNewClass({ ...newClass, [request.link_ref]: e.target.value })} className="sg-input">
                      <option value="">Choose class…</option>
                      {classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                    </select>
                    <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                      <button type="button" disabled={busy || !picked[request.link_ref] || !(newClass[request.link_ref] || request.requested_class_id)} onClick={() => decide(request, "approve")} className="sg-btn">Approve existing student</button>
                      <button type="button" disabled={busy} onClick={() => decide(request, "reject")} className="sg-btn sg-btn-ghost">Reject</button>
                    </div>
                    <div style={{ display: "grid", gap: 8 }}>
                      <label className="sg-field">Admission number for the school registry
                        <input maxLength={40} required value={newAdmission[request.link_ref] ?? request.claimed_admission_number ?? ""} onChange={(e) => setNewAdmission({ ...newAdmission, [request.link_ref]: e.target.value })} className="sg-input" />
                      </label>
                      <button type="button" disabled={busy || !(newAdmission[request.link_ref] ?? request.claimed_admission_number ?? "").trim() || !(newClass[request.link_ref] || request.requested_class_id)} onClick={() => decide(request, "new")} className="sg-btn sg-btn-ghost">Add as new student</button>
                    </div>
                  </div>
                </div>
              ))}
            </section>

            <form onSubmit={addStudent} className="sg-card">
              <h2 className="sg-h2"><UserPlus size={19} /> Add a student</h2>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 12 }}>
                <label className="sg-field">Admission number<input required maxLength={40} value={admission} onChange={(e) => setAdmission(e.target.value)} className="sg-input" /></label>
                <label className="sg-field">Full name<input required maxLength={120} value={fullName} onChange={(e) => setFullName(e.target.value)} className="sg-input" /></label>
                <label className="sg-field">Class
                  <select value={classId} onChange={(e) => setClassId(e.target.value)} className="sg-input">
                    <option value="">No class yet</option>
                    {classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                  </select>
                </label>
                <label className="sg-field">Guardian name (optional)<input maxLength={120} value={guardianName} onChange={(e) => setGuardianName(e.target.value)} className="sg-input" /></label>
                <label className="sg-field">Guardian phone (optional)<input maxLength={30} inputMode="tel" value={guardianPhone} onChange={(e) => setGuardianPhone(e.target.value)} className="sg-input" /></label>
              </div>
              <button disabled={busy} className="sg-btn" style={{ marginTop: 14 }}>Add student</button>
            </form>

            <section className="sg-card">
              <h2 className="sg-h2"><Upload size={19} /> Import from a spreadsheet</h2>
              <p className="sg-muted">Save your Excel sheet as CSV, with the columns in the template. Class names must match your classes exactly. Students whose admission number is already on your list are skipped.</p>
              <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
                <button type="button" onClick={downloadTemplate} className="sg-btn sg-btn-ghost">Download the template</button>
                <label className="sg-field" style={{ flex: "1 1 220px" }}>Choose the CSV file<input type="file" accept=".csv,text/csv" disabled={busy} onChange={importFile} className="sg-input" /></label>
              </div>
              {importResult && (
                <div style={{ marginTop: 12 }}>
                  <p className="sg-muted">Added {importResult.created}. Skipped {importResult.skipped_existing} already on your list.{importResult.errors.length > 0 ? ` ${importResult.errors.length} rows need fixing:` : ""}</p>
                  {importResult.errors.slice(0, 20).map((item) => <p key={`${item.row}-${item.message}`} className="sg-muted" style={{ color: "#a23b3b", margin: "2px 0" }}>Row {item.row}: {item.message}</p>)}
                </div>
              )}
            </section>

            <section className="sg-card">
              <h2 className="sg-h2">Student list ({students.length})</h2>
              <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 8 }}>
                <input aria-label="Search students" placeholder="Search by name or admission number" value={search} onChange={(e) => setSearch(e.target.value)} className="sg-input" style={{ flex: "2 1 220px" }} />
                <select aria-label="Filter by class" value={classFilter} onChange={(e) => setClassFilter(e.target.value)} className="sg-input" style={{ flex: "1 1 160px" }}>
                  <option value="">All classes</option>
                  {classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                </select>
              </div>
              {students.length === 0 && <p className="sg-muted">No students yet. Add one above, or import a spreadsheet.</p>}
              {students.map((student) => (
                <div key={student.id} className="sg-row">
                  <div style={{ flex: "1 1 220px" }}>
                    <strong>{student.full_name}</strong>
                    <div className="sg-muted">{student.admission_number}{student.on_knova ? " · On KNOVA" : ""}</div>
                  </div>
                  <select aria-label={`Class for ${student.full_name}`} value={student.class_id ?? ""} disabled={busy} onChange={(e) => changeClass(student, e.target.value)} className="sg-input" style={{ flex: "1 1 170px" }}>
                    <option value="">No class</option>
                    {classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                  </select>
                  <button type="button" disabled={busy} onClick={() => markLeft(student)} className="sg-btn sg-btn-ghost">Mark as left</button>
                </div>
              ))}
            </section>
          </>
        )}
      </div>
    </AppShell>
  );
}
