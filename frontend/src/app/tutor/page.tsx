"use client";

import { useMemo, useState } from "react";
import type { FormEvent } from "react";
import AppShell from "@/components/layout/AppShell";

type Message = {
  id: number;
  role: "tutor" | "student";
  text: string;
  time: string;
};

const starterMessages: Message[] = [
  {
    id: 1,
    role: "tutor",
    text: "Hello! I'm your SAGE Tutor. I can help you understand difficult ideas, practise a topic, or work through a question step by step. What would you like to learn today?",
    time: "Now",
  },
];

const suggestions = [
  "Explain a difficult topic to me",
  "Give me a short practice question",
  "Help me understand my mistakes",
];

function demoReply(prompt: string, subject: string) {
  const text = prompt.toLowerCase();

  if (text.includes("practice") || text.includes("question") || text.includes("quiz")) {
    return `Let's practise ${subject}. Try this: explain the main idea in your own words, then give one example that demonstrates it. Share your answer and I'll help you improve it.\n\nI'll guide you through the reasoning rather than simply giving you an answer.`;
  }

  if (text.includes("mistake") || text.includes("wrong") || text.includes("error")) {
    return "Mistakes are useful evidence of what to work on next. Show me the question and the steps you tried. We'll identify the first point where the reasoning changes direction, then work through a similar example together.";
  }

  if (text.includes("explain") || text.includes("understand") || text.includes("teach")) {
    return `Let's break ${subject} into smaller parts. First, tell me what you already know about the topic and which part feels unclear. I'll start from your current understanding, use a simple example, and check your understanding as we go.`;
  }

  return `Thanks for sharing that. Let's work through it together in ${subject}. What have you tried so far, and which part is giving you the most difficulty? I'll ask guiding questions and help you build the answer step by step.`;
}

export default function TutorPage() {
  const [subject, setSubject] = useState("General learning");
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<Message[]>(starterMessages);
  const [activeConversation, setActiveConversation] = useState("Getting started");
  const [notice, setNotice] = useState("");

  const conversationItems = useMemo(
    () => [
      { title: "Getting started", detail: "Today · Current session" },
      { title: "Understanding a difficult topic", detail: "Demo conversation" },
      { title: "Practice and revision", detail: "Demo conversation" },
    ],
    []
  );

  function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanDraft = draft.trim();
    if (!cleanDraft) return;

    const now = "Now";
    const studentMessage: Message = {
      id: Date.now(),
      role: "student",
      text: cleanDraft,
      time: now,
    };
    const tutorMessage: Message = {
      id: Date.now() + 1,
      role: "tutor",
      text: demoReply(cleanDraft, subject),
      time: now,
    };

    setMessages((current) => [...current, studentMessage, tutorMessage]);
    setDraft("");
    setNotice("Demo response generated locally. Live AI tutoring will be connected when the SAGE backend is ready.");
  }

  function startNewChat() {
    setMessages(starterMessages);
    setActiveConversation("New conversation");
    setNotice("");
  }

  function chooseSuggestion(suggestion: string) {
    setDraft(suggestion);
    setNotice("");
  }

  return (
    <AppShell title="AI Tutor">
      <div className="tutor-page">
        <div className="tutor-preview">
          <span>PREVIEW MODE</span>
          This is an interactive interface preview. Messages currently use local demo responses and are not sent to an AI service.
        </div>

        <section className="tutor-heading">
          <div>
            <span className="tutor-eyebrow">YOUR PERSONAL LEARNING COMPANION</span>
            <h2>Learn with <span>SAGE Tutor.</span></h2>
            <p>Ask questions, explore ideas and build understanding one step at a time.</p>
          </div>
          <div className="tutor-heading-mark" aria-hidden="true">✦</div>
        </section>

        <div className="tutor-workspace">
          <aside className="tutor-history">
            <div className="tutor-history-heading">
              <div>
                <strong>Your conversations</strong>
                <span>Pick up where you left off</span>
              </div>
              <button type="button" onClick={startNewChat} aria-label="Start a new conversation">＋</button>
            </div>
            <button type="button" className="tutor-new-chat" onClick={startNewChat}>＋ New conversation</button>
            <div className="tutor-history-list">
              {conversationItems.map((item) => (
                <button
                  type="button"
                  key={item.title}
                  className={activeConversation === item.title ? "active" : ""}
                  onClick={() => {
                    setActiveConversation(item.title);
                    setMessages(starterMessages);
                    setNotice("This is a sample conversation preview. Your saved chat history will appear here when accounts are connected.");
                  }}
                >
                  <span className="tutor-history-icon">◷</span>
                  <span><strong>{item.title}</strong><small>{item.detail}</small></span>
                </button>
              ))}
            </div>
            <div className="tutor-history-note">
              <span>✦</span>
              <div><strong>Your learning stays yours</strong><p>Conversation history and learning records will be managed through your SAGE account.</p></div>
            </div>
          </aside>

          <section className="tutor-chat" aria-label="Tutor conversation">
            <div className="tutor-chat-top">
              <div className="tutor-chat-identity">
                <div className="tutor-avatar">✦</div>
                <div><strong>SAGE Tutor</strong><span><i /> Ready to help · Demo mode</span></div>
              </div>
              <label className="tutor-subject">
                <span>LEARNING IN</span>
                <select value={subject} onChange={(event) => setSubject(event.target.value)}>
                  <option>General learning</option>
                  <option>Mathematics</option>
                  <option>English Language</option>
                  <option>Biology</option>
                  <option>Chemistry</option>
                  <option>Physics</option>
                  <option>Computer Science</option>
                  <option>Other</option>
                </select>
              </label>
            </div>

            <div className="tutor-messages" aria-live="polite" aria-relevant="additions">
              <div className="tutor-day-divider"><span>YOUR LEARNING SESSION</span></div>
              {messages.map((message) => (
                <div className={`tutor-message-row ${message.role}`} key={message.id}>
                  {message.role === "tutor" && <div className="tutor-message-avatar">✦</div>}
                  <div className="tutor-message-content">
                    <div className="tutor-message-meta">
                      <strong>{message.role === "tutor" ? "SAGE Tutor" : "You"}</strong>
                      <span>{message.time}</span>
                    </div>
                    <div className="tutor-bubble">{message.text}</div>
                  </div>
                </div>
              ))}
              {messages.length === 1 && (
                <div className="tutor-suggestions">
                  <span>NOT SURE WHERE TO START?</span>
                  <div>
                    {suggestions.map((suggestion) => (
                      <button type="button" key={suggestion} onClick={() => chooseSuggestion(suggestion)}>{suggestion} <span>↗</span></button>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="tutor-composer-wrap">
              {notice && <p className="tutor-demo-notice" role="status">{notice}</p>}
              <form className="tutor-composer" onSubmit={sendMessage}>
                <textarea
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" && !event.shiftKey) {
                      event.preventDefault();
                      event.currentTarget.form?.requestSubmit();
                    }
                  }}
                  placeholder="Ask a question or tell your tutor what you're working on..."
                  rows={2}
                  aria-label="Write a message to your tutor"
                />
                <div className="tutor-composer-bottom">
                  <span>Enter to send · Shift + Enter for a new line</span>
                  <button type="submit" disabled={!draft.trim()}>Send message <span>↑</span></button>
                </div>
              </form>
              <p className="tutor-integrity">✦ &nbsp;Guide, don't give away. SAGE helps you understand the answer, not just copy it.</p>
            </div>
          </section>
        </div>
        <p className="tutor-footer">SAGE AI Tutor · A more thoughtful way to learn.</p>
      </div>
    </AppShell>
  );
}
