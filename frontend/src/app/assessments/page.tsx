"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import AppShell from "@/components/layout/AppShell";
import { generateLearningAssessment, submitLearningAssessment, type GeneratedAssessment, type AssessmentSubmissionResult } from "@/lib/api";
import {
  ClipboardCheck, Clock3, BookOpen, Search, Filter, Sparkles,
  ArrowRight, ArrowLeft, CheckCircle2, CircleHelp, Trophy,
  RotateCcw, ShieldCheck, XCircle
} from "lucide-react";

type Question = {
  prompt: string;
  options: string[];
  answer: number;
  explanation: string;
};

type Assessment = {
  id: string;
  title: string;
  subject: string;
  topic: string;
  level: string;
  duration: string;
  questions: number;
  difficulty: "Foundational" | "Intermediate" | "Advanced";
  accent: "purple" | "green" | "gold";
  description: string;
  items: Question[];
};

const assessments: Assessment[] = [
  {
    id: "algebra-check",
    title: "Algebra foundations",
    subject: "Mathematics",
    topic: "Linear equations",
    level: "Foundation",
    duration: "10 min",
    questions: 5,
    difficulty: "Foundational",
    accent: "purple",
    description: "Check your understanding of expressions, variables and simple equations.",
    items: [
      { prompt: "Solve for x: 3x + 5 = 20.", options: ["3", "5", "7", "8"], answer: 1, explanation: "Subtract 5 from both sides to get 3x = 15, then divide by 3. Therefore x = 5." },
      { prompt: "Which expression means 'seven more than twice a number n'?", options: ["2(n + 7)", "7n + 2", "2n + 7", "n + 14"], answer: 2, explanation: "Twice n is 2n. Seven more than that gives 2n + 7." },
      { prompt: "What is the value of 4a when a = 3?", options: ["7", "12", "16", "43"], answer: 1, explanation: "Substitute 3 for a: 4 × 3 = 12." },
      { prompt: "Which operation would isolate x in x − 9 = 4?", options: ["Subtract 9", "Multiply by 9", "Divide by 9", "Add 9"], answer: 3, explanation: "Adding 9 to both sides keeps the equation balanced and gives x = 13." },
      { prompt: "If 5y = 35, what is y?", options: ["5", "6", "7", "8"], answer: 2, explanation: "Divide both sides by 5: y = 35 ÷ 5 = 7." }
    ]
  },
  {
    id: "reading-check",
    title: "Reading comprehension",
    subject: "English Language",
    topic: "Understanding a passage",
    level: "Foundation",
    duration: "12 min",
    questions: 5,
    difficulty: "Intermediate",
    accent: "green",
    description: "Practise identifying main ideas, context clues and the writer's purpose.",
    items: [
      { prompt: "What is the main purpose of a topic sentence in a paragraph?", options: ["To introduce its central idea", "To list every source used", "To repeat the conclusion", "To provide a dictionary definition"], answer: 0, explanation: "A topic sentence introduces or expresses the central idea that the paragraph develops." },
      { prompt: "A reader uses context clues mainly to…", options: ["Count the words in a text", "Infer the meaning of unfamiliar words", "Identify every punctuation mark", "Replace the title"], answer: 1, explanation: "Context clues are surrounding words and ideas that help a reader infer an unfamiliar word's meaning." },
      { prompt: "Which detail best supports a passage's main idea?", options: ["An unrelated personal opinion", "A decorative heading", "A relevant fact or example", "The page number"], answer: 2, explanation: "A relevant fact or example develops and supports the central idea." },
      { prompt: "What does an author's purpose describe?", options: ["The number of paragraphs", "The reader's age", "The length of the text", "The reason the author wrote the text"], answer: 3, explanation: "Author's purpose is the reason for writing, such as to inform, persuade, explain or entertain." },
      { prompt: "When summarising a passage, a reader should focus on…", options: ["Every minor detail", "The key ideas in their own words", "Only the first sentence", "Personal opinions not in the text"], answer: 1, explanation: "A good summary captures the important ideas concisely without adding unsupported opinions." }
    ]
  },
  {
    id: "science-check",
    title: "Living things and ecosystems",
    subject: "Basic Science",
    topic: "The living environment",
    level: "Foundation",
    duration: "10 min",
    questions: 5,
    difficulty: "Foundational",
    accent: "gold",
    description: "Explore food chains, habitats and the relationships between organisms.",
    items: [
      { prompt: "Which organism is usually a producer in a terrestrial food chain?", options: ["A green plant", "A hawk", "A mushroom", "A rabbit"], answer: 0, explanation: "Green plants make organic food through photosynthesis and form the producer level of many terrestrial food chains." },
      { prompt: "What is a habitat?", options: ["An animal's food only", "The natural place where an organism lives", "A group of predators", "A type of weather"], answer: 1, explanation: "A habitat is the natural environment in which an organism lives and obtains what it needs." },
      { prompt: "Which sequence shows a simple food chain correctly?", options: ["Snake → grass → grasshopper", "Grasshopper → grass → frog", "Grass → grasshopper → frog", "Frog → grasshopper → grass"], answer: 2, explanation: "Energy moves from the grass to the grasshopper and then to the frog." },
      { prompt: "Which term describes organisms that break down dead material?", options: ["Producers", "Herbivores", "Pollinators", "Decomposers"], answer: 3, explanation: "Decomposers, including many fungi and bacteria, break down dead organic matter and recycle nutrients." },
      { prompt: "What is one likely effect of removing a predator from a food web?", options: ["All organisms disappear immediately", "Some prey populations may increase", "Producers stop photosynthesis", "The habitat becomes non-living"], answer: 1, explanation: "With fewer predators, some prey populations may rise, changing the balance of the food web." }
    ]
  }
];

