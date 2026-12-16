"use client";

import { Menu, Search, Bell, ChevronDown } from "lucide-react";
import Link from "next/link";

export default function AppHeader({
  onMenuClick,
  title,
}: {
  onMenuClick: () => void;
  title: string;
}) {
  return (
    <header className="sage-app-header">
      <div className="sage-header-left">
        <button className="sage-menu-button"
          onClick={onMenuClick} aria-label="Open navigation">
          <Menu size={22} />
        </button>

        <div>
          <span className="sage-header-label">LEARNING SPACE</span>
          <h1>{title}</h1>
        </div>
      </div>

      <div className="sage-header-actions">
        <button className="sage-header-search" aria-label="Search">
          <Search size={19} />
        </button>

        <Link href="/notifications"
          className="sage-header-notifications" aria-label="Notifications">
          <Bell size={20} /><span />
        </Link>

        <button className="sage-header-profile">
          <div className="sage-avatar">A</div>
          <div className="sage-profile-info">
            <strong>Alex Morgan</strong>
            <small>Student</small>
          </div>
          <ChevronDown size={16} />
        </button>
      </div>
    </header>
  );
}
