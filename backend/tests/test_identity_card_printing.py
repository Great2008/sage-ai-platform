import base64
import unittest

from app.api.v1.endpoints.identity_cards import qr_svg_data_uri


class PrintableIdentityCardTests(unittest.TestCase):
    def test_qr_svg_is_embedded_as_a_data_uri(self):
        token = "00000000-0000-4000-8000-000000000000." + "x" * 43
        uri = qr_svg_data_uri(token)
        self.assertTrue(uri.startswith("data:image/svg+xml;base64,"))
        svg = base64.b64decode(uri.split(",", 1)[1])
        self.assertIn(b"<svg", svg)
        self.assertIn(b"<path", svg)


if __name__ == "__main__":
    unittest.main()
