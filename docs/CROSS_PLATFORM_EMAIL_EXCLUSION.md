# Cross-platform SAGE and KNOVA email exclusion

SAGE and KNOVA use separate Supabase Auth projects. A client-side check is not sufficient because callers can invoke Supabase Auth directly. Both projects must use the Supabase **Before User Created** Auth Hook.

## Runtime behavior

- Emails are trimmed and compared case-insensitively.
- An active SAGE account is identified by an active row in `public.users`.
- An active KNOVA account is identified by a KNOVA `auth.users` row joined to an active `public.profiles` row.
- A signup is rejected if either platform already has an active account for that email.
- Sign-in and existing accounts are unaffected.
- If either account lookup is unavailable, the hook fails closed and asks the user to retry.
- KNOVA-to-SAGE account lookup is server-to-server and signed with the existing SAGE/KNOVA integration secret. The KNOVA lookup endpoint is not public without a valid signature.

## Required database migration\n\nAfter merging the RLS-safe lookup fix, run the SAGE **Approved database migrations** workflow on `main` and confirm revision `d8f2a6c9b1e4` is applied before enabling either Auth Hook. The lookup function is private and executable only by the SAGE application role; existing row-level security policies remain unchanged.\n\n## Required one-time Supabase hook setup

1. In Supabase Auth Hooks for **both** projects, create an HTTP **Before User Created** hook.
2. Use this URL for both projects:

   `https://sage-ai-api.ccgworld.org/api/v1/integration/before-user-created`

3. Generate a webhook signing secret in Supabase. Use the same secret for both hooks.
4. Add that exact value as the Production environment variable `BEFORE_USER_CREATED_HOOK_SECRET` on the Vercel project `sage-ai-api`, then redeploy the SAGE API.
5. Confirm the SAGE API Production environment already has `SAGE_INTEGRATION_SECRET`, and that its value matches KNOVA's existing `INTEGRATION_SECRET`. These are the existing shared secrets used by the SAGE/KNOVA integration; do not expose them in frontend variables.

The hook endpoint verifies Supabase's Standard Webhooks signature and timestamp. Do not disable signature verification or expose either integration secret in a browser environment.

## Smoke tests

After configuring both hooks:

- Attempt to register in KNOVA using an email with an active SAGE account. Supabase should reject account creation with the existing-account message.
- Attempt to register in SAGE using an email with an active KNOVA account. It should be rejected identically.
- Sign in to both existing accounts to confirm sign-in remains unaffected.
- Use an email with no active account on either platform and confirm registration proceeds normally.

Do not test by creating duplicate production accounts. Use disposable test identities and remove them through the normal account lifecycle after verification.
