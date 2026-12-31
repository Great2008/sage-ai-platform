"""Institution-scoped attendance register and reporting endpoints."""
from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import get_authenticated_db
from app.models.identity import Institution, User

router = APIRouter()


def _attendance_report_actor(db: Session) -> User:
    try:
        auth_id = UUID(str(db.info["sage_claims"]["sub"]))
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(401, "Authenticated identity unavailable.") from exc
    actor = db.query(User).filter(User.auth_user_id == auth_id).one_or_none()
    if not actor or not actor.is_active or actor.role not in ("institution_admin", "teacher") or not actor.institution_id:
        raise HTTPException(403, "Only authorised school staff can view attendance reports.")
    school = db.query(Institution).filter(Institution.id == actor.institution_id, Institution.is_active.is_(True)).one_or_none()
    if school is None:
        raise HTTPException(403, "Your school is inactive or unavailable.")
    return actor


def _local_day_bounds(day: date, timezone_name: str) -> tuple[datetime, datetime]:
    try:
        zone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise HTTPException(503, "The school's attendance timezone is invalid.") from exc
    start_local = datetime.combine(day, time.min, tzinfo=zone)
    end_local = datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone)
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)


@router.get("/attendance/reports")
def attendance_report(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    q: str = Query(default="", max_length=120),
    db: Session = Depends(get_authenticated_db),
):
    actor = _attendance_report_actor(db)
    timezone_name = db.execute(text("""
      SELECT timezone_name FROM public.reads_school_attendance_settings
      WHERE institution_id=:school
    """), {"school": actor.institution_id}).scalar() or "Africa/Lagos"
    try:
        ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise HTTPException(503, "The school's attendance timezone is invalid.") from exc

    today = datetime.now(ZoneInfo(timezone_name)).date()
    first_day = start_date or end_date or today
    last_day = end_date or first_day
    if last_day < first_day:
        raise HTTPException(422, "End date must be on or after start date.")
    if (last_day - first_day).days > 30:
        raise HTTPException(422, "Attendance reports are limited to 31 days at a time.")

    start_at, _ = _local_day_bounds(first_day, timezone_name)
    _, end_at = _local_day_bounds(last_day, timezone_name)
    term = q.strip()
    params = {"school": actor.institution_id, "start_at": start_at, "end_at": end_at,
              "term": term, "like": f"%{term}%"}

    totals = db.execute(text("""
      SELECT
        (SELECT count(*) FROM public.users u
         WHERE u.institution_id=:school AND u.role='student' AND u.is_active=true) AS total_students,
        count(*) FILTER (WHERE e.event_type='arrived') AS arrival_events,
        count(*) FILTER (WHERE e.event_type='departed') AS departure_events,
        count(DISTINCT e.student_auth_user_id) AS students_with_events
      FROM public.reads_student_attendance_events e
      WHERE e.institution_id=:school AND e.event_at>=:start_at AND e.event_at<:end_at
    """), params).mappings().one()

    students = db.execute(text("""
      WITH scoped_events AS (
        SELECT e.student_auth_user_id,e.event_type,e.event_at
        FROM public.reads_student_attendance_events e
        WHERE e.institution_id=:school AND e.event_at>=:start_at AND e.event_at<:end_at
      ), rollup AS (
        SELECT student_auth_user_id,
          count(*) FILTER (WHERE event_type='arrived') AS arrival_count,
          count(*) FILTER (WHERE event_type='departed') AS departure_count,
          max(event_at) AS last_event_at,
          (array_agg(event_type ORDER BY event_at DESC))[1] AS last_event_type
        FROM scoped_events GROUP BY student_auth_user_id
      )
      SELECT u.auth_user_id,u.full_name,u.email,
        coalesce(r.arrival_count,0) AS arrival_count,
        coalesce(r.departure_count,0) AS departure_count,
        r.last_event_at,r.last_event_type
      FROM public.users u
      LEFT JOIN rollup r ON r.student_auth_user_id=u.auth_user_id
      WHERE u.institution_id=:school AND u.role='student' AND u.is_active=true
        AND (:term='' OR u.full_name ILIKE :like OR u.email ILIKE :like)
      ORDER BY u.full_name
      LIMIT 1000
    """), params).mappings().all()

    events = db.execute(text("""
      SELECT e.id,e.student_auth_user_id,u.full_name,e.event_type,e.event_at,
        e.source,staff.full_name AS recorded_by_name
      FROM public.reads_student_attendance_events e
      JOIN public.users u ON u.auth_user_id=e.student_auth_user_id
      LEFT JOIN public.users staff ON staff.auth_user_id=e.recorded_by AND staff.institution_id=:school
      WHERE e.institution_id=:school AND e.event_at>=:start_at AND e.event_at<:end_at
        AND (:term='' OR u.full_name ILIKE :like OR u.email ILIKE :like)
      ORDER BY e.event_at DESC
      LIMIT 1000
    """), params).mappings().all()

    total_students = int(totals["total_students"] or 0)
    with_events = int(totals["students_with_events"] or 0)
    return {
      "timezone_name": timezone_name,
      "start_date": first_day.isoformat(),
      "end_date": last_day.isoformat(),
      "summary": {
        "total_students": total_students,
        "students_with_events": with_events,
        "students_without_events": max(0, total_students - with_events),
        "arrival_events": int(totals["arrival_events"] or 0),
        "departure_events": int(totals["departure_events"] or 0),
      },
      "students": [{
        "auth_user_id": str(row["auth_user_id"]),
        "full_name": row["full_name"], "email": row["email"],
        "arrival_count": int(row["arrival_count"]),
        "departure_count": int(row["departure_count"]),
        "last_event_at": row["last_event_at"].isoformat() if row["last_event_at"] else None,
        "last_event_type": row["last_event_type"],
      } for row in students],
      "events": [{
        "id": str(row["id"]), "student_auth_user_id": str(row["student_auth_user_id"]),
        "student_name": row["full_name"], "event_type": row["event_type"],
        "event_at": row["event_at"].isoformat(), "source": row["source"],
        "recorded_by_name": row["recorded_by_name"],
      } for row in events],
      "events_truncated": len(events) == 1000,
    }
