import type { InstitutionLearningReport } from "@/lib/institution-reports";

function csvCell(value: string | number | null): string {
  let text = value == null ? "" : String(value);
  // Prevent spreadsheet formula execution when a label begins with a formula marker.
  if (/^[=+@\\-\\t\\r]/.test(text)) text = `'${text}`;
  return `"${text.replace(/"/g, '""')}"`;
}

export function institutionReportToCsv(report: InstitutionLearningReport): string {
  const rows: Array<Array<string | number | null>> = [
    ["Class", "Grade level", "Section", "Active students", "Assigned teachers", "Lesson activities", "Completed activities", "Active learners"],
    ...report.classes.map((item) => [
      item.class_name,
      item.grade_level,
      item.section,
      item.active_students,
      item.assigned_teachers,
      item.lesson_activities,
      item.completed_activities,
      item.active_learners,
    ]),
    [],
    ["Institution totals", "", "", report.totals.active_students, report.totals.assigned_teachers, report.totals.lesson_activities, report.totals.completed_activities, report.totals.active_learners],
    ["Report note", report.note],
  ];
  return "\\uFEFF" + rows.map((row) => row.map(csvCell).join(",")).join("\\r\\n");
}
