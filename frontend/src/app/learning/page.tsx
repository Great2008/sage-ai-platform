"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  BookOpen, Search, Clock3, Play, CheckCircle2,
  Sparkles, GraduationCap, ArrowUpRight,
  ChevronRight, Filter
} from "lucide-react";

const courses = [
  {
    id: 1,
    title: "Mathematics",
    topic: "Algebra and equations",
    description: "Build confidence in mathematical reasoning and problem-solving.",
    progress: 78,
    completed: 12,
    total: 16,
    duration: "4 hours",
    color: "purple",
    category: "In progress",
    next: "Linear equations",
  },
  {
    id: 2,
    title: "English Language",
    topic: "Reading comprehension",
    description: "Improve comprehension, vocabulary and communication skills.",
    progress: 64,
    completed: 9,
    total: 14,
    duration: "3 hours",
    color: "green",
    category: "In progress",
    next: "Understanding passages",
  },
  {
    id: 3,
    title: "Basic Science",
    topic: "The living environment",
    description: "Explore scientific concepts and the world around you.",
    progress: 45,
    completed: 5,
    total: 11,
    duration: "5 hours",
    color: "gold",
    category: "In progress",
    next: "Ecosystems",
  },
  {
    id: 4,
    title: "Computer Studies",
    topic: "Introduction to computing",
    description: "Understand computers, digital systems and technology.",
    progress: 100,
    completed: 10,
    total: 10,
    duration: "2 hours",
    color: "blue",
    category: "Completed",
    next: "Course completed",
  },
];

const filters = ["All courses", "In progress", "Completed"];

export default function LearningPage() {
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("All courses");

  const filteredCourses = useMemo(() => {
    return courses.filter((course) => {
      const matchesSearch =
        course.title.toLowerCase().includes(search.toLowerCase()) ||
        course.topic.toLowerCase().includes(search.toLowerCase());

      const matchesFilter =
        filter === "All courses" || course.category === filter;

      return matchesSearch && matchesFilter;
    });
  }, [search, filter]);

  const completed = courses.filter(
    (course) => course.category === "Completed"
  ).length;

  const ongoing = courses.filter(
    (course) => course.category === "In progress"
  ).length;

  return (
    <div className="learning-page">
      <div className="learning-preview">
        <span>PREVIEW MODE</span>
        Sample learning data is displayed. Your personal courses will appear here.
      </div>

      <section className="learning-welcome">
        <div>
          <span className="learning-eyebrow">YOUR LEARNING SPACE</span>
          <h2>My Learning</h2>
          <p>
            Every lesson takes you closer to your goals.
            Keep learning, keep growing.
          </p>
        </div>

        <div className="learning-welcome-icon">
          <GraduationCap size={35} />
        </div>
      </section>

      <section className="learning-summary">
        <article className="learning-summary-card">
          <div className="learning-summary-icon purple">
            <BookOpen size={20} />
          </div>
          <div>
            <span>Enrolled courses</span>
            <strong>{courses.length}</strong>
          </div>
        </article>

        <article className="learning-summary-card">
          <div className="learning-summary-icon green">
            <Clock3 size={20} />
          </div>
          <div>
            <span>In progress</span>
            <strong>{ongoing}</strong>
          </div>
        </article>

        <article className="learning-summary-card">
          <div className="learning-summary-icon gold">
            <CheckCircle2 size={20} />
          </div>
          <div>
            <span>Completed</span>
            <strong>{completed}</strong>
          </div>
        </article>
      </section>

      <section className="learning-section">
        <div className="learning-section-heading">
          <div>
            <h3>Your courses</h3>
            <p>Pick up where you left off.</p>
          </div>
          <span className="learning-course-count">
            {filteredCourses.length} courses
          </span>
        </div>

        <div className="learning-toolbar">
          <div className="learning-search">
            <Search size={18} />
            <input
              type="search"
              placeholder="Search subjects or topics..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>

          <div className="learning-filter-label">
            <Filter size={16} />
            <span>Filter:</span>
          </div>

          <div className="learning-filters">
            {filters.map((item) => (
              <button
                key={item}
                onClick={() => setFilter(item)}
                className={filter === item ? "active" : ""}
              >
                {item}
              </button>
            ))}
          </div>
        </div>

        <div className="learning-course-grid">
          {filteredCourses.map((course) => (
            <article className="learning-course-card" key={course.id}>
              <div className="learning-course-top">
                <div className={`learning-course-icon ${course.color}`}>
                  <BookOpen size={23} />
                </div>

                <span
                  className={`learning-status ${
                    course.category === "Completed" ? "completed" : ""
                  }`}
                >
                  {course.category}
                </span>
              </div>

              <div className="learning-course-content">
                <span className="learning-course-topic">{course.topic}</span>
                <h3>{course.title}</h3>
                <p>{course.description}</p>
              </div>

              <div className="learning-progress-heading">
                <span>Course progress</span>
                <strong>{course.progress}%</strong>
              </div>

              <div className="learning-progress-track">
                <div
                  className={course.color}
                  style={{ width: `${course.progress}%` }}
                />
              </div>

              <div className="learning-course-meta">
                <span>
                  <CheckCircle2 size={14} />
                  {course.completed}/{course.total} lessons
                </span>
                <span>
                  <Clock3 size={14} />
                  {course.duration}
                </span>
              </div>

              <div className="learning-next">
                <div>
                  <small>
                    {course.category === "Completed"
                      ? "STATUS"
                      : "NEXT LESSON"}
                  </small>
                  <strong>{course.next}</strong>
                </div>

                {course.category === "Completed" ? (
                  <span className="learning-completed-icon">
                    <CheckCircle2 size={19} />
                  </span>
                ) : (
                  <Link href="/tutor" className="learning-course-action">
                    <Play size={14} />
                    Continue
                  </Link>
                )}
              </div>
            </article>
          ))}
        </div>

        {filteredCourses.length === 0 && (
          <div className="learning-empty">
            <Search size={30} />
            <h3>No courses found</h3>
            <p>Try another search term or change your filter.</p>
            <button
              onClick={() => {
                setSearch("");
                setFilter("All courses");
              }}
            >
              Clear filters
            </button>
          </div>
        )}
      </section>

      <section className="learning-ai-banner">
        <div className="learning-ai-icon">
          <Sparkles size={25} />
        </div>

        <div>
          <span>LEARN WITH INTELLIGENCE</span>
          <h3>Need help understanding a topic?</h3>
          <p>
            Your AI Tutor can explain difficult concepts,
            answer questions and guide your learning.
          </p>
        </div>

        <Link href="/tutor">
          Meet your AI Tutor
          <ArrowUpRight size={17} />
        </Link>
      </section>

      <footer className="learning-footer">
        © 2026 SAGE · An educational platform by READS Technologies
      </footer>
    </div>
  );
}
