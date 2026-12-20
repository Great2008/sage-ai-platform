import { sageApiFetch } from "@/lib/api";

export type AcademicSession = {
  id: string;
  name: string;
  starts_on: string;
  ends_on: string;
  is_current: boolean;
  is_active: boolean;
};

export type InstitutionClass = {
  id: string;
  academic_session_id: string;
  name: string;
  grade_level: string;
  section: string | null;
  capacity: number | null;
  is_active: boolean;
  active_student_count?: number;
};

export function getAcademicSessions() {
  return sageApiFetch<{ sessions: AcademicSession[] }>("/api/v1/institutions/academic/sessions");
}

export function createAcademicSession(input: {
  name: string;
  starts_on: string;
  ends_on: string;
  is_current: boolean;
}) {
  return sageApiFetch<{ session: AcademicSession }>("/api/v1/institutions/academic/sessions", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function getInstitutionClasses() {
  return sageApiFetch<{ classes: InstitutionClass[] }>("/api/v1/institutions/academic/classes");
}

export function createInstitutionClass(input: {
  academic_session_id: string;
  name: string;
  grade_level: string;
  section?: string;
  capacity?: number;
}) {
  return sageApiFetch<{ class: InstitutionClass }>("/api/v1/institutions/academic/classes", {
    method: "POST",
    body: JSON.stringify(input),
  });
}
