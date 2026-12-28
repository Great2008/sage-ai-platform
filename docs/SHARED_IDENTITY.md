# Shared identity integration

SAGE Supabase Auth is the central identity authority for SAGE and KNOVA. The SAGE API exposes two HMAC-protected server-to-server endpoints used by KNOVA:

- POST /api/v1/integration/knova-user-provision creates a least-privilege SAGE student profile for a verified central identity, idempotently.
- POST /api/v1/integration/knova-account-migration creates the central SAGE Auth account for a verified legacy KNOVA account and sends a password setup email. It does not receive or store the old KNOVA password.

Both endpoints use the existing SAGE/KNOVA integration secret and action-scoped HMAC signatures with a five-minute clock-skew window. The migration endpoint requires the SAGE Supabase Secret key and Publishable key as server environment variables. The Secret key must never be exposed to the frontend.

Required SAGE API Production environment variables:

- SUPABASE_SECRET_KEY
- SUPABASE_PUBLISHABLE_KEY
- SAGE_FRONTEND_URL=https://sage-ai-platform.ccgworld.org

The password setup link redirects to /reset-password. Add https://sage-ai-platform.ccgworld.org/reset-password and https://knova.ccgworld.org to the SAGE Supabase Auth Redirect URLs allowlist.
