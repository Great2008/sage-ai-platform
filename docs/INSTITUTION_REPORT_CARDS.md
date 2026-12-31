# School-customisable report cards

Schools configure a default report-card template per institution. Configuration includes school identity and branding, colour, grade thresholds and remarks, optional subject weights, optional attendance/class-position/comment/behaviour/skills sections, next-term visibility and school-defined custom fields.

Institution administrators can save the template, generate draft report-card snapshots for an active class and academic session with an explicit term name and date range, review the class batch and publish it. Only assessments whose due dates fall inside the selected term range contribute. Published snapshots are immutable through regeneration. Students can retrieve only their own published report cards.

Initial academic calculations use the mean of each learner's best submitted scores for published/closed class assessments in the selected class, academic session and term date range. The overall average uses configured subject weights; subjects without an explicit weight default to 1.0. Subjects without submitted assessments are omitted; an overall grade is shown only when at least one subject has a score. Assessment scores remain separate from verified learner mastery.

Authorised teachers can complete draft report details for classes to which they are actively assigned. Institution administrators can complete all fields, including principal comments and next-term dates. Attendance, class position, behaviour, skills and school-defined custom fields are staff-entered values; READS does not invent missing data. Staff can print published report cards or use the browser's Save as PDF option.

Institution administrators can withhold an individual draft or published result. A reason of at least 10 characters is mandatory. Withheld records are hidden from the learner's published-report endpoint. The record stores the current withholding state and the database records each withholding and release action, reason, actor and timestamp in a tenant-scoped audit history. Only an institution administrator can withhold or release a result. Releasing restores the record's previous state: a previously published result becomes visible again, while a previously draft result remains hidden.

Parent/guardian report-card access remains a follow-up milestone. Class assessment scores remain separate from verified learner mastery.


## Parent and guardian access

Authenticated guardian accounts can retrieve published report cards for their actively linked children through `GET /api/v1/institution-report-cards/family`.

- Access is based on the verified `reads_guardian_school_access` relationship and the matching active KNOVA school link.
- The database function returns published snapshots only. Draft and withheld reports are never returned, and internal withholding reasons or audit history remain staff-only.
- A revoked guardian relationship or revoked school link immediately removes report-card access; the guardian cannot select an arbitrary child or report-card identifier.
- The guardian account must remain active and have the `guardian` role in the central SAGE identity record.
- KNOVA's Parent & Guardian Portal displays these snapshots and supports browser print / Save as PDF. KNOVA synchronises the current guardian and school links before each report-card request; report cards are not exposed through a separate unsynchronised SAGE guardian page.

The guardian query is a narrowly scoped, non-public database function. Execute permission is restricted to the SAGE application role; the underlying report-card table remains unavailable for direct guardian reads.
