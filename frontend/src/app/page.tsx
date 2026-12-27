"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import AppShell from "@/components/layout/AppShell";
import { useShellProfile } from "@/components/layout/ProfileContext";
import { isStaff, navFor, roleLabel } from "@/components/layout/nav";
import { getLinkRequests } from "@/lib/school-roster";

function HomeContent() {
  const profile = useShellProfile();
  const role = profile?.role ?? null;
  const [waiting, setWaiting] = useState(0);

  useEffect(() => {
    if (role !== "institution_admin") return;
    let active = true;
    getLinkRequests()
      .then((result) => { if (active) setWaiting(result.requests.length); })
      .catch(() => undefined);
    return () => { active = false; };
  }, [role]);

  if (profile === null) return <p className="sg-muted">Loading…</p>;

  return (
    <div className="sg-page">
      <p className="sg-eyebrow">{roleLabel(role).toUpperCase()}</p>
      <h1 className="sg-h1">What would you like to do?</h1>

      {!isStaff(role) && (
        <div className="sg-card">
          <p style={{ margin: 0 }}>SAGE is the platform for schools, teachers and administrators. Students learn and practise in KNOVA.</p>
        </div>
      )}

      {waiting > 0 && (
        <div className="sg-notice sg-notice-gold" role="status">
          <b>{waiting} {waiting === 1 ? "student is" : "students are"} waiting for your approval.</b>{" "}
          <Link href="/admin/students" style={{ color: "inherit", fontWeight: 800 }}>Review requests</Link>
        </div>
      )}

      <div className="sg-tiles" style={{ marginTop: 16 }}>
        {navFor(role).filter((item) => item.href !== "/").map(({ href, label, hint, Icon }) => (
          <Link key={label} href={href} className="sg-tile">
            <span className="sg-tile-icon"><Icon size={22} /></span>
            <b>{label}</b>
            <small>{hint}</small>
          </Link>
        ))}
      </div>
    </div>
  );
}

export default function Home() {
  return (
    <AppShell title="Home">
      <HomeContent />
    </AppShell>
  );
}
