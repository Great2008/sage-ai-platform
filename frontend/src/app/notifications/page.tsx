"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import AppShell from "@/components/layout/AppShell";
import {
  Bell, Check, CheckCheck, BookOpen, ClipboardCheck, Trophy,
  CalendarDays, Sparkles, ArrowRight, SlidersHorizontal, Trash2,
  MessageCircle, X, Inbox
} from "lucide-react";

type NoticeKind = "learning" | "assessment" | "achievement" | "planner" | "system";
type Notice = {
  id: number;
  kind: NoticeKind;
  title: string;
  message: string;
  time: string;
  unread: boolean;
  action?: string;
  href?: string;
};

const seed: Notice[] = [
  { id: 1, kind: "learning", title: "Pick up where you left off", message: "Your Mathematics lesson on linear equations is ready whenever you are.", time: "10 minutes ago", unread: true, action: "Continue learning", href: "/learning" },
  { id: 2, kind: "assessment", title: "Assessment feedback is ready", message: "You have feedback waiting from your English Language practice.", time: "1 hour ago", unread: true, action: "Review assessment", href: "/assessments" },
  { id: 3, kind: "planner", title: "A study session is coming up", message: "You planned a Basic Science session. Take a moment to get ready.", time: "Today · 8:00 AM", unread: true, action: "Open planner", href: "/planner" },
  { id: 4, kind: "achievement", title: "You’re building a learning habit", message: "Your sample learning streak has reached 7 days. Consistency counts!", time: "Yesterday", unread: false, action: "View progress", href: "/progress" },
  { id: 5, kind: "learning", title: "A new topic to explore", message: "Continue strengthening your understanding with a new learning activity.", time: "Yesterday", unread: false, action: "Explore learning", href: "/learning" },
  { id: 6, kind: "system", title: "Welcome to your SAGE learning space", message: "Your learning dashboard brings your lessons, practice and progress together.", time: "2 days ago", unread: false },
];

const filters = [
  { label: "All", value: "all" },
  { label: "Unread", value: "unread" },
  { label: "Learning", value: "learning" },
  { label: "Assessments", value: "assessment" },
  { label: "Achievements", value: "achievement" },
  { label: "Planner", value: "planner" },
] as const;

function NoticeIcon({ kind }: { kind: NoticeKind }) {
  const props = { size: 19, strokeWidth: 1.8 };
  if (kind === "learning") return <BookOpen {...props} />;
  if (kind === "assessment") return <ClipboardCheck {...props} />;
  if (kind === "achievement") return <Trophy {...props} />;
  if (kind === "planner") return <CalendarDays {...props} />;
  if (kind === "system") return <Sparkles {...props} />;
  return <Bell {...props} />;
}

