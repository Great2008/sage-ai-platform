# School attendance register and reports

The attendance reporting page is available to institution administrators and teachers at `/admin/attendance/reports`.

## Included

- Filter a report by a school-local date range of up to 31 days.
- Search active linked student accounts by name or email.
- View per-student arrival and departure event totals and the latest recorded event.
- Review the latest 1,000 event records, including the event source and recording staff member where available.
- Export the per-student register as CSV. Spreadsheet formula-like values are escaped before export.
- Convert date boundaries using the school's configured IANA timezone. Day boundaries are calculated independently, including daylight-saving transitions.

## Access and data handling

- The API derives the school from the authenticated, active SAGE staff account. No client-supplied institution identifier is accepted.
- Reports are limited to the actor's active institution and the existing attendance event table.
- Staff names are joined only within the same institution.
- No new tables or production migrations are required.

## Scope limitation

The current attendance event system records events for active student accounts linked to the school's SAGE identity directory. School-only roster entries that have not yet been linked to a SAGE/KNOVA account are not included in these reports and cannot yet be recorded through the existing arrival/departure event endpoint. The report does not infer attendance from class enrolment, timetable data or card issuance. A missing event means no event was recorded in the selected range, not proof of absence.

## Validation

Unit tests cover school-local UTC date conversion, daylight-saving day lengths and invalid timezone rejection. Full backend, frontend and PostgreSQL/RLS checks run in CI.
