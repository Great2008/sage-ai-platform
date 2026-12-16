"use client";

import { useState } from "react";
import AppSidebar from "./AppSidebar";
import AppHeader from "./AppHeader";

export default function AppShell({
  children,
  title,
}: {
  children: React.ReactNode;
  title: string;
}) {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="sage-app-shell">
      <AppSidebar open={menuOpen} onClose={() => setMenuOpen(false)} />

      <div className="sage-app-main">
        <AppHeader title={title} onMenuClick={() => setMenuOpen(true)} />
        <main className="sage-app-content">{children}</main>
      </div>
    </div>
  );
}
