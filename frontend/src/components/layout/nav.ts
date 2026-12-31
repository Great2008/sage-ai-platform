import {
  Building2, BookOpen, Bell, CalendarDays, ClipboardCheck, CreditCard, FilePenLine, LayoutDashboard, School, Settings, ShieldCheck, Users, ClipboardList, BarChart3,
  type LucideIcon,
} from "lucide-react";

export type NavItem = { href: string; label: string; hint: string; Icon: LucideIcon };

const HOME: NavItem = { href: "/", label: "Home", hint: "Your overview", Icon: LayoutDashboard };
const MY_ID: NavItem = { href: "/identity", label: "My READS ID", hint: "View your identity and manage your PIN", Icon: CreditCard };
const PICKUP: NavItem = { href: "/pickup", label: "Child Pickup", hint: "Verify parents and authorised collectors", Icon: ShieldCheck };
const ID_CARDS: NavItem = { href: "/admin/id-cards", label: "ID Cards & Access", hint: "Issue cards and manage school services", Icon: CreditCard };
const ATTENDANCE: NavItem = { href: "/admin/attendance", label: "Attendance", hint: "Record student arrival and departure", Icon: ClipboardList };
const ATTENDANCE_REPORTS: NavItem = { href: "/admin/attendance/reports", label: "Attendance reports", hint: "Review registers and export records", Icon: BarChart3 };
const TIMETABLE: NavItem = { href: "/admin/timetable", label: "Timetable", hint: "Build and view class schedules", Icon: CalendarDays };
const ASSESSMENTS: NavItem = { href: "/admin/assessments", label: "Class Assessments", hint: "Create assessments and review class results", Icon: ClipboardCheck };
const GRADEBOOK: NavItem = { href: "/admin/assessments/gradebook", label: "Gradebook", hint: "Review class assessment performance", Icon: ClipboardList };
const REPORT_CARDS: NavItem = { href: "/admin/report-cards", label: "Report Cards", hint: "Customise, generate and publish school reports", Icon: ClipboardList };
const OFFICIAL_RESULTS: NavItem = { href: "/admin/official-results", label: "Official Results", hint: "Enter term results and promote students", Icon: ClipboardList };
const FINANCE: NavItem = { href: "/admin/finance", label: "School Finance", hint: "Set fees, issue invoices and record payments", Icon: CreditCard };
const MY_REPORT_CARDS: NavItem = { href: "/report-cards", label: "My Report Cards", hint: "View published school reports", Icon: ClipboardList };
const MY_ASSESSMENTS: NavItem = { href: "/school-assessments", label: "My Assessments", hint: "Complete your class assessments", Icon: ClipboardCheck };
const STUDENTS: NavItem = { href: "/admin/students", label: "Students", hint: "List, requests and school code", Icon: Users };
const CLASSES: NavItem = { href: "/admin/academic", label: "Classes & Staff", hint: "Manage sessions, class rosters and teacher assignments", Icon: School };
const STUDIO: NavItem = { href: "/teacher/content", label: "Content Studio", hint: "Write and submit lessons", Icon: FilePenLine };
const LESSON_REVIEW: NavItem = { href: "/admin/lesson-review", label: "Lesson Review", hint: "Approve lessons", Icon: ClipboardCheck };
const INSTITUTION: NavItem = { href: "/admin/institutions", label: "My school", hint: "Registration and status", Icon: Building2 };
const INSTITUTIONS: NavItem = { href: "/admin/institutions", label: "Institutions", hint: "All registered schools", Icon: Building2 };
const ACADEMIC_REVIEW: NavItem = { href: "/admin/academic-review", label: "Assessment Review", hint: "Check assessment evidence", Icon: ShieldCheck };
const CLASS_LESSONS: NavItem = { href: "/admin/class-lessons", label: "Class lessons", hint: "Assign lessons and review class activity", Icon: BookOpen };
const NOTIFICATIONS: NavItem = { href: "/notifications", label: "Notifications", hint: "School and learning updates", Icon: Bell };
const LEARNING: NavItem = { href: "/learning", label: "My Learning", hint: "School assignments, lessons and progress", Icon: BookOpen };
const PARENT_SMS: NavItem = { href: "/parent/sms", label: "SMS Preferences", hint: "Manage family arrival and departure updates", Icon: Bell };
const PARENT_COLLECTORS: NavItem = { href: "/parent/collectors", label: "Child Collectors", hint: "Manage temporary child pickup authorisations", Icon: ShieldCheck };
const SETTINGS: NavItem = { href: "/settings", label: "Settings", hint: "Your account", Icon: Settings };

export function navFor(role: string | null): NavItem[] {
  switch (role) {
    case "institution_admin": return [HOME, MY_ID, NOTIFICATIONS, STUDENTS, ID_CARDS, ATTENDANCE, ATTENDANCE_REPORTS, PICKUP, CLASSES, TIMETABLE, CLASS_LESSONS, ASSESSMENTS, GRADEBOOK, REPORT_CARDS, OFFICIAL_RESULTS, FINANCE, STUDIO, LESSON_REVIEW, INSTITUTION, SETTINGS];
    case "teacher": return [HOME, MY_ID, NOTIFICATIONS, ATTENDANCE, ATTENDANCE_REPORTS, PICKUP, TIMETABLE, CLASS_LESSONS, ASSESSMENTS, GRADEBOOK, OFFICIAL_RESULTS, STUDIO, SETTINGS];
    case "sage_superadmin": return [HOME, MY_ID, INSTITUTIONS, LESSON_REVIEW, ACADEMIC_REVIEW, SETTINGS];
    case "student": return [HOME, MY_ID, NOTIFICATIONS, LEARNING, TIMETABLE, MY_ASSESSMENTS, MY_REPORT_CARDS, SETTINGS];
    case "guardian":
    case "parent": return [HOME, MY_ID, NOTIFICATIONS, PARENT_SMS, PARENT_COLLECTORS, SETTINGS];
    default: return [HOME, MY_ID, SETTINGS];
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
    case "guardian": return "Parent / Guardian";
    default: return "Account";
  }
}
