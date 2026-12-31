import {
  Building2, BookOpen, CalendarDays, ClipboardCheck, CreditCard, FilePenLine, LayoutDashboard, School, Settings, ShieldCheck, Users, ClipboardList, Bell, BarChart3,
  type LucideIcon,
} from "lucide-react";

export type NavItem = { href: string; label: string; hint: string; Icon: LucideIcon };

const HOME: NavItem = { href: "/", label: "Home", hint: "Your overview", Icon: LayoutDashboard };
const MY_ID: NavItem = { href: "/identity", label: "My READS ID", hint: "View your identity and manage your PIN", Icon: CreditCard };
const LEARNING: NavItem = { href: "/learning", label: "My Learning", hint: "School assignments, lessons and progress", Icon: BookOpen };
const PICKUP: NavItem = { href: "/pickup", label: "Child Pickup", hint: "Verify parents and authorised collectors", Icon: ShieldCheck };
const ID_CARDS: NavItem = { href: "/admin/id-cards", label: "ID Cards & Access", hint: "Issue cards and manage school services", Icon: CreditCard };
const ATTENDANCE: NavItem = { href: "/admin/attendance", label: "Attendance", hint: "Record student arrival and departure", Icon: ClipboardList };
const STUDENTS: NavItem = { href: "/admin/students", label: "Students", hint: "List, requests and school code", Icon: Users };
const CLASSES: NavItem = { href: "/admin/academic", label: "Classes", hint: "Sessions, classes and teachers", Icon: School };
const TIMETABLE: NavItem = { href: "/admin/timetable", label: "Timetable", hint: "Build and view class schedules", Icon: CalendarDays };
const REPORTS: NavItem = { href: "/admin/reports", label: "Learning reports", hint: "Class participation and progress summaries", Icon: BarChart3 };
const CLASS_LESSONS: NavItem = { href: "/admin/class-lessons", label: "Class lessons", hint: "Assign lessons and review class activity", Icon: BookOpen };
const STUDIO: NavItem = { href: "/teacher/content", label: "Content Studio", hint: "Write and submit lessons", Icon: FilePenLine };
const LESSON_REVIEW: NavItem = { href: "/admin/lesson-review", label: "Lesson Review", hint: "Approve lessons", Icon: ClipboardCheck };
const INSTITUTION: NavItem = { href: "/admin/institutions", label: "My school", hint: "Registration and status", Icon: Building2 };
const INSTITUTIONS: NavItem = { href: "/admin/institutions", label: "Institutions", hint: "All registered schools", Icon: Building2 };
const ACADEMIC_REVIEW: NavItem = { href: "/admin/academic-review", label: "Assessment Review", hint: "Check assessment evidence", Icon: ShieldCheck };
const PARENT_SMS: NavItem = { href: "/parent/sms", label: "SMS Preferences", hint: "Manage family arrival and departure updates", Icon: Bell };
const PARENT_COLLECTORS: NavItem = { href: "/parent/collectors", label: "Child Collectors", hint: "Authorise temporary child collectors", Icon: ShieldCheck };
const NOTIFICATIONS: NavItem = { href: "/notifications", label: "Notifications", hint: "Your learning updates and reminders", Icon: Bell };
const SETTINGS: NavItem = { href: "/settings", label: "Settings", hint: "Your account", Icon: Settings };

export function navFor(role: string | null): NavItem[] {
  switch (role) {
    case "institution_admin": return [HOME, MY_ID, NOTIFICATIONS, STUDENTS, ID_CARDS, ATTENDANCE, PICKUP, CLASSES, TIMETABLE, CLASS_LESSONS, REPORTS, STUDIO, LESSON_REVIEW, INSTITUTION, SETTINGS];
    case "teacher": return [HOME, MY_ID, NOTIFICATIONS, ATTENDANCE, PICKUP, TIMETABLE, STUDIO, CLASS_LESSONS, REPORTS, SETTINGS];
    case "sage_superadmin": return [HOME, MY_ID, NOTIFICATIONS, INSTITUTIONS, LESSON_REVIEW, ACADEMIC_REVIEW, SETTINGS];
    case "student": return [HOME, MY_ID, NOTIFICATIONS, LEARNING, TIMETABLE, SETTINGS];
    case "guardian":
    case "parent": return [HOME, MY_ID, NOTIFICATIONS, PARENT_SMS, PARENT_COLLECTORS, SETTINGS];
    default: return [HOME, MY_ID, NOTIFICATIONS, SETTINGS];
  }
}

export function isStaff(role: string | null): boolean {
  return role === "institution_admin" || role === "teacher" || role === "sage_superadmin";
}

export function roleLabel(role: string | null): string {
  switch (role) {
    case "institution_admin": return "School admin";
    case "teacher": return "Teacher";
    case "sage_superadmin": return "SAGE admin";
    case "guardian":
    case "parent": return "Parent / guardian";
    default: return "Account";
  }
}
