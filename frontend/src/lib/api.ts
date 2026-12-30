import { getSupabaseBrowserClient } from "@/lib/supabase/client";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_SAGE_API_URL || "https://sage-ai-api-two.vercel.app"
).replace(/\/$/, "");

export type ApiRequestOptions = Omit<RequestInit, "headers"> & {
  accessToken?: string;
  headers?: HeadersInit;
};

export class SageApiError extends Error {
  status: number;
  detail: unknown;

  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.name = "SageApiError";
    this.status = status;
    this.detail = detail;
  }
}

/**
 * Shared browser/server API client for the SAGE backend.
 * Pass a Supabase access token when calling protected endpoints.
 */
export async function sageApiFetch<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const { accessToken, headers: suppliedHeaders, ...requestOptions } = options;
  const headers = new Headers(suppliedHeaders);

  if (!headers.has("Accept")) headers.set("Accept", "application/json");
  if (requestOptions.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const token = accessToken ?? (await getSupabaseBrowserClient().auth.getSession()).data.session?.access_token;
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(
    `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`,
    { ...requestOptions, headers, cache: "no-store" },
  );

  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const detail =
      payload && typeof payload === "object" && "detail" in payload
        ? (payload as { detail: unknown }).detail
        : payload;
    const message =
      typeof detail === "string"
        ? detail
        : `SAGE API request failed (${response.status}).`;
    throw new SageApiError(message, response.status, detail);
  }

  return payload as T;
}

export type SageHealth = {
  status: string;
  application: string;
  version: string;
};

export type SageReadiness = {
  status: string;
  checks: {
    supabase_auth_configured: boolean;
    database_configured: boolean;
    gemini_configured: boolean;
  };
};

export function getSageHealth() {
  return sageApiFetch<SageHealth>("/health");
}

export function getSageReadiness() {
  return sageApiFetch<SageReadiness>("/health/ready");
}


export type TutorConversation = {
  id: string;
  title: string;
  subject: string;
  created_at: string;
  updated_at: string;
};

export type TutorConversationMessage = {
  id: string;
  role: "user" | "model";
  content: string;
  created_at: string;
};

export type TutorChatResponse = {
  conversation_id: string;
  reply: string;
  subject: string;
  authenticated: boolean;
  learner_id: string;
};

export function getTutorConversations() {
  return sageApiFetch<{ conversations: TutorConversation[] }>(
    "/api/v1/tutor/conversations",
  );
}

export function getTutorConversation(conversationId: string) {
  return sageApiFetch<{
    conversation: TutorConversation;
    messages: TutorConversationMessage[];
  }>(`/api/v1/tutor/conversations/${encodeURIComponent(conversationId)}`);
}

export function createTutorConversation(subject: string) {
  return sageApiFetch<{ conversation: TutorConversation }>(
    "/api/v1/tutor/conversations",
    { method: "POST", body: JSON.stringify({ subject }) },
  );
}

export function sendTutorMessage(input: {
  message: string;
  subject: string;
  conversationId?: string | null;
}) {
  return sageApiFetch<TutorChatResponse>("/api/v1/tutor/chat", {
    method: "POST",
    body: JSON.stringify({
      message: input.message,
      subject: input.subject,
      conversation_id: input.conversationId ?? null,
    }),
  });
}

export type AuthenticatedProfile = {
  id: string;
  email: string | null;
  role: string | null;
  authenticated: boolean;
};

export function getAuthenticatedProfile() {
  return sageApiFetch<AuthenticatedProfile>("/api/v1/auth/me");
}

export type StudentLearningProfile = {
  id: string;
  education_level: string;
  academic_stage: string;
  country: string;
  curriculum: string;
  subjects: string[];
  learning_goals: string | null;
  learning_style: string | null;
  additional_information: Record<string, unknown>;
  created_at: string;
  updated_at: string;
};

export type StudentLearningProfileInput = Omit<
  StudentLearningProfile,
  "id" | "created_at" | "updated_at"
>;

export function getMyStudentLearningProfile() {
  return sageApiFetch<{ profile: StudentLearningProfile | null }>(
    "/api/v1/student-profile/me",
  );
}

export function saveMyStudentLearningProfile(input: StudentLearningProfileInput) {
  return sageApiFetch<{ profile: StudentLearningProfile }>(
    "/api/v1/student-profile/me",
    { method: "PUT", body: JSON.stringify(input) },
  );
}


export type GeneratedAssessmentQuestion = {
  id: string;
  question: string;
  options: Record<string, string>;
  difficulty: string;
};

export type GeneratedAssessment = {
  id: string;
  subject: string;
  topic: string;
  difficulty: string;
  total_questions: number;
  questions: GeneratedAssessmentQuestion[];
  evidence_status: string;
};

export type AssessmentQuestionResult = {
  question_id: string;
  question: string;
  student_answer: string;
  is_correct: boolean;
  explanation: string;
  topic: string;
};

