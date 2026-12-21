"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile } from "@/lib/api";
import {
  createInstitution,
  getInstitutions,
  updateInstitution,
  getInstitutionAdmins,
  provisionInstitutionAdmin,
  type InstitutionAdmin,
  type SageInstitution,
  getInstitutionMembers,
  provisionInstitutionMember,
  type InstitutionMember,
} from "@/lib/institutions";
import { Building2, Plus, RefreshCw } from "lucide-react";

export default function InstitutionsPage() {
  const [role, setRole] = useState<string | null>(null);
  const [items, setItems] = useState<SageInstitution[]>([]);
  const [name, setName] = useState("");
  const [type, setType] = useState("school");
  const [country, setCountry] = useState("Nigeria");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [adminEmails, setAdminEmails] = useState<Record<string, string>>({});
  const [adminsByInstitution, setAdminsByInstitution] = useState<Record<string, InstitutionAdmin[]>>({});
  const [provisioningFor, setProvisioningFor] = useState<string | null>(null);
  const [membersByInstitution, setMembersByInstitution] = useState<Record<string, InstitutionMember[]>>({});
  const [memberEmails, setMemberEmails] = useState<Record<string, string>>({});
  const [memberRoles, setMemberRoles] = useState<Record<string, "student" | "teacher">>({});
  const [memberProvisioningFor, setMemberProvisioningFor] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const profile = await getAuthenticatedProfile();
      setRole(profile.role);
      if (profile.role !== "institution_admin" && profile.role !== "sage_superadmin") {
        setError("Your account does not have permission to manage institutions.");
        return;
      }
      const result = await getInstitutions();
      setItems(result.institutions);
      if (profile.role === "sage_superadmin") {
        const [adminResults, studentResults, teacherResults] = await Promise.all([
          Promise.all(result.institutions.map(async (institution) => {
            try { const admins = await getInstitutionAdmins(institution.id); return [institution.id, admins.admins] as const; }
            catch { return [institution.id, []] as const; }
          })),
          Promise.all(result.institutions.map(async (institution) => {
            try { const members = await getInstitutionMembers(institution.id, "student"); return [institution.id, members.members] as const; }
            catch { return [institution.id, []] as const; }
          })),
          Promise.all(result.institutions.map(async (institution) => {
            try { const members = await getInstitutionMembers(institution.id, "teacher"); return [institution.id, members.members] as const; }
            catch { return [institution.id, []] as const; }
          })),
        ]);
        setAdminsByInstitution(Object.fromEntries(adminResults));
        setMembersByInstitution(Object.fromEntries(result.institutions.map((institution) => [
          institution.id,
          [...(studentResults.find(([id]) => id === institution.id)?.[1] ?? []),
           ...(teacherResults.find(([id]) => id === institution.id)?.[1] ?? [])],
        ])));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load institution information.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true); setError(""); setNotice("");
    try {
      const result = await createInstitution({ name, institution_type: type, country });
      setItems((current) => [...current, result.institution].sort((a, b) => a.name.localeCompare(b.name)));
      setName("");
      setNotice("Institution registered. An authorised Superadmin must provision its Institution Admin account.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not register this institution.");
    } finally { setSaving(false); }
  }

  async function toggle(institution: SageInstitution) {
    setError(""); setNotice("");
    try {
      const result = await updateInstitution(institution.id, { is_active: !institution.is_active });
      setItems((current) => current.map((item) => item.id === institution.id ? result.institution : item));
      setNotice(result.institution.is_active ? "Institution reactivated." : "Institution suspended.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update institution status.");
    }
  }

  async function provision(institution: SageInstitution) {
    const email = (adminEmails[institution.id] ?? "").trim();
    if (!email) {
      setError("Enter the email address of an existing SAGE account.");
      return;
    }
    setProvisioningFor(institution.id); setError(""); setNotice("");
    try {
      const result = await provisionInstitutionAdmin(institution.id, email);
      setAdminsByInstitution((current) => ({
        ...current,
        [institution.id]: [...(current[institution.id] ?? []), result.admin],
      }));
      setAdminEmails((current) => ({ ...current, [institution.id]: "" }));
      setNotice(`${result.admin.full_name} has been assigned as Institution Admin for ${institution.name}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not provision the Institution Admin.");
    } finally {
      setProvisioningFor(null);
    }
  }

  async function provisionMember(institution: SageInstitution) {
    const email = (memberEmails[institution.id] ?? "").trim();
    const role = memberRoles[institution.id] ?? "student";
    if (!email) { setError("Enter the email address of an existing independent SAGE student or teacher account."); return; }
    setMemberProvisioningFor(institution.id); setError(""); setNotice("");
    try {
      const result = await provisionInstitutionMember(institution.id, email, role);
      setMembersByInstitution((current) => ({ ...current, [institution.id]: [...(current[institution.id] ?? []), result.member] }));
      setMemberEmails((current) => ({ ...current, [institution.id]: "" }));
      setNotice(result.member.full_name + " has been linked to " + institution.name + " as a " + role + ".");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add this institution member.");
    } finally { setMemberProvisioningFor(null); }
  }

  return (
    <AppShell title="Institution Management">
      <main style={{ maxWidth: 1050, margin: "0 auto", padding: "12px 0 44px" }}>
        <header style={{ marginBottom: 22 }}>
          <span style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>INSTITUTION ADMINISTRATION</span>
          <h1 style={{ color: "#2b2035", fontSize: 29, margin: "7px 0" }}>Institutions</h1>
          <p style={{ color: "#6b6472", margin: 0, lineHeight: 1.6 }}>
            {role === "sage_superadmin" ? "Register and manage institutions across SAGE." : "View your institution's registration and active status."}
          </p>
        </header>
        {notice && <p role="status" style={{ background: "#edf7f0", color: "#176b40", padding: 13, borderRadius: 10 }}>{notice}</p>}
        {error && <p role="alert" style={{ background: "#fff0f0", color: "#a23b3b", padding: 13, borderRadius: 10 }}>{error}</p>}

        {role === "sage_superadmin" && (
          <form onSubmit={submit} style={panel}>
            <h2 style={heading}><Plus size={18} /> Register an institution</h2>
            <div style={fields}>
              <label style={field}>Institution name
                <input required minLength={2} maxLength={200} value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Riverside College" style={input} />
              </label>
              <label style={field}>Institution type
                <select value={type} onChange={(event) => setType(event.target.value)} style={input}>
                  <option value="school">School</option>
                  <option value="college">College</option>
                  <option value="university">University</option>
                  <option value="training_centre">Training centre</option>
                  <option value="other">Other</option>
                </select>
              </label>
              <label style={field}>Country
                <input required minLength={2} maxLength={100} value={country} onChange={(event) => setCountry(event.target.value)} style={input} />
              </label>
            </div>
            <button type="submit" disabled={saving} style={primary}>{saving ? "Registering…" : "Register institution"}</button>
          </form>
        )}

        <section style={{ ...panel, marginTop: 18 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
            <h2 style={heading}><Building2 size={19} /> Registered institutions</h2>
            <button type="button" onClick={() => void load()} style={secondary}><RefreshCw size={15} /> Refresh</button>
          </div>
          {loading ? <p style={{ color: "#6b6472" }}>Loading institutions…</p> : items.length === 0 ? (
            <p style={{ color: "#6b6472" }}>No institution records are available in your access scope.</p>
          ) : items.map((item) => (
            <article key={item.id} style={institutionRow}>
              <div>
                <strong style={{ color: "#30243b" }}>{item.name}</strong>
                <p style={{ color: "#6b6472", margin: "4px 0", fontSize: 13 }}>{item.institution_type.replaceAll("_", " ")} · {item.country}</p>
                <span style={{ color: item.is_active ? "#176b40" : "#a23b3b", fontSize: 12, fontWeight: 700 }}>{item.is_active ? "Active" : "Suspended"}</span>
              </div>
              {role === "sage_superadmin" && (
                <div style={{ display: "grid", gap: 10, minWidth: 260, maxWidth: 360 }}>
                  <button type="button" onClick={() => void toggle(item)} style={secondary}>{item.is_active ? "Suspend" : "Reactivate"}</button>
                  <div>
                    <strong style={{ color: "#30243b", fontSize: 13 }}>Institution Admins</strong>
                    {(adminsByInstitution[item.id] ?? []).length === 0 ? (
                      <p style={{ color: "#6b6472", fontSize: 12, margin: "5px 0" }}>No administrators assigned yet.</p>
                    ) : (adminsByInstitution[item.id] ?? []).map((admin) => (
                      <p key={admin.id} style={{ color: "#4c4058", fontSize: 12, margin: "5px 0" }}>{admin.full_name} · {admin.email}</p>
                    ))}
                  </div>
                  <form onSubmit={(event) => { event.preventDefault(); void provision(item); }} style={{ display: "flex", gap: 6 }}>
                    <input
                      required
                      type="email"
                      value={adminEmails[item.id] ?? ""}
                      onChange={(event) => setAdminEmails((current) => ({ ...current, [item.id]: event.target.value }))}
                      placeholder="Existing SAGE account email"
                      style={{ ...input, minWidth: 0, padding: "9px 10px", fontSize: 12 }}
                    />
                    <button type="submit" disabled={provisioningFor === item.id || !item.is_active} style={primary}>
                      {provisioningFor === item.id ? "Assigning…" : "Assign"}
                    </button>
                  </form>
                  <div style={{ borderTop: "1px solid #eee9f2", paddingTop: 10 }}>
                    <strong style={{ color: "#30243b", fontSize: 13 }}>Institution members</strong>
                    {(membersByInstitution[item.id] ?? []).map((member) => (
                      <p key={member.id} style={{ color: "#4c4058", fontSize: 12, margin: "5px 0" }}>
                        {member.full_name} · {member.email} · {member.role}
                      </p>
                    ))}
                    <form onSubmit={(event) => { event.preventDefault(); void provisionMember(item); }} style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) 105px auto", gap: 6, marginTop: 9 }}>
                      <input required type="email" value={memberEmails[item.id] ?? ""}
                        onChange={(event) => setMemberEmails((current) => ({ ...current, [item.id]: event.target.value }))}
                        placeholder="Existing SAGE account email"
                        style={{ ...input, minWidth: 0, padding: "9px 10px", fontSize: 12 }} />
                      <select value={memberRoles[item.id] ?? "student"}
                        onChange={(event) => setMemberRoles((current) => ({ ...current, [item.id]: event.target.value as "student" | "teacher" }))}
                        style={{ ...input, padding: "9px 6px", fontSize: 12 }}>
                        <option value="student">Student</option><option value="teacher">Teacher</option>
                      </select>
                      <button type="submit" disabled={memberProvisioningFor === item.id || !item.is_active} style={primary}>
                        {memberProvisioningFor === item.id ? "Adding…" : "Add"}
                      </button>
                    </form>
                    <p style={{ color: "#6b6472", fontSize: 11, margin: "6px 0 0" }}>
                      Links an existing active, unassigned account. It does not create accounts or change their student/teacher role.
                    </p>
                  </div>
                </div>
              )}
            </article>
          ))}
        </section>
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
const institutionRow: React.CSSProperties = { display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, borderTop: "1px solid #eee9f2", padding: "14px 0" };