export default function NotificationsPage() {
  const [items, setItems] = useState(seed);
  const [filter, setFilter] = useState<(typeof filters)[number]["value"]>("all");
  const [showSettings, setShowSettings] = useState(false);
  const unread = items.filter((item) => item.unread).length;
  const visible = useMemo(() => items.filter((item) => {
    if (filter === "unread") return item.unread;
    if (filter === "all") return true;
    return item.kind === filter;
  }), [items, filter]);

  const markRead = (id: number) => setItems((current) => current.map((item) => item.id === id ? { ...item, unread: false } : item));
  const markAllRead = () => setItems((current) => current.map((item) => ({ ...item, unread: false })));
  const remove = (id: number) => setItems((current) => current.filter((item) => item.id !== id));

  return (
    <AppShell title="Notifications">
      <div className="sage-notifications">
        <div className="sage-preview-banner notification-preview"><Sparkles size={15} /><span><strong>Preview experience</strong> — these are sample notifications. Read and dismiss actions are temporary and are not yet connected to a notification service.</span></div>

        <section className="notification-hero">
          <div className="notification-hero-copy">
            <span className="notification-eyebrow"><Bell size={14} /> YOUR LEARNING, IN THE LOOP</span>
            <h2>Good things happen.<br /><em>Stay in the know.</em></h2>
            <p>Helpful reminders, learning updates and milestones — all in one place, so you can focus on what matters.</p>
            <div className="notification-hero-count"><span className="notification-count-icon"><Inbox size={18} /></span><span><strong>{unread} unread {unread === 1 ? "update" : "updates"}</strong><small>You’re all caught up when this reaches zero.</small></span></div>
          </div>
          <div className="notification-hero-art" aria-hidden="true">
            <div className="notification-orbit orbit-one" /><div className="notification-orbit orbit-two" />
            <div className="notification-bell-art"><Bell size={53} strokeWidth={1.35} /><i /></div>
            <span className="notification-spark spark-one">✦</span><span className="notification-spark spark-two">✧</span>
            <div className="notification-float-card"><CheckCircle2Icon /><span><strong>You're up to date</strong><small>One step at a time</small></span></div>
          </div>
        </section>

        <div className="notification-toolbar">
          <div><span className="notification-kicker">YOUR INBOX</span><h2>Recent updates <span>{items.length}</span></h2></div>
          <div className="notification-toolbar-actions">
            <button onClick={() => setShowSettings((value) => !value)} className={showSettings ? "active" : ""}><SlidersHorizontal size={15} /> Preferences</button>
            <button onClick={markAllRead} disabled={!unread}><CheckCheck size={15} /> Mark all read</button>
          </div>
        </div>

        {showSettings && <section className="notification-preferences">
          <div className="notification-preferences-icon"><MessageCircle size={18} /></div>
          <div><strong>Notification preferences</strong><p>In this preview, notification preferences are display-only. Delivery controls and email or push settings will be connected when account settings are implemented.</p></div>
          <button onClick={() => setShowSettings(false)} aria-label="Close preferences"><X size={17} /></button>
        </section>}

        <section className="notification-inbox">
          <div className="notification-filter-row" role="group" aria-label="Filter notifications">
            <div className="notification-filter-scroll">{filters.map((item) => <button key={item.value} className={filter === item.value ? "active" : ""} onClick={() => setFilter(item.value)}>{item.label}{item.value === "unread" && unread > 0 && <i>{unread}</i>}</button>)}</div>
          </div>
          {visible.length ? <div className="notification-list">
            {visible.map((item) => <article key={item.id} className={`notification-item ${item.unread ? "unread" : ""}`}>
              <div className={`notification-item-icon ${item.kind}`}><NoticeIcon kind={item.kind} /></div>
              <div className="notification-item-content">
                <div className="notification-item-top"><span className="notification-category">{item.kind === "system" ? "SAGE UPDATE" : item.kind.toUpperCase()}</span>{item.unread && <i className="notification-unread-dot" />}</div>
                <h3>{item.title}</h3><p>{item.message}</p>
                <div className="notification-item-bottom"><time>{item.time}</time>{item.action && item.href && <Link href={item.href} onClick={() => markRead(item.id)}>{item.action} <ArrowRight size={13} /></Link>}</div>
              </div>
              <div className="notification-item-actions">
                {item.unread && <button onClick={() => markRead(item.id)} aria-label="Mark as read" title="Mark as read"><Check size={16} /></button>}
                <button onClick={() => remove(item.id)} aria-label="Dismiss notification" title="Dismiss"><Trash2 size={15} /></button>
              </div>
            </article>)}
          </div> : <div className="notification-empty"><div><Inbox size={27} /></div><h3>{filter === "unread" ? "You’re all caught up" : "Nothing to see here yet"}</h3><p>{filter === "unread" ? "There are no unread notifications. Nice work staying up to date." : "New updates will appear here as you continue learning with SAGE."}</p>{filter !== "all" && <button onClick={() => setFilter("all")}>View all notifications</button>}</div>}
          <div className="notification-inbox-foot"><Sparkles size={14} /><span>That’s everything for now. Keep showing up for your learning journey.</span></div>
        </section>

        <section className="notification-bottom-tip"><span><Bell size={18} /></span><div><strong>Stay informed, not overwhelmed.</strong><p>SAGE notifications are designed to bring useful learning updates to your attention without interrupting your focus.</p></div><Link href="/settings">Account settings <ArrowRight size={14} /></Link></section>
      </div>
    </AppShell>
  );
}

function CheckCircle2Icon() {
  return <Check size={16} />;
}
