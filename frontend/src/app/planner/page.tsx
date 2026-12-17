"use client";

import { useMemo, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import {
  ArrowLeft, ArrowRight, CalendarDays, Check, CheckCircle2, Clock3,
  Plus, Sparkles, Target, Trash2, BookOpen, Brain, X
} from "lucide-react";

type Task = {
  id: number;
  title: string;
  subject: string;
  date: string;
  start: string;
  duration: number;
  done: boolean;
  color: "purple" | "green" | "gold" | "blue";
};

const today = new Date();
const dateKey = (date: Date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
const shiftDate = (date: Date, amount: number) => {
  const next = new Date(date);
  next.setDate(next.getDate() + amount);
  return next;
};
const initialTasks: Task[] = [
  { id: 1, title: "Linear equations", subject: "Mathematics", date: dateKey(today), start: "09:00", duration: 45, done: false, color: "purple" },
  { id: 2, title: "Reading comprehension", subject: "English Language", date: dateKey(today), start: "11:00", duration: 30, done: false, color: "green" },
  { id: 3, title: "The living environment", subject: "Basic Science", date: dateKey(shiftDate(today, 1)), start: "10:00", duration: 40, done: false, color: "gold" },
  { id: 4, title: "Computer fundamentals", subject: "Computer Studies", date: dateKey(shiftDate(today, 2)), start: "14:00", duration: 35, done: true, color: "blue" },
  { id: 5, title: "Algebra practice", subject: "Mathematics", date: dateKey(shiftDate(today, 3)), start: "09:30", duration: 50, done: false, color: "purple" },
];

const subjects = [
  { name: "Mathematics", color: "purple" as const },
  { name: "English Language", color: "green" as const },
  { name: "Basic Science", color: "gold" as const },
  { name: "Computer Studies", color: "blue" as const },
];

export default function PlannerPage() {
  const [tasks, setTasks] = useState<Task[]>(initialTasks);
  const [weekOffset, setWeekOffset] = useState(0);
  const [selectedDate, setSelectedDate] = useState(dateKey(today));
  const [showForm, setShowForm] = useState(false);
  const [title, setTitle] = useState("");
  const [subject, setSubject] = useState("Mathematics");
  const [start, setStart] = useState("09:00");
  const [duration, setDuration] = useState("45");
  const [formDate, setFormDate] = useState(dateKey(today));

  const monday = useMemo(() => {
    const base = new Date(today.getFullYear(), today.getMonth(), today.getDate() + weekOffset * 7);
    const day = (base.getDay() + 6) % 7;
    base.setDate(base.getDate() - day);
    return base;
  }, [weekOffset]);

  const days = useMemo(() => Array.from({ length: 7 }, (_, index) => shiftDate(monday, index)), [monday]);
  const selectedTasks = tasks.filter((task) => task.date === selectedDate).sort((a, b) => a.start.localeCompare(b.start));
  const weekTasks = tasks.filter((task) => days.some((day) => dateKey(day) === task.date));
  const completed = weekTasks.filter((task) => task.done).length;
  const plannedMinutes = weekTasks.reduce((sum, task) => sum + task.duration, 0);
  const subjectColor = (name: string) => subjects.find((item) => item.name === name)?.color ?? "purple";

  const addTask = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!title.trim()) return;
    setTasks((current) => [...current, {
      id: Date.now(), title: title.trim(), subject, date: formDate,
      start, duration: Number(duration), done: false, color: subjectColor(subject),
    }]);
    setSelectedDate(formDate);
    setTitle("");
    setShowForm(false);
  };

  const toggleTask = (id: number) => setTasks((current) =>
    current.map((task) => task.id === id ? { ...task, done: !task.done } : task)
  );
  const removeTask = (id: number) => setTasks((current) => current.filter((task) => task.id !== id));
  const formatTime = (value: string) => {
    const [hour, minute] = value.split(":").map(Number);
    return new Date(2000, 0, 1, hour, minute).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  };

  return (
    <AppShell title="Study Planner">
      <div className="planner-page">
        <div className="planner-preview"><Sparkles size={15} /><span><strong>Preview experience</strong> — this planner uses sample activities. Changes you make here stay in this session and are not yet saved to your learning account.</span></div>

        <section className="planner-hero">
          <div className="planner-hero-copy">
            <span className="planner-eyebrow"><CalendarDays size={14} /> PLAN WITH PURPOSE</span>
            <h1>Your goals deserve<br /><em>a plan.</em></h1>
            <p>Make room for focused learning. Build a rhythm that works for you, one study session at a time.</p>
            <button className="planner-primary" onClick={() => { setFormDate(selectedDate); setShowForm(true); }}><Plus size={17} /> Add a study session</button>
          </div>
          <div className="planner-hero-art" aria-hidden="true">
            <div className="planner-art-ring ring-a" /><div className="planner-art-ring ring-b" />
            <div className="planner-art-calendar"><CalendarDays size={39} /><strong>PLAN</strong><span>LEARN · GROW</span></div>
            <span className="planner-art-star star-a">✦</span><span className="planner-art-star star-b">✧</span>
            <div className="planner-art-note"><Target size={16} /><span><strong>Stay focused</strong><small>One step at a time</small></span></div>
          </div>
        </section>

        <section className="planner-summary">
          <article><span className="planner-summary-icon purple"><CalendarDays size={19} /></span><div><small>Sessions this week</small><strong>{weekTasks.length}</strong></div></article>
          <article><span className="planner-summary-icon green"><CheckCircle2 size={19} /></span><div><small>Sessions completed</small><strong>{completed}<i> / {weekTasks.length}</i></strong></div></article>
          <article><span className="planner-summary-icon gold"><Clock3 size={19} /></span><div><small>Planned study time</small><strong>{plannedMinutes >= 60 ? `${Math.floor(plannedMinutes / 60)}h ${plannedMinutes % 60}m` : `${plannedMinutes}m`}</strong></div></article>
        </section>

        <section className="planner-calendar-panel">
          <div className="planner-section-head">
            <div><span className="planner-kicker">YOUR STUDY RHYTHM</span><h2>Weekly calendar</h2><p>Choose a day to see what you have planned.</p></div>
            <div className="planner-week-controls"><button aria-label="Previous week" onClick={() => setWeekOffset((value) => value - 1)}><ArrowLeft size={16} /></button><strong>{monday.toLocaleDateString([], { month: "long", year: "numeric" })}</strong><button aria-label="Next week" onClick={() => setWeekOffset((value) => value + 1)}><ArrowRight size={16} /></button><button className="planner-today" onClick={() => { setWeekOffset(0); setSelectedDate(dateKey(today)); }}>Today</button></div>
          </div>
          <div className="planner-week-grid">
            {days.map((day) => {
              const key = dateKey(day);
              const dayTasks = tasks.filter((task) => task.date === key);
              const isToday = key === dateKey(today);
              return <button key={key} onClick={() => setSelectedDate(key)} className={`planner-day ${selectedDate === key ? "selected" : ""} ${isToday ? "is-today" : ""}`}>
                <span>{day.toLocaleDateString([], { weekday: "short" })}</span><strong>{day.getDate()}</strong>
                <i className="planner-day-dots">{dayTasks.slice(0, 3).map((task) => <b key={task.id} className={task.color} />)}</i>
                <small>{dayTasks.length ? `${dayTasks.length} session${dayTasks.length > 1 ? "s" : ""}` : "Free day"}</small>
              </button>;
            })}
          </div>
        </section>

        <div className="planner-content-grid">
          <section className="planner-schedule-panel">
            <div className="planner-section-head planner-schedule-head">
              <div><span className="planner-kicker">YOUR DAILY PLAN</span><h2>{new Date(`${selectedDate}T12:00:00`).toLocaleDateString([], { weekday: "long", month: "long", day: "numeric" })}</h2><p>{selectedTasks.length ? `${selectedTasks.length} planned session${selectedTasks.length > 1 ? "s" : ""}` : "A fresh day to make progress."}</p></div>
              <button className="planner-add-small" onClick={() => { setFormDate(selectedDate); setShowForm(true); }}><Plus size={15} /> Add session</button>
            </div>
            {selectedTasks.length ? <div className="planner-timeline">{selectedTasks.map((task) => <article className={`planner-session ${task.done ? "is-done" : ""}`} key={task.id}>
              <div className="planner-session-time"><strong>{formatTime(task.start)}</strong><small>{task.duration} min</small></div>
              <div className={`planner-session-marker ${task.color}`}><i /></div>
              <div className={`planner-session-card ${task.color}`}>
                <div className="planner-session-main"><div><span>{task.subject}</span><h3>{task.title}</h3><small><Clock3 size={12} /> {formatTime(task.start)} · {task.duration} minutes</small></div><div className="planner-session-actions">
                  <button onClick={() => toggleTask(task.id)} className={task.done ? "completed" : ""} aria-label={task.done ? "Mark session incomplete" : "Mark session complete"}>{task.done ? <Check size={16} /> : <CheckCircle2 size={16} />}</button>
                  <button onClick={() => removeTask(task.id)} aria-label="Delete session"><Trash2 size={15} /></button>
                </div></div>
                <div className="planner-session-status">{task.done ? "Completed" : "Planned"}</div>
              </div>
            </article>)}</div> : <div className="planner-empty"><div><BookOpen size={25} /></div><h3>No sessions planned yet</h3><p>Give this day some direction. Add a study session and make it count.</p><button onClick={() => { setFormDate(selectedDate); setShowForm(true); }}><Plus size={15} /> Plan a session</button></div>}
          </section>

          <aside className="planner-side-column">
            <section className="planner-focus-card"><span className="planner-kicker">A GENTLE REMINDER</span><div className="planner-focus-icon"><Brain size={23} /></div><h3>Focus beats pressure.</h3><p>Short, consistent study sessions can help you build understanding over time. Take breaks and give yourself room to grow.</p><div className="planner-focus-footer"><Sparkles size={15} /> Learn at your own pace.</div></section>
            <section className="planner-subject-panel"><div className="planner-section-head"><div><span className="planner-kicker">KEEP IT BALANCED</span><h2>Study subjects</h2></div></div>
              {subjects.map((item) => { const count = weekTasks.filter((task) => task.subject === item.name).length; return <div className="planner-subject-row" key={item.name}><span className={`planner-subject-dot ${item.color}`} /><strong>{item.name}</strong><small>{count} session{count === 1 ? "" : "s"}</small></div>; })}
            </section>
          </aside>
        </div>

        {showForm && <div className="planner-modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowForm(false); }}>
          <form className="planner-modal" onSubmit={addTask}>
            <div className="planner-modal-head"><div><span className="planner-kicker">MAKE TIME TO LEARN</span><h2>New study session</h2></div><button type="button" onClick={() => setShowForm(false)} aria-label="Close"><X size={19} /></button></div>
            <label>What will you study?<input autoFocus required value={title} onChange={(event) => setTitle(event.target.value)} placeholder="e.g. Fractions and decimals" /></label>
            <label>Subject<select value={subject} onChange={(event) => setSubject(event.target.value)}>{subjects.map((item) => <option key={item.name}>{item.name}</option>)}</select></label>
            <div className="planner-form-row"><label>Date<input required type="date" value={formDate} onChange={(event) => setFormDate(event.target.value)} /></label><label>Start time<input required type="time" value={start} onChange={(event) => setStart(event.target.value)} /></label></div>
            <label>Duration<select value={duration} onChange={(event) => setDuration(event.target.value)}><option value="20">20 minutes</option><option value="30">30 minutes</option><option value="45">45 minutes</option><option value="60">1 hour</option><option value="90">1 hour 30 minutes</option></select></label>
            <div className="planner-modal-actions"><button type="button" className="planner-cancel" onClick={() => setShowForm(false)}>Cancel</button><button type="submit" className="planner-save"><Plus size={15} /> Add to planner</button></div>
          </form>
        </div>}
      </div>
    </AppShell>
  );
}
