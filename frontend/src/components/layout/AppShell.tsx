"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import AppSidebar from "./AppSidebar";
import AppHeader from "./AppHeader";
import { getSupabaseBrowserClient } from "@/lib/supabase/client";

export default function AppShell({
  children,
  title,
}: {
  children: React.ReactNode;
  title: string;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [authChecked, setAuthChecked] = useState(title === "API Connection");
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (pathname === "/api-status") {
      setAuthChecked(true);
      return;
    }

    let active = true;
    const supabase = getSupabaseBrowserClient();

    void supabase.auth.getSession().then(({ data }) => {
      if (!active) return;
      if (!data.session) {
        router.replace("/login");
      } else {
        setAuthChecked(true);
      }
    });

    const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
      if (!active) return;
      if (!session) router.replace("/login");
      else setAuthChecked(true);
    });

    return () => {
      active = false;
      listener.subscription.unsubscribe();
    };
  }, [pathname, router]);

  if (!authChecked) {
    return (
      <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", color: "#4b267d", fontWeight: 700 }}>
        Checking your SAGE session…
      </div>
    );
  }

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
