import { sageApiFetch } from "@/lib/api";

const BASE = "/api/v1/institutions/academic";

export type RosterStudent = {
  id: string;
  admission_number: string;
  full_name: string;
  class_id: string | null;
  class_name: string | null;
  guardian_name: string | null;
  guardian_phone: string | null;
  status: "active" | "left";
  on_knova: boolean;
};

export type LinkRequest = {
  link_ref: string;
  display_name: string;
  claimed_admission_number: string | null;
  requested_class_id: string | null;
  requested_class: string | null;
  status: string;
  requested_at: string;
  suggested_id: string | null;
  suggested_name: string | null;
  suggested_class: string | null;
  suggested_taken: boolean | null;
};

export type BulkRow = {
  admission_number: string;
  full_name: string;
  class_name?: string;
  guardian_name?: string;
  guardian_phone?: string;
};

export type BulkResult = {
  created: number;
  skipped_existing: number;
  errors: { row: number; message: string }[];
};

export const getSchoolCode = () => sageApiFetch<{ school_code: string }>(`${BASE}/school-code`);

export const rotateSchoolCode = () => sageApiFetch<{ school_code: string }>(`${BASE}/school-code/rotate`, { method: "POST" });

export function getStudents(params: { classId?: string; q?: string } = {}) {
  const query = new URLSearchParams();
  if (params.classId) query.set("class_id", params.classId);
  if (params.q?.trim()) query.set("q", params.q.trim());
  const suffix = query.toString() ? `?${query}` : "";
  return sageApiFetch<{ students: RosterStudent[] }>(`${BASE}/students${suffix}`);
}

export const createStudent = (input: {
  admission_number: string;
  full_name: string;
  class_id?: string;
  guardian_name?: string;
  guardian_phone?: string;
}) => sageApiFetch<{ student: RosterStudent }>(`${BASE}/students`, { method: "POST", body: JSON.stringify(input) });

export const updateStudent = (id: string, input: { class_id?: string | null; status?: "active" | "left" }) =>
  sageApiFetch<{ student: RosterStudent }>(`${BASE}/students/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(input) });

export const bulkStudents = (students: BulkRow[]) =>
  sageApiFetch<BulkResult>(`${BASE}/students/bulk`, { method: "POST", body: JSON.stringify({ students }) });

export const getLinkRequests = (status = "pending_school") =>
  sageApiFetch<{ requests: LinkRequest[] }>(`${BASE}/link-requests?status=${encodeURIComponent(status)}`);

export const approveLinkRequest = (linkRef: string, input: { school_student_id?: string; create_student?: boolean; class_id?: string; admission_number?: string }) =>
  sageApiFetch<{ ok: boolean }>(`${BASE}/link-requests/${encodeURIComponent(linkRef)}/approve`, { method: "POST", body: JSON.stringify(input) });

export const rejectLinkRequest = (linkRef: string) =>
  sageApiFetch<{ ok: boolean }>(`${BASE}/link-requests/${encodeURIComponent(linkRef)}/reject`, { method: "POST" });
  
