from fastapi import APIRouter
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.tutor import router as tutor_router
from app.api.v1.endpoints.student_profile import router as student_profile_router
from app.api.v1.endpoints.assessments import router as assessments_router
from app.api.v1.endpoints.learner_summary import router as learner_summary_router
from app.api.v1.endpoints.planner import router as planner_router
from app.api.v1.endpoints.lessons import router as lessons_router
from app.api.v1.endpoints.institutions import router as institutions_router
from app.api.v1.endpoints.institution_academics import router as institution_academics_router
from app.api.v1.endpoints.integration import router as integration_router
from app.api.v1.endpoints.school_roster import router as school_roster_router
from app.api.v1.endpoints.identity_cards import router as identity_cards_router
from app.api.v1.endpoints.attendance import router as attendance_router
from app.api.v1.endpoints.attendance_reports import router as attendance_reports_router
from app.api.v1.endpoints.timetables import router as timetables_router
from app.api.v1.endpoints.parent_collectors import router as parent_collectors_router
from app.api.v1.endpoints.class_lessons import router as class_lessons_router
from app.api.v1.endpoints.notifications import router as notifications_router
from app.api.v1.endpoints.parent_sms import router as parent_sms_router
from app.api.v1.endpoints.sms_dispatch import router as sms_dispatch_router
from app.api.v1.endpoints.institution_assessments import router as institution_assessments_router
from app.api.v1.endpoints.institution_report_cards import router as institution_report_cards_router
from app.api.v1.endpoints.institution_term_results import router as institution_term_results_router
from app.api.v1.endpoints.institution_finance import router as institution_finance_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["authentication"])
api_router.include_router(tutor_router, prefix="/tutor", tags=["AI tutor"])
api_router.include_router(student_profile_router, prefix="/student-profile", tags=["student profile"])
api_router.include_router(assessments_router, prefix="/assessments", tags=["assessments"])
api_router.include_router(learner_summary_router, prefix="/learner", tags=["learner dashboard"])
api_router.include_router(planner_router, prefix="/planner", tags=["study planner"])
api_router.include_router(lessons_router, prefix="/lessons", tags=["structured lessons"])
api_router.include_router(institutions_router, prefix="/institutions", tags=["institution administration"])
api_router.include_router(institution_academics_router, prefix="/institutions/academic", tags=["institution academic organisation"])
api_router.include_router(integration_router, prefix="/integration", tags=["integration"], include_in_schema=False)
api_router.include_router(school_roster_router, prefix="/institutions/academic", tags=["school roster"])
api_router.include_router(identity_cards_router, tags=["READS identity and ID cards"])
api_router.include_router(attendance_router, tags=["Student attendance"])
api_router.include_router(attendance_reports_router, tags=["Attendance reports"])
api_router.include_router(timetables_router, prefix="/institutions/academic", tags=["School timetables"])
api_router.include_router(parent_collectors_router, tags=["Parent collector management"])
api_router.include_router(class_lessons_router, prefix="/institutions/academic", tags=["Class lesson assignments"])
api_router.include_router(notifications_router, prefix="/notifications", tags=["User notifications"])
api_router.include_router(parent_sms_router, prefix="/parent/sms", tags=["Parent SMS consent"])
api_router.include_router(sms_dispatch_router, prefix="/internal/sms", tags=["Internal SMS dispatch"], include_in_schema=False)
api_router.include_router(institution_assessments_router, prefix="/institution-assessments", tags=["Institution assessments"])
api_router.include_router(institution_report_cards_router, prefix="/institution-report-cards", tags=["Institution report cards"])
api_router.include_router(institution_term_results_router, prefix="/institution-academics", tags=["Official term results and promotion"])

api_router.include_router(institution_finance_router, prefix="/institution-finance", tags=["Institution finance"])
