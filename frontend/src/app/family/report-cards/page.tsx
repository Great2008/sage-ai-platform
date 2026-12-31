"use client";

import { useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import { getAuthenticatedProfile, sageApiFetch } from "@/lib/api";

type SubjectResult = { subject: string; average_score: number; grade: string; remark: string };
type ReportSnapshot = {
  school_name: string | null; school_address: string | null; logo_url: string | null;
  primary_colour: string; learner_name: string; class_name: string;
  academic_session: string; term: string; subjects: SubjectResult[];
  overall_average: number | null; overall_grade: { grade: string; remark: string } | null;
  attendance?: string | null; class_position?: string | null; teacher_comment?: string | null;
  principal_comment?: string | null; next_term_begins?: string | null;
  behaviour?: Record<string, string>; skills?: Record<string, string>;
  custom_fields?: Record<string, string>; display?: Record<string, boolean>;
};
type FamilyReport = { id: string; snapshot: ReportSnapshot; published_at: string | null };

export default function FamilyReportCardsPage() {
  const [reports, setReports] = useState<FamilyReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const profile = await getAuthenticatedProfile();
        if (profile.role !== "guardian") throw new Error("This page is available to parent and guardian accounts.");
        const data = await sageApiFetch<{ report_cards: FamilyReport[] }>("/api/v1/institution-report-cards/family");
        if (active) setReports(data.report_cards);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Could not load family report cards.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, []);

  return (
    <AppShell title="Family Report Cards">
      <main className="family-report-print" style={{ maxWidth: 960, margin: "0 auto", padding: "16px 0 48px" }}>
        <style jsx global>{`
          @media print {
            @page { size: A4; margin: 14mm; }
            body * { visibility: hidden !important; }
            .family-report-print, .family-report-print * { visibility: visible !important; }
            .family-report-print { position: absolute !important; left: 0; top: 0; width: 100% !important; max-width: none !important; padding: 0 !important; }
            .no-print { display: none !important; }
            .family-report-print article { break-inside: avoid; box-shadow: none !important; margin-bottom: 8mm !important; }
          }
        `}</style>
        <header style={{ marginBottom: 22 }}>
          <p style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>FAMILY SCHOOL RECORDS</p>
          <h1 style={{ color: "#2b2035", fontSize: 29, margin: "7px 0" }}>Children's report cards</h1>
          <p style={{ color: "#6b6472", lineHeight: 1.6 }}>Published academic reports for children actively linked to your family account.</p>
          <button className="no-print" type="button" onClick={() => window.print()} disabled={reports.length === 0}
            style={{ border: 0, borderRadius: 9, padding: "10px 14px", background: "#4b267d", color: "#fff", fontWeight: 700, cursor: "pointer" }}>
            Print / Save as PDF
          </button>
        </header>
        {error && <p role="alert" style={{ background: "#fff0f0", color: "#a23b3b", padding: 12, borderRadius: 9 }}>{error}</p>}
        {loading ? <p>Loading family report cards…</p> : reports.length === 0 ? (
          <section style={{ background: "#f8f5fb", borderRadius: 12, padding: 20, color: "#62586d" }}>
            <strong>No published report cards are available yet.</strong>
            <p style={{ marginBottom: 0 }}>When your child's school publishes a report, it will appear here. Contact the school if you expected a report.</p>
          </section>
        ) : reports.map((report) => {
          const card = report.snapshot;
          const colour = card.primary_colour || "#4b267d";
          return (
            <article key={report.id} style={{ background: "#fff", border: "1px solid #e8e1ef", borderTop: "5px solid " + colour, borderRadius: 14, padding: 22, marginBottom: 18 }}>
              <header style={{ display: "flex", justifyContent: "space-between", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
                <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
                  {card.logo_url && <img src={card.logo_url} alt="" style={{ width: 56, height: 56, objectFit: "contain" }} />}
                  <div><h2 style={{ color: colour, margin: "0 0 4px" }}>{card.school_name || "School Report Card"}</h2><p style={{ margin: 0, color: "#6b6472", fontSize: 12 }}>{card.school_address}</p></div>
                </div>
                <span style={{ fontSize: 12, color: "#176b40", fontWeight: 800 }}>PUBLISHED</span>
              </header>
              <h3 style={{ color: "#30243b", marginBottom: 5 }}>{card.learner_name}</h3>
              <p style={{ color: "#6b6472", fontSize: 13, marginTop: 0 }}>{card.class_name} · {card.term} · {card.academic_session}</p>
              <div style={{ overflowX: "auto" }}>
                <table style={{ width: "100%", borderCollapse: "collapse", textAlign: "left", minWidth: 440 }}>
                  <thead><tr>{["Subject", "Average", "Grade", "Remark"].map(label => <th key={label} style={{ padding: 9, borderBottom: "1px solid #e8e1ef", color: "#6b6472", fontSize: 12 }}>{label}</th>)}</tr></thead>
                  <tbody>{card.subjects.map(item => <tr key={item.subject}>
                    <td style={{ padding: 9, borderBottom: "1px solid #f0edf3", fontWeight: 700 }}>{item.subject}</td>
                    <td style={{ padding: 9, borderBottom: "1px solid #f0edf3" }}>{item.average_score.toFixed(1)}%</td>
                    <td style={{ padding: 9, borderBottom: "1px solid #f0edf3", fontWeight: 800, color: colour }}>{item.grade}</td>
                    <td style={{ padding: 9, borderBottom: "1px solid #f0edf3" }}>{item.remark}</td>
                  </tr>)}</tbody>
                </table>
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", background: "#f8f5fb", padding: 14, borderRadius: 10, marginTop: 14 }}>
                <strong style={{ color: "#30243b" }}>Overall average</strong>
                <strong style={{ color: colour, fontSize: 20 }}>{card.overall_average === null ? "—" : card.overall_average.toFixed(1) + "%"}{card.overall_grade ? " · " + card.overall_grade.grade : ""}</strong>
              </div>
              {card.display?.show_attendance && card.attendance && <p><strong>Attendance:</strong> {card.attendance}</p>}
              {card.display?.show_class_position && card.class_position && <p><strong>Class position:</strong> {card.class_position}</p>}
              {card.display?.show_teacher_comment && card.teacher_comment && <p><strong>Class teacher's comment:</strong> {card.teacher_comment}</p>}
              {card.display?.show_principal_comment && card.principal_comment && <p><strong>Principal's comment:</strong> {card.principal_comment}</p>}
              {card.display?.show_behaviour && card.behaviour && Object.keys(card.behaviour).length > 0 && <section><h4>Behaviour and conduct</h4>{Object.entries(card.behaviour).map(([key, value]) => <p key={key}><strong>{key}:</strong> {value}</p>)}</section>}
              {card.display?.show_skills && card.skills && Object.keys(card.skills).length > 0 && <section><h4>Skills and development</h4>{Object.entries(card.skills).map(([key, value]) => <p key={key}><strong>{key}:</strong> {value}</p>)}</section>}
              {card.custom_fields && Object.entries(card.custom_fields).filter(([, value]) => value).map(([key, value]) => <p key={key}><strong>{key}:</strong> {value}</p>)}
              {card.display?.show_next_term_begins && card.next_term_begins && <p><strong>Next term begins:</strong> {card.next_term_begins}</p>}
              <p style={{ fontSize: 11, color: "#817889", marginBottom: 0 }}>Published {report.published_at ? new Date(report.published_at).toLocaleDateString() : ""}. Academic assessment results are separate from verified learning mastery.</p>
            </article>
          );
        })}
      </main>
    </AppShell>
  );
}
