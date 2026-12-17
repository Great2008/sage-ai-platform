"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getSupabaseBrowserClient } from "@/lib/supabase/client";
import { getAuthenticatedProfile, type AuthenticatedProfile } from "@/lib/api";
import AppShell from "@/components/layout/AppShell";
import {
  UserRound, ShieldCheck, Bell, BookOpen, Eye, LockKeyhole,
  Save, Camera, Check, Globe2, GraduationCap, Accessibility,
  Smartphone, Mail, ChevronRight
} from "lucide-react";

type Section = "profile" | "preferences" | "notifications" | "security" | "accessibility";



function AccountIdentity() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [userId, setUserId] = useState("");
  const [profile, setProfile] = useState<AuthenticatedProfile | null>(null);
  const [sessionState, setSessionState] = useState<"checking" | "signed-in" | "signed-out">("checking");
  const [apiState, setApiState] = useState<"checking" | "verified" | "failed">("checking");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    const supabase = getSupabaseBrowserClient();
    supabase.auth.getUser().then(async ({ data, error }) => {
      if (!active) return;
      if (error || !data.user) {
        setSessionState("signed-out");
        setApiState("failed");
        return;
      }
      setEmail(data.user.email ?? "");
      setUserId(data.user.id);
      setSessionState("signed-in");
      try {
        const verified = await getAuthenticatedProfile();
        if (!active) return;
        setProfile(verified);
        setApiState(verified.authenticated && verified.id === data.user.id ? "verified" : "failed");
      } catch {
        if (active) setApiState("failed");
      }
    }).catch(() => {
      if (active) {
        setSessionState("signed-out");
        setApiState("failed");
      }
    });
    return () => { active = false; };
  }, []);

  async function signOut() {
    setBusy(true);
    const { error } = await getSupabaseBrowserClient().auth.signOut();
    setBusy(false);
    if (!error) router.replace("/login");
  }

  const statusColor = (ok: boolean) => ({ color: ok ? "#16834a" : "#a36b14" });
  return (
    <section className="settings-main" style={{ marginBottom: 20 }}>
      <div className="settings-section-head">
        <div><h3>Live account status</h3><p>Your current Supabase session and SAGE API identity.</p></div>
        <span className="settings-section-icon"><ShieldCheck size={20}/></span>
      </div>
      <div className="settings-security-card">
        <div className="settings-security-icon"><UserRound size={22}/></div>
        <div style={{ flex: 1, minWidth: 0 }}>
          <strong>{email || (sessionState === "checking" ? "Checking account…" : "No active sign-in")}</strong>
          <p>{sessionState === "signed-in" ? "Supabase session is active on this device." : sessionState === "signed-out" ? "Sign in to use protected SAGE features." : "Checking your saved session."}</p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12, marginTop: 10, fontSize: 12 }}>
            <span style={statusColor(sessionState === "signed-in")}><Check size={13} style={{ display: "inline", verticalAlign: "middle" }}/> Supabase: {sessionState === "signed-in" ? "Signed in" : sessionState === "signed-out" ? "Signed out" : "Checking"}</span>
            <span style={statusColor(apiState === "verified")}><Check size={13} style={{ display: "inline", verticalAlign: "middle" }}/> SAGE API: {apiState === "verified" ? "Identity verified" : apiState === "failed" ? "Not verified" : "Checking"}</span>
          </div>
          {userId && <p style={{ marginTop: 8, overflowWrap: "anywhere" }}>User ID: {userId}</p>}
          {profile?.role && <p>Account role: {profile.role}</p>}
          {apiState === "failed" && sessionState === "signed-in" && <p role="status">Your frontend session is active, but the backend identity check did not complete. Check the API deployment and authentication configuration.</p>}
        </div>
      </div>
      <div style={{ display: "flex", justifyContent: "flex-end", marginTop: 14 }}>
        {sessionState === "signed-in"
          ? <button type="button" className="settings-outline" onClick={signOut} disabled={busy}>{busy ? "Signing out…" : "Sign out"}</button>
          : <button type="button" className="settings-save" onClick={() => router.push("/login")}>Go to sign in</button>}
      </div>
    </section>
  );
}

