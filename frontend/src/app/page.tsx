"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import AppShell from "@/components/layout/AppShell";
import {
  BookOpen, Target, ChartNoAxesCombined, ChevronRight, ArrowUpRight,
  Sparkles, Play, ClipboardCheck, RefreshCw
} from "lucide-react";
import { getLearnerSummary, getMySageLessonProgress, type LearnerSummary } from "@/lib/api";

export default function Dashboard() {
  const router = useRouter();
  const [data, setData] = useState<LearnerSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lessonActivity, setLessonActivity] = useState<Awaited<ReturnType<typeof getMySageLessonProgress>>["items"]>([]);

  useEffect(() => {
    let active = true;
    getLearnerSummary()
      .then((result) => { if (active) setData(result); })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "We couldn't load your learning records.");
      })
      .finally(() => { if (active) setLoading(false); });
    getMySageLessonProgress()
      .then((result) => { if (active) setLessonActivity(result.items); })
      .catch(() => { if (active) setLessonActivity([]); });
    return () => { active = false; };
  }, []);

  const summary = data?.summary;
  const greeting = data?.learner_name ? `Welcome back, ${data.learner_name.split(" ")[0]}` : "Welcome to SAGE";

  return (
    <AppShell title="Dashboard">
      <div className="content">
        <section className="welcome">
          <div>
            <span className="eyebrow">YOUR LEARNING JOURNEY CONTINUES</span>
            <h1>{greeting} <span>✦</span></h1>
            <p>Your dashboard reflects learning records saved to your SAGE account.</p>
          </div>
          <button className="primary" onClick={() => router.push(data?.profile_required ? "/student-profile" : "/assessments")}>
            <Play size={15} /> {data?.profile_required ? "Complete your profile" : "Start an assessment"}
          </button>
        </section>

        {loading && <div className="panel" role="status">Loading your learning records…</div>}
        {error && <div className="panel" role="alert"><p>{error}</p><button onClick={() => window.location.reload()}><RefreshCw size={14}/> Try again</button></div>}

        {!loading && !error && data?.profile_required && (
          <section className="panel">
            <h3>Set up your learner profile</h3>
            <p>Complete your academic profile to start assessments and build your learning record.</p>
            <button className="primary" onClick={() => router.push("/student-profile")}>Complete profile <ArrowUpRight size={15}/></button>
          </section>
        )}

        {!loading && !error && data && !data.profile_required && summary && <>
          <section className="stats">
            <article className="stat">
              <div className="stat-label">Average mastery <ChartNoAxesCombined /></div>
              <h2>{summary.average_mastery === null ? "—" : <>{summary.average_mastery}<span>%</span></>}</h2>
              <p>Across recorded learning topics</p>
              <small>Only verified learning records are counted.</small>
            </article>
            <article className="stat">
              <div className="stat-label">Tracked topics <BookOpen /></div>
              <h2>{summary.tracked_topics}</h2>
              <p>Topics with saved progress</p>
              <small>From your learning profile.</small>
            </article>
            <article className="stat">
              <div className="stat-label">Mastered topics <Target /></div>
              <h2>{summary.mastered_topics}</h2>
              <p>Topics at 80% mastery or above</p>
              <small>Based on verified mastery records.</small>
            </article>
            <article className="stat">
              <div className="stat-label">Assessments submitted <ClipboardCheck /></div>
              <h2>{summary.submitted_assessments}</h2>
              <p>{summary.pending_reviews} awaiting academic review</p>
              <small>{summary.average_assessment_score === null ? "No submitted scores yet." : `Average submitted score: ${summary.average_assessment_score}%`}</small>
            </article>
          </section>

          <section className="columns">
            <article className="panel">
              <div className="panel-heading">
                <div><h3>Your learning topics</h3><p>Subject mastery from your saved records.</p></div>
                <button onClick={() => router.push("/progress")}>View progress <ArrowUpRight size={15}/></button>
              </div>
              {data.subjects.length === 0 ? <p>No topic progress has been recorded yet. Complete an assessment and have its evidence reviewed to begin tracking mastery.</p> : data.subjects.map((subject, index) => (
                <div className="subject" key={subject.name}>
                  <div className={`subject-icon ${["purple", "green", "gold"][index % 3]}`}>{subject.name.slice(0, 2)}</div>
                  <div className="subject-info">
                    <div className="subject-title"><strong>{subject.name}</strong><b>{subject.average_mastery}%</b></div>
                    <p>{subject.tracked_topics} tracked {subject.tracked_topics === 1 ? "topic" : "topics"} · {subject.mastered_topics} mastered</p>
                    <div className="track"><div className={["purple", "green", "gold"][index % 3]} style={{width:`${subject.average_mastery}%`}} /></div>
                  </div>
                  <ChevronRight className="subject-arrow" size={18}/>
                </div>
              ))}
            </article>

            <article className="panel goal">
              <div className="panel-heading">
                <div><h3>Assessment overview</h3><p>Your saved assessment activity.</p></div>
                <ClipboardCheck />
              </div>
              <div className="goal-ring"><div><strong>{summary.submitted_assessments}</strong><span>submitted</span></div></div>
              <p className="goal-message">{summary.pending_reviews} assessment{summary.pending_reviews === 1 ? "" : "s"} awaiting academic review.</p>
              <button onClick={() => router.push("/assessments")}>View assessments <ArrowUpRight size={15}/></button>
            </article>
          </section>

          <section className="panel" style={{ marginTop: 22 }}>
            <div className="panel-heading"><div><h3>Structured lesson activity</h3><p>Your saved lesson progress and resumable learning.</p></div><button onClick={() => router.push("/learning/lessons")}>Browse lessons <ArrowUpRight size={15}/></button></div>
            {lessonActivity.length === 0 ? <p>No structured lesson activity yet. Browse the lesson library to begin a guided learning journey.</p> : lessonActivity.slice(0, 5).map(({ lesson, progress }) => <div className="activity" key={progress.id}><div className="activity-icon"><BookOpen size={18}/></div><div><strong>{lesson.title}</strong><p>{lesson.subject} · {lesson.topic} · {progress.status === "completed" ? "Completed" : "In progress"} · {progress.completed_sections.length} sections completed</p></div><button onClick={() => router.push(`/learning/lessons/${lesson.id}`)}>{progress.status === "completed" ? "Review" : "Resume"} <ArrowUpRight size={14}/></button></div>)}
          </section>

          <section className="columns lower">
            <article className="panel">
              <div className="panel-heading">
                <div><h3>Recent learning activity</h3><p>Events recorded in your account.</p></div>
                <button onClick={() => router.push("/progress")}>See progress <ArrowUpRight size={15}/></button>
              </div>
              {data.recent_activity.length === 0 ? <p>Your recent learning activity will appear here as you complete assessments and build verified topic records.</p> : data.recent_activity.slice(0, 5).map((activity) => (
                <div className="activity" key={activity.id}>
                  <div className="activity-icon"><BookOpen size={18}/></div>
                  <div><strong>{activity.title}</strong><p>{activity.detail} · {new Date(activity.occurred_at).toLocaleDateString()}</p></div>
                  {activity.score !== null && <strong>{activity.score}%</strong>}
                </div>
              ))}
            </article>

            <article className="ai-card">
              <div className="ai-icon"><Sparkles size={25}/></div>
              <span>YOUR PERSONAL AI COMPANION</span>
              <h2>Meet your AI Tutor</h2>
              <p>Ask questions, explore difficult topics and get explanations tailored to your saved learning context.</p>
              <button onClick={() => router.push("/tutor")}>Start a conversation <ArrowUpRight size={16}/></button>
            </article>
          </section>
        </>}

        <footer>© 2026 SAGE · An educational platform by READS Technologies</footer>
      </div>
    </AppShell>
  );
}
