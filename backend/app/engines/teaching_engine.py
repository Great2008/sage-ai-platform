
import json

def sage_teach(
    topic,
    student_id=None,
    education_level=None,
    teaching_style="Step-by-step",
    learning_goal="Understand the topic"
):
    """
    Generates a structured, curriculum-aware lesson.
    """

    if not str(topic).strip():
        raise ValueError("A lesson topic is required.")

    if student_id:
        student = sage_get_student(
            student_id,
            SAGE_STUDENT_RECORDS_PATH
        )

        if not student:
            raise ValueError("Student not found.")

        education_level = student["class_or_stage"]
        teaching_style = student["preferred_teaching_style"]
        learning_goal = student["learning_goal"] or learning_goal

    if not education_level:
        raise ValueError(
            "Provide an education level or registered student ID."
        )

    if education_level not in [
        stage
        for stages in SAGE_STAGE_GROUPS.values()
        for stage in stages
    ]:
        raise ValueError("Unrecognised student education stage.")

    retrieval = sage_retrieve(
        question=topic,
        education_level=(
            "Primary" if education_level.startswith("Primary")
            else "Junior Secondary"
            if education_level.startswith("JSS")
            or education_level == "BECE"
            else "Senior Secondary"
            if education_level.startswith("SS")
            or education_level in ["WAEC", "NECO", "NABTEB"]
            else None
        ),
        n_results=3
    )

    documents = retrieval["documents"][0]
    metadatas = retrieval["metadatas"][0]

    context = []
    sources = []

    for document, metadata in zip(documents, metadatas):
        source = (
            f"{metadata.get('title', 'Unknown source')}, "
            f"Page {metadata.get('page', 'Unknown')}, "
            f"Section: {metadata.get('section', 'Unknown')}"
        )

        context.append(
            f"SOURCE: {source}\nCONTENT: {document}"
        )

        sources.append(source)

    verified_material = (
        "\n\n".join(context)
        if context
        else "No verified source material was retrieved."
    )

    prompt = f"""
You are SAGE, an intelligent educational teacher.

LESSON TOPIC: {topic}
STUDENT LEVEL: {education_level}
TEACHING STYLE: {teaching_style}
LEARNING GOAL: {learning_goal}

VERIFIED EDUCATIONAL MATERIAL:
{verified_material}

TEACHING REQUIREMENTS:

1. Explain the topic at the student's educational level.
2. Introduce the topic with a clear definition.
3. Teach progressively, from simple to complex.
4. Break difficult concepts into understandable steps.
5. Use Nigerian examples where appropriate.
6. Include practical applications.
7. Explain important terminology.
8. Include three questions to test understanding.
9. Provide suggested answers separately.
10. Do not invent curriculum requirements or citations.

SOURCE RULES:

- Distinguish verified source information from supplementary explanations.
- Cite sources only when actually supported by retrieved material.
- If no verified material was retrieved, disclose this clearly.
- Never pretend general knowledge came from an official curriculum.

Return the lesson using these headings:

LESSON OBJECTIVE
INTRODUCTION
MAIN LESSON
STEP-BY-STEP EXPLANATION
PRACTICAL EXAMPLES
KEY POINTS
UNDERSTANDING CHECK
SUGGESTED ANSWERS
SOURCES AND LIMITATIONS
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    return {
        "topic": topic,
        "student_level": education_level,
        "lesson": response.text,
        "sources": sources,
        "verified_sources_found": len(sources)
    }


def sage_explain_differently(
    topic,
    original_explanation,
    education_level,
    difficulty="simpler"
):
    """
    Re-explains a concept using a different teaching approach.
    """

    prompt = f"""
You are SAGE, a patient educational teacher.

TOPIC: {topic}
STUDENT LEVEL: {education_level}
REQUESTED APPROACH: {difficulty}

PREVIOUS EXPLANATION:
{original_explanation}

Explain the same concept differently.

Use:
- Simpler language where appropriate.
- New examples.
- Smaller learning steps.
- Nigerian everyday experiences where useful.

Do not change the underlying academic facts.
End with one short question to check understanding.
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    return response.text


def sage_check_understanding(
    topic,
    student_answer,
    lesson_context,
    education_level
):
    """
    Provides formative feedback, not a formal examination score.
    """

    prompt = f"""
You are SAGE, an educational tutor.

TOPIC: {topic}
STUDENT LEVEL: {education_level}

LESSON:
{lesson_context}

STUDENT ANSWER:
{student_answer}

Evaluate the student's understanding.

Return:
1. What the student understood correctly.
2. What needs correction.
3. A clear explanation of any mistake.
4. One follow-up question.

Be encouraging and accurate.
Do not invent a numerical examination score.
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    return response.text
