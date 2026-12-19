"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import AppShell from "@/components/layout/AppShell";
import { getPublishedSageLesson, getMySageLessonProgress, saveSageLessonProgress, type SageLesson } from "@/lib/api";
import { ArrowLeft, ArrowRight, BookOpen, CheckCircle2, Circle, Clock3, Sparkles } from "lucide-react";

type CheckQuestion = {
  prompt: string;
  options: string[];
  correct_answer: number;
  explanation?: string;
};
type LessonSection = {
  key: string;
  type: string;
  title: string;
  body: string;
  examples?: Array<string | { title?: string; body?: string }>;
  practice?: Array<string | { prompt?: string; hint?: string }>;
  questions?: CheckQuestion[];
};

export default function LessonReaderPage() {
  return <Suspense fallback={<main style={shell}>Loading lesson…</main>}><LessonReaderContent /></Suspense>;
}

function LessonReaderContent() {
  const params = useParams<{ id: string }>();
  const lessonId = params.id;
  const [lesson, setLesson] = useState<SageLesson | null>(null);
  const [completedSections, setCompletedSections] = useState<string[]>([]);
  const [currentKey, setCurrentKey] = useState<string | null>(null);
  const [completed, setCompleted] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([getPublishedSageLesson(lessonId), getMySageLessonProgress()])
      .then(([result, saved]) => {
        if (!active) return;
        setLesson(result.lesson);
        const previous = saved.items.find((item) =>
          item.lesson.id === lessonId &&
          item.progress.lesson_version_id === result.lesson.version?.id
        );
        if (previous) {
          setCompletedSections(previous.progress.completed_sections);
          setCurrentKey(previous.progress.current_section_key);
          setCompleted(previous.progress.status === "completed");
        }
      })
      .catch((err: unknown) => { if (active) setError(err instanceof Error ? err.message : "Could not open this lesson."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [lessonId]);

  const sections = useMemo(() => (lesson?.version?.content.sections ?? []) as LessonSection[], [lesson]);
  const activeIndex = useMemo(() => {
    const index = sections.findIndex((section) => section.key === currentKey);
    return index >= 0 ? index : 0;
  }, [sections, currentKey]);
  const activeSection = sections[activeIndex];
  const questions = (activeSection?.questions ?? []).filter((question) =>
    typeof question.prompt === "string" &&
    Array.isArray(question.options) &&
    question.options.length >= 2 &&
    question.options.every((option) => typeof option === "string") &&
    Number.isInteger(question.correct_answer) &&
    question.correct_answer >= 0 &&
    question.correct_answer < question.options.length
  );
  const allAnswered = questions.length > 0 && questions.every((question, index) => Number.isInteger(answers[`${activeSection.key}:${index}`]));
  const correctCount = questions.reduce((count, question, index) => count + (answers[`${activeSection?.key}:${index}`] === question.correct_answer ? 1 : 0), 0);

  async function save(nextCompleted: string[], nextKey: string | null, nextStatus: "in_progress" | "completed") {
    setSaving(true); setError("");
    try {
      await saveSageLessonProgress(lessonId, {
        current_section_key: nextKey,
        completed_sections: nextCompleted,
        status: nextStatus,
      });
      setCompletedSections(nextCompleted);
      setCurrentKey(nextKey);
      setCompleted(nextStatus === "completed");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Your lesson progress could not be saved.");
    } finally { setSaving(false); }
  }

  async function toggleSection(key: string) {
    if (key === activeSection?.key && questions.length && (!checked || correctCount !== questions.length)) return;
    const next = completedSections.includes(key)
      ? completedSections.filter((item) => item !== key)
      : [...completedSections, key];
    await save(next, key, "in_progress");
  }

  async function moveTo(index: number) {
    if (sections[index]) {
      setChecked(false);
      setAnswers({});
      await save(completedSections, sections[index].key, "in_progress");
    }
  }

  async function completeLesson() {
    if (sections.length && sections.every((section) => completedSections.includes(section.key))) {
      await save(completedSections, sections[sections.length - 1].key, "completed");
    }
  }

  if (loading) return <AppShell title="Lesson"><main style={shell}>Loading lesson…</main></AppShell>;
  if (error && !lesson) return <AppShell title="Lesson"><main style={shell}><p role="alert">{error}</p><Link href="/learning">Back to My Learning</Link></main></AppShell>;
  if (!lesson || !activeSection) return <AppShell title="Lesson"><main style={shell}><h1>Lesson unavailable</h1><p>This lesson may no longer be published or available to your account.</p><Link href="/learning">Back to My Learning</Link></main></AppShell>;

  const allDone = sections.length > 0 && sections.every((section) => completedSections.includes(section.key));

  return (
    <AppShell title="Lesson">
      <main style={shell}>
        <Link href="/learning" style={{ display: "inline-flex", alignItems: "center", gap: 7, color: "#4b267d", textDecoration: "none", fontWeight: 700, fontSize: 13 }}><ArrowLeft size={16} /> Back to My Learning</Link>
        <header style={{ margin: "20px 0 22px" }}>
          <span style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>{lesson.subject} · {lesson.topic}</span>
          <h1 style={{ color: "#2b2035", fontSize: 30, margin: "7px 0" }}>{lesson.title}</h1>
          <p style={{ color: "#6b6472", lineHeight: 1.6, margin: "0 0 10px" }}>{lesson.summary}</p>
          <div style={{ display: "flex", gap: 14, flexWrap: "wrap", color: "#766b80", fontSize: 12 }}><span><GraduationCapIcon /> {lesson.education_level}</span><span><Clock3 size={14} /> {lesson.estimated_minutes} minutes</span><span>Version {lesson.version?.version_number}</span></div>
        </header>

        <section style={{ background: "#fff", border: "1px solid #e8e1ef", borderRadius: 15, padding: 18, marginBottom: 18 }}>
          <h2 style={{ color: "#30243b", fontSize: 16, margin: "0 0 10px" }}>What you will learn</h2>
          <ul style={{ color: "#61576b", paddingLeft: 20, lineHeight: 1.8, margin: 0 }}>{lesson.learning_objectives.map((item) => <li key={item}>{item}</li>)}</ul>
        </section>

        <div style={{ display: "grid", gridTemplateColumns: "minmax(210px,260px) minmax(0,1fr)", gap: 18, alignItems: "start" }}>
          <aside style={{ background: "#fff", border: "1px solid #e8e1ef", borderRadius: 14, padding: 14 }}>
            <strong style={{ color: "#30243b", fontSize: 14 }}>Lesson sections</strong>
            <div style={{ display: "grid", gap: 6, marginTop: 12 }}>
              {sections.map((section, index) => <button key={section.key} type="button" disabled={saving} onClick={() => void moveTo(index)} style={{ display: "flex", alignItems: "center", gap: 9, textAlign: "left", border: activeIndex === index ? "1px solid #bca7d2" : "1px solid transparent", background: activeIndex === index ? "#f5f0fa" : "#fff", color: "#4c4058", borderRadius: 9, padding: "10px 9px", cursor: "pointer" }}>
                {completedSections.includes(section.key) ? <CheckCircle2 size={16} color="#208451" /> : <Circle size={16} color="#988aa5" />}
                <span style={{ fontSize: 13, fontWeight: activeIndex === index ? 700 : 500 }}>{index + 1}. {section.title}</span>
              </button>)}
            </div>
            <div style={{ marginTop: 15, color: "#766b80", fontSize: 12 }}>{completedSections.length} of {sections.length} sections completed</div>
            <div style={{ height: 6, background: "#eee9f2", borderRadius: 8, overflow: "hidden", marginTop: 7 }}><div style={{ height: "100%", width: `${sections.length ? completedSections.length / sections.length * 100 : 0}%`, background: "#28a85a" }} /></div>
          </aside>

          <article style={{ background: "#fff", border: "1px solid #e8e1ef", borderRadius: 15, padding: 24, minHeight: 340 }}>
            <span style={{ color: "#80639b", fontSize: 11, fontWeight: 800, letterSpacing: 1 }}>SECTION {activeIndex + 1} OF {sections.length}</span>
            <h2 style={{ color: "#30243b", fontSize: 23, margin: "8px 0 15px" }}>{activeSection.title}</h2>
            <p style={{ color: "#4c4058", fontSize: 15, lineHeight: 1.85, whiteSpace: "pre-wrap" }}>{activeSection.body}</p>

            {activeSection.examples?.length ? <section style={activityPanel}><h3 style={activityHeading}>Worked examples</h3>{activeSection.examples.map((example, index) => <div key={index} style={{ borderTop: "1px solid #e8e1ef", paddingTop: 10, marginTop: 10 }}><strong style={{ color: "#4b267d" }}>{typeof example === "string" ? `Example ${index + 1}` : example.title ?? `Example ${index + 1}`}</strong><p style={activityText}>{typeof example === "string" ? example : example.body ?? ""}</p></div>)}</section> : null}

            {activeSection.practice?.length ? <section style={activityPanel}><h3 style={activityHeading}>Guided practice</h3>{activeSection.practice.map((item, index) => <div key={index} style={{ borderTop: "1px solid #e8e1ef", paddingTop: 10, marginTop: 10 }}><p style={activityText}>{typeof item === "string" ? item : item.prompt ?? ""}</p>{typeof item !== "string" && item.hint ? <details style={{ color: "#6b6472", fontSize: 13 }}><summary style={{ cursor: "pointer", color: "#4b267d", fontWeight: 700 }}>Show a hint</summary><p>{item.hint}</p></details> : null}</div>)}</section> : null}

            {questions.length > 0 && <section style={activityPanel}>
              <h3 style={activityHeading}>Quick comprehension check</h3>
              <p style={{ color: "#766b80", fontSize: 12 }}>Try each question. These practice answers are for learning feedback only and do not change your verified mastery.</p>
              {questions.map((question, index) => <fieldset key={index} style={{ border: 0, borderTop: "1px solid #e8e1ef", padding: "13px 0 0", margin: "12px 0 0" }}>
                <legend style={{ color: "#30243b", fontWeight: 700, fontSize: 14 }}>{index + 1}. {question.prompt}</legend>
                {question.options.map((option, optionIndex) => <label key={optionIndex} style={{ display: "flex", alignItems: "flex-start", gap: 8, color: "#4c4058", fontSize: 13, padding: "7px 0", cursor: checked ? "default" : "pointer" }}>
                  <input type="radio" name={`${activeSection.key}-question-${index}`} checked={answers[`${activeSection.key}:${index}`] === optionIndex} disabled={checked} onChange={() => setAnswers((current) => ({ ...current, [`${activeSection.key}:${index}`]: optionIndex }))} />
                  {option}
                </label>)}
                {checked && <p style={{ color: answers[`${activeSection.key}:${index}`] === question.correct_answer ? "#176b40" : "#9a4b27", fontSize: 13, fontWeight: 600 }}>{answers[`${activeSection.key}:${index}`] === question.correct_answer ? "Correct. " : "Not quite. "}{question.explanation ?? ""}</p>}
              </fieldset>)}
              {!checked ? <button type="button" disabled={!allAnswered} onClick={() => setChecked(true)} style={{ ...navButton, marginTop: 12, opacity: allAnswered ? 1 : 0.55 }}>Check answers</button> : <div style={{ marginTop: 12, color: "#4c4058", fontSize: 13 }}><strong>{correctCount} of {questions.length} correct.</strong> <button type="button" onClick={() => { setAnswers({}); setChecked(false); }} style={{ ...navButton, marginLeft: 8 }}>Try again</button></div>}
            </section>}

            <button type="button" disabled={saving || (questions.length > 0 && (!checked || correctCount !== questions.length))} onClick={() => void toggleSection(activeSection.key)} style={{ display: "inline-flex", alignItems: "center", gap: 8, marginTop: 18, border: 0, borderRadius: 9, padding: "10px 14px", background: completedSections.includes(activeSection.key) ? "#edf7f0" : "#4b267d", color: completedSections.includes(activeSection.key) ? "#176b40" : "#fff", fontWeight: 700, cursor: "pointer" }}>
              <CheckCircle2 size={16} /> {saving ? "Saving…" : completedSections.includes(activeSection.key) ? "Section completed" : questions.length ? "Complete check to finish section" : "Mark section complete"}
            </button>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 10, marginTop: 30, borderTop: "1px solid #eee9f2", paddingTop: 16 }}>
              <button type="button" disabled={activeIndex === 0 || saving} onClick={() => void moveTo(activeIndex - 1)} style={navButton}><ArrowLeft size={15} /> Previous</button>
              <button type="button" disabled={activeIndex >= sections.length - 1 || saving} onClick={() => void moveTo(activeIndex + 1)} style={navButton}>Next <ArrowRight size={15} /></button>
            </div>
          </article>
        </div>

        {error && <p role="alert" style={{ color: "#a23b3b", background: "#fff0f0", padding: 12, borderRadius: 9, marginTop: 15 }}>{error}</p>}
        <section style={{ marginTop: 18, background: "#f5f0fa", borderRadius: 14, padding: 18, display: "flex", justifyContent: "space-between", gap: 14, flexWrap: "wrap", alignItems: "center" }}>
          <div><strong style={{ color: "#30243b" }}>{completed ? "Lesson completed" : "Keep going at your pace"}</strong><p style={{ color: "#6b6472", margin: "5px 0 0", fontSize: 13 }}>Lesson completion records learning activity. It does not automatically change your verified mastery.</p></div>
          <button type="button" disabled={!allDone || saving || completed} onClick={() => void completeLesson()} style={{ display: "inline-flex", alignItems: "center", gap: 8, border: 0, borderRadius: 9, padding: "11px 14px", background: allDone && !completed ? "#176b40" : "#b9afc4", color: "#fff", fontWeight: 700, cursor: allDone && !completed ? "pointer" : "not-allowed" }}><CheckCircle2 size={16} /> {completed ? "Completed" : "Complete lesson"}</button>
        </section>
        <section style={{ marginTop: 16, display: "flex", alignItems: "center", gap: 10, color: "#6b6472", fontSize: 13 }}><Sparkles size={18} color="#4b267d" /> Need a clearer explanation? <Link href={`/tutor?lesson=${encodeURIComponent(lesson.title)}&subject=${encodeURIComponent(lesson.subject)}&topic=${encodeURIComponent(lesson.topic)}&section=${encodeURIComponent(activeSection.title)}&explanation=${encodeURIComponent(activeSection.body.slice(0, 1800))}`} style={{ color: "#4b267d", fontWeight: 700 }}>Ask SAGE Tutor</Link></section>
      </main>
    </AppShell>
  );
}

function GraduationCapIcon() {
  return <BookOpen size={14} />;
}

const shell: React.CSSProperties = { maxWidth: 1050, margin: "0 auto", padding: "12px 0 44px" };
const navButton: React.CSSProperties = { display: "inline-flex", alignItems: "center", gap: 7, border: "1px solid #d8cde3", borderRadius: 9, padding: "9px 12px", background: "#fff", color: "#4b267d", fontWeight: 700, cursor: "pointer" };
const activityPanel: React.CSSProperties = { background: "#faf8fc", border: "1px solid #e8e1ef", borderRadius: 11, padding: 15, marginTop: 18 };
const activityHeading: React.CSSProperties = { color: "#30243b", fontSize: 16, margin: "0 0 8px" };
const activityText: React.CSSProperties = { color: "#4c4058", fontSize: 14, lineHeight: 1.7, whiteSpace: "pre-wrap" };