export default function SettingsPage() {
  const [section, setSection] = useState<Section>("profile");
  const [saved, setSaved] = useState(false);
  const [profile, setProfile] = useState({ firstName: "Alex", lastName: "Morgan", email: "alex.morgan@example.com", phone: "", country: "Nigeria", bio: "Curious learner building knowledge one lesson at a time." });
  const [preferences, setPreferences] = useState({ language: "English", level: "Secondary", studyGoal: "1 hour per day", reminder: "17:00", theme: "Light", explanations: "Balanced" });
  const [notifications, setNotifications] = useState({ lesson: true, assessment: true, weekly: true, product: false, email: true, inApp: true });
  const [accessibility, setAccessibility] = useState({ reduceMotion: false, largerText: false, highContrast: false, readingGuide: false });

  const nav = [
    { id: "profile" as const, label: "Personal information", hint: "Your name and contact details", Icon: UserRound },
    { id: "preferences" as const, label: "Learning preferences", hint: "Tailor your SAGE experience", Icon: BookOpen },
    { id: "notifications" as const, label: "Notifications", hint: "Choose what updates you receive", Icon: Bell },
    { id: "security" as const, label: "Security & privacy", hint: "Account protection and privacy", Icon: ShieldCheck },
    { id: "accessibility" as const, label: "Accessibility", hint: "Make learning more comfortable", Icon: Accessibility },
  ];

  function save() {
    setSaved(true);
    window.setTimeout(() => setSaved(false), 2600);
  }

  const toggle = (label: string, checked: boolean, onChange: (value: boolean) => void, description: string) => (
    <div className="settings-toggle-row">
      <div><strong>{label}</strong><p>{description}</p></div>
      <button type="button" role="switch" aria-checked={checked} onClick={() => onChange(!checked)} className={`settings-switch ${checked ? "on" : ""}`}><span /></button>
    </div>
  );

  return (
    <AppShell title="Profile & Settings">
      <div className="settings-page">
        <div className="settings-preview"><span>ACCOUNT CONNECTED</span> Your live sign-in and backend identity status are shown below. Other profile preferences remain preview-only until profile storage is implemented.</div>
        <div className="settings-intro">
          <div><span className="settings-kicker">YOUR ACCOUNT</span><h2>Profile & Settings</h2><p>Manage your personal details and shape the way you learn with SAGE.</p></div>
          <div className="settings-profile-chip"><div className="settings-avatar">S</div><div><strong>Account overview</strong><span>Live account information below</span></div></div>
        </div>
        <AccountIdentity />
        <div className="settings-layout">
          <aside className="settings-nav">
            <span className="settings-nav-label">ACCOUNT SETTINGS</span>
            {nav.map(({id,label,hint,Icon}) => <button key={id} onClick={() => setSection(id)} className={section === id ? "active" : ""}><span className="settings-nav-icon"><Icon size={18}/></span><span className="settings-nav-copy"><strong>{label}</strong><small>{hint}</small></span><ChevronRight size={16}/></button>)}
            <div className="settings-help"><ShieldCheck size={20}/><strong>Your learning, your control.</strong><p>SAGE uses your information to support your learning experience.</p></div>
          </aside>
          <section className="settings-main">
            {section === "profile" && <>
              <div className="settings-section-head"><div><h3>Personal information</h3><p>Keep your account details accurate and up to date.</p></div><span className="settings-section-icon"><UserRound size={20}/></span></div>
              <div className="settings-photo-row"><div className="settings-avatar large">AM</div><div><strong>Profile photo</strong><p>Your profile image helps identify you across SAGE.</p><button className="settings-outline" type="button"><Camera size={15}/> Change photo</button></div></div>
              <div className="settings-form-grid">
                <label>First name<input value={profile.firstName} onChange={e=>setProfile({...profile,firstName:e.target.value})}/></label>
                <label>Last name<input value={profile.lastName} onChange={e=>setProfile({...profile,lastName:e.target.value})}/></label>
                <label>Email address<input type="email" value={profile.email} onChange={e=>setProfile({...profile,email:e.target.value})}/></label>
                <label>Phone number<input placeholder="Add a phone number" value={profile.phone} onChange={e=>setProfile({...profile,phone:e.target.value})}/></label>
                <label>Country<select value={profile.country} onChange={e=>setProfile({...profile,country:e.target.value})}><option>Nigeria</option><option>Ghana</option><option>Kenya</option><option>South Africa</option><option>United Kingdom</option><option>United States</option></select></label>
                <label className="wide">About me<textarea rows={3} value={profile.bio} onChange={e=>setProfile({...profile,bio:e.target.value})}/></label>
              </div>
            </>}
            {section === "preferences" && <>
              <div className="settings-section-head"><div><h3>Learning preferences</h3><p>Help SAGE adapt explanations and study routines to you.</p></div><span className="settings-section-icon"><GraduationCap size={20}/></span></div>
              <div className="settings-form-grid">
                <label>Preferred language<select value={preferences.language} onChange={e=>setPreferences({...preferences,language:e.target.value})}><option>English</option><option>French</option><option>Yoruba</option><option>Igbo</option><option>Hausa</option></select></label>
                <label>Learning level<select value={preferences.level} onChange={e=>setPreferences({...preferences,level:e.target.value})}><option>Primary</option><option>Secondary</option><option>University</option><option>Independent</option></select></label>
                <label>Daily study goal<select value={preferences.studyGoal} onChange={e=>setPreferences({...preferences,studyGoal:e.target.value})}><option>20 minutes per day</option><option>30 minutes per day</option><option>1 hour per day</option><option>2 hours per day</option></select></label>
                <label>Study reminder time<input type="time" value={preferences.reminder} onChange={e=>setPreferences({...preferences,reminder:e.target.value})}/></label>
                <label>Explanation style<select value={preferences.explanations} onChange={e=>setPreferences({...preferences,explanations:e.target.value})}><option>Simple</option><option>Balanced</option><option>Detailed</option></select></label>
                <label>Appearance<select value={preferences.theme} onChange={e=>setPreferences({...preferences,theme:e.target.value})}><option>Light</option><option>Dark (coming soon)</option><option>System (coming soon)</option></select></label>
              </div>
              <div className="settings-note"><BookOpen size={18}/><p><strong>Learning that adapts.</strong> These preferences help guide the pace, language and style of your learning experience. Your demonstrated understanding remains the basis for mastery tracking.</p></div>
            </>}
            {section === "notifications" && <>
              <div className="settings-section-head"><div><h3>Notification preferences</h3><p>Choose the learning updates that matter to you.</p></div><span className="settings-section-icon"><Bell size={20}/></span></div>
              <div className="settings-group"><h4>Learning updates</h4>{toggle("Lesson reminders",notifications.lesson,v=>setNotifications({...notifications,lesson:v}),"Reminders about planned or unfinished lessons.")}{toggle("Assessment updates",notifications.assessment,v=>setNotifications({...notifications,assessment:v}),"Assessment availability, results and feedback.")}{toggle("Weekly learning summary",notifications.weekly,v=>setNotifications({...notifications,weekly:v}),"A recap of your learning activity and progress.")}{toggle("SAGE news and tips",notifications.product,v=>setNotifications({...notifications,product:v}),"Occasional product updates and learning suggestions.")}</div>
              <div className="settings-group"><h4>Where to receive updates</h4>{toggle("In-app notifications",notifications.inApp,v=>setNotifications({...notifications,inApp:v}),"Show updates in your SAGE notification centre.")}{toggle("Email notifications",notifications.email,v=>setNotifications({...notifications,email:v}),"Send selected updates to your account email.")}</div>
            </>}
            {section === "security" && <>
              <div className="settings-section-head"><div><h3>Security & privacy</h3><p>Review the tools that help keep your account safe.</p></div><span className="settings-section-icon"><LockKeyhole size={20}/></span></div>
              <div className="settings-security-card"><div className="settings-security-icon"><ShieldCheck size={22}/></div><div><strong>Account protection</strong><p>Your sign-in and identity are managed through the secure account service connected to SAGE.</p><span className="settings-status"><Check size={13}/> Authentication service configured</span></div></div>
              <div className="settings-security-row"><div><strong>Password and sign-in</strong><p>Password changes and recovery are handled by your account provider.</p></div><span className="settings-coming">Account integration</span></div>
              <div className="settings-security-row"><div><strong>Active sessions</strong><p>Review and sign out of devices connected to your account.</p></div><span className="settings-coming">Coming soon</span></div>
              <div className="settings-security-row"><div><strong>Data and privacy</strong><p>Manage data access, consent and account privacy requests.</p></div><span className="settings-coming">Coming soon</span></div>
              <div className="settings-note"><Eye size={18}/><p><strong>Your privacy matters.</strong> Institutional and parent/guardian access is intended to follow the permissions and consent associated with each account.</p></div>
            </>}
            {section === "accessibility" && <>
              <div className="settings-section-head"><div><h3>Accessibility</h3><p>Adjust the interface to make studying more comfortable.</p></div><span className="settings-section-icon"><Accessibility size={20}/></span></div>
              <div className="settings-group">{toggle("Larger text",accessibility.largerText,v=>setAccessibility({...accessibility,largerText:v}),"Increase text size across supported learning screens.")}{toggle("Reduce motion",accessibility.reduceMotion,v=>setAccessibility({...accessibility,reduceMotion:v}),"Limit non-essential movement and transitions.")}{toggle("Higher contrast",accessibility.highContrast,v=>setAccessibility({...accessibility,highContrast:v}),"Strengthen contrast between text and backgrounds.")}{toggle("Reading guide",accessibility.readingGuide,v=>setAccessibility({...accessibility,readingGuide:v}),"Enable a visual guide to help follow lines of text.")}</div>
              <div className="settings-note"><Accessibility size={18}/><p><strong>Designed for more learners.</strong> Accessibility controls are shown here as a preview; full application-wide support will be connected as the interface is integrated.</p></div>
            </>}
            <div className="settings-savebar"><span>{saved ? <><Check size={15}/> Preview changes applied</> : "Changes are held in this preview only."}</span><button onClick={save} className="settings-save"><Save size={16}/>{saved ? "Applied" : "Save changes"}</button></div>
          </section>
        </div>
        <div className="settings-footer"><span><Globe2 size={14}/> SAGE learning platform</span><span>Need help? Contact support through your institution.</span></div>
      </div>
    </AppShell>
  );
}
