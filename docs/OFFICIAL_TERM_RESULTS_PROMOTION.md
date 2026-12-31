# Official school term results and student promotion

This milestone adds a separate official-results register for school-managed roster records (school_students). It does not convert KNOVA practice/class-assessment scores into official term results.

## Term results
- Staff save per-student, per-subject scores as drafts for a class, academic session and term.
- Scores must be non-negative and cannot exceed the supplied maximum score.
- A student must be active and belong to the selected class and school.
- Teachers can enter only subjects assigned to them; school administrators can manage all subjects.
- Published results are immutable through the draft endpoint. Only school administrators can publish.
- Result listing is school/class/session/term scoped; teachers see only their assigned subjects.

## Promotion
- Only school administrators can promote students.
- A promotion moves active school-roster records to a class in an active academic session in the same school.
- Each promotion writes an immutable history record with source and destination class/session, reason, actor and timestamp.
- Promotion history is available to school administrators.

## Scope and limitations
- This initial register covers school_students, the school-managed roster. It does not yet automatically include students who exist only as SAGE user enrolments without a school-roster record.
- It does not yet automatically feed official scores into the report-card snapshot or KNOVA guardian view; that integration is a subsequent step.
- No migration is applied to production and no deployment is performed by this change.
