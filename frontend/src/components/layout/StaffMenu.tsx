"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Plus, X } from "lucide-react";
import { navFor } from "./nav";

// Phone navigation: a floating button that opens a grid of tiles. There is no hamburger menu.
export default function StaffMenu({ role }: { role: string | null }) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") setOpen(false); };
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [open]);

  return (
    <>
      {open && (
        <div className="sg-sheet" role="dialog" aria-modal="true" aria-label="Go to">
          <h2>Go to</h2>
          <div className="sg-tiles">
            {navFor(role).map(({ href, label, hint, Icon }) => (
              <Link key={label} href={href} className="sg-tile" onClick={() => setOpen(false)}>
                <span className="sg-tile-icon"><Icon size={22} /></span>
                <b>{label}</b>
                <small>{hint}</small>
              </Link>
            ))}
          </div>
        </div>
      )}
      <button type="button" className="sg-fab" onClick={() => setOpen(!open)} aria-expanded={open} aria-label={open ? "Close menu" : "Open menu"}>
        {open ? <X size={28} /> : <Plus size={28} />}
      </button>
    </>
  );
}
