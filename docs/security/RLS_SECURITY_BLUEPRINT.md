
# SAGE Database Security and RLS Blueprint

**Status:** Draft for engineering review
**Project:** SAGE
**Architecture:** Modular monolith — FastAPI + Supabase PostgreSQL
**Database:** PostgreSQL 17
**Migration policy:** Additive migrations; preserve existing migration history.

---

## 1. Security objectives

SAGE database security must enforce:

1. User identity verification.
2. Role-based access control (RBAC).
3. Institution-level tenant isolation.
4. Record ownership and relationship-based access.
5. Student privacy and separation of private learning data from institutional records.
6. Parent/guardian access based on verified relationships and active permissions.
7. Auditable privileged operations.
8. Deny-by-default behaviour.
9. Database-level enforcement through PostgreSQL Row Level Security (RLS).

Application checks supplement RLS; they do not replace it.

## 2. Database connection roles

### 2.1 Migration and administration role

The existing `postgres` connection is reserved for:
- Alembic migrations.
- Controlled database administration.
- Approved maintenance operations.

It must not be used for ordinary student, teacher, parent or institution requests.

### 2.2 SAGE application role

Proposed dedicated PostgreSQL login: `sage_app`.

Required characteristics:
- LOGIN enabled.
- NOSUPERUSER.
- NOBYPASSRLS.
- No membership in privileged or RLS-bypassing roles.
- No schema creation privileges.
- No ownership of application tables.
- Only explicitly granted schema, table and sequence permissions.
- No access to database passwords or service-role credentials from frontend clients.

The role must be provisioned and tested before application deployment.

### 2.3 Supabase roles

- `anon`: no access to private SAGE application records.
- `authenticated`: access only through explicitly approved Supabase policies and grants.
- `service_role`: never used for ordinary user requests because it bypasses RLS.
- `supabase_admin`: managed platform administration; not an application identity.

Do not assume that membership in Supabase roles is necessary for `sage_app`.

## 3. Authentication and database identity

### 3.1 Authentication sequence

1. Client authenticates through Supabase Auth.
2. Client sends its access token to FastAPI.
3. FastAPI validates the JWT signature using Supabase JWKS.
4. FastAPI validates issuer, audience, expiry and subject.
5. FastAPI resolves the SAGE user profile using the verified Auth subject.
6. FastAPI opens a database transaction.
7. FastAPI establishes the verified identity in transaction-local PostgreSQL settings.
8. Database RLS policies evaluate the identity and permitted relationships.
9. Transaction ends; transaction-local identity settings are cleared automatically.

### 3.2 Identity propagation

Use parameterised SQL and transaction-local settings, conceptually:

    SELECT set_config('request.jwt.claim.sub', :verified_user_id, true);

The third argument must be true so the setting is local to the current transaction.

Where required, also establish a consistent claims context for Supabase-compatible helper functions.

Identity values must come exclusively from the verified JWT and trusted server-side profile resolution.

Never accept a user ID, role, institution ID or privilege claim directly from an untrusted request body or query parameter as proof of identity.

### 3.3 Trust boundary

PostgreSQL auth.uid() reads request identity settings. It does not independently validate a JWT supplied to a direct PostgreSQL connection.

Therefore:
- FastAPI is responsible for JWT verification.
- Only trusted backend code may establish transaction identity.
- Database connections must not be available to clients.
- Every request must establish identity inside its own transaction.
- Connection pooling must not leak identity between transactions.
- SQL must be parameterised.
- Database permissions must be restricted.
- SQL injection prevention is mandatory.

A compromised backend with permission to set identity context may impersonate users. This is an acknowledged trust boundary requiring strong backend security and monitoring.

## 4. Identity and roles

SAGE has five application roles:

| Role | Scope |
|---|---|
| Student | Own learning data and authorised academic records |
| Teacher | Assigned classes and authorised students |
| Institution Admin | One institution's authorised administration |
| Parent/Guardian | Verified children and authorised information |
| SAGE Superadmin | Explicitly authorised platform operations |

