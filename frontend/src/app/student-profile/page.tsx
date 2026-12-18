"use client";

import { FormEvent, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import {
  getMyStudentLearningProfile,
  saveMyStudentLearningProfile,
  type StudentLearningProfile,
} from "@/lib/api";
import { BookOpen, CheckCircle2, GraduationCap, LoaderCircle, Save } from "lucide-react";

type FormState = {
  education_level: string;
  academic_stage: string;
  country: string;
  curriculum: string;
  subjects: string;
  learning_goals: string;
  learning_style: string;
};

const emptyForm: FormState = {
  education_level: "Secondary",
  academic_stage: "",
  country: "Nigeria",
  curriculum: "Nigerian Curriculum",
  subjects: "",
  learning_goals: "",
  learning_style: "",
};

function toForm(profile: StudentLearningProfile): FormState {
  return {
    education_level: profile.education_level,
    academic_stage: profile.academic_stage,
    country: profile.country,
    curriculum: profile.curriculum,
    subjects: profile.subjects.join(", "),
    learning_goals: profile.learning_goals ?? "",
    learning_style: profile.learning_style ?? "",
  };
}

export default function StudentProfilePage() {
  const [form, setForm] = useState<FormState>(emptyForm);
  const [existing, setExisting] = useState<StudentLearningProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let active = true;
    getMyStudentLearningProfile()
      .then(({ profile }) => {
        if (!active) return;
        setExisting(profile);
        if (profile) setForm(toForm(profile));
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Could not load your learning profile.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, []);

  function update<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    setNotice("");
  }

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const { profile } = await saveMyStudentLearningProfile({
        education_level: form.education_level,
        academic_stage: form.academic_stage.trim(),
        country: form.country.trim(),
        curriculum: form.curriculum.trim(),
        subjects: [...new Set(form.subjects.split(",").map((item) => item.trim()).filter(Boolean))],
        learning_goals: form.learning_goals.trim() || null,
        learning_style: form.learning_style || null,
        additional_information: existing?.additional_information ?? {},
      });
      setExisting(profile);
      setForm(toForm(profile));
      setNotice("Your learning profile has been saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Your profile could not be saved. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  const inputStyle = {
    width: "100%",
    minHeight: 46,
    padding: "11px 13px",
    border: "1px solid #e7e2ed",
    borderRadius: 9,
    background: "#fff",
    color: "#282431",
    font: "inherit",
    fontSize: 13,
    outlineColor: "#4b267d",
  } as const;
  const labelStyle = {
    display: "grid",
    gap: 8,
    color: "#514b5e",
    fontSize: 12,
    fontWeight: 700,
  } as const;

  return (
    <AppShell title="Student Learning Profile">
      <div style={{ maxWidth: 980, margin: "0 auto", color: "#282431" }}>
        <div style={{ padding: "25px 27px", borderRadius: 16, color: "white", background: "linear-gradient(115deg,#4b267d,#68439a)", display: "flex", alignItems: "center", gap: 17, marginBottom: 22 }}>
          <div style={{ width: 54, height: 54, display: "grid", placeItems: "center", flexShrink: 0, borderRadius: 14, background: "#ffffff20", color: "#f0d98f" }}>
            <GraduationCap size={29} />
          </div>
          <div>
            <div style={{ fontSize: 10, fontWeight: 800, letterSpacing: 1.5, color: "#e7d9f5" }}>YOUR LEARNING FOUNDATION</div>
            <h2 style={{ margin: "5px 0", fontSize: 23 }}>Student Learning Profile</h2>
            <p style={{ margin: 0, color: "#eee5f6", fontSize: 12, lineHeight: 1.6 }}>Tell SAGE where you are in your learning journey so lessons and guidance can be shaped around your academic context.</p>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, margin: "0 0 14px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 9, color: "#625b70", fontSize: 12 }}>
            <BookOpen size={17} color="#4b267d" />
            {existing ? "Your saved learning information" : "Create your learning information"}
          </div>
          {existing && <span style={{ color: "#21834b", fontSize: 11, fontWeight: 700 }}>Profile saved</span>}
        </div>

        <form onSubmit={handleSave} style={{ padding: 25, background: "white", border: "1px solid #eeeaf3", borderRadius: 14, boxShadow: "0 8px 28px #30204408" }}>
          {loading ? (
            <div style={{ minHeight: 230, display: "grid", placeItems: "center", color: "#70697b", fontSize: 13 }}>
              <span><LoaderCircle size={18} style={{ display: "inline", verticalAlign: "middle", marginRight: 8 }} />Loading your profile…</span>
            </div>
          ) : (
            <>
              <div className="student-profile-grid">
                <label style={labelStyle}>Education level
                  <select required value={form.education_level} onChange={(e) => update("education_level", e.target.value)} style={inputStyle}>
                    <option value="Primary">Primary</option>
                    <option value="Secondary">Secondary</option>
                    <option value="Undergraduate">Undergraduate</option>
                    <option value="Postgraduate">Postgraduate</option>
                    <option value="Independent">Independent learner</option>
                    <option value="Other">Other</option>
                  </select>
                </label>
                <label style={labelStyle}>Academic stage / class
                  <input required maxLength={100} placeholder="e.g. SS2, JSS3, Year 1" value={form.academic_stage} onChange={(e) => update("academic_stage", e.target.value)} style={inputStyle} />
                </label>
                <label style={labelStyle}>Country
                  <input required maxLength={100} value={form.country} onChange={(e) => update("country", e.target.value)} style={inputStyle} />
                </label>
                <label style={labelStyle}>Curriculum
                  <input required maxLength={150} placeholder="e.g. Nigerian, Cambridge, WAEC" value={form.curriculum} onChange={(e) => update("curriculum", e.target.value)} style={inputStyle} />
                </label>
                <label style={{ ...labelStyle, gridColumn: "1 / -1" }}>Subjects you are studying
                  <input maxLength={2000} placeholder="e.g. Mathematics, English, Biology, Chemistry" value={form.subjects} onChange={(e) => update("subjects", e.target.value)} style={inputStyle} />
                  <span style={{ color: "#928b9d", fontSize: 10, fontWeight: 400 }}>Separate subjects with commas.</span>
                </label>
                <label style={{ ...labelStyle, gridColumn: "1 / -1" }}>Your learning goals
                  <textarea maxLength={5000} rows={4} placeholder="What would you like to achieve? Include exams, skills or topics you want to improve." value={form.learning_goals} onChange={(e) => update("learning_goals", e.target.value)} style={{ ...inputStyle, minHeight: 105, resize: "vertical" }} />
                </label>
                <label style={labelStyle}>Preferred learning style
                  <select value={form.learning_style} onChange={(e) => update("learning_style", e.target.value)} style={inputStyle}>
                    <option value="">Let SAGE adapt as I learn</option>
                    <option value="Visual">Visual explanations</option>
                    <option value="Step-by-step">Step-by-step explanations</option>
                    <option value="Examples and practice">Examples and practice</option>
                    <option value="Reading and summaries">Reading and summaries</option>
                    <option value="Mixed">A mix of approaches</option>
                  </select>
                </label>
              </div>

              {error && <p role="alert" style={{ margin: "18px 0 0", padding: 12, borderRadius: 8, background: "#fff1f0", color: "#a33a32", fontSize: 12 }}>{error}</p>}
              {notice && <p role="status" style={{ margin: "18px 0 0", padding: 12, borderRadius: 8, background: "#edf8f0", color: "#217a43", fontSize: 12 }}><CheckCircle2 size={15} style={{ display: "inline", verticalAlign: "middle", marginRight: 7 }} />{notice}</p>}

              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 14, flexWrap: "wrap", borderTop: "1px solid #f0edf3", marginTop: 24, paddingTop: 20 }}>
                <p style={{ margin: 0, maxWidth: 520, color: "#918a9b", fontSize: 10, lineHeight: 1.6 }}>Your profile is private to your authenticated account. SAGE uses it to contextualise learning, not to automatically assign mastery.</p>
                <button type="submit" disabled={saving || loading} style={{ display: "inline-flex", alignItems: "center", justifyContent: "center", gap: 9, minHeight: 44, padding: "0 19px", border: 0, borderRadius: 9, color: "white", background: saving ? "#8872a4" : "#4b267d", fontSize: 12, fontWeight: 750, cursor: saving ? "wait" : "pointer" }}>
                  {saving ? <LoaderCircle size={16} /> : <Save size={16} />}
                  {saving ? "Saving…" : existing ? "Save changes" : "Create learning profile"}
                </button>
              </div>
            </>
          )}
        </form>
      </div>
    </AppShell>
  );
}
