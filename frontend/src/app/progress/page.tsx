"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import AppShell from "@/components/layout/AppShell";
import {
  ArrowDownRight, ArrowRight, ArrowUpRight, Award, BookOpen,
  CalendarDays, CheckCircle2, Clock3, Flame, Goal, GraduationCap,
  Lightbulb, Sparkles, Target, TrendingUp, Trophy, Zap
} from "lucide-react";

type Period = "7 days" | "30 days" | "All time";

const periodData: Record<Period, { label: string; hours: string; lessons: string; average: string; points: number[]; days: string[] }> = {
  "7 days": { label: "This week", hours: "6h 40m", lessons: "12", average: "82%", points: [34, 48, 42, 68, 55, 84, 72], days: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"] },
  "30 days": { label: "Last 30 days", hours: "24h 15m", lessons: "46", average: "78%", points: [30, 43, 38, 56, 48, 67, 60, 75, 63, 81, 70, 88], days: ["1", "4", "7", "10", "13", "16", "19", "22", "25", "28", "30", "Today"] },
  "All time": { label: "All time", hours: "86h 30m", lessons: "168", average: "76%", points: [22, 35, 31, 48, 44, 57, 52, 66, 61, 74, 70, 86], days: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Now"] },
};

const subjects = [
  { name: "Mathematics", topic: "Algebra & equations", mastery: 78, change: "+8%", color: "purple", icon: "∑", note: "Proficient" },
  { name: "English Language", topic: "Reading & comprehension", mastery: 68, change: "+5%", color: "green", icon: "Aa", note: "Proficient" },
  { name: "Basic Science", topic: "Living things & ecosystems", mastery: 54, change: "+11%", color: "gold", icon: "⚛", note: "Developing" },
  { name: "Computer Studies", topic: "Digital fundamentals", mastery: 86, change: "+3%", color: "blue", icon: "⌘", note: "Mastered" },
];

const activities = [
  { title: "Algebra foundations", detail: "Mathematics · Lesson completed", time: "Today, 10:42 AM", icon: BookOpen, color: "purple" },
  { title: "Reading comprehension", detail: "English Language · Assessment", time: "Yesterday, 4:18 PM", icon: CheckCircle2, color: "green" },
  { title: "The living environment", detail: "Basic Science · Practice session", time: "Yesterday, 11:05 AM", icon: Lightbulb, color: "gold" },
];

const bands = [
  { label: "Not yet understood", range: "0–19", count: 2, color: "rose" },
  { label: "Beginner", range: "20–39", count: 4, color: "orange" },
  { label: "Developing", range: "40–59", count: 8, color: "gold" },
  { label: "Proficient", range: "60–79", count: 12, color: "green" },
  { label: "Mastered", range: "80–100", count: 6, color: "purple" },
];

export default function ProgressPage() {
  const [period, setPeriod] = useState<Period>("7 days");
  const [showAll, setShowAll] = useState(false);
  const selected = periodData[period];
  const totalTopics = bands.reduce((sum, band) => sum + band.count, 0);
  const averageMastery = useMemo(() => Math.round(subjects.reduce((sum, subject) => sum + subject.mastery, 0) / subjects.length), []);

  return (
    <AppShell title="My Progress">
      <div className="sage-preview-banner progress-preview">
        <Sparkles size={15} />
        <span><strong>Preview experience</strong> — progress figures are sample data and are not yet connected to your learning records.</span>
      </div>

      <section className="progress-hero">
        <div className="progress-hero-copy">
          <div className="progress-eyebrow"><TrendingUp size={14} /> YOUR LEARNING JOURNEY</div>
          <h1>Every step forward<br /><span>counts.</span></h1>
          <p>See how far you’ve come, celebrate what you’ve mastered, and discover where to focus next.</p>
          <div className="progress-hero-meta">
            <span><Flame size={16} /> 7-day learning streak</span>
            <span><Target size={16} /> 4 subjects in focus</span>
          </div>
        </div>
        <div className="progress-hero-art" aria-hidden="true">
          <div className="progress-orbit orbit-one" />
          <div className="progress-orbit orbit-two" />
          <div className="progress-trophy"><Trophy size={54} strokeWidth={1.4} /></div>
          <div className="progress-float progress-float-one"><TrendingUp size={17} /><strong>+12%</strong><small>Growth</small></div>
          <div className="progress-float progress-float-two"><Flame size={18} /><strong>7 days</strong><small>On a roll</small></div>
          <span className="progress-spark spark-one">✦</span><span className="progress-spark spark-two">✧</span>
        </div>
      </section>

      <section className="progress-stat-grid" aria-label="Learning summary">
        <article className="progress-stat-card stat-purple">
          <div className="progress-stat-top"><span className="progress-stat-icon"><Clock3 size={19} /></span><span className="progress-stat-change"><ArrowUpRight size={13} /> 18%</span></div>
          <strong>{selected.hours}</strong><span>Study time</span><small>Compared with previous period</small>
        </article>
        <article className="progress-stat-card stat-green">
          <div className="progress-stat-top"><span className="progress-stat-icon"><BookOpen size={19} /></span><span className="progress-stat-change"><ArrowUpRight size={13} /> 12%</span></div>
          <strong>{selected.lessons}</strong><span>Lessons completed</span><small>Keep building your momentum</small>
        </article>
        <article className="progress-stat-card stat-gold">
          <div className="progress-stat-top"><span className="progress-stat-icon"><Target size={19} /></span><span className="progress-stat-change"><ArrowUpRight size={13} /> 6%</span></div>
          <strong>{selected.average}</strong><span>Assessment average</span><small>Across completed practice</small>
        </article>
        <article className="progress-stat-card stat-blue">
          <div className="progress-stat-top"><span className="progress-stat-icon"><Award size={19} /></span><span className="progress-stat-change neutral">Learning level</span></div>
          <strong>{averageMastery}%</strong><span>Average mastery</span><small>Across your tracked subjects</small>
        </article>
      </section>

      <div className="progress-main-grid">
        <section className="progress-panel progress-activity-panel">
          <div className="progress-panel-heading">
            <div><span className="progress-kicker">YOUR CONSISTENCY</span><h2>Learning activity</h2><p>A snapshot of the time you’ve invested.</p></div>
            <div className="progress-period-switch" role="group" aria-label="Activity time period">
              {(["7 days", "30 days", "All time"] as Period[]).map((item) => <button key={item} onClick={() => setPeriod(item)} className={period === item ? "active" : ""}>{item}</button>)}
            </div>
          </div>
          <div className="progress-chart-summary"><div><strong>{selected.hours}</strong><span>total study time</span></div><div className="progress-chart-legend"><i /> Study activity</div></div>
          <div className="progress-bar-chart" role="img" aria-label={`Study activity for ${period}: ${selected.points.join(", ")} relative activity points`}>
            {selected.points.map((point, index) => <div className="progress-bar-column" key={selected.days[index]}><div className="progress-bar-track"><div className={index === selected.points.length - 1 ? "progress-bar-fill latest" : "progress-bar-fill"} style={{ height: `${point}%` }} /></div><span>{selected.days[index]}</span></div>)}
          </div>
          <div className="progress-chart-foot"><span><span className="progress-dot good" /> Your activity is trending upward</span><span>{selected.label}</span></div>
        </section>

        <section className="progress-panel progress-streak-panel">
          <div className="progress-panel-heading"><div><span className="progress-kicker">SHOWING UP MATTERS</span><h2>Your streak</h2><p>Small steps, repeated daily.</p></div><span className="progress-streak-icon"><Flame size={22} /></span></div>
          <div className="progress-streak-number"><strong>7</strong><span>days in a row</span></div>
          <div className="progress-week-row">
            {["M", "T", "W", "T", "F", "S", "S"].map((day, index) => <div className={index < 6 ? "progress-week-day done" : "progress-week-day today"} key={day + index}><span>{day}</span><i>{index < 6 ? <CheckCircle2 size={15} /> : <Flame size={15} />}</i></div>)}
          </div>
          <div className="progress-streak-note"><Sparkles size={15} /><span>You’re building a healthy learning habit. Keep it going!</span></div>
        </section>
      </div>

      <section className="progress-section">
        <div className="progress-section-heading"><div><span className="progress-kicker">WHAT YOU KNOW</span><h2>Subject mastery</h2><p>Mastery reflects demonstrated understanding, not just lesson completion.</p></div><Link href="/learning">Explore learning <ArrowRight size={15} /></Link></div>
        <div className="progress-subject-grid">
          {subjects.map((subject) => <article className={`progress-subject-card ${subject.color}`} key={subject.name}>
            <div className="progress-subject-top"><span className="progress-subject-symbol">{subject.icon}</span><span className="progress-subject-change"><ArrowUpRight size={13} /> {subject.change}</span></div>
            <h3>{subject.name}</h3><p>{subject.topic}</p>
            <div className="progress-subject-score"><strong>{subject.mastery}%</strong><span>{subject.note}</span></div>
            <div className="progress-subject-track"><i style={{ width: `${subject.mastery}%` }} /></div>
            <Link href="/learning">Continue learning <ArrowRight size={14} /></Link>
          </article>)}
        </div>
      </section>

      <div className="progress-lower-grid">
        <section className="progress-panel progress-mastery-panel">
          <div className="progress-panel-heading"><div><span className="progress-kicker">YOUR KNOWLEDGE MAP</span><h2>Mastery distribution</h2><p>How your learning topics are currently grouped.</p></div><span className="progress-total-topics"><strong>{totalTopics}</strong><small>topics</small></span></div>
          <div className="progress-mastery-stack" aria-label="Mastery distribution stacked bar">{bands.map((band) => <i key={band.label} className={band.color} style={{ width: `${(band.count / totalTopics) * 100}%` }} title={`${band.label}: ${band.count}`} />)}</div>
          <div className="progress-mastery-list">{bands.map((band) => <div className="progress-mastery-row" key={band.label}><span><i className={band.color} />{band.label}<small>{band.range}</small></span><strong>{band.count}</strong></div>)}</div>
          <p className="progress-mastery-foot"><Lightbulb size={14} /> Focus on developing topics to strengthen your foundation.</p>
        </section>

        <section className="progress-panel progress-goals-panel">
          <div className="progress-panel-heading"><div><span className="progress-kicker">A LITTLE EACH DAY</span><h2>Weekly goals</h2><p>Progress towards your personal targets.</p></div><span className="progress-goal-icon"><Goal size={21} /></span></div>
          <div className="progress-goal-item"><div className="progress-goal-info"><span><Clock3 size={15} /> Study for 8 hours</span><strong>6h 40m <small>/ 8h</small></strong></div><div className="progress-goal-track"><i style={{ width: "83%" }} /></div><small className="progress-goal-caption">1h 20m left to reach your goal</small></div>
          <div className="progress-goal-item"><div className="progress-goal-info"><span><BookOpen size={15} /> Complete 15 lessons</span><strong>12 <small>/ 15</small></strong></div><div className="progress-goal-track green"><i style={{ width: "80%" }} /></div><small className="progress-goal-caption">3 lessons left to reach your goal</small></div>
          <div className="progress-goal-item"><div className="progress-goal-info"><span><CalendarDays size={15} /> Study 7 days</span><strong>6 <small>/ 7</small></strong></div><div className="progress-goal-track gold"><i style={{ width: "86%" }} /></div><small className="progress-goal-caption">One more day to complete your streak goal</small></div>
          <div className="progress-goal-encouragement"><Zap size={16} /><span>You’re close. A focused session today can make the difference.</span></div>
        </section>
      </div>

      <section className="progress-panel progress-recent-panel">
        <div className="progress-section-heading"><div><span className="progress-kicker">KEEP THE MOMENTUM</span><h2>Recent learning activity</h2><p>Your latest learning milestones.</p></div><button className="progress-text-button" onClick={() => setShowAll((value) => !value)}>{showAll ? "Show less" : "View all"} <ArrowRight size={14} /></button></div>
        <div className="progress-activity-list">{(showAll ? [...activities, { title: "Computer fundamentals", detail: "Computer Studies · Topic mastered", time: "Monday, 2:30 PM", icon: GraduationCap, color: "blue" }] : activities).map((activity) => { const Icon = activity.icon; return <div className="progress-activity-row" key={activity.title}><span className={`progress-activity-icon ${activity.color}`}><Icon size={17} /></span><div className="progress-activity-copy"><strong>{activity.title}</strong><span>{activity.detail}</span></div><time>{activity.time}</time><CheckCircle2 className="progress-activity-check" size={17} /></div>; })}</div>
      </section>

      <section className="progress-next-step"><div className="progress-next-icon"><Sparkles size={22} /></div><div><span>YOUR NEXT STEP</span><h2>Turn progress into your next breakthrough.</h2><p>Choose a subject and keep building your understanding with SAGE.</p></div><Link href="/tutor">Learn with AI Tutor <ArrowRight size={16} /></Link></section>
    </AppShell>
  );
}
