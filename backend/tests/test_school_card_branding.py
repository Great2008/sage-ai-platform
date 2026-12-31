import unittest
from pydantic import ValidationError

from app.api.v1.endpoints.identity_cards import SchoolCardBrandingRequest


class SchoolCardBrandingTests(unittest.TestCase):
    def test_https_logo_and_hex_colours_are_accepted(self):
        branding = SchoolCardBrandingRequest(
            display_name="Northfield Academy",
            logo_url="https://school.example/logo.png",
            primary_color="#112233",
            accent_color="#AABBCC",
        )
        self.assertEqual(branding.display_name, "Northfield Academy")
        self.assertEqual(branding.primary_color, "#112233")

    def test_non_https_logo_is_rejected(self):
        with self.assertRaises(ValidationError):
            SchoolCardBrandingRequest(logo_url="http://school.example/logo.png")

    def test_custom_css_and_malformed_colours_are_rejected(self):
        for colour in ("red", "#123", "url(javascript:alert(1))"):
            with self.subTest(colour=colour), self.assertRaises(ValidationError):
                SchoolCardBrandingRequest(primary_color=colour)

    def test_blank_display_name_falls_back_to_official_school_name(self):
        branding = SchoolCardBrandingRequest(display_name="   ")
        self.assertIsNone(branding.display_name)


if __name__ == "__main__":
    unittest.main()
