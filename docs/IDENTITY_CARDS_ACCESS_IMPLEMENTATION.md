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

### Implemented in the current SAGE branch
- Global READS User ID and PIN setup with rate-limited cardless verification.
- Individual student/staff card issuance, digital QR credential retrieval, card status management and owner lost-card reporting.
- Parent family-card provisioning through signed KNOVA guardian sync; one global parent identity/card can be authorised at multiple schools.
- Parent QR or User ID + PIN verification, child-specific pickup challenges and staff-confirmed handover.
- Parent-authorised temporary collector requests with school approval and limited-use credentials.
- Named temporary staff credentials with service scopes, expiry and optional use limits.
- School-scoped service permissions and audit records.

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
- Synchronise verified guardian-to-child/school links from KNOVA into SAGE, provision one global parent READS User ID and family card, and expose the family card number in the KNOVA guardian portal.

### Phase 3 — Student and staff experiences
- Automatically issue/associate student credentials after approved enrolment.
- Automatically issue/associate staff credentials after approved appointment.
- Show digital IDs in the relevant authenticated portals.
- Add school-branded physical card rendering/printing and replacement workflows.

### Phase 4 — Temporary credentials and school services
- Named temporary staff credentials that do not require permanent READS accounts, with service permissions, expiry and optional use limits.
- Parent-authorised child-collector credentials with child-specific limits and expiry.
- Attendance, library, exam and other school-authorised service integrations.
- Pickup verification and staff-confirmed handover workflow.

## Current architecture constraints found during repository audit

- SAGE has institution, user, school roster, class/enrolment and staff-role foundations.
- Parent identity and family-card provisioning now depends on a signed SAGE–KNOVA guardian sync and active school-link records. A parent is not granted school access solely because a family card exists.
- KNOVA holds verified guardian relationships in `guardian_links` and consent records. Those records, not client input or SAGE's legacy guardian name/phone fields, must drive parent-child permissions.
- The SAGE branch for this work is `feat/identity-id-cards-access`. It remains an unmerged pull request; production migrations and deployment have not been run.


## Student arrival, departure and parent SMS

### Implemented in the current SAGE branch
- Staff attendance dashboard with student search by name or READS User ID.
- Student QR credential verification for arrival/departure.
- Family lookup through verified guardian-to-child school links. Staff see the siblings enrolled in that school and explicitly select each child whose arrival or departure is being recorded.
- Individual, timestamped attendance events with the staff actor, source (manual or ID card) and a family batch reference.
- Independent school administrator switches for arrival SMS and departure SMS.
- A tenant-scoped SMS notification outbox, with one notification record per verified guardian and child attendance event.

### Delivery still outstanding
- The outbox currently records notifications as awaiting contact. SAGE does not yet have a verified parent mobile-number sync path or a configured SMS gateway/dispatcher. Therefore, switching SMS on currently records the notification intent but does not deliver a text message. Provider integration, delivery retries, opt-out/consent handling and delivery receipts must be completed and tested before this feature is represented as live.
- QR credential verification accepts a scanner-provided QR payload. A built-in camera scanning interface and print-ready QR card rendering are separate remaining tasks.

The initial identity, ID-card, safeguarding and attendance foundation was merged to `main` in PR #29 (merge commit `9b071ebf18ea209916368e5044787dafedd84bb5`). Production database migrations and Vercel deployments are still pending.


## Family-grouped arrival/departure SMS and selected provider

