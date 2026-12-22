"use client";

import { useCallback, useEffect, useState } from "react";
import { Copy, KeyRound, Users } from "lucide-react";
import {
  JoinCode,
  KnovaStudent,
  createJoinCode,
  deactivateJoinCode,
  getJoinCodes,
  getKnovaStudents,
} from "@/lib/institution-academics";

type Props = { classId: string; canManage: boolean };

function codeState(item: JoinCode) {
  if (!item.is_active) return "Turned off";
  if (item.expired) return "Expired";
  if (item.uses >= item.max_uses) return "Full";
  return "Active";
}

export default function SchoolCodes({ classId, canManage }: Props) {
  const [codes, setCodes] = useState<JoinCode[]>([]);
  const [students, setStudents] = useState<KnovaStudent[]>([]);
  const [days, setDays] = useState("14");
  const [maxUses, setMaxUses] = useState("100");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const [studentResult, codeResult] = await Promise.all([
        getKnovaStudents(classId),
        canManage ? getJoinCodes(classId) : Promise.resolve({ join_codes: [] as JoinCode[] }),
      ]);
      setStudents(studentResult.students);
      setCodes(codeResult.join_codes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the KNOVA class details.");
    }
  }, [classId, canManage]);

  useEffect(() => {
    void load();
  }, [load]);

  async function addCode() {
    const uses = Number(maxUses);
    if (!Number.isInteger(uses) || uses < 1 || uses > 500) {
      setError("Enter a number of students between 1 and 500.");
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await createJoinCode(classId, { expires_in_days: Number(days), max_uses: uses });
      setNotice(`Class code ${result.join_code.code} created.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create the code.");
    } finally {
      setBusy(false);
    }
  }

  async function copy(code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setNotice(`Copied ${code}.`);
    } catch {
      setNotice(`Your code is ${code}.`);
    }
  }

  async function turnOff(code: string) {
    if (!window.confirm("Turn off this code? Students will no longer be able to join with it.")) return;
    setBusy(true);
    setError("");
    try {
      await deactivateJoinCode(code);
      setNotice(`Code ${code} turned off.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not turn off the code.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section style={panel}>
      {canManage && (
        <>
          <h2 style={heading}><KeyRound size={19} /> KNOVA class code</h2>
          <p style={muted}>Give this code to your students. They enter it in KNOVA under My school to join this class.</p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12, alignItems: "end", marginBottom: 16 }}>
            <label style={field}>Valid for
              <select value={days} onChange={(event) => setDays(event.target.value)} style={input}>
                <option value="7">7 days</option>
                <option value="14">14 days</option>
                <option value="30">30 days</option>
                <option value="90">90 days</option>
              </select>
            </label>
            <label style={field}>Students who can join
              <input type="number" min={1} max={500} value={maxUses} onChange={(event) => setMaxUses(event.target.value)} style={input} />
            </label>
            <button type="button" disabled={busy} onClick={addCode} style={primary}>Create a class code</button>
          </div>
          {codes.length === 0 ? <p style={muted}>No codes for this class yet.</p> : codes.map((item) => (
            <div key={item.code} style={row}>
              <div>
                <strong style={{ fontSize: 22, letterSpacing: 3, color: "#30243b" }}>{item.code}</strong>
                <div style={muted}>
                  {codeState(item)} · {item.uses} of {item.max_uses} joined · expires {new Date(item.expires_at).toLocaleDateString()}
                </div>
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button type="button" onClick={() => copy(item.code)} style={secondary}><Copy size={15} /> Copy</button>
                {codeState(item) === "Active" && (
                  <button type="button" disabled={busy} onClick={() => turnOff(item.code)} style={secondary}>Turn off</button>
                )}
              </div>
            </div>
          ))}
        </>
      )}
      {notice && <p role="status" style={{ background: "#edf7f0", color: "#176b40", padding: 12, borderRadius: 10 }}>{notice}</p>}
      {error && <p role="alert" style={{ background: "#fff0f0", color: "#a23b3b", padding: 12, borderRadius: 10 }}>{error}</p>}
      <h2 style={{ ...heading, marginTop: canManage ? 22 : 0 }}><Users size={19} /> Students on KNOVA ({students.length})</h2>
      {students.length === 0 ? (
        <p style={muted}>No students have joined this class through KNOVA yet.</p>
      ) : students.map((student) => (
        <p key={student.link_ref} style={{ ...row, margin: 0, fontSize: 15, color: "#4c4058" }}>
          <span>{student.full_name}</span>
          <span style={muted}>Joined {new Date(student.linked_at).toLocaleDateString()}</span>
        </p>
      ))}
      <p style={{ ...muted, marginTop: 14 }}>Students under 18 appear here after a guardian approves.</p>
    </section>
  );
}

const panel: React.CSSProperties = { background: "#fff", border: "1px solid #e8e1ef", borderRadius: 15, padding: 20, marginTop: 16 };
const heading: React.CSSProperties = { display: "flex", alignItems: "center", gap: 9, color: "#30243b", fontSize: 18, margin: "0 0 12px" };
const muted: React.CSSProperties = { color: "#6b6472", fontSize: 14, lineHeight: 1.5, margin: "4px 0" };
const field: React.CSSProperties = { display: "grid", gap: 6, color: "#4c4058", fontSize: 14, fontWeight: 700 };
const input: React.CSSProperties = { boxSizing: "border-box", padding: "11px 12px", border: "1px solid #ded6e7", borderRadius: 9, font: "inherit", background: "#fff", minWidth: 150 };
const primary: React.CSSProperties = { border: 0, borderRadius: 9, padding: "12px 16px", background: "#4b267d", color: "#fff", fontWeight: 700, cursor: "pointer" };
const secondary: React.CSSProperties = { display: "inline-flex", alignItems: "center", gap: 7, border: "1px solid #d8cde3", borderRadius: 9, padding: "10px 13px", background: "#fff", color: "#4b267d", fontWeight: 700, cursor: "pointer" };
const row: React.CSSProperties = { display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap", borderTop: "1px solid #eee9f2", padding: "12px 0" };