Global platform privileges are stored separately from institutional memberships.

`users.platform_role` controls global platform privilege.

`institution_memberships` stores institution-specific roles and membership status.

Institution Admin inherits teacher permissions without requiring duplicate memberships.

A user's frontend role selection must never grant database privileges.

## 5. Tenant isolation

Every institution-owned record must have an explicit tenant relationship or a verifiable path to its institution.

Examples:
- Classes.
- Academic sessions and periods.
- Class enrolments.
- Institutional assessments.
- Institutional resources.
- Results.
- Attendance.
- Report cards.
- Institutional announcements.
- Teacher assignments.

RLS must ensure that a user cannot access another institution's records merely by changing a record UUID.

Use composite foreign keys where appropriate to prevent cross-institution relationships.

## 6. Student access rules

### Students
- Access their own profile.
- Access their own private AI conversations.
- Access their own learning plans and progress.
- Access their own authorised academic records.
- Cannot approve their own institutional membership.
- Cannot change their platform or institutional role.

### Teachers
- Access only classes to which they are assigned.
- Access students enrolled in those classes.
- Access only the academic records required for their teaching responsibilities.
- Cannot access private AI conversations.
- Cannot access unrelated institutions or unassigned classes.

### Institution Admins
- Manage authorised institutional records.
- Manage memberships, classes, sessions and institutional settings.
- Access institutional academic records within their authority.
- Cannot automatically access private AI conversations.
- Cannot exercise global SAGE Superadmin privileges.

## 7. Parent and guardian access

Parent access requires:
1. A verified parent/guardian identity.
2. A verified relationship with the student.
3. An approved and active access permission.
4. Required consent under applicable age and jurisdiction rules.

Parents may view authorised:
- Results.
- Report cards.
- Attendance.
- Academic progress.
- Announcements.
- Teacher communication.

Parents cannot:
- Modify academic results.
- Modify student learning evidence.
- Access private AI conversations by default.
- Access unrelated children's records.

Revocation of a relationship or permission must immediately invalidate access.

Consent records and access permissions are separate controls.

## 8. Private and institutional data separation

SAGE distinguishes:

**Personal learning data**
- Private AI conversations.
- Personal goals.
- Personal learning preferences.
- Private learning notes.

**Institutional academic data**
- Class enrolments.
- Attendance.
- Assessments.
- Published results.
- Report cards.
- Approved academic records.

Institutional membership does not automatically grant access to private learning conversations.

Historical institutional records remain subject to authorised retention and access rules.

## 9. Institution membership

Membership access must consider:
- User identity.
- Institution identity.
- Membership role.
- Membership status.
- Active membership dates.
- Assigned class or responsibility.

Rules:
- Students have at most one active institutional membership.
- Teachers may belong to multiple institutions.
- Institution Admins may administer at most one institution.
- Pending join requests grant no institutional access.
- Institution Codes identify institutions; they do not grant membership.
- Former memberships retain historical records but do not grant active access.

## 10. RLS policy architecture

Policies must be designed around the following categories:

### User-owned records
Allow access only where the record belongs to the verified user or an explicitly authorised relationship.

### Institution-owned records
Require active institutional membership and the appropriate role.

### Class-owned records
Require active teacher assignment or authorised institution administration.

### Parent-accessible records
Require a verified relationship and active access permission.

### Public or reference records
Only explicitly approved, non-sensitive records may be publicly readable.

### Privileged operations
Require explicit authorisation, narrow permissions and audit logging.

Policies should use restrictive defaults and avoid broad policies that accidentally combine with permissive policies to grant unintended access.

Avoid recursive RLS policy dependencies. Where helper functions are necessary, review SECURITY DEFINER usage, ownership, search_path, execute grants and privilege escalation risks.

## 11. Audit requirements

Record sensitive operations, including:
- Student academic record access where required.
- Parent access and revocation.
- Membership approval and removal.
- Role changes.
- Result publication and correction.
- Institution administration.
- Superadmin access.
- Sensitive data exports.
- Privileged maintenance operations.

