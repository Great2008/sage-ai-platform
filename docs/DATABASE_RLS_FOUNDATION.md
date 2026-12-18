# SAGE database security foundation

## What this change does

- Adds an additive Alembic revision that enables row-level security (RLS) on the existing `institutions`, `users`, `student_profiles`, and `learning_progress` tables.
- Creates a restricted, non-login PostgreSQL group role named `sage_app`. It is not a superuser and cannot bypass RLS.
- Limits the application role's table and column privileges. In particular, it cannot change a user's role or institution assignment.
- Removes existing table-level and column-level grants from the Supabase API roles and PUBLIC on the protected core tables; CI checks both privilege types.
- Adds transaction-local binding of the verified Supabase Auth user ID through `get_authenticated_db`. RLS policies use that value to limit reads and writes to the authenticated learner's records.
- Does not edit or replace the original core-table migration.

## Important: this has NOT been applied to Supabase

This branch is for review only. Do not run the production migration workflow until the role setup and policy review are complete. No database schema or data has been changed by creating this branch.

## Required database roles

The existing `DATABASE_URL` is the migration/admin connection. Keep it in the GitHub Environment secret `production-database-migrations` only.

After the reviewed RLS migration has been approved and applied, create a separate login role in the Supabase SQL Editor. Replace the placeholder with a newly generated strong password; do not paste it into GitHub commits, issues, or chat.

```sql
CREATE ROLE sage_app_login
  LOGIN
  INHERIT
  NOSUPERUSER
  NOCREATEDB
  NOCREATEROLE
  NOREPLICATION
  NOBYPASSRLS
  PASSWORD 'REPLACE_WITH_A_LONG_RANDOM_PASSWORD';

GRANT sage_app TO sage_app_login;
```

Use the `sage_app_login` connection string as `SAGE_APP_DATABASE_URL` on the SAGE API's Vercel project. Do not use the Supabase `postgres` or `service_role` credentials for application traffic.

If `sage_app` already exists before the migration, inspect its attributes and privileges before proceeding. The migration deliberately does not set a password or create a login credential.

## RLS request context

Protected database endpoints must use `get_authenticated_db`, not the plain `get_db` dependency. It verifies the Supabase JWT first, then sets `sage.auth_user_id` with PostgreSQL `set_config(..., true)`. The final `true` makes the setting transaction-local, preventing identity from leaking when pooled connections are reused.

Never accept an auth user ID from a request body, query parameter, or client-controlled header.

## Current policy scope

- A learner can select their own SAGE user row.
- Self-provisioning through the app role is limited to a standalone `student` row with no institution assignment.
- A learner can select, create, and update only their own student profile and learning-progress rows.
- Institution rows are visible only to users linked to that institution.
- The app role cannot delete records and cannot change a user's role or institution assignment.

Institution staff, parents/guardians, superadmins, account linking, deletion, and consent workflows require separately reviewed policies and trusted server-side provisioning. They are intentionally not granted by this first migration.

## Review checklist before applying

1. Confirm the Supabase database supports creating the `sage_app` role and granting role membership.
2. Confirm the four existing core tables and column names match the original migration.
3. Review the policies against the intended independent-learner and institution access model.
4. Confirm the app's protected database routes use `get_authenticated_db`.
5. Run migration tests against a disposable Supabase branch/database first.
6. Configure `SAGE_APP_DATABASE_URL` with the restricted login role.
7. Only then approve and manually run the production migration workflow.

## Rollback

The security migration intentionally refuses an automated downgrade. Disabling RLS during rollback could expose learner records. Make policy changes through a separately reviewed forward migration.


## Future table permissions

This migration deliberately does not change schema-wide PostgreSQL default privileges. Its privilege revocations and grants are scoped to the five named SAGE core tables only. Whenever a future SAGE table is introduced, its own reviewed migration must explicitly:
- revoke unintended privileges from PUBLIC and Supabase API roles;
- grant only the required operations to `sage_app`;
- enable RLS and add policies before application access is enabled.

This avoids changing access defaults for unrelated applications or tables in the shared Supabase `public` schema.
