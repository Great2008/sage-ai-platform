"use client";

import { useEffect, useState } from "react";
import AppShell from "@/components/layout/AppShell";
import {
  getAcademicReviewQueue,
  reviewLearningAssessment,
  type AcademicReviewAttempt,
  type AcademicReviewDecision,
} from "@/lib/api";

function ReviewCard({
  attempt,
  onReviewed,
}: {
  attempt: AcademicReviewAttempt;
  onReviewed: (message: string) => void;
}) {
  const [decisions, setDecisions] = useState<Record<string, "approved" | "rejected">>({});
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submitReview() {
    const reviewDecisions: AcademicReviewDecision[] = attempt.questions.map((question) => ({
      question_id: question.id,
      decision: decisions[question.id],
    }));
    setLoading(true);
    setError("");
    try {
      const response = await reviewLearningAssessment({
        assessmentId: attempt.id,
        decisions: reviewDecisions,
        notes,
      });
      onReviewed(response.review.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit this review.");
    } finally {
      setLoading(false);
    }
  }

  const complete = attempt.questions.every((question) => decisions[question.id]);

  return (
    <article style={{ background: "#fff", border: "1px solid #e8e1ef", borderRadius: 16, padding: 22, marginBottom: 18 }}>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12, marginBottom: 18 }}>
        <div>
          <div style={{ color: "#6b4b8e", fontSize: 12, fontWeight: 800, letterSpacing: 1 }}>ACADEMIC REVIEW</div>
          <h2 style={{ margin: "5px 0", fontSize: 20, color: "#261a32" }}>{attempt.subject} · {attempt.topic}</h2>
          <p style={{ margin: 0, color: "#6b6472", fontSize: 13 }}>{attempt.education_level} · {attempt.difficulty} · {attempt.total_questions} questions</p>
        </div>
        <div style={{ textAlign: "right" }}>
          <strong style={{ display: "block", color: "#4b267d", fontSize: 22 }}>{attempt.score}%</strong>
          <span style={{ color: "#777", fontSize: 12 }}>Provisional learner score</span>
        </div>
      </div>

      {attempt.questions.map((question, index) => (
        <section key={question.id} style={{ borderTop: "1px solid #eee9f2", padding: "18px 0" }}>
          <div style={{ color: "#80639b", fontSize: 11, fontWeight: 800, letterSpacing: 1 }}>QUESTION {index + 1}</div>
          <h3 style={{ fontSize: 16, lineHeight: 1.5, margin: "7px 0 12px", color: "#30243b" }}>{question.question}</h3>
          <div style={{ display: "grid", gap: 7 }}>
            {Object.entries(question.options).map(([letter, option]) => (
              <div key={letter} style={{
                border: "1px solid #eee9f2", borderRadius: 9, padding: "9px 12px",
                background: letter === question.proposed_answer ? "#f5f0fa" : "#fff",
                color: "#51465f", fontSize: 14,
              }}>
                <strong>{letter}.</strong> {option}
                {letter === question.proposed_answer && <span style={{ color: "#4b267d", fontWeight: 700 }}> · AI-proposed answer</span>}
              </div>
            ))}
          </div>
          <p style={{ color: "#62576c", fontSize: 13, lineHeight: 1.5, margin: "10px 0" }}>
            <strong>AI explanation:</strong> {question.explanation}
          </p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            <button type="button" onClick={() => setDecisions((current) => ({ ...current, [question.id]: "approved" }))} style={{
              border: decisions[question.id] === "approved" ? "2px solid #208451" : "1px solid #cbded2",
              background: decisions[question.id] === "approved" ? "#eaf6ef" : "#fff",
              color: "#176b40", borderRadius: 9, padding: "8px 12px", fontWeight: 700, cursor: "pointer",
            }}>Approve question and answer</button>
            <button type="button" onClick={() => setDecisions((current) => ({ ...current, [question.id]: "rejected" }))} style={{
              border: decisions[question.id] === "rejected" ? "2px solid #b54747" : "1px solid #e6cccc",
              background: decisions[question.id] === "rejected" ? "#fff0f0" : "#fff",
              color: "#a23b3b", borderRadius: 9, padding: "8px 12px", fontWeight: 700, cursor: "pointer",
            }}>Reject question or answer key</button>
            <span style={{ alignSelf: "center", color: "#6b6472", fontSize: 12 }}>
              {decisions[question.id] ? "Selected: " + decisions[question.id] : "Review required"}
            </span>
          </div>
        </section>
      ))}

      <label style={{ display: "block", color: "#4c4058", fontWeight: 700, fontSize: 13, marginTop: 4 }}>
        Overall review notes (optional)
        <textarea value={notes} onChange={(event) => setNotes(event.target.value)} rows={3} maxLength={2000} placeholder="Record any academic concerns or corrections..." style={{
          display: "block", width: "100%", marginTop: 7, padding: 11, borderRadius: 9,
          border: "1px solid #ded6e7", resize: "vertical", font: "inherit", boxSizing: "border-box",
        }} />
      </label>
      {error && <p role="alert" style={{ color: "#a23b3b", fontSize: 13 }}>{error}</p>}
      <button type="button" disabled={!complete || loading} onClick={submitReview} style={{
        marginTop: 14, background: complete && !loading ? "#4b267d" : "#b9afc4",
        color: "#fff", border: 0, borderRadius: 10, padding: "11px 17px",
        fontWeight: 800, cursor: complete && !loading ? "pointer" : "not-allowed",
      }}>{loading ? "Submitting review..." : complete ? "Submit academic review" : "Review all " + attempt.questions.length + " questions to continue"}</button>
    </article>
  );
}

