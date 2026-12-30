import { sageApiFetch } from "@/lib/api";

export type ClassAssignedLesson = {
  id: string;
  lesson_id: string;
  lesson_version_id: string;
  title: string;
  subject: string;
  topic: string;
  summary: string;
  estimated_minutes: number;
  due_at: string | null;
  assigned_at: string | null;
};

export type ClassLearningActivity = {
  class_id: string;
  totals: {
    active_students: number;
    assigned_lessons: number;
    started_activities: number;
    completed_activities: number;
    not_started_activities: number;
  };
  students: Array<{
    student_id: string;
    student_name: string;
    assigned_lessons: number;
    started_lessons: number;
    completed_lessons: number;
    last_activity_at: string | null;
    lessons: Array<{
      assignment_id: string;
      lesson_id: string;
      title: string;
      status: "not_started" | "in_progress" | "completed";
      last_activity_at: string | null;
    }>;
  }>;
};

export function getAvailableClassLessons(classId: string) {
  return sageApiFetch<{ lessons: Array<{ id: string; title: string; subject: string; topic: string; institution_id: string; version: { id: string; status: string; version_number: number } }> }>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/available-lessons`,
  );
}

export function getClassAssignedLessons(classId: string) {
  return sageApiFetch<{ lessons: ClassAssignedLesson[] }>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/lessons`,
  );
}

export function assignLessonToClass(classId: string, lessonId: string, dueAt?: string) {
  return sageApiFetch<{ assignment: ClassAssignedLesson }>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/lessons`,
    { method: "POST", body: JSON.stringify({ lesson_id: lessonId, ...(dueAt ? { due_at: dueAt } : {}) }) },
  );
}

export function updateClassLessonDueDate(classId: string, assignmentId: string, dueAt: string | null) {
  return sageApiFetch<{ assignment: ClassAssignedLesson }>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/lessons/${encodeURIComponent(assignmentId)}`,
    { method: "PATCH", body: JSON.stringify({ due_at: dueAt }) },
  );
}

export function removeClassLesson(classId: string, assignmentId: string) {
  return sageApiFetch<void>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/lessons/${encodeURIComponent(assignmentId)}`,
    { method: "DELETE" },
  );
}

export function getClassLearningActivity(classId: string) {
  return sageApiFetch<ClassLearningActivity>(
    `/api/v1/institutions/academic/classes/${encodeURIComponent(classId)}/learning-activity`,
  );
}
