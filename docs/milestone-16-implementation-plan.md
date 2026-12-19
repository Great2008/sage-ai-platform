# Milestone 16 — Implementation foundation

## Product rules

- Teachers may create manually authored lessons or AI-generated drafts.
- Independent teachers own their lessons. Institutional teachers create institution-owned lessons.
- Institution Admins review only lessons owned by their own institution.
- SAGE Superadmins can review all lessons, including independent-teacher lessons.
- Institution-only publication requires Institution Admin approval.
- Platform-wide publication requires SAGE Superadmin approval. An Institution Admin cannot publish institutional material to the platform-wide library.
- A lesson version is immutable once published. Material edits create a new version and require review.
- Students can access only published versions and must pass the lesson's entitlement rule.
- Lesson progress is tied to the exact lesson version. A later version must not erase prior progress.
- Lesson completion is learning activity, not verified mastery evidence.

## Hybrid access

- `free`: available to authenticated students, subject to published status.
- `institution`: available only to students in the owning institution.
- `subscription`: requires a current per-user access grant. The grant model is a billing integration seam; this milestone does not implement payment processing.

## Review authority

| Content | Institution Admin | SAGE Superadmin |
| --- | --- | --- |
| Institution-only lesson belonging to own institution | Approve/reject/request changes | Approve/reject/request changes |
| Institution lesson requesting platform-wide publication | Cannot publish platform-wide | Approve/reject/request changes |
| Independent teacher lesson | No access | Approve/reject/request changes |
| Other institution's lesson | No access | Approve/reject/request changes |

An approval event is append-only and records reviewer identity, reviewer role, decision, notes and timestamp. Review endpoints must re-check active user status and institution scope in the backend; UI visibility is not an authorization control.

## First implementation slice

The initial schema introduces lesson ownership, versioned JSON content, immutable review events, version-specific learner progress and subscription/manual access grants. API and UI work should build on these models in subsequent slices. Existing learner and assessment records must not be deleted or rewritten.

## Study Planner follow-up

The current planner page already appends the API-confirmed create response and applies API-confirmed update/delete responses to local state. Reproduce the reported refresh-only issue with the live workflow before changing this code; avoid replacing working state management without a failing test or confirmed reproduction.


## First implementation slice now present in the feature branch

- SQLAlchemy models: `Lesson`, `LessonVersion`, `LessonReviewEvent`, `LessonProgress`, and `LessonAccessGrant`.
- Teacher authoring endpoints: create a manual draft, generate an AI draft, list managed lessons, create a new version and submit for review.
- Review endpoints: institution-scoped review queue and approve/reject/request-changes decision endpoint.
- Student endpoints: browse accessible published lessons, retrieve a published lesson, save version-specific progress and list saved progress.
- Frontend: Content Studio, scoped lesson review queue, live lesson library and lesson reader.
- Navigation: Content Studio for teachers/institution admins/Superadmins; lesson review for institution admins/Superadmins; assessment review remains Superadmin-only.

## Important implementation boundaries

- The API uses the configured Gemini model and stores AI output as a draft. It does not publish AI output.
- Institution Admin review is restricted to their institution and institution-scoped publication. Platform-wide publication requires a SAGE Superadmin.
- Published lesson versions are protected by a database trigger; subsequent edits require a new version.
- Student completion requires all lesson section keys to be marked complete. This remains activity only and never updates mastery.
- Subscription access is represented by lesson access grants. Payment processing and subscription lifecycle integration are not part of this slice.
- Study Planner create/update/delete already apply confirmed API responses to frontend state in the inspected main-branch page. The remaining refresh-only report needs a reproducible failing scenario before changing that code.


## Delivery checklist

- [x] Teacher-authored and AI-generated lesson drafts.
- [x] Draft editing creates a new immutable version rather than overwriting published content.
- [x] AI lesson activities are validated by the same server-side content rules as teacher-authored lessons.
- [x] Institution-scoped and platform-wide review authority is enforced in the API.
- [x] Student lesson access is publication- and entitlement-aware.
- [x] Student progress resumes against the exact published lesson version.
- [x] Examples, guided practice and comprehension checks render in the lesson reader.
- [x] Tutor handoff carries the active lesson section as bounded reference context.
- [x] Dashboard shows saved lesson progress and resume actions.
- [x] Study Planner local state reflects confirmed create, completion and delete responses; saving also navigates to the correct calendar week.
- [x] RLS integration workflow checks cross-learner lesson-progress isolation and prevents students from reading unpublished lesson drafts.

### Release caveats

- This PR does not apply production migrations or deploy either Vercel project.
- Before production migration work, reconcile the hosted `public.alembic_version` value with the repository's Alembic chain and inspect the actual hosted schema. Do not blindly stamp the revision.
- Subscription access grants are an integration seam; payment/billing automation is not part of this milestone.
- Live production verification of lesson creation, review, entitlement and learner progress remains a post-deployment acceptance step.
