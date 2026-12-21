# Milestone 17 — Institution and Classroom Management

## Objective

Extend SAGE from independent learner and teacher workflows into a secure institutional learning-management foundation. Institutions must be able to organise staff, classes, enrolments and learning oversight without weakening existing learner privacy or SAGE's academic-governance rules.

## Existing foundation

- `institutions` and `users.institution_id` already exist.
- Roles already include `institution_admin`, `teacher`, `student` and `sage_superadmin`.
- Student profiles, lessons, lesson progress, assessments and study sessions already exist.
- Institution-scoped lesson review is already enforced by the lesson API and database policies.

This milestone extends these structures; it must not create a second identity system or duplicate student profiles.

## Product scope

### 17A — Institution administration foundation
1. Institution profile and lifecycle (name, type, country, active/suspended state).
2. Institution Admin dashboard and institution-scoped overview.
3. Trusted provisioning of Institution Admins from an existing active, unassigned SAGE student or teacher account; no public self-promotion or client-controlled role changes. The action is audited.
4. Institution-scoped directory of active student and teacher accounts for authorised enrolment and assignment.
5. Institution-scoped API authorization and database RLS tests.

### 17B — Academic organisation
1. Academic years/sessions and terms.
2. Classes/sections with grade or level, label and academic session.
3. Student enrolment and class membership history.
4. Teacher-to-class and subject assignments.
5. Safe transfer, withdrawal and promotion workflows with audit history.

### 17C — Institutional learning operations
1. Class roster and teacher class views.
2. Class-level lesson assignment and learning activity views.
3. Student participation and progress summaries.
4. Institution reports with filters for academic session, class, subject and date range.
5. CSV export only after access controls and privacy review.


## Implemented foundation on PR #19

- Superadmins can register institutions, suspend/reactivate them, provision an Institution Admin, and link existing active independent student/teacher accounts to an institution by verified account email. Member linking preserves the account's existing student/teacher role and is audited.
- Provisioning changes the database-backed role and institution membership in one transaction and records an audit event. Client payloads cannot supply a role or institution ID.
- Institution Admins can create academic sessions and classes, enrol existing institution students, and assign existing institution teachers to class subjects.
- Teachers are limited to their assigned classes and enrolled learners. Students see only their own class and enrolment records.
- Composite foreign keys prevent cross-institution class, session, student and teacher references. RLS policies and disposable PostgreSQL checks cover institution isolation.
- Independent learner and teacher accounts remain unlinked until an authorised Superadmin provisions them. Institution Admins can then enrol linked students and assign linked teachers to classes; they cannot self-link accounts or change roles.

Provisioning requires the intended Institution Admin to register a normal SAGE account and complete the existing learning-profile onboarding first. A Superadmin then enters that account's email in Institution Management. No user account is created by this endpoint, and no password or authentication credential is handled by SAGE's institution API.

## Roles and access rules

- **SAGE Superadmin:** create, activate, suspend and oversee institutions; provision or revoke Institution Admin access through trusted server-side operations.
- **Institution Admin:** administer only their own institution, its staff, classes, enrolments and reports.
- **Teacher:** see only assigned classes and authorised students; manage learning activities only within those assignments.
- **Student:** see their own enrolments, assigned classes and learning records.
- **Independent teachers/students:** retain existing standalone workflows and cannot access institutional records.
- No institution user may read or modify another institution's records.
- Role and institution membership are database-managed; never trust editable Supabase user metadata or frontend-supplied role/institution identifiers.

## Data and engineering principles

- Reuse the existing `institutions`, `users` and `student_profiles` records.
- Use explicit foreign keys, uniqueness constraints, indexes and lifecycle timestamps.
- Preserve enrolment history; do not hard-delete academic records to represent transfers or withdrawals.
- Every new table in the exposed `public` schema must have RLS enabled, least-privilege grants and policies.
- API handlers must derive the acting user from the verified Supabase JWT and the database-backed SAGE user record.
- Institution scoping must be enforced server-side and in RLS, not just by filtering UI results.
- Keep institutional reporting read-only in the first release. Do not infer or alter mastery from lesson completion.
- Avoid introducing billing, payments, parent access, attendance, timetable automation or external SIS integrations in this milestone unless separately approved.

## Delivery sequence

1. Inspect and document the current identity, role, RLS and frontend navigation contracts.
2. Implement 17A as a reviewed, testable vertical slice.
3. Implement 17B on top of the approved institution foundation.
4. Implement 17C after class/enrolment/assignment data and privacy tests are stable.
5. Run frontend typecheck, backend validation, disposable PostgreSQL/RLS integration tests and migration checks.
6. Open reviewable pull requests. Do not merge or deploy to production without explicit user approval.

## Acceptance criteria

- An authorised Superadmin can create and manage an institution.
- An Institution Admin can see and manage only their own institution.
- Staff roles and institution memberships cannot be self-assigned or changed by ordinary client requests.
- Classes, student enrolments and teacher assignments are institution-scoped and auditable.
- Teachers can access only their assigned classes and students.
- Students can access only their own class/enrolment information.
- Cross-institution and unauthorised access tests fail closed.
- Existing independent learner, teacher, lesson, tutor, assessment and study-planner workflows remain compatible.
- No production database or deployment changes occur before review and explicit approval.
