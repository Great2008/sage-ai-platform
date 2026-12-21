import { sageApiFetch } from "@/lib/api";

export type SageInstitution = {
  id: string;
  name: string;
  institution_type: string;
  country: string;
  is_active: boolean;
  created_at: string;
};

export type SageInstitutionInput = {
  name: string;
  institution_type: string;
  country: string;
};

export function getInstitutions() {
  return sageApiFetch<{ institutions: SageInstitution[] }>("/api/v1/institutions");
}

export function createInstitution(input: SageInstitutionInput) {
  return sageApiFetch<{ institution: SageInstitution }>("/api/v1/institutions", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function updateInstitution(
  id: string,
  input: Partial<SageInstitutionInput> & { is_active?: boolean },
) {
  return sageApiFetch<{ institution: SageInstitution }>(
    `/api/v1/institutions/${encodeURIComponent(id)}`,
    { method: "PATCH", body: JSON.stringify(input) },
  );
}


export type InstitutionAdmin = {
  id: string;
  full_name: string;
  email: string;
};

export function getInstitutionAdmins(institutionId: string) {
  return sageApiFetch<{ admins: InstitutionAdmin[] }>(
    `/api/v1/institutions/${encodeURIComponent(institutionId)}/admins`,
  );
}

export function provisionInstitutionAdmin(institutionId: string, email: string) {
  return sageApiFetch<{ admin: InstitutionAdmin & { role: string; institution_id: string } }>(
    `/api/v1/institutions/${encodeURIComponent(institutionId)}/admins`,
    { method: "POST", body: JSON.stringify({ email }) },
  );
}


export type InstitutionMember = {
  id: string;
  full_name: string;
  email: string;
  role: "student" | "teacher";
};

export function getInstitutionMembers(institutionId: string, role: "student" | "teacher") {
  return sageApiFetch<{ members: InstitutionMember[] }>(
    `/api/v1/institutions/${encodeURIComponent(institutionId)}/members?role=${role}`,
  );
}

export function provisionInstitutionMember(
  institutionId: string,
  email: string,
  role: "student" | "teacher",
) {
  return sageApiFetch<{ member: InstitutionMember & { institution_id: string } }>(
    `/api/v1/institutions/${encodeURIComponent(institutionId)}/members`,
    { method: "POST", body: JSON.stringify({ email, role }) },
  );
}
