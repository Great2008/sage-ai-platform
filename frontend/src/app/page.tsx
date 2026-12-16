"use client";

import { useRouter } from "next/navigation";
import AppShell from "@/components/layout/AppShell";
import {
  BookOpen, Flame, Target, Clock3, ChartNoAxesCombined,
  ChevronRight, ArrowUpRight, Sparkles, Play
} from "lucide-react";

const subjects = [
  { name: "Mathematics", topic: "Algebra and equations", progress: 78, color: "purple" },
  { name: "English Language", topic: "Reading comprehension", progress: 64, color: "green" },
  { name: "Basic Science", topic: "The living environment", progress: 45, color: "gold" },
];

const activities = [
  ["Algebra: Linear equations", "Mathematics", "20 min"],
  ["Understanding ecosystems", "Basic Science", "15 min"],
  ["Comprehension practice", "English Language", "10 min"],
];

export default function Dashboard() {
  const router = useRouter();

  return (
    <AppShell title="Dashboard">
        <div className="content">
          <div className="preview">
            PREVIEW MODE — Sample dashboard data. Personal learning records will appear here.
          </div>

          <section className="welcome">
            <div>
              <span className="eyebrow">YOUR LEARNING JOURNEY CONTINUES</span>
              <h1>Good morning, Alex <span>✦</span></h1>
              <p>Every step forward is progress. Ready to learn something new today?</p>
            </div>
            <button className="primary" onClick={() => router.push("/learning")}>
              <Play size={15} /> Continue learning
            </button>
          </section>

          <section className="stats">
            <article className="stat">
              <div className="stat-label">Learning progress <ChartNoAxesCombined /></div>
              <h2>68<span>%</span></h2>
              <p><b>↑ 8%</b> from last week</p>
              <div className="track"><div style={{width:"68%"}} /></div>
            </article>
            <article className="stat">
              <div className="stat-label">Study time <Clock3 /></div>
              <h2>12.5 <span>hrs</span></h2>
              <p><b>↑ 2.5 hrs</b> this week</p>
              <small>Weekly goal: 15 hours</small>
            </article>
            <article className="stat">
              <div className="stat-label">Study streak <Flame /></div>
              <h2>7 <span>days</span></h2>
              <p><b>Keep it up!</b> Building a habit</p>
              <small>You've been showing up consistently.</small>
            </article>
            <article className="stat">
              <div className="stat-label">Mastered topics <Target /></div>
              <h2>24</h2>
              <p><b>4 new</b> this month</p>
              <small>Keep strengthening what you know.</small>
            </article>
          </section>

          <section className="columns">
            <article className="panel">
              <div className="panel-heading">
                <div><h3>Your subjects</h3><p>Track your learning across subjects.</p></div>
                <button onClick={() => router.push("/learning")}>View all <ArrowUpRight size={15}/></button>
              </div>
              {subjects.map(subject => (
                <div className="subject" key={subject.name}>
                  <div className={`subject-icon ${subject.color}`}>
                    {subject.color === "purple" ? "∑" : subject.color === "green" ? "Aa" : "⚛"}
                  </div>
                  <div className="subject-info">
                    <div className="subject-title"><strong>{subject.name}</strong><b>{subject.progress}%</b></div>
                    <p>{subject.topic}</p>
                    <div className="track"><div className={subject.color} style={{width:`${subject.progress}%`}} /></div>
                  </div>
                  <ChevronRight className="subject-arrow" size={18}/>
                </div>
              ))}
            </article>

            <article className="panel goal">
              <div className="panel-heading">
                <div><h3>Weekly goal</h3><p>Small steps make big progress.</p></div>
                <Target />
              </div>
              <div className="goal-ring"><div><strong>12.5</strong><span>of 15 hours</span></div></div>
              <p className="goal-message">You're almost there! Just <b>2.5 hours</b> to reach your goal.</p>
              <div className="days">
                {["M","T","W","T","F","S","S"].map((day,i) =>
                  <span className={i < 5 ? "done" : ""} key={i}>{day}</span>
                )}
              </div>
            </article>
          </section>

          <section className="columns lower">
            <article className="panel">
              <div className="panel-heading">
                <div><h3>Today's learning</h3><p>Pick up where you left off.</p></div>
                <button onClick={() => router.push("/planner")}>See schedule <ArrowUpRight size={15}/></button>
              </div>
              {activities.map(([title, subject, time]) => (
                <div className="activity" key={title}>
                  <div className="activity-icon"><BookOpen size={18}/></div>
                  <div><strong>{title}</strong><p>{subject} · {time}</p></div>
                  <button onClick={() => router.push("/learning")}>Start <ChevronRight size={14}/></button>
                </div>
              ))}
            </article>

            <article className="ai-card">
              <div className="ai-icon"><Sparkles size={25}/></div>
              <span>YOUR PERSONAL AI COMPANION</span>
              <h2>Meet your AI Tutor</h2>
              <p>Ask questions, explore difficult topics and get explanations tailored to the way you learn.</p>
              <button onClick={() => router.push("/tutor")}>Start a conversation <ArrowUpRight size={16}/></button>
            </article>
          </section>

          <footer>© 2026 SAGE · An educational platform by READS Technologies</footer>
        </div>
    </AppShell>
  );
}
