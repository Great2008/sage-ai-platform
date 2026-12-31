# School-customisable report cards

Schools configure a default report-card template per institution. Configuration includes school identity and branding, colour, grade thresholds and remarks, optional subject weights, optional attendance/class-position/comment/behaviour/skills sections, next-term visibility and school-defined custom fields.

Institution administrators can save the template, generate draft report-card snapshots for an active class and academic session with an explicit term name and date range, review the class batch and publish it. Only assessments whose due dates fall inside the selected term range contribute. Published snapshots are immutable through regeneration. Students can retrieve only their own published report cards.

Initial academic calculations use the mean of each learner's best submitted scores for published/closed class assessments in the selected class, academic session and term date range. The overall average uses configured subject weights; subjects without an explicit weight default to 1.0. Subjects without submitted assessments are omitted; an overall grade is shown only when at least one subject has a score. Assessment scores remain separate from verified learner mastery.

Attendance and qualitative sections can be enabled in the template, but are currently reserved in the snapshot for staff completion in a later milestone; this release does not fabricate those values. Parent/guardian access, PDF printing and staff entry for attendance, behaviour, skills and comments are follow-up milestones.
