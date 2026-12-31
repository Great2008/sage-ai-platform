# SAGE + KNOVA launch-readiness and staging runbook

Status: **pre-staging; not production approval**. This document records the release order and the evidence required before a school pilot. No production credentials or student data belong in this document.

## 1. Change and migration order

The current feature stack is intentionally sequential:

1. Official term-result promotion migration `a6d9c2e5f801` (the prerequisite already present on the guardian-results feature base).
2. Guardian official term-results migration `b7e2c9a5d103` (depends on `a6d9c2e5f801`).
3. School finance migration `c8f3a1d7e205` (depends on `b7e2c9a5d103`).
4. School staff assignment operations (no new migration in this milestone).
5. Guardian official-results RLS coverage (test-only; no schema change).

Do not cherry-pick these migrations out of order. Before staging, check the full target branch—not an isolated feature branch—with:

- `python -m alembic -c alembic.ini heads` — exactly one intended head.
- `python -m alembic -c alembic.ini history` — verify the chain and all parent revisions.
- Restore a recent, access-controlled staging database backup and run `python -m alembic -c alembic.ini upgrade head` against staging.
- Verify the deployed revision using `alembic_version`; retain the migration log and backup/restore reference.

The older SAGE integration branch with known multiple Alembic heads is not part of this linear sequence. Do not combine it into this migration rollout until its independent migration history is resolved and tested.

## 2. Cross-system configuration

Configure secrets independently in the staging secret stores; never paste values into Git, logs, tickets, or this checklist.

- SAGE API: `SAGE_INTEGRATION_SECRET` (at least 32 characters); `SUPABASE_URL`; `SUPABASE_SECRET_KEY`; and the configured central-auth service credentials.
- KNOVA API: `SAGE_INTEGRATION_URL` pointing to the SAGE staging API; `INTEGRATION_SECRET` set to the exact same secret value as SAGE; `IDENTITY_SUPABASE_URL` and its publishable key for the central identity issuer.
- Confirm both applications use the same canonical staging SAGE API origin and the secret is rotated as a coordinated change.
- Confirm SAGE's integration endpoint is reachable only over TLS and is not exposed through browser code.

The signed request contract is HMAC-SHA256 over `timestamp.action.body`, with compact JSON body serialization and a five-minute clock-skew limit. KNOVA's guardian report-card call uses action `knova.guardian.report-cards.list` and path `/guardian-report-cards`. Keep action, exact bytes, and secret aligned on both sides. Confirm system clocks are synchronized.

## 3. Guardian-results security acceptance

Use synthetic staging accounts and records only.

- [ ] A verified guardian with one active KNOVA child-school link sees only that child's published report cards and published official term-result snapshots.
- [ ] Draft, withheld, unrelated-school, and unlinked-child results are absent.
- [ ] Withheld reasons remain internal to SAGE and are not exposed through the guardian response.
- [ ] Revoking the KNOVA school link immediately removes report-card and official-result access on the next request.
- [ ] A guardian cannot call the SAGE endpoint without a valid signature, with a stale timestamp, or with a changed body/action.
- [ ] A mismatched central user ID/email, unverified central email, or inactive guardian is rejected.
- [ ] SAGE integration failure or guardian-link synchronization failure fails closed; KNOVA does not display stale cached results.
- [ ] Direct table access remains denied to public API roles; the guardian-scoped database functions enforce active identity and school-link scope.
- [ ] Verify audit logs contain request outcome and correlation metadata but no secret, signature, full student result, or unnecessary PII.

The guardian endpoint currently combines published report cards and official term-result snapshots into the `report_cards` response collection. The client must render the snapshot's display metadata and `official_result` marker correctly; do not infer mastery or academic promotion from this record.

## 4. Finance and school operations acceptance

- [ ] Confirm fee schedules are scoped to the owning school, class, session and term.
- [ ] Confirm invoice and receipt ownership cannot cross school boundaries.
- [ ] Confirm receipt records are immutable and partial/full balances reconcile against synthetic payments.
- [ ] Confirm the user interface states that payments are recorded after school confirmation; this milestone does not process bank/card/wallet transactions.
- [ ] Confirm only institution administrators can deactivate teacher assignments and historical academic records remain intact.
- [ ] Verify staff, teacher and learner access with separate least-privilege test accounts.

## 5. Staging end-to-end sequence

Run in this order and record date, build SHA, test account IDs (synthetic only), result, and evidence URL:

1. Deploy SAGE API and KNOVA API to isolated staging only after migration checks and backup verification.
2. Verify health checks, TLS, CORS, authentication, central identity lookup and integration-secret configuration.
3. Create a synthetic school, admin, teacher, learner, guardian and active school link.
4. Publish a report card and official term result; separately create a draft and a withheld result.
5. Sign in as guardian in KNOVA and verify only the two published records are returned and rendered.
6. Revoke the school link in KNOVA; repeat the request and confirm both result types disappear.
7. Exercise invalid signature, stale timestamp, mismatched identity and SAGE-unavailable paths.
8. Exercise finance and staff assignment flows using synthetic data.
9. Capture API logs, browser evidence, database policy test output and migration revision. Remove synthetic data using the approved staging cleanup process.

## 6. Pilot go/no-go gates

A school pilot is **NO-GO** until all are true:

- All required PRs are reviewed and merged in dependency order by an authorised maintainer.
- The final target branch has one valid Alembic head and a successful staging upgrade/restore rehearsal.
- SAGE and KNOVA staging builds are deployed from recorded SHAs and pass the end-to-end sequence above.
- Security acceptance tests pass, including link revocation and fail-closed behaviour.
- School staff training, support contact, incident escalation, data-processing responsibilities and guardian communications are approved.
- School-specific report-card configuration and withholding procedures are demonstrated.
- SMS, payments and other external providers are not represented as live unless credentials, delivery/settlement evidence and operational ownership have separately been verified.

## 7. Current known boundaries

- Automated repository quality checks and disposable PostgreSQL RLS tests have passed for the reviewed changes; this is not proof of a deployed cross-system end-to-end test.
- No staging or production deployment is performed by this change.
- Fee payments are receipt records, not payment processing.
- Live SMS delivery is not established by these milestones.
- Do not use real student data in staging unless the organisation has explicitly approved the environment and safeguards.
