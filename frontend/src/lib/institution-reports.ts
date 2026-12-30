import { sageApiFetch } from "@/lib/api";

export type InstitutionLearningReport = {
  filters: {
    academic_session_id: string | null;
    class_id: string | null;
    subject: string | null;
    from_date: string | null;
    to_date: string | null;
  };
  totals: {
    active_students: number;
    assigned_teachers: number;
    lesson_activities: number;
    completed_activities: number;
    active_learners: number;
  };
  classes: Array<{
    class_id: string;
    class_name: string;
    grade_level: string;
    section: string | null;
    academic_session_id: string;
    active_students: number;
    assigned_teachers: number;
    lesson_activities: number;
    completed_activities: number;
    active_learners: number;
  }>;
  note: string;
};

export function getInstitutionLearningReport(filters: {
  academic_session_id?: string;
  class_id?: string;
  subject?: string;
  from_date?: string;
  to_date?: string;
}) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.set(key, value);
  }
  const suffix = params.size ? `?${params.toString()}` : "";
  return sageApiFetch<InstitutionLearningReport>(
    `/api/v1/institutions/academic/reports/learning${suffix}`,
  );
}
