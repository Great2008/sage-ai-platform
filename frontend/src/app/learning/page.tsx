"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import AppShell from "@/components/layout/AppShell";
import { getSageLessonLibrary, getMySageLessonProgress, getMyAssignedSageLessons, type SageLesson, type AssignedSageLesson } from "@/lib/api";
import { BookOpen, Search, Clock3, Play, CheckCircle2, Sparkles, GraduationCap } from "lucide-react";

export default function LearningPage() {
  const [lessons, setLessons] = useState<SageLesson[]>([]);
  const [assignedLessons, setAssignedLessons] = useState<AssignedSageLesson[]>([]);
  const [progress, setProgress] = useState<Awaited<ReturnType<typeof getMySageLessonProgress>>["items"]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [now, setNow] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    setNow(Date.now());
    Promise.all([getSageLessonLibrary(), getMySageLessonProgress(), getMyAssignedSageLessons()])
      .then(([library, saved, assigned]) => {
        if (!active) return;
        setLessons(library.lessons);
        setProgress(saved.items);
        setAssignedLessons(assigned.lessons);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Unable to load your learning library.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const currentProgress = progress.filter(
    (item) => item.progress.lesson_version_id === item.lesson.version?.id,
  );
  const progressByLesson = useMemo(
    () => new Map(currentProgress.map((item) => [item.lesson.id, item.progress])),
    [currentProgress],
  );
  const sortedAssignedLessons = useMemo(() => [...assignedLessons].sort((a, b) => {
    const aDone = progressByLesson.get(a.id)?.status === "completed";
    const bDone = progressByLesson.get(b.id)?.status === "completed";
    if (aDone !== bDone) return aDone ? 1 : -1;
    const aDue = a.assignment.due_at ? new Date(a.assignment.due_at).getTime() : Number.POSITIVE_INFINITY;
    const bDue = b.assignment.due_at ? new Date(b.assignment.due_at).getTime() : Number.POSITIVE_INFINITY;
    return aDue - bDue;
  }), [assignedLessons, progressByLesson]);
  const filtered = lessons.filter((lesson) => {
    const term = search.trim().toLowerCase();
    return !term || [lesson.title, lesson.subject, lesson.topic, lesson.summary].some((value) => value.toLowerCase().includes(term));
  });
  const completed = currentProgress.filter((item) => item.progress.status === "completed").length;
  const ongoing = currentProgress.filter((item) => item.progress.status === "in_progress").length;

  return (
    <AppShell title="My Learning">
      <div className="learning-page">
        <section className="learning-welcome">
          <div>
            <span className="learning-eyebrow">YOUR LEARNING SPACE</span>
            <h2>My Learning</h2>
            <p>Explore approved lessons, continue where you stopped and build understanding one topic at a time.</p>
          </div>
          <div className="learning-welcome-icon"><GraduationCap size={35} /></div>
        </section>

        <section className="learning-summary" aria-label="Learning summary">
          <article className="learning-summary-card">
            <div className="learning-summary-icon purple"><BookOpen size={20} /></div>
            <div><span>Available lessons</span><strong>{lessons.length + assignedLessons.length}</strong></div>
          </article>
          <article className="learning-summary-card">
            <div className="learning-summary-icon green"><Clock3 size={20} /></div>
            <div><span>In progress</span><strong>{ongoing}</strong></div>
          </article>
          <article className="learning-summary-card">
            <div className="learning-summary-icon gold"><CheckCircle2 size={20} /></div>
            <div><span>Completed</span><strong>{completed}</strong></div>
          </article>
        </section>

        {error && <div className="learning-empty" role="alert"><h3>We could not load your lessons</h3><p>{error}</p></div>}

        {sortedAssignedLessons.length > 0 && (
          <section className="learning-section">
            <div className="learning-section-heading"><div><h3>Assigned by your school</h3><p>Lessons selected for your active class. Check due dates and continue your class work.</p></div><span className="learning-course-count">{sortedAssignedLessons.length} assigned</span></div>
            <div className="learning-course-grid">
              {sortedAssignedLessons.map((lesson) => {
                const saved = progressByLesson.get(lesson.id);
                const done = saved?.status === "completed";
                const dueAt = lesson.assignment.due_at ? new Date(lesson.assignment.due_at).getTime() : null;
                const overdue = now !== null && !done && dueAt !== null && dueAt < now;
                const dueSoon = now !== null && !done && dueAt !== null && dueAt >= now && dueAt - now <= 48 * 60 * 60 * 1000;
                return <article className="learning-course-card" key={lesson.assignment.id}>
                  <div className="learning-course-top"><div className="learning-course-icon purple"><BookOpen size={23} /></div><span className={`learning-status ${done ? "completed" : overdue ? "overdue" : dueSoon ? "due-soon" : ""}`}>{done ? "Completed" : overdue ? "Overdue" : dueSoon ? "Due soon" : saved ? "In progress" : "Assigned"}</span></div>
                  <div className="learning-course-content"><span className="learning-course-topic">{lesson.subject} · {lesson.topic}</span><h3>{lesson.title}</h3><p>{lesson.summary}</p></div>
                  <div className="learning-course-meta"><span><GraduationCap size={14} />{lesson.education_level}</span><span><Clock3 size={14} />{lesson.estimated_minutes} min</span></div>
                  <div className="learning-next"><div><small>{overdue ? "OVERDUE" : lesson.assignment.due_at ? "DUE" : "ASSIGNED"}</small><strong>{lesson.assignment.due_at ? `${overdue ? "Past due · " : ""}${new Date(lesson.assignment.due_at).toLocaleDateString()}` : "No due date"}</strong></div><Link href={`/learning/lessons/${lesson.id}`} className="learning-course-action"><Play size={14} />{done ? "Review" : saved ? "Continue" : "Start"}</Link></div>
                </article>;
              })}
            </div>
          </section>
        )}

        {currentProgress.some((item) => item.progress.status === "in_progress") && (
          <section className="learning-section">
            <div className="learning-section-heading"><div><h3>Continue learning</h3><p>Pick up from your saved lesson progress.</p></div></div>
            <div className="learning-course-grid">
              {currentProgress.filter((item) => item.progress.status === "in_progress").slice(0, 4).map((item) => (
                <article className="learning-course-card" key={item.lesson.id}>
                  <div className="learning-course-top"><div className="learning-course-icon purple"><BookOpen size={23} /></div><span className="learning-status">In progress</span></div>
                  <div className="learning-course-content"><span className="learning-course-topic">{item.lesson.subject} · {item.lesson.topic}</span><h3>{item.lesson.title}</h3><p>{item.lesson.summary}</p></div>
                  <div className="learning-course-meta"><span><CheckCircle2 size={14} />{item.progress.completed_sections.length} sections completed</span><span><Clock3 size={14} />{item.lesson.estimated_minutes} min</span></div>
                  <div className="learning-next"><div><small>RESUME LESSON</small><strong>{item.progress.current_section_key || "Introduction"}</strong></div><Link href={`/learning/lessons/${item.lesson.id}`} className="learning-course-action"><Play size={14} />Continue</Link></div>
                </article>
              ))}
            </div>
          </section>
        )}

        <section className="learning-section">
          <div className="learning-section-heading"><div><h3>Lesson library</h3><p>Explore platform lessons available to all learners.</p></div><span className="learning-course-count">{filtered.length} lessons</span></div>
          <label className="learning-search"><Search size={18} /><input type="search" aria-label="Search lessons" placeholder="Search lessons, subjects or topics…" value={search} onChange={(event) => setSearch(event.target.value)} /></label>
          {loading ? <div className="learning-empty" role="status">Loading approved lessons…</div> : filtered.length ? (
            <div className="learning-course-grid">
              {filtered.map((lesson) => {
                const saved = progressByLesson.get(lesson.id);
                const done = saved?.status === "completed";
                return <article className="learning-course-card" key={lesson.id}>
                  <div className="learning-course-top"><div className="learning-course-icon green"><BookOpen size={23} /></div><span className={`learning-status ${done ? "completed" : ""}`}>{done ? "Completed" : saved ? "In progress" : "Ready to learn"}</span></div>
                  <div className="learning-course-content"><span className="learning-course-topic">{lesson.subject} · {lesson.topic}</span><h3>{lesson.title}</h3><p>{lesson.summary}</p></div>
                  <div className="learning-course-meta"><span><GraduationCap size={14} />{lesson.education_level}</span><span><Clock3 size={14} />{lesson.estimated_minutes} min</span></div>
                  <div className="learning-next"><div><small>{done ? "COMPLETED" : "LESSON"}</small><strong>{lesson.curriculum}</strong></div><Link href={`/learning/lessons/${lesson.id}`} className="learning-course-action"><Play size={14} />{done ? "Review" : saved ? "Continue" : "Start"}</Link></div>
                </article>;
              })}
            </div>
          ) : <div className="learning-empty"><Search size={30} /><h3>{lessons.length ? "No lessons found" : "No platform lessons yet"}</h3><p>{lessons.length ? "Try another search term." : "Approved lessons will appear here when they become available to your account."}</p></div>}
        </section>

        <section className="learning-ai-banner">
          <div className="learning-ai-icon"><Sparkles size={25} /></div>
          <div><span>LEARN WITH INTELLIGENCE</span><h3>Need help understanding a topic?</h3><p>Your AI Tutor can explain difficult concepts and guide your learning.</p></div>
          <Link href="/tutor">Meet your AI Tutor</Link>
        </section>
      </div>
    </AppShell>
  );
}
