"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import AppShell from "@/components/layout/AppShell";
import { getNotifications, markAllNotificationsRead, markNotificationRead, type SageNotification } from "@/lib/notifications";
import { Bell, Check, CheckCheck, Clock3, RefreshCw } from "lucide-react";

export default function NotificationsPage() {
  const [items, setItems] = useState<SageNotification[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const result = await getNotifications();
      setItems(result.notifications); setUnread(result.unread_count);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not load notifications."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function markRead(id: string) {
    setBusy(true);
    try {
      const result = await markNotificationRead(id);
      setItems(current => current.map(item => item.id === id ? result.notification : item));
      setUnread(current => Math.max(0, current - 1));
    } catch (err) { setError(err instanceof Error ? err.message : "Could not update notification."); }
    finally { setBusy(false); }
  }

  async function markAllRead() {
    setBusy(true);
    try {
      await markAllNotificationsRead();
      const now = new Date().toISOString();
      setItems(current => current.map(item => ({ ...item, read_at: item.read_at ?? now })));
      setUnread(0);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not update notifications."); }
    finally { setBusy(false); }
  }

  return (
    <AppShell title="Notifications">
      <div className="sage-notifications">
        <section className="notification-hero">
          <div className="notification-hero-copy">
            <span className="notification-eyebrow"><Bell size={14} /> YOUR SAGE UPDATES</span>
            <h2>Good things happen.<br /><em>Stay in the know.</em></h2>
            <p>Learning updates and school assignment notices — all in one place, so you can focus on what matters.</p>
            <div className="notification-hero-count"><span className="notification-count-icon"><Bell size={18} /></span><span><strong>{unread} unread {unread === 1 ? "update" : "updates"}</strong><small>Your notifications are saved to your SAGE account.</small></span></div>
          </div>
        </section>
        <div className="notification-toolbar">
          <div><span className="notification-kicker">YOUR INBOX</span><h2>Recent updates <span>{items.length}</span></h2></div>
          <div className="notification-toolbar-actions">
            <button onClick={() => void load()} disabled={loading || busy}><RefreshCw size={15} /> Refresh</button>
            <button onClick={() => void markAllRead()} disabled={!unread || busy}><CheckCheck size={15} /> Mark all read</button>
          </div>
        </div>
        {error && <p role="alert" style={{ color: "#a23b3b" }}>{error}</p>}
        <section className="notification-inbox">
          {loading ? <div className="notification-empty"><p>Loading your notifications…</p></div> : items.length ? <div className="notification-list">
            {items.map(item => <article key={item.id} className={`notification-item ${item.read_at ? "" : "unread"}`}>
              <div className="notification-item-icon learning"><Bell size={19}/></div>
              <div className="notification-item-content">
                <div className="notification-item-top"><span className="notification-category">{item.type.replaceAll("_", " ").toUpperCase()}</span>{!item.read_at && <i className="notification-unread-dot" />}</div>
                <h3>{item.title}</h3><p>{item.message}</p>
                <div className="notification-item-bottom">
                  <time><Clock3 size={12} style={{ display: "inline", verticalAlign: "middle" }}/> {item.created_at ? new Date(item.created_at).toLocaleString() : "Recently"}</time>
                  {item.action_url && <Link href={item.action_url} onClick={() => { if (!item.read_at) void markRead(item.id); }}>Open <span aria-hidden="true">→</span></Link>}
                </div>
              </div>
              {!item.read_at && <div className="notification-item-actions"><button type="button" disabled={busy} onClick={() => void markRead(item.id)} aria-label="Mark as read" title="Mark as read"><Check size={16}/></button></div>}
            </article>)}
          </div> : <div className="notification-empty"><div><Bell size={27}/></div><h3>You’re all caught up</h3><p>New learning and school assignment updates will appear here.</p></div>}
        </section>
        <div className="notification-inbox-foot"><Bell size={14}/><span>Useful updates, saved securely to your account. These notifications do not use SMS units.</span></div>
      </div>
    </AppShell>
  );
}
