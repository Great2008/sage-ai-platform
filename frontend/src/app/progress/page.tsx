"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import AppShell from "@/components/layout/AppShell";
import {
  ArrowRight, Award, BookOpen, CheckCircle2, ClipboardCheck, Lightbulb,
  RefreshCw, Sparkles, Target, TrendingUp, Trophy
} from "lucide-react";
import { getLearnerSummary, type LearnerSummary } from "@/lib/api";

const bands = [
  { label: "Not yet understood", range: "0–19", color: "rose", min: 0, max: 19 },
  { label: "Beginner", range: "20–39", color: "orange", min: 20, max: 39 },
  { label: "Developing", range: "40–59", color: "gold", min: 40, max: 59 },
  { label: "Proficient", range: "60–79", color: "green", min: 60, max: 79 },
  { label: "Mastered", range: "80–100", color: "purple", min: 80, max: 100 },
];

export default function ProgressPage() {
  const [data, setData] = useState<LearnerSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showAll, setShowAll] = useState(false);

  useEffect(() => {
    let active = true;
    getLearnerSummary()
      .then((result) => { if (active) setData(result); })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "We couldn't load your progress.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const topics = useMemo(() => data?.subjects.flatMap((subject) =>
    subject.topics.map((topic) => ({ ...topic, subject: subject.name }))
  ) ?? [], [data]);
  const distribution = bands.map((band) => ({
    ...band,
    count: topics.filter((topic) => topic.mastery >= band.min && topic.mastery <= band.max).length,
  }));
  const totalTopics = topics.length;
  const average = data?.summary.average_mastery;

  return (
    <AppShell title="My Progress">
      <section className="progress-hero">
        <div className="progress-hero-copy">
          <div className="progress-eyebrow"><TrendingUp size={14} /> YOUR LEARNING JOURNEY</div>
          <h1>Every step forward<br /><span>counts.</span></h1>
          <p>Your progress is based on saved learning records and academically verified assessment evidence.</p>
          <div className="progress-hero-meta">
            <span><Target size={16} /> {totalTopics} tracked topics</span>
            <span><ClipboardCheck size={16} /> {data?.summary.submitted_assessments ?? 0} submitted assessments</span>
          </div>
        </div>
        <div className="progress-hero-art" aria-hidden="true">
          <div className="progress-orbit orbit-one" />
          <div className="progress-orbit orbit-two" />
          <div className="progress-trophy"><Trophy size={54} strokeWidth={1.4} /></div>
          <div className="progress-float progress-float-one"><TrendingUp size={17} /><strong>{average === null || average === undefined ? "—" : `${average}%`}</strong><small>Average mastery</small></div>
          <div className="progress-float progress-float-two"><Award size={18} /><strong>{data?.summary.mastered_topics ?? 0}</strong><small>Mastered topics</small></div>
          <span className="progress-spark spark-one">✦</span><span className="progress-spark spark-two">✧</span>
        </div>
      </section>

      {loading && <div className="progress-panel" role="status">Loading your progress records…</div>}
      {error && <div className="progress-panel" role="alert"><p>{error}</p><button onClick={() => window.location.reload()}><RefreshCw size={14}/> Try again</button></div>}

      {!loading && !error && data?.profile_required && (
        <section className="progress-panel">
          <h2>Complete your learner profile</h2>
          <p>Your learning progress will appear here after your learner profile is set up and you begin recording assessment evidence.</p>
          <Link href="/student-profile">Go to profile settings <ArrowRight size={15}/></Link>
        </section>
      )}

      {!loading && !error && data && !data.profile_required && <>
        <section className="progress-stat-grid" aria-label="Learning summary">
          <article className="progress-stat-card stat-purple">
            <div className="progress-stat-top"><span className="progress-stat-icon"><BookOpen size={19} /></span></div>
            <strong>{data.summary.tracked_topics}</strong><span>Tracked topics</span><small>Topics with saved progress records</small>
          </article>
          <article className="progress-stat-card stat-green">
            <div className="progress-stat-top"><span className="progress-stat-icon"><CheckCircle2 size={19} /></span></div>
            <strong>{data.summary.mastered_topics}</strong><span>Mastered topics</span><small>Verified mastery of 80% or above</small>
          </article>
          <article className="progress-stat-card stat-gold">
            <div className="progress-stat-top"><span className="progress-stat-icon"><ClipboardCheck size={19} /></span></div>
            <strong>{data.summary.submitted_assessments}</strong><span>Submitted assessments</span><small>{data.summary.pending_reviews} pending academic review</small>
          </article>
          <article className="progress-stat-card stat-blue">
            <div className="progress-stat-top"><span className="progress-stat-icon"><Award size={19} /></span></div>
            <strong>{data.summary.average_assessment_score === null ? "—" : `${data.summary.average_assessment_score}%`}</strong><span>Assessment average</span><small>Across submitted assessments</small>
          </article>
        </section>

        <section className="progress-section">
          <div className="progress-section-heading"><div><span className="progress-kicker">WHAT YOU KNOW</span><h2>Subject mastery</h2><p>Mastery reflects demonstrated understanding, not just lesson completion.</p></div><Link href="/learning">Explore learning <ArrowRight size={15} /></Link></div>
          {data.subjects.length === 0 ? <div className="progress-panel"><p>No topic mastery has been recorded yet. Assessment evidence must be academically reviewed before it can contribute to mastery.</p><Link href="/assessments">Start an assessment <ArrowRight size={15}/></Link></div> : (
            <div className="progress-subject-grid">
              {data.subjects.map((subject, index) => <article className={`progress-subject-card ${["purple", "green", "gold", "blue"][index % 4]}`} key={subject.name}>
                <div className="progress-subject-top"><span className="progress-subject-symbol">{subject.name.slice(0, 2)}</span><span className="progress-subject-change">{subject.mastered_topics} mastered</span></div>
                <h3>{subject.name}</h3><p>{subject.tracked_topics} tracked topics</p>
                <div className="progress-subject-score"><strong>{subject.average_mastery}%</strong><span>Average mastery</span></div>
                <div className="progress-subject-track"><i style={{ width: `${subject.average_mastery}%` }} /></div>
                <Link href="/assessments">Practise with an assessment <ArrowRight size={14} /></Link>
              </article>)}
            </div>
          )}
        </section>

        <div className="progress-lower-grid">
          <section className="progress-panel progress-mastery-panel">
            <div className="progress-panel-heading"><div><span className="progress-kicker">YOUR KNOWLEDGE MAP</span><h2>Mastery distribution</h2><p>How recorded topics are currently grouped.</p></div><span className="progress-total-topics"><strong>{totalTopics}</strong><small>topics</small></span></div>
            {totalTopics > 0 ? <>
              <div className="progress-mastery-stack" aria-label="Mastery distribution stacked bar">{distribution.map((band) => <i key={band.label} className={band.color} style={{ width: `${(band.count / totalTopics) * 100}%` }} title={`${band.label}: ${band.count}`} />)}</div>
              <div className="progress-mastery-list">{distribution.map((band) => <div className="progress-mastery-row" key={band.label}><span><i className={band.color} />{band.label}<small>{band.range}</small></span><strong>{band.count}</strong></div>)}</div>
            </> : <p>No topic mastery data is available yet.</p>}
            <p className="progress-mastery-foot"><Lightbulb size={14} /> Mastery changes only when evidence meets SAGE's academic review requirements.</p>
          </section>

          <section className="progress-panel progress-goals-panel">
            <div className="progress-panel-heading"><div><span className="progress-kicker">ASSESSMENT EVIDENCE</span><h2>Evidence status</h2><p>Understand what contributes to mastery.</p></div><span className="progress-goal-icon"><Target size={21} /></span></div>
            <div className="progress-goal-item"><div className="progress-goal-info"><span><ClipboardCheck size={15} /> Submitted</span><strong>{data.summary.submitted_assessments}</strong></div></div>
            <div className="progress-goal-item"><div className="progress-goal-info"><span><RefreshCw size={15} /> Awaiting review</span><strong>{data.summary.pending_reviews}</strong></div></div>
            <div className="progress-goal-item"><div className="progress-goal-info"><span><Award size={15} /> Verified mastery topics</span><strong>{data.summary.mastered_topics}</strong></div></div>
            <div className="progress-goal-encouragement"><Sparkles size={16} /><span>Only academically verified assessment evidence can update topic mastery.</span></div>
          </section>
        </div>

        <section className="progress-panel progress-recent-panel">
          <div className="progress-section-heading"><div><span className="progress-kicker">KEEP THE MOMENTUM</span><h2>Recent learning activity</h2><p>Recent events recorded in your SAGE account.</p></div><button className="progress-text-button" onClick={() => setShowAll((value) => !value)}>{showAll ? "Show less" : "View all"} <ArrowRight size={14} /></button></div>
          {data.recent_activity.length === 0 ? <p>No learning activity has been recorded yet.</p> : (
            <div className="progress-activity-list">{(showAll ? data.recent_activity : data.recent_activity.slice(0, 4)).map((activity) => <div className="progress-activity-row" key={activity.id}><span className="progress-activity-icon purple">{activity.type === "assessment" ? <ClipboardCheck size={17}/> : <BookOpen size={17}/>}</span><div className="progress-activity-copy"><strong>{activity.title}</strong><span>{activity.detail}</span></div><time>{new Date(activity.occurred_at).toLocaleString()}</time>{activity.score !== null && <strong>{activity.score}%</strong>}</div>)}</div>
          )}
        </section>

        <section className="progress-next-step"><div className="progress-next-icon"><Sparkles size={22} /></div><div><span>YOUR NEXT STEP</span><h2>Turn progress into your next breakthrough.</h2><p>Choose a subject and keep building your understanding with SAGE.</p></div><Link href="/tutor">Learn with AI Tutor <ArrowRight size={16} /></Link></section>
      </>}
    </AppShell>
  );
}
