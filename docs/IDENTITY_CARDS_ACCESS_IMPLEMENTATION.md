# READS Identity, ID Cards & School Access

## Product decisions

- Every parent/guardian, student and teacher/staff member has a READS identity.
- Each person has a physical card and a digital ID in their relevant portal.
- Every identity supports cardless verification with READS User ID + PIN.
- One parent card represents the parent/guardian and can be associated with all children they are authorised to access.
- Each student receives an individual card. Each staff member receives an individual card.
- Cards use opaque QR credentials; no personal or child data is embedded in the QR payload.
- Schools customise card appearance (logo, colours, school name and approved fields) but cannot weaken platform security.
- Card services are enabled per school and assigned by role or individual.
- Service examples: attendance, library, examination identity, approved facility/resource access and child pickup.
- Temporary credentials are restricted to temporary staff and parent-authorised child collectors. There is no general visitor-pass feature.
- Lost cards can be suspended/revoked and replaced without changing the underlying READS identity.
- Every sensitive verification, permission change, revocation and handover is auditable.

## Security and authorisation rules

1. Identification and authorisation are separate. A valid card or User ID + PIN proves identity; it does not grant every service.
2. QR values are random, high-entropy, opaque credentials. Store only a cryptographic hash server-side.
3. PINs are never stored or returned in plaintext. Use a memory-hard password hashing/KDF, rate limits, lockouts and secure recovery.
4. QR scans are school-scoped: the backend checks the school's active card association and the service permission for that school.
5. Parent access is child-specific and based on verified guardian relationships and active consent/authorisation.
6. A parent/collector scan never releases a child by itself. The handover flow requires child-specific permission, validity checks and staff confirmation.
7. Temporary child-collector credentials are limited by child, validity window and one-time/limited-use policy; parent or school can revoke them.
8. School permissions and card events are tenant-isolated and audit logged.
9. Do not put address, date of birth, phone number, guardian contact or other sensitive information in QR data.

## Implementation sequence

### Phase 1 — Identity and credential foundation (SAGE)
- Add global identity account/User ID and PIN credential model.
- Add school-scoped card records and card lifecycle.
- Add QR verification, User ID + PIN verification, rate limiting and audit events.
- Add school service permission management and card status/replacement operations.
- Add admin APIs and automated tests for tenant isolation and credential security.

### Phase 2 — Parent relationship integration (KNOVA ↔ SAGE)
- Use KNOVA's verified guardian relationship and consent records as the source for parent-to-child authorisation.
- Add signed server-to-server checks; do not trust client-supplied guardian/child relationships.
- Support one parent identity/card across multiple participating schools without sharing school data between schools.
- Expose the digital parent ID in the KNOVA guardian portal.

### Phase 3 — Student and staff experiences
- Automatically issue/associate student credentials after approved enrolment.
- Automatically issue/associate staff credentials after approved appointment.
- Show digital IDs in the relevant authenticated portals.
- Add school-branded physical card rendering/printing and replacement workflows.

### Phase 4 — Temporary credentials and school services
- Temporary staff cards with role permissions and expiry.
- Parent-authorised child-collector credentials with child-specific limits and expiry.
- Attendance, library, exam and other school-authorised service integrations.
- Pickup verification and staff-confirmed handover workflow.

## Current architecture constraints found during repository audit

- SAGE has institution, user, school roster, class/enrolment and staff-role foundations.
- SAGE's current RLS/security blueprint explicitly identifies parent/guardian relationship policies as not yet implemented. Parent card issuance must therefore remain unavailable until the KNOVA relationship integration is verified.
- KNOVA holds verified guardian relationships in `guardian_links` and consent records. Those records, not client input or SAGE's legacy guardian name/phone fields, must drive parent-child permissions.
- The SAGE branch for this work is `feat/identity-id-cards-access`.
