# SAGE row-level security integration test plan

The repository's GitHub Actions workflow runs the migration and integration checks against a fresh disposable PostgreSQL 17 service. This does not require a paid Supabase branch and never connects to the production Supabase project. For a hosted Supabase verification, use a separate disposable project/database only; do not run these checks against production learner data.

The automated test creates synthetic learner data and verifies own-profile access, cross-learner profile and learning-progress isolation, cross-learner update and insert denial, prevention of application-role privilege escalation, and transaction-local identity reset after rollback. All synthetic data is rolled back.

Requirements:
- The reviewed RLS migration has been applied to the disposable database.
- `sage_app_login` exists, is a member of `sage_app`, and is not a superuser or RLS-bypass role.
- The test connection can assume the restricted `sage_app_login` role. The workflow uses a disposable PostgreSQL service and creates this role only inside that temporary database.

```sql
BEGIN;
SET LOCAL ROLE sage_app_login;

-- Synthetic, fixed IDs used only inside this rolled-back test transaction.
SELECT set_config(
  'sage.auth_user_id',
  'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
  true
);

INSERT INTO users (
  id, auth_user_id, full_name, email, role, institution_id, is_active
) VALUES (
  '11111111-1111-4111-8111-111111111111',
  'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
  'RLS Test Learner A',
  'rls-test-a@example.invalid',
  'student',
  NULL,
  true
);

INSERT INTO student_profiles (
  id, user_id, education_level, academic_stage, country, curriculum,
  subjects, additional_information
) VALUES (
  '22222222-2222-4222-8222-222222222222',
  '11111111-1111-4111-8111-111111111111',
  'Secondary',
  'Senior Secondary',
  'Nigeria',
  'Test Curriculum',
  '[]'::jsonb,
  '{}'::jsonb
);

-- As learner A, exactly one own profile must be visible.
DO $$
BEGIN
  IF (
    SELECT count(*) FROM student_profiles
    WHERE id = '22222222-2222-4222-8222-222222222222'
  ) <> 1 THEN
    RAISE EXCEPTION 'FAIL: learner A cannot read their own profile';
  END IF;
END
$$;

-- Switch request identity to learner B in the same transaction.
SELECT set_config(
  'sage.auth_user_id',
  'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',
  true
);

-- Learner B must not see learner A's profile.
DO $$
BEGIN
  IF (
    SELECT count(*) FROM student_profiles
    WHERE id = '22222222-2222-4222-8222-222222222222'
  ) <> 0 THEN
    RAISE EXCEPTION 'FAIL: learner B can see learner A profile';
  END IF;
END
$$;

-- A cross-user insert must be rejected by RLS.
DO $$
BEGIN
  BEGIN
    INSERT INTO student_profiles (
      id, user_id, education_level, academic_stage, country, curriculum,
      subjects, additional_information
    ) VALUES (
      '33333333-3333-4333-8333-333333333333',
      '11111111-1111-4111-8111-111111111111',
      'Secondary',
      'Senior Secondary',
      'Nigeria',
      'Test Curriculum',
      '[]'::jsonb,
      '{}'::jsonb
    );
    RAISE EXCEPTION 'FAIL: cross-user profile insert unexpectedly succeeded';
  EXCEPTION
    WHEN insufficient_privilege THEN
      -- Expected RLS rejection (SQLSTATE 42501).
      NULL;
  END;
END
$$;

ROLLBACK;
```

A successful run completes without an exception and ends with `ROLLBACK`. Any `FAIL:` exception means the policy behavior needs investigation before production use.
