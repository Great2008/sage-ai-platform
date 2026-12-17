# SAGE database connection and migration deployment

## Connection separation

SAGE uses two different PostgreSQL connection strings:

- `DATABASE_URL`: migration/admin connection. Used only by Alembic in the controlled GitHub Actions workflow.
- `SAGE_APP_DATABASE_URL`: least-privilege application connection. Used by FastAPI at runtime.

Do not put the migration/admin connection string in `SAGE_APP_DATABASE_URL`. Do not expose either value to browser code or commit them to Git.

The application connection must be provisioned for a dedicated role with the permissions and RLS restrictions described in [the RLS security blueprint](security/RLS_SECURITY_BLUEPRINT.md). Until that role and its policies are provisioned and tested, do not use a privileged database account for ordinary application requests.

## Vercel environment variables

In the Vercel project serving the FastAPI backend, configure:

- `SAGE_APP_DATABASE_URL`: connection string for the dedicated least-privilege SAGE application role.
- Keep `SUPABASE_URL` configured for JWT verification.

Do not configure the migration/admin `DATABASE_URL` as the runtime application connection.

## GitHub migration workflow setup

1. Open the repository Settings → Environments.
2. Create an environment named `production-database-migrations`.
3. Add required reviewers and prevent self-review where the repository plan/settings support it.
4. Add `DATABASE_URL` as an environment secret. Use the migration connection string, not the application-role connection string.
5. Review the pending Alembic migration files before every production run.
6. Open Actions → Approved database migrations → Run workflow.
7. Confirm the environment approval request and inspect the run logs.

The workflow is manual only. It is not triggered by a push or deployment. It runs the existing Alembic history and does not create a second Supabase migration history.

## Current safety boundary

No database migration has been executed by these code changes. The existing core-table migration is preserved unchanged. Database RLS policies, application-role provisioning, and the user-to-student-profile provisioning flow still require separate implementation and review before persistent student data endpoints are enabled.