Audit records should include:
- Actor.
- Action.
- Target record.
- Institution context where applicable.
- Timestamp.
- Outcome.
- Relevant reason or request correlation identifier.

Ordinary application users must not be able to modify or delete protected audit history.

## 12. Superadmin controls

SAGE Superadmin must:
- Be assigned through a trusted administrative process.
- Require MFA.
- Use least-privilege access.
- Have sensitive operations audited.
- Use explicit elevated workflows for private data.
- Never obtain unrestricted access merely because a user interface identifies them as Superadmin.

Break-glass access procedures remain a separate design requirement.

## 13. Background jobs and integrations

Background tasks must use narrowly scoped service credentials or dedicated database roles.

Examples:
- Notification delivery.
- Assessment processing.
- AI processing.
- Integration event delivery.
- Offline synchronisation.

Background jobs must preserve the initiating user's or institution's authorisation context where applicable.

READS and KNOVA integration events must be scoped, authenticated, idempotent and auditable.

## 14. Storage security

Supabase Storage buckets containing private records must be private by default.

Storage policies must verify:
- Authenticated identity.
- File ownership or authorised institutional relationship.
- Institution boundaries.
- Permitted operation.

Use short-lived signed URLs where appropriate.

File paths or UUIDs must never be treated as proof of permission.

## 15. Database permission principles

- Enable RLS on all applicable application tables.
- Use FORCE ROW LEVEL SECURITY where appropriate and compatible with table ownership and operational requirements.
- Grant only required table operations.
- Avoid unnecessary grants to anon and authenticated.
- Restrict sequence and function permissions.
- Review default privileges for future tables.
- Ensure privileged helper functions cannot be abused.
- Do not allow ordinary users to alter security policies or database roles.

## 16. Testing requirements

Before production, test:

1. Anonymous access is denied.
2. A student cannot read another student's private data.
3. A teacher cannot access an unassigned class.
4. A teacher cannot cross institution boundaries.
5. An institution admin cannot administer another institution.
6. A parent cannot access an unverified child.
7. Revoked parent access stops working.
8. Former membership does not grant active access.
9. Students cannot self-assign roles.
10. Superadmin privileges cannot be self-assigned.
11. Connection pooling does not leak transaction identity.
12. Missing identity context denies protected access.
13. A direct application database connection cannot bypass RLS.
14. Background jobs cannot exceed their intended scope.
15. Cross-institution foreign-key relationships are rejected.

Test with real database roles, not only the postgres migration connection.

## 17. Implementation sequence

1. Finalise database connection-role design.
2. Create the restricted application role.
3. Validate transaction-local identity propagation.
4. Define canonical identity and membership tables.
5. Define tenant-aware foreign keys and constraints.
6. Implement RLS policies in reviewed migrations.
7. Configure minimum required grants.
8. Test access using separate database roles and test identities.
9. Integrate RLS context into FastAPI transaction handling.
10. Audit application and background-job access.
11. Complete security review before production.

## 18. Existing database compatibility

The initial migration `67d443bff504` must not be edited.

Existing tables:
- institutions
- users
- student_profiles
- learning_progress

Changes must be introduced through new additive migrations.

Legacy `users.role` and `users.institution_id` must remain until the membership transition is completed and verified.

No existing records should be deleted as part of the transition.

## 19. Outstanding security decisions

The following require explicit design and testing before production:

- Whether the managed Supabase project permits the proposed dedicated login role.
- Exact grants and role inheritance.
- JWT claim propagation and connection-pool behaviour.
- RLS helper-function ownership and execution permissions.
- Parent/guardian age and jurisdiction rules.
- Superadmin break-glass access.
- Retention and anonymisation policies.
- Storage access policies.
- Background job identity propagation.
- Backup and disaster recovery.
- Security testing and independent review.

---

**Implementation status:** Not implemented.
**Database changes:** None made by this document.
**Approval required:** Yes, before generating security migrations.
