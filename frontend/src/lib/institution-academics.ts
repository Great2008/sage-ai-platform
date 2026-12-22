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


export type InstitutionMember = {
  id: string;
  full_name: string;
  email: string;
  role: string;
};

export type ClassEnrolment = {
  enrolment_id: string;
  user_id: string;
  full_name: string;
  email: string;
};

export type TeachingAssignment = {
  id: string;
  teacher_user_id: string;
  teacher_name: string;
  subject: string;
};

export function getInstitutionMembers(role: "student" | "teacher") {
  return sageApiFetch<{ members: InstitutionMember[] }>(
    `/api/v1/institutions/academic/members?role=${role}`,
  );
}

export function enrolStudent(classId: string, studentUserId: string) {
  return sageApiFetch<{ enrolment: { id: string; class_id: string; student_user_id: string; status: string } }>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/enrolments`,
    { method: "POST", body: JSON.stringify({ student_user_id: studentUserId }) },
  );
}

export function getClassEnrolments(classId: string) {
  return sageApiFetch<{ students: ClassEnrolment[] }>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/enrolments`,
  );
}

export function assignTeacher(classId: string, teacherUserId: string, subject: string) {
  return sageApiFetch<{ assignment: { id: string; class_id: string; teacher_user_id: string; subject: string; is_active: boolean } }>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/assignments`,
    { method: "POST", body: JSON.stringify({ teacher_user_id: teacherUserId, subject }) },
  );
}

export function getClassAssignments(classId: string) {
  return sageApiFetch<{ assignments: TeachingAssignment[] }>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/assignments`,
  );
}

export type JoinCode = {
  code: string;
  expires_at: string;
  max_uses: number;
  uses: number;
  is_active: boolean;
  expired: boolean;
  created_at: string;
};

export type KnovaStudent = {
  link_ref: string;
  full_name: string;
  linked_at: string;
};

export function createJoinCode(classId: string, input: { expires_in_days: number; max_uses: number }) {
  return sageApiFetch<{ join_code: JoinCode }>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/join-codes`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function getJoinCodes(classId: string) {
  return sageApiFetch<{ join_codes: JoinCode[] }>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/join-codes`,
  );
}

export function deactivateJoinCode(code: string) {
  return sageApiFetch<{ ok: boolean }>(
    `/api/v1/institutions/academic/join-codes/${encodeURIComponent(code)}/deactivate`,
    { method: "POST" },
  );
}

export function getKnovaStudents(classId: string) {
  return sageApiFetch<{ students: KnovaStudent[] }>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/knova-students`,
  );
}
