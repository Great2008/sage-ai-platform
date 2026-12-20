import unittest

from pydantic import ValidationError

from app.api.v1.endpoints.institutions import (
    InstitutionCreateRequest,
    InstitutionUpdateRequest,
)


class InstitutionRequestValidationTests(unittest.TestCase):
    def test_create_request_trims_text(self):
        request = InstitutionCreateRequest(
            name="  Riverside College ",
            institution_type="  secondary_school ",
            country=" Nigeria ",
        )
        self.assertEqual(request.name, "Riverside College")
        self.assertEqual(request.institution_type, "secondary_school")
        self.assertEqual(request.country, "Nigeria")

    def test_create_request_rejects_blank_name(self):
        with self.assertRaises(ValidationError):
            InstitutionCreateRequest(
                name="   ",
                institution_type="secondary_school",
            )

    def test_create_request_rejects_extra_role_or_membership_fields(self):
        with self.assertRaises(ValidationError):
            InstitutionCreateRequest(
                name="Riverside College",
                institution_type="secondary_school",
                role="institution_admin",
                institution_id="00000000-0000-0000-0000-000000000001",
            )

    def test_update_request_accepts_lifecycle_change(self):
        request = InstitutionUpdateRequest(is_active=False)
        self.assertEqual(request.model_dump(exclude_unset=True), {"is_active": False})

    def test_update_request_rejects_blank_name(self):
        with self.assertRaises(ValidationError):
            InstitutionUpdateRequest(name="  ")


if __name__ == "__main__":
    unittest.main()
