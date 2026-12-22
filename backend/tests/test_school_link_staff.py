import unittest

from pydantic import ValidationError

from app.api.v1.endpoints.school_links import CODE_ALPHABET, JoinCodeCreate, generate_code


class SchoolLinkStaffTests(unittest.TestCase):
    def test_generated_codes_are_eight_readable_characters(self):
        for _ in range(200):
            code = generate_code()
            self.assertEqual(len(code), 8)
            self.assertTrue(set(code) <= set(CODE_ALPHABET))
        self.assertTrue(set("01OI").isdisjoint(CODE_ALPHABET))

    def test_defaults(self):
        request = JoinCodeCreate()
        self.assertEqual((request.expires_in_days, request.max_uses), (14, 100))

    def test_limits_are_enforced(self):
        for bad in [dict(expires_in_days=0), dict(expires_in_days=91), dict(max_uses=0), dict(max_uses=501)]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValidationError):
                    JoinCodeCreate(**bad)

    def test_client_cannot_set_institution_or_code(self):
        for extra in [dict(institution_id="x"), dict(code="AAAAAAAA"), dict(class_id="x")]:
            with self.subTest(extra=extra):
                with self.assertRaises(ValidationError):
                    JoinCodeCreate(**extra)


if __name__ == "__main__":
    unittest.main()
