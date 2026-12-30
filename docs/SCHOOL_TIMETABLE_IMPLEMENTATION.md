# READS School Timetable

## Current scope

The timetable foundation supports weekly schedules per class and academic session.

- A school administrator creates one active timetable for each class/session.
- Lesson periods are linked to existing class teacher/subject assignments.
- Each period records weekday, local school start/end time, optional room and optional lesson topic.
- PostgreSQL rejects overlapping periods for the same class, teacher or room.
- Period writes are serialized per school and academic session to prevent concurrent requests bypassing clash detection.
- Draft timetables can be edited by adding/removing periods and then published.
- Published timetables are visible to assigned teachers and students with an active class enrolment.
- Draft schedules are visible only to school administrators.
- Published schedules can be archived; an archived timetable can be replaced with a new timetable for the same class/session.

## Access control

- Timetable and slot tables have RLS enabled.
- Only institution administrators can create, edit, publish or archive timetables.
- Teachers can view published timetables for classes to which they have an active teaching assignment.
- Students can view published timetables only for their active enrolment.
- Teacher names are exposed to timetable viewers only when that teacher is assigned to the same published class timetable.
- Database policies enforce draft visibility; API checks are an additional layer.

## API

Under `/api/v1/institutions/academic`:

- `GET /timetables?academic_session_id=...`
- `POST /timetables`
- `GET /timetables/{timetable_id}`
- `POST /timetables/{timetable_id}/slots`
- `DELETE /timetable-slots/{slot_id}`
- `POST /timetables/{timetable_id}/publish`
- `POST /timetables/{timetable_id}/archive`

## Deliberate limits in this milestone

- Weekly recurring schedules use local school wall-clock time; no UTC conversion is performed for lesson periods.
- No room directory, substitute-teacher workflow, one-off calendar exceptions, holiday calendar or timetable export is included yet.
- Teacher availability and room availability are checked against existing active timetable records in the same academic session.
