# School Operations: staff assignments, rosters and attendance

## Staff access and class responsibility

- Institution membership and account roles are provisioned through the existing institution identity workflow.
- School administrators can list active teachers and assign them to a class and subject.
- Teachers can view only classes and assignments they are authorised to teach.
- School administrators can deactivate an active teacher assignment.
- Deactivation affects future class access; historical assessment and result records are retained and are not reassigned or deleted.
- Only institution administrators can create or revoke teaching assignments. Teachers cannot grant themselves additional classes or subjects.

## Student records

- The school roster remains the authoritative school-managed directory for admission numbers, names, class placement, guardian contact details and active/left status.
- Student records can be added, edited, searched, imported in bounded batches and matched to KNOVA link requests through the existing Students workspace.
- Teachers do not receive guardian contact details through the roster list.
- School roster students and SAGE-linked student accounts remain distinct identity records. Features that require a linked SAGE identity (for example current attendance events and some learner-facing services) must not be described as covering every roster-only student.

## Attendance and parent communications

- Staff can record arrivals and departures, including family-grouped events and verified READS ID-card scans where the school has enabled that service.
- School administrators control the school timezone and arrival/departure parent SMS preferences.
- Parent recipient records are consent-gated, and SMS delivery uses the prepaid school wallet.
- SMS provider delivery remains dependent on the school's configured provider credentials and delivery receipts. The application scaffold and wallet are not proof that live SMS delivery is active.
- In-app learning reminders remain separate from parent attendance SMS.

## Security boundaries

- Staff role and active status are checked server-side on every action.
- Assignment operations are scoped to the actor's institution and class.
- Assignment revocation is a soft deactivation; it does not erase the audit/history of academic work.
- School administrators retain access to the school-managed roster; teachers receive only their permitted academic views.