const filters = ["All", "Foundational", "Intermediate", "Advanced"];


function LiveAssessmentBuilder() {
  const [subject, setSubject] = useState("");
  const [topic, setTopic] = useState("");
  const [difficulty, setDifficulty] = useState<"easy" | "medium" | "hard" | "mixed">("medium");
  const [assessment, setAssessment] = useState<GeneratedAssessment | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<AssessmentSubmissionResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function createAssessment() {
    setLoading(true);
    setError("");
    setResult(null);
    setAssessment(null);
    setAnswers({});
    try {
      const response = await generateLearningAssessment({
        subject: subject.trim(), topic: topic.trim(), difficulty, number_of_questions: 5,
      });
      setAssessment(response.assessment);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create your assessment.");
    } finally {
      setLoading(false);
    }
  }

  async function submitAssessment() {
    if (!assessment) return;
    setLoading(true);
    setError("");
    try {
      const response = await submitLearningAssessment({
        assessmentId: assessment.id, answers,
      });
      setResult(response.result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit your assessment.");
    } finally {
      setLoading(false);
    }
  }

  const panelStyle = { background: "#fff", border: "1px solid #e8e2ef", borderRadius: 18, padding: 24, marginBottom: 28 } as const;
  const fieldStyle = { padding: "12px 14px", border: "1px solid #d9d2e2", borderRadius: 10, width: "100%", minWidth: 0, background: "#fff" } as const;

  return (
    <section style={panelStyle} aria-label="Create a personalised assessment">
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 8 }}>
        <Sparkles size={19} color="#4B267D" />
        <span style={{ color: "#4B267D", fontSize: 12, fontWeight: 800, letterSpacing: ".08em" }}>PERSONALISED AI ASSESSMENT</span>
      </div>
      <h2 style={{ margin: "0 0 8px", fontSize: 24, color: "#282230" }}>Test your understanding</h2>
      <p style={{ margin: "0 0 18px", color: "#6b6472" }}>Choose a subject and topic. SAGE will create questions suited to your learning level and save your attempt.</p>
      {!assessment && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 12 }}>
          <label style={{ display: "grid", gap: 6, fontSize: 13, fontWeight: 600 }}>Subject
            <input style={fieldStyle} value={subject} onChange={e => setSubject(e.target.value)} placeholder="e.g. Biology" maxLength={150} />
          </label>
          <label style={{ display: "grid", gap: 6, fontSize: 13, fontWeight: 600 }}>Topic
            <input style={fieldStyle} value={topic} onChange={e => setTopic(e.target.value)} placeholder="e.g. Photosynthesis" maxLength={250} />
          </label>
          <label style={{ display: "grid", gap: 6, fontSize: 13, fontWeight: 600 }}>Difficulty
            <select style={fieldStyle} value={difficulty} onChange={e => setDifficulty(e.target.value as typeof difficulty)}>
              <option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option><option value="mixed">Mixed</option>
            </select>
          </label>
          <div style={{ display: "flex", alignItems: "end" }}>
            <button type="button" className="assessment-next" disabled={loading || !subject.trim() || !topic.trim()} onClick={createAssessment}>
              {loading ? "Creating..." : "Create assessment"} <ArrowRight size={15} />
            </button>
          </div>
        </div>
      )}
      {error && <p role="alert" style={{ color: "#b42318", marginTop: 12 }}>{error}</p>}
      {assessment && !result && (
        <div style={{ display: "grid", gap: 16, marginTop: 18 }}>
          <div style={{ color: "#6b6472", fontSize: 13 }}>{assessment.subject} · {assessment.topic} · {assessment.total_questions} questions</div>
          {assessment.questions.map((question, index) => (
            <article key={question.id} style={{ borderTop: "1px solid #eee9f2", paddingTop: 14 }}>
              <h3 style={{ fontSize: 16, margin: "0 0 12px" }}>{index + 1}. {question.question}</h3>
              <div style={{ display: "grid", gap: 8 }}>
                {Object.entries(question.options).map(([letter, option]) => (
                  <label key={letter} style={{ display: "flex", gap: 10, alignItems: "center", padding: 10, border: "1px solid #e8e2ef", borderRadius: 10, cursor: "pointer" }}>
                    <input type="radio" name={question.id} value={letter} checked={answers[question.id] === letter} onChange={() => setAnswers(current => ({ ...current, [question.id]: letter }))} />
                    <span><strong>{letter}.</strong> {option}</span>
                  </label>
                ))}
              </div>
            </article>
          ))}
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <button type="button" className="assessment-submit" disabled={loading || Object.keys(answers).length !== assessment.questions.length} onClick={submitAssessment}>{loading ? "Submitting..." : "Submit answers"} <CheckCircle2 size={16} /></button>
            <button type="button" className="assessment-previous" disabled={loading} onClick={() => { setAssessment(null); setAnswers({}); setError(""); }}>Start over</button>
          </div>
        </div>
      )}
      {result && (
        <div style={{ marginTop: 18 }}>
          <h3 style={{ fontSize: 22, marginBottom: 4 }}>You scored {result.score}%</h3>
          <p style={{ color: "#6b6472" }}>{result.correct_answers} of {result.total_questions} correct. Your answers and feedback have been saved.</p>
          <div style={{ display: "grid", gap: 12 }}>
            {result.results.map((item, index) => (
              <article key={item.question_id} style={{ borderTop: "1px solid #eee9f2", paddingTop: 12 }}>
                <strong style={{ color: item.is_correct ? "#16834b" : "#b54708" }}>Question {index + 1}: {item.is_correct ? "Correct" : "Needs review"}</strong>
                <p style={{ margin: "6px 0" }}>{item.question}</p>
                <p style={{ margin: 0, color: "#6b6472" }}>{item.explanation}</p>
              </article>
            ))}
          </div>
          <p style={{ background: "#f7f4fa", borderRadius: 10, padding: 12, color: "#51465f", marginTop: 16 }}>{result.mastery_message}</p>
          <button type="button" className="assessment-next" onClick={() => { setAssessment(null); setResult(null); setAnswers({}); setSubject(""); setTopic(""); }}>Create another assessment <ArrowRight size={15} /></button>
        </div>
      )}
    </section>
  );
}

