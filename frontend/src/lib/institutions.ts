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
