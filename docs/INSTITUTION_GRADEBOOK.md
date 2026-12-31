# Institution Gradebook

The school gradebook is available to institution administrators and teachers from the Gradebook navigation item.

## Included data

- Published and closed class assessments only.
- Active student enrolments and active student accounts in the owning institution.
- One row per learner and assessment, showing the learner's best score, number of attempts, due date and latest submission.
- Optional class and subject filters.
- CSV export from the gradebook page.

## Access boundaries

- Institution administrators see gradebook rows for their institution.
- Teachers see only assessments attached to their active teaching assignments.
- Every query is scoped to the authenticated user's institution and joins enrolments to active student accounts in that same institution.
- Student answer payloads, correct-answer keys and explanations are not returned by the gradebook endpoint.
- Unsubmitted work is represented by an empty score and zero attempts; it is not interpreted as a zero mark.

## Academic governance

These scores are class-assessment outcomes only. They do not create, update or imply verified learner mastery. Existing SAGE academic review and mastery evidence workflows remain separate.

## Limits

The endpoint returns at most 10,000 learner-assessment rows and marks the response as truncated at that limit. Users should narrow the class or subject filters when the result is truncated.

No new database tables or migrations are introduced. This feature builds on the institution assessment tables and policies from the preceding assessment milestone.