- Attendance events remain one row per child. Every selected student is independently timestamped and attributable to the staff member who recorded the event.
- SMS notifications are grouped by the exact attendance transaction (family_batch_id), guardian and event type. A guardian receives one notification for the siblings in that transaction whom that guardian is authorised to access. Guardians with different child permissions receive only the names of their own linked children.
- Separate arrival and departure transactions remain separate messages. The SMS text builder uses singular/plural grammar and combines names into one message; long family lists may use multiple SMS segments, which the provider bills accordingly.
- Selected provider: **Africa's Talking**, using its Nigeria transactional bind. Its published entry-level rates are NGN 5.80 (MTN), NGN 6.00 (Airtel), NGN 5.50 (Glo) and NGN 5.64 (T2/9mobile). These are below BulkSMSNigeria's published NGN 6.49 plus VAT on the listed networks. Africa's Talking documents DND delivery for solicited transactional messages, subject to approved transactional sender-ID whitelisting. Sender ID setup is free, but the telco approval process takes at least two weeks. Rates and coverage must be reconfirmed before production funding.
- Provider adapter and environment configuration are added. Required deployment secrets are AFRICASTALKING_USERNAME, AFRICASTALKING_API_KEY, and an approved AFRICASTALKING_SENDER_ID. No credentials have been added and no real SMS has been sent.
- **Still required before live delivery:** verified parent phone-number collection/synchronisation, consent/opt-out handling, sender-ID approval, wallet funding, a durable outbox worker, provider delivery-receipt webhook and retry/idempotency handling. The current attendance API creates one grouped outbox record per guardian per family transaction; it does not yet dispatch messages.


## READS SMS recipient controls and prepaid wallet milestone

- Parents/guardians verify their own Nigerian mobile number and grant separate arrival/departure consent for each linked child and school. Schools may enable or disable delivery only after that consent exists.
- An attendance transaction creates grouped outbox rows only for guardians selected by the school, whose active guardian-child-school link is still valid and whose notification consent is confirmed. Each guardian's message is scoped to the children they are authorised to access.
- Schools can configure an IANA timezone (default `Africa/Lagos`) for local arrival/departure timestamps. The SMS message builder supports an individual timestamp for each child in a grouped family message.
- SMS wallet price is NGN 8 per SMS segment. The school dashboard shows the unit balance and provides Paystack checkout for purchases (minimum 10 units). Units are credited only after server-side Paystack transaction verification confirms a successful NGN payment for the exact expected amount and reference.
- Wallet purchase intents and ledger entries are school-scoped. The SQL debit function uses a locked wallet row and an idempotent reference to prevent double debits; the attendance API does not create new outbox rows when the school's balance is zero.
- **Not yet live:** no production Paystack secret or Africa's Talking credentials/sender ID have been configured. A durable SMS dispatcher, segment-aware wallet debit/refund around provider acceptance, and provider delivery receipts/retries remain required before outgoing SMS is enabled. Parent phone ownership verification and consent are implemented in PR #33 but await CI review, migration and production provider setup.


## Durable prepaid SMS dispatch milestone (PR #30)

- Adds a protected internal dispatcher endpoint at `GET /api/v1/attendance/sms-dispatch`. It requires a bearer secret of at least 32 characters and refuses to claim work if Africa's Talking credentials or sender ID are missing.
- Adds database-backed `FOR UPDATE SKIP LOCKED` claims with three-minute leases, preventing overlapping scheduler runs from sending the same outbox row concurrently.
- The worker composes one family message from the exact attendance batch and each child's own event timestamp/timezone.
- It calculates GSM-7/UCS-2 segment units and atomically debits the school's wallet before making a provider request. Debits and refunds use attempt-specific idempotency references.
- Definitive provider rejections are refunded and retried with backoff up to three attempts. Ambiguous network/provider outcomes are marked `uncertain` and are not automatically resent, to avoid duplicate safeguarding notifications. Expired pre-submission leases are requeued; expired in-flight submissions become `uncertain`.
- A GitHub Actions schedule calls the dispatcher every five minutes. It requires repository secrets `SAGE_SMS_DISPATCH_URL` and `SAGE_SMS_DISPATCH_SECRET`; the API must also have the matching `SAGE_SMS_DISPATCH_SECRET` configured.
- **Not live until operational setup:** PR #30 must pass CI and be merged; Alembic migration `d4a7c9e2f601` must be applied through the protected production migration workflow; API deployment and secrets must be configured; Africa's Talking credentials and approved sender ID must be provisioned.
- Provider delivery receipts/webhook and parent phone ownership verification/consent remain outstanding. `sent` means provider accepted the request, not handset delivery confirmation.


## Parent-controlled SMS verification and consent (PR #33)

