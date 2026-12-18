# Production RLS Security Review

**Status: security hardening in progress; production rollout is not approved.**

## Hosted Supabase inspection (read-only, 2026-12-18)

The connected production project was inspected without changing its schema or data.

- PostgreSQL 17.12; project active and healthy.
- The original core migration `67d443bff504` is recorded.
- `sage_app` does not yet exist.
- RLS is disabled on `institutions`, `users`, `student_profiles`, `learning_progress`, and `alembic_version`.
- The table ACLs explicitly grant `TRUNCATE`, `REFERENCES`, and `TRIGGER` to `anon`, `authenticated`, and `service_role`. These grants are not protected by row-level policies; in particular, RLS does not filter `TRUNCATE`.
- The standard API roles `anon` and `authenticated` do not have `BYPASSRLS`; Supabase `service_role` does have `BYPASSRLS` and must never be used as the SAGE runtime database identity.
- A read-only query confirmed PostgreSQL supports the transaction-local `set_config` mechanism used by the proposed application dependency. The exact application-role/pooler transaction behaviour remains unverified.

No production migration, role creation, grant change, or table alteration has been performed.

## Changes in this pull request

The additive migration `b91f2a7c4d10` now:

- Creates the `sage_app` NOLOGIN group role with least-privilege role attributes.
- Revokes existing table privileges from `PUBLIC` and, when present, `anon`, `authenticated`, and `service_role` on the five SAGE core tables, including `alembic_version`.
- Revokes default table privileges for future objects created by the migration owner in `public`, so new tables are not automatically exposed to those API roles.
- Grants only the required current operations to `sage_app`.
- Enables RLS on the four application tables and the Alembic version table.
- Adds narrow independent-learner policies for the current SAGE endpoints.

The disposable PostgreSQL workflow now creates Supabase-like API roles, applies the original core schema, reproduces the broad legacy table grants found in the hosted project, and then applies the security migration. It asserts that those API roles have no direct table privileges and that RLS is enabled before running the learner isolation tests.

## What has been verified

Earlier disposable PostgreSQL 16 runs passed the core learner A/B RLS tests and backend/frontend validation. The updated test workflow has been changed to include the hosted-grant regression case; its new run must complete successfully before this PR is considered ready.

## Security design and remaining boundaries

1. **Hosted role provisioning remains unverified.** Confirm that the hosted database owner can create the NOLOGIN group role and a separate LOGIN role. The runtime login must be NOSUPERUSER, NOBYPASSRLS, must not own protected tables, and must inherit `sage_app`. Never use Supabase `service_role`, `postgres`, or a migration connection as the application runtime identity.
2. **Connection pooling remains untested.** Verify the exact runtime connection string and pooler mode. The identity-setting query and protected data queries must run in the same database transaction.
3. **RLS is enabled, not forced.** Table owners and privileged Supabase roles can bypass ordinary RLS. The application runtime login must not own tables or have elevated privileges.
4. **Institution, parent/guardian and superadmin policies are not implemented.** This is only an independent-learner foundation. Do not expose institutional or parent-facing access through this role until relationship, consent, and tenant-isolation policies are designed and tested.
5. **More adversarial tests remain required.** Add/retain checks for cross-learner UPDATE, learning-progress isolation, missing transaction identity, pooled-connection identity reset, institution boundaries, and attempts to change a user's role or institution assignment.
6. **Operational controls remain outstanding.** Confirm backups, audit logging, alerting, migration ownership, secret rotation, and a tested forward-only policy correction procedure.

## Production preflight checklist

Only after code review and a successful disposable test:

- Apply the reviewed migration to an isolated Supabase branch/project first, if available.
- Confirm `sage_app` exists with NOLOGIN, NOSUPERUSER and NOBYPASSRLS.
- Create a distinct application LOGIN role with a secure password stored only in the deployment secret manager.
- Set the login role to INHERIT and grant membership in `sage_app`.
- Confirm the login role is not table owner, superuser, or BYPASSRLS.
- Configure Vercel `SAGE_APP_DATABASE_URL` to use that login role; keep `DATABASE_URL` restricted to manual migrations.
- Verify role privileges, transaction-local identity, and pooled-connection reset using synthetic accounts.
- Run A/B isolation checks against the isolated Supabase environment before enabling real learner data.

## Rollout decision

**Do not run the production migration yet.** The PR is still for review. Production rollout requires a successful updated disposable workflow, hosted-role and pooler preflight, additional adversarial tests, and a separate explicit approval to apply the migration.
