"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import AppShell from "@/components/layout/AppShell";
import { sendTutorMessage, type TutorHistoryMessage } from "@/lib/api";

type Message = { id: number; role: "tutor" | "student"; text: string; time: string };

const starterMessages: Message[] = [{
  id: 1, role: "tutor",
  text: "Hello! I'm your SAGE Tutor. I can help you understand difficult ideas, practise a topic, or work through a question step by step. What would you like to learn today?",
  time: "Now",
}];

const suggestions = [
  "Explain a difficult topic to me",
  "Give me a short practice question",
  "Help me understand my mistakes",
];

export default function TutorPage() {
  const [subject, setSubject] = useState("General learning");
  const [draft, setDraft] = useState("");
  const [messages, setMessages] = useState<Message[]>(starterMessages);
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleanDraft = draft.trim();
    if (!cleanDraft || sending) return;

    const previous = messages
      .filter((message) => message.id !== 1)
      .map<TutorHistoryMessage>((message) => ({
        role: message.role === "student" ? "user" : "model",
        content: message.text,
      }));

    const studentMessage: Message = {
      id: Date.now(), role: "student", text: cleanDraft, time: "Now",
    };
    setMessages((current) => [...current, studentMessage]);
    setDraft("");
    setSending(true);
    setError("");
    setNotice("");

    try {
      const result = await sendTutorMessage({
        message: cleanDraft,
        subject,
        history: previous,
      });
      setMessages((current) => [...current, {
        id: Date.now() + 1, role: "tutor", text: result.reply, time: "Now",
      }]);
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "Unable to reach SAGE Tutor.";
      setError(message);
      setMessages((current) => current.filter((item) => item.id !== studentMessage.id));
      setDraft(cleanDraft);
    } finally {
      setSending(false);
    }
  }

  function startNewChat() {
    setMessages(starterMessages);
    setNotice("Started a new conversation. Previous messages are not saved between sessions yet.");
    setError("");
  }

  function chooseSuggestion(value: string) {
    setDraft(value);
    setError("");
  }

  return (
    <AppShell title="AI Tutor">
      <div className="tutor-page">
        <div className="tutor-preview">
          <span>LIVE AI TUTOR</span>
          Your messages are sent securely to SAGE's authenticated API and answered by Gemini.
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
              <div><strong>Your conversations</strong><span>Pick up where you left off</span></div>
              <button type="button" onClick={startNewChat} aria-label="Start a new conversation">＋</button>
            </div>
            <button type="button" className="tutor-new-chat" onClick={startNewChat}>＋ New conversation</button>
            <div className="tutor-history-list">
              <button type="button" className="active">
                <span className="tutor-history-icon">◷</span>
                <span><strong>Current conversation</strong><small>This session</small></span>
              </button>
            </div>
            <div className="tutor-history-note">
              <span>✦</span>
              <div><strong>Guide, don't give away</strong><p>SAGE helps you build understanding through explanations and guided questions.</p></div>
            </div>
          </aside>
          <section className="tutor-chat" aria-label="Tutor conversation">
            <div className="tutor-chat-top">
              <div className="tutor-chat-identity">
                <div className="tutor-avatar">✦</div>
                <div><strong>SAGE Tutor</strong><span><i /> {sending ? "Thinking…" : "Connected · Gemini AI"}</span></div>
              </div>
              <label className="tutor-subject">
                <span>LEARNING IN</span>
                <select value={subject} onChange={(event) => setSubject(event.target.value)}>
                  <option>General learning</option><option>Mathematics</option>
                  <option>English Language</option><option>Biology</option>
                  <option>Chemistry</option><option>Physics</option>
                  <option>Computer Science</option><option>Other</option>
                </select>
              </label>
            </div>
            <div className="tutor-messages" aria-live="polite" aria-relevant="additions">
              <div className="tutor-day-divider"><span>YOUR LEARNING SESSION</span></div>
              {messages.map((message) => (
                <div className={`tutor-message-row ${message.role}`} key={message.id}>
                  {message.role === "tutor" && <div className="tutor-message-avatar">✦</div>}
                  <div className="tutor-message-content">
                    <div className="tutor-message-meta"><strong>{message.role === "tutor" ? "SAGE Tutor" : "You"}</strong><span>{message.time}</span></div>
                    <div className="tutor-bubble">{message.text}</div>
                  </div>
                </div>
              ))}
              {sending && <div className="tutor-message-row tutor"><div className="tutor-message-avatar">✦</div><div className="tutor-message-content"><div className="tutor-message-meta"><strong>SAGE Tutor</strong><span>Now</span></div><div className="tutor-bubble">Thinking through your question…</div></div></div>}
              {messages.length === 1 && (
                <div className="tutor-suggestions">
                  <span>NOT SURE WHERE TO START?</span>
                  <div>{suggestions.map((suggestion) => <button type="button" key={suggestion} onClick={() => chooseSuggestion(suggestion)}>{suggestion} <span>↗</span></button>)}</div>
                </div>
              )}
            </div>
            <div className="tutor-composer-wrap">
              {notice && <p className="tutor-demo-notice" role="status">{notice}</p>}
              {error && <p className="tutor-demo-notice" role="alert">{error} If this continues, check that you're signed in and the AI service is configured.</p>}
              <form className="tutor-composer" onSubmit={sendMessage}>
                <textarea value={draft} onChange={(event) => setDraft(event.target.value)}
                  onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }}
                  placeholder="Ask a question or tell your tutor what you're working on..." rows={2}
                  aria-label="Write a message to your tutor" />
                <div className="tutor-composer-bottom">
                  <span>Enter to send · Shift + Enter for a new line</span>
                  <button type="submit" disabled={!draft.trim() || sending}>{sending ? "Sending…" : "Send message"} <span>↑</span></button>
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