export type AssessmentSubmissionResult = {
  assessment_id: string;
  subject: string;
  topic: string;
  score: number;
  correct_answers: number;
  total_questions: number;
  results: AssessmentQuestionResult[];
  evidence_status: string;
  mastery_updated: boolean;
  mastery_message: string;
};

export function generateLearningAssessment(input: {
  subject: string;
  topic: string;
  difficulty: "easy" | "medium" | "hard" | "mixed";
  number_of_questions: number;
}) {
  return sageApiFetch<{ assessment: GeneratedAssessment }>("/api/v1/assessments", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function submitLearningAssessment(input: {
  assessmentId: string;
  answers: Record<string, string>;
}) {
  return sageApiFetch<{ result: AssessmentSubmissionResult }>(
    `/api/v1/assessments/${encodeURIComponent(input.assessmentId)}/submit`,
    {
      method: "POST",
      body: JSON.stringify({ answers: input.answers }),
    },
  );
}

export type AssessmentHistoryItem = {
  id: string;
  subject: string;
  topic: string;
  score: number | null;
  total_questions: number;
  evidence_status: string;
  mastery_updated: boolean;
  created_at: string;
  submitted_at: string | null;
};

export function getAssessmentHistory() {
  return sageApiFetch<{ attempts: AssessmentHistoryItem[] }>(
    "/api/v1/assessments/history",
  );
}


export type AcademicReviewQuestion = {
  id: string;
  question: string;
  options: Record<string, string>;
  proposed_answer: string;
  explanation: string;
  review_status: string;
};

export type AcademicReviewAttempt = {
  id: string;
  subject: string;
  topic: string;
  education_level: string;
  difficulty: string;
  score: number;
  total_questions: number;
  questions: AcademicReviewQuestion[];
  submitted_at: string;
};

export type AcademicReviewDecision = {
  question_id: string;
  decision: "approved" | "rejected";
  note?: string | null;
};

export function getAcademicReviewQueue() {
  return sageApiFetch<{ attempts: AcademicReviewAttempt[] }>(
    "/api/v1/assessments/review-queue",
  );
}

export function reviewLearningAssessment(input: {
  assessmentId: string;
  decisions: AcademicReviewDecision[];
  notes?: string;
}) {
  return sageApiFetch<{
    review: {
      assessment_id: string;
      evidence_status: string;
      mastery_updated: boolean;
      mastery_level?: number | null;
      verified_attempts?: number;
      message: string;
    };
  }>("/api/v1/assessments/" + encodeURIComponent(input.assessmentId) + "/review", {
    method: "POST",
    body: JSON.stringify({ decisions: input.decisions, notes: input.notes }),
  });
}


export type LearnerSummaryTopic = {
  name: string;
  mastery: number;
  status: string;
  updated_at: string | null;
};

export type LearnerSummarySubject = {
  name: string;
  tracked_topics: number;
  mastered_topics: number;
  average_mastery: number;
  topics: LearnerSummaryTopic[];
};

export type LearnerSummaryActivity = {
  id: string;
  type: "assessment" | "topic";
  title: string;
  detail: string;
  occurred_at: string;
  score: number | null;
};

export type LearnerSummary = {
  learner_name?: string;
  profile_required: boolean;
  summary: {
    tracked_topics: number;
    mastered_topics: number;
    average_mastery: number | null;
    assessment_attempts: number;
    submitted_assessments: number;
    average_assessment_score: number | null;
    pending_reviews: number;
  };
  subjects: LearnerSummarySubject[];
  recent_activity: LearnerSummaryActivity[];
};

export function getLearnerSummary() {
  return sageApiFetch<LearnerSummary>("/api/v1/learner/summary");
}


export type StudySession = {
  id: string;
  title: string;
  subject: string;
  scheduled_date: string;
  start_time: string;
  duration_minutes: number;
  status: "planned" | "completed";
  created_at: string;
  updated_at: string;
};

export type StudySessionInput = {
  title: string;
  subject: string;
  scheduled_date: string;
  start_time: string;
  duration_minutes: number;
};

export function getStudySessions(startDate?: string, endDate?: string) {
  const params = new URLSearchParams();
  if (startDate) params.set("start_date", startDate);
  if (endDate) params.set("end_date", endDate);
  const query = params.toString();
  return sageApiFetch<{ sessions: StudySession[] }>(
    `/api/v1/planner${query ? `?${query}` : ""}`,
  );
}

export function createStudySession(input: StudySessionInput) {
  return sageApiFetch<{ session: StudySession }>("/api/v1/planner", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updateStudySession(id: string, status: StudySession["status"]) {
  return sageApiFetch<{ session: StudySession }>(
    `/api/v1/planner/${encodeURIComponent(id)}`,
    { method: "PATCH", body: JSON.stringify({ status }) },
  );
}

export function deleteStudySession(id: string) {
  return sageApiFetch<void>(`/api/v1/planner/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}


export type SageLessonVersion = {
  id: string;
  version_number: number;
  status: "draft" | "submitted" | "changes_requested" | "approved" | "published" | "rejected" | "archived";
  requested_publication_scope: "institution" | "platform";
  content: { sections: Array<{ key: string; type: string; title: string; body: string; [key: string]: unknown }>; metadata?: Record<string, unknown> };
  submitted_at: string | null;
  published_at: string | null;
};

export type SageLesson = {
  id: string;
  title: string;
  slug: string;
  summary: string;
  curriculum: string;
  education_level: string;
  subject: string;
  topic: string;
  subtopic: string | null;
  learning_objectives: string[];
  estimated_minutes: number;
  content_source: "teacher" | "ai";
  access_type: "free" | "subscription" | "institution";
  publication_scope: "institution" | "platform";
  institution_id: string | null;
  version: SageLessonVersion | null;
  created_at: string;
  updated_at: string;
};

export type SageLessonInput = {
  curriculum: string;
  education_level: string;
  subject: string;
  topic: string;
  subtopic?: string | null;
  title: string;
  summary: string;
  learning_objectives: string[];
  estimated_minutes: number;
  access_type: "free" | "subscription" | "institution";
  content: { sections: Array<{ key: string; type: string; title: string; body: string; [key: string]: unknown }> };
};

export type GenerateSageLessonInput = Omit<SageLessonInput, "summary" | "learning_objectives" | "content"> & {
  learning_objectives?: string[];
};

export function createSageLesson(input: SageLessonInput) {
  return sageApiFetch<{ lesson: SageLesson }>("/api/v1/lessons/content", {
    method: "POST", body: JSON.stringify(input),
  });
}

export function generateSageLessonDraft(input: GenerateSageLessonInput) {
  return sageApiFetch<{ lesson: SageLesson }>("/api/v1/lessons/content/generate", {
    method: "POST", body: JSON.stringify(input),
  });
}

export function getManagedSageLessons() {
  return sageApiFetch<{ lessons: SageLesson[] }>("/api/v1/lessons/content/mine");
}

export function createSageLessonVersion(lessonId: string, input: SageLessonInput) {
  return sageApiFetch<{ version: SageLessonVersion }>(
    `/api/v1/lessons/content/${encodeURIComponent(lessonId)}/versions`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function submitSageLesson(lessonId: string, publicationScope: "institution" | "platform") {
  return sageApiFetch<{ submission: { lesson_id: string; version_id: string; status: string; publication_scope: string } }>(
    `/api/v1/lessons/content/${encodeURIComponent(lessonId)}/submit`,
    { method: "POST", body: JSON.stringify({ publication_scope: publicationScope }) },
  );
}

export function getSageLessonReviewQueue() {
  return sageApiFetch<{ lessons: SageLesson[] }>("/api/v1/lessons/review-queue");
}

export function reviewSageLesson(versionId: string, decision: "approved" | "rejected" | "changes_requested", notes?: string) {
  return sageApiFetch<{ review: { lesson_id: string; version_id: string; status: string; decision: string } }>(
    `/api/v1/lessons/versions/${encodeURIComponent(versionId)}/review`,
    { method: "POST", body: JSON.stringify({ decision, notes }) },
  );
}

export function getSageLessonLibrary(filters?: { subject?: string; topic?: string }) {
  const params = new URLSearchParams();
  if (filters?.subject) params.set("subject", filters.subject);
  if (filters?.topic) params.set("topic", filters.topic);
  const query = params.toString();
  return sageApiFetch<{ lessons: SageLesson[] }>(
    `/api/v1/lessons/library${query ? `?${query}` : ""}`,
  );
}

export type AssignedSageLesson = SageLesson & {
  assignment: {
    id: string;
    due_at: string | null;
    assigned_at: string | null;
  };
};

export function getMyAssignedSageLessons() {
  return sageApiFetch<{ lessons: AssignedSageLesson[] }>("/api/v1/lessons/assigned/me");
}

export function getPublishedSageLesson(lessonId: string) {
  return sageApiFetch<{ lesson: SageLesson }>(
    `/api/v1/lessons/library/${encodeURIComponent(lessonId)}`,
  );
}

export function saveSageLessonProgress(lessonId: string, input: {
  current_section_key?: string | null;
  completed_sections: string[];
  status: "in_progress" | "completed";
}) {
  return sageApiFetch<{ progress: {
    id: string; lesson_id: string; lesson_version_id: string;
    current_section_key: string | null; completed_sections: string[];
    status: "in_progress" | "completed"; mastery_updated: false;
  } }>(`/api/v1/lessons/library/${encodeURIComponent(lessonId)}/progress`, {
    method: "POST", body: JSON.stringify(input),
  });
}

export function getMySageLessonProgress() {
  return sageApiFetch<{ items: Array<{
    lesson: SageLesson;
    progress: {
      id: string; lesson_version_id: string; current_section_key: string | null; completed_sections: string[];
      status: "in_progress" | "completed"; last_activity_at: string; completed_at: string | null;
    };
  }> }>("/api/v1/lessons/progress/me");
}
