"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LogOut } from "lucide-react";
import { navFor, roleLabel } from "./nav";

<<<<<<< HEAD
export default function AppSidebar({ role, email, onSignOut }: { role: string | null; email: string | null; onSignOut: () => void }) {
  const pathname = usePathname();
  return (
    <aside className="sg-side" aria-label="Main">
      <Link href="/" className="sg-brand">
        <span className="sg-mark">S</span>
        <span><b>SAGE</b><small>for schools</small></span>
      </Link>
      <nav className="sg-nav">
        {navFor(role).map(({ href, label, Icon }) => {
          const current = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link key={label} href={href} className="sg-link" aria-current={current ? "page" : undefined}>
              <Icon size={20} />
=======
type AppSidebarProps = {
  role: string | null;
  email: string | null;
  onSignOut: () => void | Promise<void>;
};

export default function AppSidebar({ role, email, onSignOut }: AppSidebarProps) {
  const pathname = usePathname();

  return (
    <aside className="sg-side" aria-label="Main navigation">
      <Link href="/" className="sg-brand" aria-label="SAGE home">
        <span className="sg-avatar" aria-hidden="true">S</span>
        <span>
          <b>SAGE</b>
          <small>Learning Space</small>
        </span>
      </Link>

      <nav className="sg-nav">
        {navFor(role).map(({ href, label, Icon }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className="sg-link"
              aria-current={active ? "page" : undefined}
            >
              <Icon size={19} aria-hidden="true" />
>>>>>>> 2fb9667d13d7becb7345354326e578e13ce839bb
              <span>{label}</span>
            </Link>
          );
        })}
      </nav>
<<<<<<< HEAD
      <div className="sg-user">
        <span className="sg-avatar">{(email ?? "S").charAt(0).toUpperCase()}</span>
        <div style={{ minWidth: 0, flex: 1 }}>
          <b>{roleLabel(role)}</b>
          <small>{email}</small>
        </div>
        <button type="button" className="sg-iconbtn" onClick={onSignOut} aria-label="Sign out"><LogOut size={18} /></button>
=======

      <div className="sg-user">
        <span className="sg-avatar" aria-hidden="true">
          {(email?.trim().charAt(0) || "U").toUpperCase()}
        </span>
        <span style={{ minWidth: 0, flex: 1 }}>
          <b>{roleLabel(role)}</b>
          <small>{email || "Signed-in account"}</small>
        </span>
        <button
          type="button"
          className="sg-iconbtn"
          onClick={() => { void onSignOut(); }}
          aria-label="Sign out"
          title="Sign out"
        >
          <LogOut size={18} />
        </button>
>>>>>>> 2fb9667d13d7becb7345354326e578e13ce839bb
      </div>
    </aside>
  );
}
