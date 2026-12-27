"use client";

import Link from "next/link";
import { LogOut } from "lucide-react";
import { roleLabel } from "./nav";

export default function AppHeader({ title, role, onSignOut }: { title: string; role: string | null; onSignOut: () => void }) {
  return (
    <header className="sg-top">
      <Link href="/" className="sg-mark" aria-label="SAGE home">S</Link>
      <p className="sg-top-title">{title}</p>
      {role && <span className="sg-chip">{roleLabel(role)}</span>}
      <button type="button" className="sg-iconbtn sg-signout" onClick={onSignOut} aria-label="Sign out"><LogOut size={18} /></button>
    </header>
  );
}
