import unittest

from fastapi.testclient import TestClient

from app.main import app
from app.core.config import get_settings


class CorsPreflightTests(unittest.TestCase):
    def test_lesson_progress_preflight_allows_authenticated_json_post(self):
        origin = get_settings().FRONTEND_ORIGINS.split(",")[0].strip().rstrip("/")
        with TestClient(app) as client:
            response = client.options(
                "/api/v1/lessons/library/00000000-0000-0000-0000-000000000000/progress",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": (
                        "authorization,content-type,x-client-info"
                    ),
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("access-control-allow-origin"), origin)
        self.assertIn("POST", response.headers.get("access-control-allow-methods", ""))
        allowed_headers = response.headers.get("access-control-allow-headers", "").lower()
        self.assertIn("authorization", allowed_headers)
        self.assertIn("content-type", allowed_headers)
        self.assertIn("x-client-info", allowed_headers)

    def test_tutor_preflight_allows_authenticated_json_post(self):
        origin = get_settings().FRONTEND_ORIGINS.split(",")[0].strip().rstrip("/")
        with TestClient(app) as client:
            response = client.options(
                "/api/v1/tutor/conversations",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "authorization,content-type",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("access-control-allow-origin"), origin)
        self.assertIn("POST", response.headers.get("access-control-allow-methods", ""))


if __name__ == "__main__":
    unittest.main()
