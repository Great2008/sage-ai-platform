"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LogOut } from "lucide-react";
import { navFor, roleLabel } from "./nav";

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
              <span>{label}</span>
            </Link>
          );
        })}
      </nav>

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
      </div>
    </aside>
  );
}
