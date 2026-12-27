"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard, BookOpen, Brain, ClipboardList,
  ChartNoAxesCombined, CalendarDays, Settings,
  Bell, X, GraduationCap, UserRound, ShieldCheck, FilePenLine, Building2, School, Users
} from "lucide-react";
import { getAuthenticatedProfile } from "@/lib/api";

const navigation = [
  { label: "Dashboard", href: "/", Icon: LayoutDashboard },
  { label: "My Learning", href: "/learning", Icon: BookOpen },
  { label: "AI Tutor", href: "/tutor", Icon: Brain },
  { label: "Assessments", href: "/assessments", Icon: ClipboardList },
  { label: "My Progress", href: "/progress", Icon: ChartNoAxesCombined },
  { label: "Study Planner", href: "/planner", Icon: CalendarDays },
  { label: "Learning Profile", href: "/student-profile", Icon: UserRound },
];

export default function AppSidebar({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const pathname = usePathname();
  const [role, setRole] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getAuthenticatedProfile()
      .then((profile) => {
        if (active) setRole(profile.role);
      })
      .catch(() => {
        if (active) setRole(null);
      });
    return () => { active = false; };
  }, []);

  return (
    <>
      {open && (
        <button className="sage-sidebar-overlay"
          onClick={onClose} aria-label="Close navigation" />
      )}

      <aside className={`sage-sidebar ${open ? "sage-sidebar-open" : ""}`}>
        <div className="sage-sidebar-brand">
          <img src="/sage-logo.png" alt="SAGE" />
          <button onClick={onClose} aria-label="Close menu">
            <X size={20} />
          </button>
        </div>

        <div className="sage-sidebar-label">LEARNING SPACE</div>

        <nav className="sage-sidebar-nav">
          {navigation.map(({ label, href, Icon }) => {
            const active = href === "/"
              ? pathname === "/"
              : pathname.startsWith(href);

            return (
              <Link key={href} href={href} onClick={onClose}
                className={`sage-sidebar-link ${active ? "active" : ""}`}>
                <Icon size={19} />
                <span>{label}</span>
              </Link>
            );
          })}
        </nav>

        {(role === "teacher" || role === "institution_admin" || role === "sage_superadmin") && (
          <>
            <div className="sage-sidebar-label">TEACHING</div>
            <nav className="sage-sidebar-nav">
              <Link href="/teacher/content" onClick={onClose}
                className={`sage-sidebar-link ${pathname.startsWith("/teacher/content") ? "active" : ""}`}>
                <FilePenLine size={19} />
                <span>Content Studio</span>
              </Link>
            </nav>
          </>
        )}

        {(role === "institution_admin" || role === "sage_superadmin") && (
          <>
            <div className="sage-sidebar-label">INSTITUTION</div>
            <nav className="sage-sidebar-nav">
              <Link href="/admin/institutions" onClick={onClose}
                className={`sage-sidebar-link ${pathname.startsWith("/admin/institutions") ? "active" : ""}`}>
                <Building2 size={19} />
                <span>Institution Management</span>
              </Link>
              {role === "institution_admin" && (
                <Link href="/admin/academic" onClick={onClose}
                  className={`sage-sidebar-link ${pathname.startsWith("/admin/academic") ? "active" : ""}`}>
                  <School size={19} />
                  <span>Academic Organisation</span>
                </Link>
              )}
              {role === "institution_admin" && (
                <Link href="/admin/students" onClick={onClose}
                  className={`sage-sidebar-link ${pathname.startsWith("/admin/students") ? "active" : ""}`}>
                  <Users size={19} />
                  <span>Students</span>
                </Link>
              )}
            </nav>
            <div className="sage-sidebar-label">ACADEMIC GOVERNANCE</div>
            <nav className="sage-sidebar-nav">
              <Link href="/admin/lesson-review" onClick={onClose}
                className={`sage-sidebar-link ${pathname.startsWith("/admin/lesson-review") ? "active" : ""}`}>
                <BookOpen size={19} />
                <span>Lesson Review</span>
              </Link>
              {role === "sage_superadmin" && (
                <Link href="/admin/academic-review" onClick={onClose}
                  className={`sage-sidebar-link ${pathname.startsWith("/admin/academic-review") ? "active" : ""}`}>
                  <ShieldCheck size={19} />
                  <span>Assessment Review</span>
                </Link>
              )}
            </nav>
          </>
        )}

        <div className="sage-sidebar-bottom">
          <div className="sage-sidebar-help">
            <GraduationCap size={22} />
            <div>
              <strong>Keep learning!</strong>
              <span>Your next achievement awaits.</span>
            </div>
          </div>

          <Link href="/notifications" onClick={onClose}
            className={`sage-sidebar-link ${pathname.startsWith("/notifications") ? "active" : ""}`}>
            <Bell size={19} /><span>Notifications</span>
          </Link>

          <Link href="/settings" onClick={onClose}
            className={`sage-sidebar-link ${pathname.startsWith("/settings") ? "active" : ""}`}>
            <Settings size={19} /><span>Settings</span>
          </Link>

          <div className="sage-sidebar-powered">
            POWERED BY READS TECHNOLOGIES
          </div>
        </div>
      </aside>
    </>
  );
}
