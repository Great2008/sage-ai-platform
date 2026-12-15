
import os
import json
import uuid
import re
import tempfile
import shutil
from datetime import datetime, timezone


SAGE_STAGE_GROUPS = {
    "Primary": [f"Primary {i}" for i in range(1, 7)],
    "Junior Secondary": [
        "JSS 1", "JSS 2", "JSS 3", "BECE"
    ],
    "Senior Secondary": [
        "SS 1", "SS 2", "SS 3",
        "WAEC", "NECO", "NABTEB"
    ],
    "University Preparation": ["JAMB", "UTME"],
    "Undergraduate": [
        f"{i} Level" for i in range(100, 701, 100)
    ]
}


def sage_detect_level(student_stage):

    stage = str(student_stage).strip().upper()

    for level, stages in SAGE_STAGE_GROUPS.items():
        if stage in [s.upper() for s in stages]:
            return level

    raise ValueError("Unrecognised education stage: " + stage)


def sage_validate_student_profile(profile):

    if not isinstance(profile, dict):
        raise ValueError("Profile must be a dictionary.")

    name = str(profile.get("student_name", "")).strip()
    stage = str(profile.get("class_or_stage", "")).strip()

    if not name:
        raise ValueError("Student name is required.")

    if not stage:
        raise ValueError("Education stage is required.")

    level = sage_detect_level(stage)

    return {
        "student_name": name,
        "class_or_stage": stage,
        "education_level": level
    }


def sage_load_student_records(storage_path):

    if not os.path.exists(storage_path):
        return {}

    with open(storage_path, "r", encoding="utf-8") as f:
        records = json.load(f)

    if not isinstance(records, dict):
        raise ValueError("Invalid student records file.")

    return records


def sage_save_student_records(records, storage_path):

    os.makedirs(os.path.dirname(storage_path), exist_ok=True)

    temporary_path = storage_path + ".tmp"

    with open(temporary_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=4, ensure_ascii=False)

    os.replace(temporary_path, storage_path)

    return True


def sage_register_student(profile, storage_path):

    validated = sage_validate_student_profile(profile)

    records = sage_load_student_records(storage_path)

    student_id = str(
        profile.get("student_id") or
        "SAGE-STU-" + uuid.uuid4().hex[:12].upper()
    )

    if student_id in records:
        raise ValueError("Student ID already exists.")

    student = {
        "student_id": student_id,
        "student_name": validated["student_name"],
        "country": profile.get("country", "Nigeria"),
        "education_level": validated["education_level"],
        "class_or_stage": validated["class_or_stage"],
        "curriculum": profile.get(
            "curriculum", "Nigerian Curriculum"
        ),
        "learning_goal": profile.get("learning_goal", ""),
        "preferred_teaching_style": profile.get(
            "preferred_teaching_style", "Step-by-step"
        ),
        "registered_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": "active"
    }

    records[student_id] = student

    sage_save_student_records(records, storage_path)

    return student


def sage_get_student(student_id, storage_path):

    records = sage_load_student_records(storage_path)

    return records.get(student_id)


def sage_update_student(student_id, updates, storage_path):

    allowed_fields = {
        "student_name",
        "class_or_stage",
        "country",
        "curriculum",
        "learning_goal",
        "preferred_teaching_style",
        "status"
    }

    records = sage_load_student_records(storage_path)

    if student_id not in records:
        raise ValueError("Student not found.")

    for field, value in updates.items():
        if field not in allowed_fields:
            raise ValueError("Field cannot be updated: " + field)

        records[student_id][field] = value

    # Recalculate education level if stage changes.
    if "class_or_stage" in updates:
        records[student_id]["education_level"] = (
            sage_detect_level(updates["class_or_stage"])
        )

    records[student_id]["updated_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    sage_save_student_records(records, storage_path)

    return records[student_id]


def sage_list_students(storage_path):

    records = sage_load_student_records(storage_path)

    return list(records.values())


def sage_student_intelligence_self_test():

    test_dir = tempfile.mkdtemp()
    test_path = os.path.join(test_dir, "students.json")

    try:
        assert sage_detect_level("Primary 4") == "Primary"
        assert sage_detect_level("JSS 2") == "Junior Secondary"
        assert sage_detect_level("WAEC") == "Senior Secondary"
        assert sage_detect_level("JAMB") == "University Preparation"
        assert sage_detect_level("200 Level") == "Undergraduate"

        student = sage_register_student(
            {
                "student_name": "SAGE Test Student",
                "class_or_stage": "JSS 2"
            },
            test_path
        )

        assert student["education_level"] == "Junior Secondary"

        loaded = sage_get_student(
            student["student_id"], test_path
        )

        assert loaded["student_name"] == "SAGE Test Student"

        updated = sage_update_student(
            student["student_id"],
            {"class_or_stage": "JSS 3"},
            test_path
        )

        assert updated["education_level"] == "Junior Secondary"
        assert len(sage_list_students(test_path)) == 1

        return {
            "status": "PASSED",
            "tests": 8,
            "message": "Student Intelligence tests successful."
        }

    finally:
        shutil.rmtree(test_dir)
