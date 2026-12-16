 "use client";

import { useState } from "react";
import {
  LayoutDashboard, BookOpen, Brain, ClipboardList,
  ChartNoAxesCombined, CalendarDays, Settings, Bell,
  Search, Flame, Target, Clock3, ChevronRight,
  ArrowUpRight, Sparkles, Menu, X, Play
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

const navigation = [
  { label: "Dashboard", Icon: LayoutDashboard },
  { label: "My Learning", Icon: BookOpen },
  { label: "AI Tutor", Icon: Brain },
  { label: "Assessments", Icon: ClipboardList },
  { label: "My Progress", Icon: ChartNoAxesCombined },
  { label: "Study Planner", Icon: CalendarDays },
];

export default function Dashboard() {
  const [active, setActive] = useState("Dashboard");
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="sage-shell">
      {menuOpen && <button className="overlay" onClick={() => setMenuOpen(false)} />}

      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <div className="brand">
          <img src="/sage-logo.png" alt="SAGE" />
          <small>LEARN · GROW · EXCEL</small>
          <button className="close-menu" onClick={() => setMenuOpen(false)}><X /></button>
        </div>

        <p className="nav-heading">LEARNING SPACE</p>
        <nav>
          {navigation.map(({ label, Icon }) => (
            <button
              key={label}
              className={`nav-item ${active === label ? "selected" : ""}`}
              onClick={() => { setActive(label); setMenuOpen(false); }}
            >
              <Icon size={19} />
              <span>{label}</span>
              {label === "AI Tutor" && <small>AI</small>}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="help-card">
            <strong>Need some help?</strong>
            <span>We're here to support you.</span>
          </div>
          <button className="nav-item" onClick={() => setActive("Settings")}>
            <Settings size={19} /> Settings
          </button>
          <p className="powered">POWERED BY READS TECHNOLOGIES</p>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="menu-button" onClick={() => setMenuOpen(true)}><Menu /></button>
          <div className="breadcrumb">Learning Space <ChevronRight size={14} /> <strong>{active}</strong></div>
          <div className="top-actions">
            <div className="search"><Search size={16} /><span>Search anything...</span></div>
            <button className="bell"><Bell size={19} /></button>
            <div className="avatar">A</div>
            <div className="profile-name"><strong>Alex Morgan</strong><small>Student</small></div>
          </div>
        </header>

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
            <button className="primary" onClick={() => setActive("My Learning")}>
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
                <button onClick={() => setActive("My Learning")}>View all <ArrowUpRight size={15}/></button>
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
                <button onClick={() => setActive("Study Planner")}>See schedule <ArrowUpRight size={15}/></button>
              </div>
              {activities.map(([title, subject, time]) => (
                <div className="activity" key={title}>
                  <div className="activity-icon"><BookOpen size={18}/></div>
                  <div><strong>{title}</strong><p>{subject} · {time}</p></div>
                  <button onClick={() => setActive("My Learning")}>Start <ChevronRight size={14}/></button>
                </div>
              ))}
            </article>

            <article className="ai-card">
              <div className="ai-icon"><Sparkles size={25}/></div>
              <span>YOUR PERSONAL AI COMPANION</span>
              <h2>Meet your AI Tutor</h2>
              <p>Ask questions, explore difficult topics and get explanations tailored to the way you learn.</p>
              <button onClick={() => setActive("AI Tutor")}>Start a conversation <ArrowUpRight size={16}/></button>
            </article>
          </section>

          <footer>© 2026 SAGE · An educational platform by READS Technologies</footer>
        </div>
      </main>
    </div>
  );
}
