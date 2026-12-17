# Production RLS Security Review

**Status: reviewed for design and disposable-PostgreSQL behaviour; not approved for production rollout.**

## What has been verified

The GitHub Actions disposable PostgreSQL 16 workflow completed successfully twice on commit `3f32cb30bac3914077ed74d90d857e08a637fffc`.

The successful runs applied the Alembic migrations to a fresh temporary database, created a restricted login role with membership in `sage_app`, verified that neither role is superuser or has `BYPASSRLS`, and passed the scripted learner A/B profile visibility and cross-learner insert checks.

This is meaningful integration evidence for PostgreSQL policy behaviour. It is not a test against the hosted Supabase project.

## Security design review

### Positive controls

- JWT signature, issuer, audience, expiry and required identity claims are verified before the protected database dependency is used.
- The authenticated Supabase subject is parsed as a UUID.
- The database identity is set with transaction-local `set_config(..., true)`, avoiding a session-level identity that could leak through a pooled connection.
- The application uses `SAGE_APP_DATABASE_URL`; the migration/admin `DATABASE_URL` is deliberately not used as the runtime fallback.
- The `sage_app` group role is NOLOGIN, NOSUPERUSER and NOBYPASSRLS.
- Grants are limited to the tables and operations needed by the current endpoints. The role has no DELETE grant.
- Learner profile policies scope reads, inserts and updates to the authenticated subject's own SAGE user row.
- The student profile GET endpoint is read-only: it no longer provisions a SAGE user row as a side effect.
- The profile endpoint only provisions a default independent-learner record on an authenticated profile save, and rejects an existing non-student or institution-linked account.

### Important boundaries and remaining work

1. **Supabase role provisioning is not verified.** Confirm the hosted project's database owner can create the NOLOGIN group role and that a separate LOGIN role can be created and granted membership. The runtime login must be NOSUPERUSER, NOBYPASSRLS, must not own protected tables, and must inherit `sage_app` privileges. Never use Supabase `service_role`, `postgres`, or a migration connection as the application runtime identity.
2. **Hosted Supabase connection behaviour is untested.** Verify the exact runtime connection string and pooling mode with transaction-local identity binding. The identity-setting query and protected data queries must execute within the same database transaction.
3. **RLS is ENABLED, not FORCEd.** This is intentional for controlled schema migrations. Table owners and privileged Supabase roles can bypass ordinary RLS. The application runtime login must not own tables and must not be privileged.
4. **Institution, parent/guardian and superadmin policies are not implemented.** The current policies are a narrow independent-learner foundation. Do not expose institutional or parent-facing data access through this role until those policies and relationship/consent checks are designed and tested.
5. **Broader adversarial tests remain required.** Extend disposable tests to cover cross-learner UPDATE, learning-progress isolation, missing/cleared transaction identity, pooled-connection identity reset, institution boundaries, and attempts to alter a user's role or institution assignment.
6. **Operational controls remain outstanding.** Confirm backups, audit logging, alerting, migration ownership, secret rotation, and a tested forward-only policy correction procedure before production rollout.

## Supabase preflight checklist

Run these checks only after a reviewed migration is intentionally applied to the hosted project, using an appropriately privileged administrative session. Do not paste database passwords or connection strings into chat or commit them to GitHub.

- Confirm `sage_app` exists and is NOLOGIN, NOSUPERUSER and NOBYPASSRLS.
- Create a distinct application LOGIN role using a secure password stored only in the deployment secret manager.
- Set that login role to INHERIT and grant membership in `sage_app`.
- Confirm the login role is not table owner, superuser, or BYPASSRLS.
- Configure Vercel `SAGE_APP_DATABASE_URL` to use that login role; keep `DATABASE_URL` restricted to manual migrations.
- Verify the runtime role and transaction-local identity using a controlled synthetic account before enabling profile writes.
- Run the same A/B isolation checks on a disposable Supabase project or a separately approved isolated environment before enabling real learner data.

## Rollout decision

**Do not run the production migration yet.** The current evidence supports continuing code review and frontend integration on this pull request. Production rollout requires the hosted-role preflight, the additional adversarial tests, and an explicit approval to apply the migration.