- Parents and guardians can select a linked school, verify their own Nigerian mobile number through a six-digit one-time code, and independently opt in to arrival and/or departure SMS.
- Verification codes are stored only as HMAC hashes using the configured READS signing secret, expire after five minutes, allow at most five attempts, and have a 60-second per-parent/per-school resend cooldown.
- A successful verification creates per-child, per-school, per-event consent records and synchronises only the parent's selected preferences into the existing school SMS recipient records.
- Parents can withdraw arrival or departure consent at any time. Withdrawal disables the corresponding recipient rows immediately, preventing future dispatch. Revoking a guardian-child school link also automatically withdraws that link's SMS consent and disables its recipients.
- Consent changes are written to an append-only audit table containing the event type, action and last four phone digits; the full phone number is not copied into the audit log.
- School administrators can see whether a parent has verified and consented, and can enable or disable an already-consented notification. They cannot enter a parent's phone number or assert consent on the parent's behalf.
- Parent self-service UI is available under **SMS Preferences** for guardian/parent accounts.
- OTP delivery requires the configured Africa's Talking transactional SMS credentials and approved sender ID, and consumes one unit from the school's prepaid SMS wallet. Definite provider rejections are refunded; ambiguous delivery outcomes remain charged to avoid free duplicate attempts. No production SMS has been sent as part of this build.
- Migration `e8b4c2d7a901` depends on the SMS dispatch migration `d4a7c9e2f601`; both remain unapplied in production.


## Printable READS identity cards (PR #34)

- Active student and staff cards can be printed by school administrators; each card is prepared on demand so QR artwork is not generated for the entire school roster.
- Parents, students and staff can print their own active digital card from My READS ID. The global parent family card remains one card for the parent across linked schools.
- Cards print at standard ID-1 dimensions (85.6 × 54 mm) and include the owner's name, READS User ID, card number, card category, school/family identity and expiry state.
- QR artwork is generated locally as SVG from the signed opaque card credential. The QR contains no personal information and is not sent to a third-party QR service.
- The initial print template uses READS styling and the school name. Per-school logo, colour, approved-field and reverse-side customisation remain the next card-design enhancement.


## School ID card branding (PR #35)

- Each school can set a printed display name, HTTPS logo URL, primary and accent colours, and visibility for the READS User ID, card number and expiry date.
- The full name, card category, school name and secure QR credential remain mandatory; schools cannot add sensitive personal fields such as addresses, phone numbers or dates of birth.
- Branding is tenant-scoped. School administrators can edit their own school's branding; card owners can read only the branding attached to their active school card or guardian-school relationship.
- The parent family card remains a global READS identity card and uses the standard READS appearance rather than belonging to one school.


## Parent-managed child collector authorisations (PR #37)

- Parents can request a temporary collector credential for one selected child at one linked school, using the collector's READS User ID.
- The parent chooses an expiry (maximum 30 days) and a limited number of handovers (1–20). Every request remains pending until the school approves it.
- The raw collector credential is displayed once. The parent can revoke a pending or active authorisation; lost credentials must be revoked and reissued.
- School staff verify the collector credential together with the child's READS User ID, then separately confirm the handover. Verification alone never releases a child.
- Each completed handover consumes one authorised use. Exhausted, expired, rejected or revoked credentials cannot be reused.
- Revoking the underlying guardian-child school link automatically revokes its pending and active collector authorisations.
- Parents can list only their own collector authorisations through a narrow security-definer function; credential hashes are never exposed to the parent API.


## Automatic student and permanent staff card issuance (PR #38)

- Active students automatically receive an individual school-scoped student card when their school account is created or assigned to a school.
- Teachers and institution administrators automatically receive individual school-scoped staff cards.
- The migration backfills existing active student, teacher and institution-administrator accounts that do not already have a card.
- Each eligible account is assigned a READS User ID if it does not already have one.
- If a user becomes inactive, changes school, or changes between student/staff/other roles, the old active card is revoked and audited. A new card is issued for a new eligible school/role only if no card already exists for that identity/school/category.
- Revoked cards are not silently reactivated or duplicated; replacement remains an explicit school-admin action.
- Parent family cards remain provisioned through the verified guardian sync flow.
