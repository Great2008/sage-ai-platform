"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LogOut } from "lucide-react";
import { navFor, roleLabel } from "./nav";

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
              <span>{label}</span>
            </Link>
          );
        })}
      </nav>
      <div className="sg-user">
        <span className="sg-avatar">{(email ?? "S").charAt(0).toUpperCase()}</span>
        <div style={{ minWidth: 0, flex: 1 }}>
          <b>{roleLabel(role)}</b>
          <small>{email}</small>
        </div>
        <button type="button" className="sg-iconbtn" onClick={onSignOut} aria-label="Sign out"><LogOut size={18} /></button>
      </div>
    </aside>
  );
}
