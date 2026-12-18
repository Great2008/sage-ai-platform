# SAGE Superadmin provisioning

Superadmin access is granted only by a trusted database administrator. There is deliberately no public endpoint or user-facing control that can promote an account.

## Before granting access

1. Have the intended reviewer create and verify their normal SAGE account through the existing sign-up process.
2. Confirm the account is active and that the corresponding row exists in `public.users`.
3. Obtain the exact email address from the trusted account owner. Do not ask them to share a password, access token, or recovery code.
4. Open the production Supabase SQL Editor using an administrator account with permission to update `public.users`.

## Verify the account mapping first

Replace the email below with the reviewer's exact registered email:

```sql
SELECT
  auth_user.id AS auth_user_id,
  auth_user.email,
  app_user.id AS sage_user_id,
  app_user.role,
  app_user.is_active
FROM auth.users AS auth_user
LEFT JOIN public.users AS app_user
  ON app_user.auth_user_id = auth_user.id
WHERE lower(auth_user.email) = lower('REVIEWER_EMAIL_HERE');
```

Do not proceed unless this returns exactly one expected Auth account and one matching SAGE user row, and the SAGE user is already active. If the SAGE row is missing, stop and use the approved account-provisioning process; do not create an ad-hoc identity mapping.

## Grant Superadmin access

After verifying the identity mapping, run:

```sql
UPDATE public.users AS app_user
SET role = 'sage_superadmin',
    updated_at = now()
FROM auth.users AS auth_user
WHERE app_user.auth_user_id = auth_user.id
  AND lower(auth_user.email) = lower('REVIEWER_EMAIL_HERE')
  AND app_user.is_active = true
RETURNING app_user.auth_user_id, app_user.email, app_user.role, app_user.is_active;
```

Confirm that exactly one row is returned with role `sage_superadmin` and `is_active = true`.

The account owner should sign out and sign in again, then open the SAGE navigation. The **Academic Review** link appears under **Administration**. The page is available at `/admin/academic-review`.

## Revoke Superadmin access

Run this only after confirming the target account:

```sql
UPDATE public.users AS app_user
SET role = 'student',
    updated_at = now()
FROM auth.users AS auth_user
WHERE app_user.auth_user_id = auth_user.id
  AND lower(auth_user.email) = lower('REVIEWER_EMAIL_HERE')
  AND app_user.role = 'sage_superadmin'
RETURNING app_user.auth_user_id, app_user.email, app_user.role;
```

If the account should not retain learner access, deactivate it through the normal account administration process instead of changing its role to student.

## Security notes

- Never place a Supabase service-role key, database password, or reviewer credentials in frontend code, GitHub issues, or chat.
- Never use user-editable Supabase `user_metadata` as an authorisation source.
- SAGE reads the role from its database-backed `public.users` record. The academic-review API independently checks that the account is active and has role `sage_superadmin`.
- Hiding the navigation link is only a usability measure. API-side role checks and database RLS remain the security boundary.
- Keep the number of Superadmin accounts to the minimum required and periodically review them.