export default function AcademicReviewPage() {
  const [attempts, setAttempts] = useState<AcademicReviewAttempt[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function loadQueue() {
    setLoading(true);
    setError("");
    try {
      const response = await getAcademicReviewQueue();
      setAttempts(response.attempts);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the academic review queue.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadQueue();
  }, []);

  function handleReviewed(message: string, id: string) {
    setNotice(message);
    setAttempts((current) => current.filter((attempt) => attempt.id !== id));
  }

  return (
    <AppShell title="Academic Review">
      <main style={{ maxWidth: 1000, margin: "0 auto", padding: "12px 0 40px" }}>
        <div style={{ marginBottom: 22 }}>
          <span style={{ color: "#6b4b8e", fontWeight: 800, fontSize: 12, letterSpacing: 1 }}>SAGE SUPERADMIN</span>
          <h1 style={{ color: "#2b2035", fontSize: 28, margin: "7px 0" }}>Assessment review queue</h1>
          <p style={{ color: "#6b6472", margin: 0, lineHeight: 1.6 }}>
            Verify each AI-generated question and its proposed answer before learner results can contribute to topic mastery.
          </p>
        </div>
        {notice && <p role="status" style={{ padding: 13, background: "#edf7f0", borderRadius: 10, color: "#176b40" }}>{notice}</p>}
        {error && <div role="alert" style={{ padding: 14, background: "#fff0f0", borderRadius: 10, color: "#a23b3b", marginBottom: 16 }}>
          {error} {error.includes("403") ? "This page is restricted to authorised SAGE Superadmins." : ""}
        </div>}
        {loading ? <p style={{ color: "#6b6472" }}>Loading assessments awaiting review…</p> : attempts.length === 0 ? (
          <section style={{ padding: 28, background: "#fff", border: "1px solid #e8e1ef", borderRadius: 14, textAlign: "center" }}>
            <h2 style={{ color: "#30243b", fontSize: 18 }}>No assessments awaiting review</h2>
            <p style={{ color: "#6b6472" }}>New learner submissions will appear here.</p>
            <button type="button" onClick={() => void loadQueue()} style={{ border: "1px solid #d8cde3", background: "#fff", color: "#4b267d", borderRadius: 9, padding: "9px 13px", fontWeight: 700 }}>Refresh queue</button>
          </section>
        ) : (
          <>
            <p style={{ color: "#6b6472", fontSize: 13 }}>{attempts.length} assessment{attempts.length === 1 ? "" : "s"} awaiting academic review</p>
            {attempts.map((attempt) => (
              <ReviewCard key={attempt.id} attempt={attempt} onReviewed={(message) => handleReviewed(message, attempt.id)} />
            ))}
          </>
        )}
      </main>
    </AppShell>
  );
}
