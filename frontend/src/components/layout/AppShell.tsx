"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import AppSidebar from "./AppSidebar";
import AppHeader from "./AppHeader";
import StaffMenu from "./StaffMenu";
import { ProfileContext, type ShellProfile } from "./ProfileContext";
import { getAuthenticatedProfile } from "@/lib/api";
import { getSupabaseBrowserClient } from "@/lib/supabase/client";

export default function AppShell({ children, title }: { children: React.ReactNode; title: string }) {
  const [authChecked, setAuthChecked] = useState(title === "API Connection");
  const [profile, setProfile] = useState<ShellProfile>(null);
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    document.title = `${title} | SAGE`;
  }, [title]);

  useEffect(() => {
    if (pathname === "/api-status") {
      setAuthChecked(true);
      return;
    }

    let active = true;
    const supabase = getSupabaseBrowserClient();

    void supabase.auth.getSession().then(({ data }) => {
      if (!active) return;
      if (!data.session) router.replace("/login");
      else setAuthChecked(true);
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

  useEffect(() => {
    if (!authChecked) return;
    let active = true;
    getAuthenticatedProfile()
      .then((result) => { if (active) setProfile({ role: result.role, email: result.email }); })
      .catch(() => undefined);
    return () => { active = false; };
  }, [authChecked]);

  async function signOut() {
    await getSupabaseBrowserClient().auth.signOut();
    router.replace("/login");
  }

  if (!authChecked) {
    return <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", color: "#4b267d", fontWeight: 700 }}>Checking your SAGE session…</div>;
  }

  const role = profile?.role ?? null;
  return (
    <ProfileContext.Provider value={profile}>
      <div className="sg-shell">
        <AppSidebar role={role} email={profile?.email ?? null} onSignOut={signOut} />
        <div className="sg-main">
          <AppHeader title={title} role={role} onSignOut={signOut} />
          <main className="sg-content">{children}</main>
        </div>
        <StaffMenu role={role} />
      </div>
    </ProfileContext.Provider>
  );
}
