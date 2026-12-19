"use client";

import { useCallback, useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import {
  createSageLesson, createSageLessonVersion, generateSageLessonDraft, getManagedSageLessons,
  submitSageLesson, getAuthenticatedProfile, type SageLesson, type SageLessonInput,
} from "@/lib/api";
import { BookOpen, Sparkles, Plus, Send, RefreshCw } from "lucide-react";

const initialSections = JSON.stringify({
  sections: [
    { key: "introduction", type: "introduction", title: "Introduction", body: "Introduce the topic and connect it to what learners already know." },
    { key: "explanation", type: "explanation", title: "Explanation", body: "Explain the main concept in clear, age-appropriate steps." },
    { key: "examples", type: "examples", title: "Worked examples", body: "Show worked examples and explain each step." },
    { key: "guided-practice", type: "guided_practice", title: "Guided practice", body: "Provide a practice activity with hints." },
    { key: "comprehension-check", type: "comprehension_check", title: "Comprehension check", body: "Add short questions to check understanding." },
    { key: "summary", type: "summary", title: "Summary", body: "Summarise the most important ideas." },
  ],
}, null, 2);

export default function TeacherContentPage() {
  const [lessons, setLessons] = useState<SageLesson[]>([]);
  const [role, setRole] = useState<string | null>(null);
  const [scopeByLesson, setScopeByLesson] = useState<Record<string, "institution" | "platform">>({});
  const [editingLessonId, setEditingLessonId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [curriculum, setCurriculum] = useState("Nigerian Curriculum");
  const [level, setLevel] = useState("Secondary");
  const [subject, setSubject] = useState("");
  const [topic, setTopic] = useState("");
  const [subtopic, setSubtopic] = useState("");
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [objectives, setObjectives] = useState("");
  const [duration, setDuration] = useState("30");
  const [access, setAccess] = useState<"free" | "subscription" | "institution">("free");
  const [sections, setSections] = useState(initialSections);

  const loadLessons = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [result, profile] = await Promise.all([getManagedSageLessons(), getAuthenticatedProfile()]);
      setLessons(result.lessons);
      setRole(profile.role);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load your lesson drafts.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void Promise.resolve().then(loadLessons); }, [loadLessons]);

  function baseInput() {
    return {
      curriculum, education_level: level, subject: subject.trim(), topic: topic.trim(),
      subtopic: subtopic.trim() || null, title: title.trim(), estimated_minutes: Number(duration),
      access_type: access,
    };
  }

  async function createManual(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true); setError(""); setNotice("");
    try {
      const parsed = JSON.parse(sections) as SageLessonInput["content"];
      const input: SageLessonInput = {
        ...baseInput(), summary: summary.trim(),
        learning_objectives: objectives.split("\n").map((item) => item.trim()).filter(Boolean),
        content: parsed,
      };
      if (editingLessonId) {
        await createSageLessonVersion(editingLessonId, input);
        setEditingLessonId(null);
        setNotice("A new lesson version has been saved as a draft. The published version remains unchanged until approval.");
        await loadLessons();
      } else {
        const result = await createSageLesson(input);
        setLessons((current) => [result.lesson, ...current]);
        setNotice("Lesson draft saved. It is not visible to students until approved and published.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the lesson draft. Check the lesson structure.");
    } finally {
      setSaving(false);
    }
  }

  async function generateDraft() {
    if (!subject.trim() || !topic.trim() || !title.trim()) {
      setError("Enter a subject, topic and lesson title before generating a draft.");
      return;
    }
    setSaving(true); setError(""); setNotice("");
    try {
      const result = await generateSageLessonDraft({
        ...baseInput(),
        learning_objectives: objectives.split("\n").map((item) => item.trim()).filter(Boolean),
      });
      setLessons((current) => [result.lesson, ...current]);
      setNotice("SAGE generated a draft for teacher review. It has not been published.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "SAGE could not generate the lesson draft.");
    } finally {
      setSaving(false);
    }
  }

  function editLesson(lesson: SageLesson) {
    if (!lesson.version || !["draft", "changes_requested"].includes(lesson.version.status)) {
      setError("Only draft lessons or versions returned for changes can be edited.");
      return;
    }
    const metadata = lesson.version.content.metadata ?? {};
    setEditingLessonId(lesson.id);
    setTitle(lesson.title);
    setCurriculum(lesson.curriculum);
    setLevel(lesson.education_level);
    setSubject(lesson.subject);
    setTopic(lesson.topic);
    setSubtopic(lesson.subtopic ?? "");
    setDuration(String(lesson.estimated_minutes));
    setAccess(lesson.access_type);
    setSummary(lesson.summary);
    setObjectives(lesson.learning_objectives.join("\\n"));
    setSections(JSON.stringify({ sections: lesson.version.content.sections }, null, 2));
    setNotice("Editing this draft. Saving will create a new version; published versions are never overwritten.");
    setError("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function submit(lesson: SageLesson) {
    if (!lesson.version || !["draft", "changes_requested"].includes(lesson.version.status)) return;
    setSaving(true); setError(""); setNotice("");
    try {
      const scope = scopeByLesson[lesson.id] ?? lesson.publication_scope;
      await submitSageLesson(lesson.id, scope);
      setNotice("Lesson submitted for academic approval.");
      await loadLessons();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit this lesson.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <AppShell title="Content Studio">
      <main style={{ maxWidth: 1100, margin: "0 auto", padding: "12px 0 44px" }}>
        <header style={{ marginBottom: 22 }}>
          <span style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>SAGE LESSON AUTHORING</span>
          <h1 style={{ color: "#2b2035", fontSize: 29, margin: "7px 0" }}>Content Studio</h1>
          <p style={{ color: "#6b6472", margin: 0, lineHeight: 1.6 }}>Create structured lessons or let SAGE prepare a draft for you to review. Nothing reaches students before approval.</p>
        </header>

        {notice && <p role="status" style={{ background: "#edf7f0", color: "#176b40", padding: 13, borderRadius: 10 }}>{notice}</p>}
        {error && <p role="alert" style={{ background: "#fff0f0", color: "#a23b3b", padding: 13, borderRadius: 10 }}>{error}</p>}

        <form onSubmit={createManual} style={{ background: "#fff", border: "1px solid #e8e1ef", borderRadius: 16, padding: 22, marginBottom: 26 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 18 }}>
            <BookOpen color="#4b267d" size={22} /><h2 style={{ margin: 0, color: "#30243b", fontSize: 19 }}>{editingLessonId ? "Edit lesson draft" : "Create a lesson"}</h2>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(220px,1fr))", gap: 13 }}>
            <label style={field}>Lesson title<input style={input} required minLength={3} value={title} onChange={(e) => setTitle(e.target.value)} /></label>
            <label style={field}>Curriculum<input style={input} required value={curriculum} onChange={(e) => setCurriculum(e.target.value)} /></label>
            <label style={field}>Education level<input style={input} required value={level} onChange={(e) => setLevel(e.target.value)} /></label>
            <label style={field}>Subject<input style={input} required value={subject} onChange={(e) => setSubject(e.target.value)} /></label>
            <label style={field}>Topic<input style={input} required value={topic} onChange={(e) => setTopic(e.target.value)} /></label>
            <label style={field}>Subtopic (optional)<input style={input} value={subtopic} onChange={(e) => setSubtopic(e.target.value)} /></label>
            <label style={field}>Estimated minutes<input style={input} type="number" min={1} max={600} value={duration} onChange={(e) => setDuration(e.target.value)} /></label>
            <label style={field}>Access type<select style={input} value={access} onChange={(e) => setAccess(e.target.value as typeof access)}><option value="free">Free</option><option value="subscription">Subscription</option><option value="institution">Institution only</option></select></label>
          </div>
          <label style={{ ...field, marginTop: 14 }}>Lesson summary<textarea style={{ ...input, minHeight: 70 }} required minLength={10} value={summary} onChange={(e) => setSummary(e.target.value)} /></label>
          <label style={{ ...field, marginTop: 14 }}>Learning objectives (one per line)<textarea style={{ ...input, minHeight: 90 }} required value={objectives} onChange={(e) => setObjectives(e.target.value)} placeholder={"Explain the key concept\nApply the concept to an example"} /></label>
          <label style={{ ...field, marginTop: 14 }}>Structured lesson sections (JSON)<textarea style={{ ...input, minHeight: 260, fontFamily: "monospace", fontSize: 12 }} required value={sections} onChange={(e) => setSections(e.target.value)} /></label>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 10, marginTop: 17 }}>
            <button disabled={saving} type="submit" style={primary}><Plus size={16} /> {saving ? "Saving…" : editingLessonId ? "Save new version" : "Save teacher draft"}</button>
            {editingLessonId && <button disabled={saving} type="button" style={secondary} onClick={() => { setEditingLessonId(null); setNotice("Editing cancelled."); }}>Cancel editing</button>}
            <button disabled={saving} type="button" onClick={() => void generateDraft()} style={secondary}><Sparkles size={16} /> Generate with SAGE AI</button>
          </div>
        </form>

        <section>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, marginBottom: 14 }}>
            <div><h2 style={{ color: "#30243b", fontSize: 20, margin: 0 }}>Your lessons</h2><p style={{ color: "#6b6472", margin: "5px 0 0", fontSize: 13 }}>Drafts, submitted versions and published lessons.</p></div>
            <button onClick={() => void loadLessons()} style={secondary} type="button"><RefreshCw size={15} /> Refresh</button>
          </div>
          {loading ? <p>Loading lessons…</p> : lessons.length === 0 ? <p style={{ color: "#6b6472" }}>You have not created any lessons yet.</p> : lessons.map((lesson) => (
            <article key={lesson.id} style={{ background: "#fff", border: "1px solid #e8e1ef", borderRadius: 13, padding: 17, marginBottom: 12 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 14, flexWrap: "wrap" }}>
                <div style={{ flex: 1, minWidth: 220 }}>
                  <span style={{ color: "#80639b", fontSize: 11, fontWeight: 800, letterSpacing: 1 }}>{lesson.subject} · {lesson.topic}</span>
                  <h3 style={{ color: "#30243b", margin: "5px 0", fontSize: 17 }}>{lesson.title}</h3>
                  <p style={{ color: "#6b6472", fontSize: 13, margin: 0 }}>{lesson.summary}</p>
                  <small style={{ color: "#776c82" }}>{lesson.content_source === "ai" ? "AI-generated draft" : "Teacher-created"} · {lesson.version?.status ?? "No version"} · {lesson.access_type}</small>
                </div>
                {lesson.version && ["draft", "changes_requested"].includes(lesson.version.status) && (
                  <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                    <button type="button" disabled={saving} onClick={() => editLesson(lesson)} style={secondary}>Edit draft</button>
                    {lesson.institution_id && role !== "institution_admin" ? (
                      <select aria-label="Publication scope" value={scopeByLesson[lesson.id] ?? lesson.publication_scope} onChange={(event) => setScopeByLesson((current) => ({ ...current, [lesson.id]: event.target.value as "institution" | "platform" }))} style={{ ...input, width: "auto" }}>
                        <option value="institution">Institution only</option>
                        <option value="platform">Request platform-wide publication</option>
                      </select>
                    ) : <small style={{ color: "#766b80" }}>{lesson.institution_id ? "Institution-only review" : "Platform-wide review"}</small>}
                    <button type="button" disabled={saving} onClick={() => void submit(lesson)} style={primary}><Send size={15} /> Submit for approval</button>
                  </div>
                )}
              </div>
            </article>
          ))}
        </section>
      </main>
    </AppShell>
  );
}

const field: React.CSSProperties = { display: "grid", gap: 6, color: "#4c4058", fontSize: 13, fontWeight: 700 };
const input: React.CSSProperties = { width: "100%", boxSizing: "border-box", padding: "10px 11px", border: "1px solid #ded6e7", borderRadius: 9, color: "#30243b", background: "#fff", font: "inherit" };
const primary: React.CSSProperties = { display: "inline-flex", alignItems: "center", gap: 8, border: 0, borderRadius: 9, padding: "10px 14px", background: "#4b267d", color: "#fff", fontWeight: 700, cursor: "pointer" };
const secondary: React.CSSProperties = { display: "inline-flex", alignItems: "center", gap: 8, border: "1px solid #d8cde3", borderRadius: 9, padding: "10px 14px", background: "#fff", color: "#4b267d", fontWeight: 700, cursor: "pointer" };