export default function AssessmentsPage() {
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("All");
  const [activeId, setActiveId] = useState<string | null>(null);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [submitted, setSubmitted] = useState(false);

  const visibleAssessments = useMemo(() => assessments.filter((assessment) => {
    const term = search.trim().toLowerCase();
    const matchesSearch = !term || [assessment.title, assessment.subject, assessment.topic].some((value) => value.toLowerCase().includes(term));
    const matchesFilter = filter === "All" || assessment.difficulty === filter;
    return matchesSearch && matchesFilter;
  }), [search, filter]);

  const activeAssessment = assessments.find((assessment) => assessment.id === activeId) ?? null;
  const currentQuestion = activeAssessment?.items[questionIndex];
  const score = activeAssessment
    ? activeAssessment.items.reduce((total, question, index) => total + (answers[index] === question.answer ? 1 : 0), 0)
    : 0;

  function startAssessment(id: string) {
    setActiveId(id);
    setQuestionIndex(0);
    setAnswers({});
    setSubmitted(false);
  }

  function leaveAssessment() {
    setActiveId(null);
    setQuestionIndex(0);
    setAnswers({});
    setSubmitted(false);
  }

  return (
    <AppShell title="Assessments">
      <div className="assessment-page">
        <div className="assessment-preview">
          <span>PREVIEW MODE</span>
          These are sample assessments. Scores and answers are held in this session only; nothing is saved to your learning record yet.
        </div>

        {!activeAssessment ? (
          <>
            <section className="assessment-hero">
              <div className="assessment-hero-copy">
                <span className="assessment-eyebrow">CHECK YOUR UNDERSTANDING</span>
                <h2>Make your progress <em>count.</em></h2>
                <p>Thoughtful practice helps you see what you understand, what needs work and where to focus next.</p>
                <div className="assessment-hero-points">
                  <span><ShieldCheck size={15} /> Learn at your pace</span>
                  <span><ClipboardCheck size={15} /> Clear feedback</span>
                </div>
              </div>
              <div className="assessment-hero-art" aria-hidden="true">
                <div className="assessment-orbit orbit-one" />
                <div className="assessment-orbit orbit-two" />
                <div className="assessment-paper">
                  <div className="paper-check"><CheckCircle2 size={29} /></div>
                  <span className="paper-line long" /><span className="paper-line" /><span className="paper-line short" />
                  <div className="paper-score">A+</div>
                </div>
                <div className="assessment-sparkle sparkle-one">✦</div>
                <div className="assessment-sparkle sparkle-two">✧</div>
              </div>
            </section>

            <section className="assessment-overview">
              <article><span className="assessment-overview-icon purple"><ClipboardCheck size={20} /></span><div><strong>{assessments.length}</strong><small>Practice assessments</small></div></article>
              <article><span className="assessment-overview-icon green"><BookOpen size={20} /></span><div><strong>{new Set(assessments.map((item) => item.subject)).size}</strong><small>Learning subjects</small></div></article>
              <article><span className="assessment-overview-icon gold"><Clock3 size={20} /></span><div><strong>10–12 min</strong><small>Typical duration</small></div></article>
            </section>

            <section className="assessment-library">
              <div className="assessment-section-heading">
                <div><span className="assessment-section-kicker">YOUR PRACTICE SPACE</span><h3>Available assessments</h3><p>Choose a short practice assessment to get started.</p></div>
                <span className="assessment-count">{visibleAssessments.length} available</span>
              </div>

              <div className="assessment-toolbar">
                <label className="assessment-search"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search subjects or topics..." aria-label="Search assessments" /></label>
                <div className="assessment-filter-label"><Filter size={15} /> Level</div>
                <div className="assessment-filters" aria-label="Filter by difficulty">
                  {filters.map((item) => <button key={item} type="button" aria-pressed={filter === item} className={filter === item ? "active" : ""} onClick={() => setFilter(item)}>{item}</button>)}
                </div>
              </div>

              <div className="assessment-grid">
                {visibleAssessments.map((assessment, index) => (
                  <article className={`assessment-card ${assessment.accent}`} key={assessment.id}>
                    <div className="assessment-card-top">
                      <span className={`assessment-card-icon ${assessment.accent}`}>{assessment.accent === "purple" ? "∑" : assessment.accent === "green" ? "Aa" : "✳"}</span>
                      <span className={`assessment-difficulty ${assessment.difficulty.toLowerCase()}`}>{assessment.difficulty}</span>
                    </div>
                    <span className="assessment-card-subject">{assessment.subject}</span>
                    <h4>{assessment.title}</h4>
                    <p>{assessment.description}</p>
                    <div className="assessment-card-meta"><span><CircleHelp size={14} />{assessment.questions} questions</span><span><Clock3 size={14} />{assessment.duration}</span></div>
                    <div className="assessment-card-bottom">
                      <span>{assessment.topic}</span>
                      <button type="button" onClick={() => startAssessment(assessment.id)}>Start assessment <ArrowRight size={15} /></button>
                    </div>
                    <span className="assessment-card-number">0{index + 1}</span>
                  </article>
                ))}
              </div>

              {visibleAssessments.length === 0 && <div className="assessment-empty"><Search size={28} /><h4>No assessments found</h4><p>Try another search or choose a different level.</p><button type="button" onClick={() => { setSearch(""); setFilter("All"); }}>Clear filters</button></div>}
            </section>

            <section className="assessment-guidance">
              <div className="assessment-guidance-icon"><Sparkles size={22} /></div>
              <div><span>BETTER LEARNING, NOT JUST BETTER SCORES</span><h3>Use feedback to grow your understanding.</h3><p>Take your time. Read each question carefully, then review the explanations after you submit.</p></div>
              <Link href="/tutor">Ask your AI Tutor <ArrowRight size={16} /></Link>
            </section>
          </>
        ) : (
          <section className="assessment-taking">
            <div className="assessment-taking-top">
              <button className="assessment-back" type="button" onClick={leaveAssessment}><ArrowLeft size={16} /> All assessments</button>
              <span className="assessment-session-label"><span /> PRACTICE SESSION</span>
            </div>
            {!submitted ? (
              <>
                <div className="assessment-taking-heading">
                  <span>{activeAssessment.subject} · {activeAssessment.topic}</span>
                  <h2>{activeAssessment.title}</h2>
                  <p>Choose the best answer for each question. You can move between questions before submitting.</p>
                </div>
                <div className="assessment-progress-row"><span>Question {questionIndex + 1} of {activeAssessment.items.length}</span><strong>{Math.round(((questionIndex + 1) / activeAssessment.items.length) * 100)}%</strong></div>
                <div className="assessment-progress-track"><div style={{ width: `${((questionIndex + 1) / activeAssessment.items.length) * 100}%` }} /></div>
                <div className="assessment-question-card">
                  <div className="assessment-question-number">QUESTION {String(questionIndex + 1).padStart(2, "0")}</div>
                  <h3>{currentQuestion?.prompt}</h3>
                  <div className="assessment-options">
                    {currentQuestion?.options.map((option, index) => (
                      <button type="button" key={option} className={answers[questionIndex] === index ? "selected" : ""} aria-pressed={answers[questionIndex] === index} onClick={() => setAnswers((current) => ({ ...current, [questionIndex]: index }))}>
                        <span className="assessment-option-letter">{String.fromCharCode(65 + index)}</span><span>{option}</span><span className="assessment-option-radio" />
                      </button>
                    ))}
                  </div>
                </div>
                <div className="assessment-question-footer">
                  <span>{Object.keys(answers).length} of {activeAssessment.items.length} answered</span>
                  <div>
                    <button type="button" className="assessment-previous" disabled={questionIndex === 0} onClick={() => setQuestionIndex((value) => value - 1)}><ArrowLeft size={15} /> Previous</button>
                    {questionIndex < activeAssessment.items.length - 1 ? (
                      <button type="button" className="assessment-next" onClick={() => setQuestionIndex((value) => value + 1)}>Next question <ArrowRight size={15} /></button>
                    ) : (
                      <button type="button" className="assessment-submit" onClick={() => setSubmitted(true)} disabled={Object.keys(answers).length !== activeAssessment.items.length}>Submit assessment <CheckCircle2 size={16} /></button>
                    )}
                  </div>
                </div>
                <div className="assessment-question-dots">{activeAssessment.items.map((_, index) => <button key={index} type="button" aria-label={`Go to question ${index + 1}`} className={`${questionIndex === index ? "current" : ""} ${answers[index] !== undefined ? "answered" : ""}`} onClick={() => setQuestionIndex(index)} />)}</div>
              </>
            ) : (
              <>
                <div className="assessment-result-hero">
                  <div className="assessment-result-medal"><Trophy size={31} /></div>
                  <span>ASSESSMENT COMPLETE</span>
                  <h2>{score === activeAssessment.items.length ? "Excellent work!" : score >= 3 ? "Good effort. Keep going!" : "A good start. Keep practising!"}</h2>
                  <p>You've completed {activeAssessment.title}. Review the feedback below to strengthen your understanding.</p>
                  <div className="assessment-result-score"><strong>{score}/{activeAssessment.items.length}</strong><span>{Math.round((score / activeAssessment.items.length) * 100)}% score</span></div>
                </div>
                <div className="assessment-review-heading"><div><span>LEARNING REVIEW</span><h3>Your answers and feedback</h3></div><span>{score} correct · {activeAssessment.items.length - score} to revisit</span></div>
                <div className="assessment-review-list">
                  {activeAssessment.items.map((question, index) => {
                    const correct = answers[index] === question.answer;
                    return <article className="assessment-review-item" key={index}>
                      <div className="assessment-review-status">{correct ? <CheckCircle2 size={19} /> : <XCircle size={19} />}</div>
                      <div className="assessment-review-content"><span>QUESTION {String(index + 1).padStart(2, "0")}</span><h4>{question.prompt}</h4><p className="assessment-review-answer">Your answer: <strong>{question.options[answers[index]]}</strong>{!correct && <> · Correct answer: <strong>{question.options[question.answer]}</strong></>}</p><p className="assessment-explanation">{question.explanation}</p></div>
                    </article>;
                  })}
                </div>
                <div className="assessment-result-actions"><button type="button" className="assessment-retry" onClick={() => startAssessment(activeAssessment.id)}><RotateCcw size={16} /> Try again</button><button type="button" className="assessment-done" onClick={leaveAssessment}>Back to assessments <ArrowRight size={16} /></button></div>
              </>
            )}
          </section>
        )}
        <footer className="assessment-footer">SAGE Assessments · Understand more with every attempt.</footer>
      </div>
    </AppShell>
  );
}
