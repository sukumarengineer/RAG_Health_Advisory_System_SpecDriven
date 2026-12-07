import { useState } from "react";

interface Message {
  role: "user" | "assistant" | "error";
  content: string;
  rated?: boolean;
}

const SUGGESTIONS = [
  "What are the symptoms of Dengue?",
  "Which pain medication should be avoided for Dengue?",
  "What is the first-line treatment for P. falciparum malaria?",
];

export default function App() {
  const [sessionId, setSessionId] = useState(() => crypto.randomUUID());
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [department, setDepartment] = useState("");
  const [loading, setLoading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<{ text: string; ok: boolean } | null>(null);

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadStatus({ text: `Uploading ${file.name}...`, ok: true });
    const form = new FormData();
    form.append("file", file);
    const res = await fetch("/api/documents", { method: "POST", body: form });
    if (res.ok) {
      const data = await res.json();
      const label = data.status === "duplicate_skipped" ? "Duplicate skipped" : "Queued for indexing";
      setUploadStatus({ text: `${label}: ${file.name}`, ok: true });
    } else {
      const err = await res.json().catch(() => ({ detail: "Upload failed" }));
      setUploadStatus({ text: err.detail, ok: false });
    }
  }

  async function sendFeedback(idx: number, rating: number) {
    await fetch("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId, rating }),
    });
    setMessages((prev) => prev.map((m, i) => (i === idx ? { ...m, rated: true } : m)));
  }

  async function sendMessage(text: string) {
    if (!text.trim() || loading) return;
    const userMsg: Message = { role: "user", content: text.trim() };
    const history = messages.filter((m) => m.role !== "error").slice(-3);
    setMessages((prev) => [...prev, userMsg, { role: "assistant", content: "" }]);
    setInput("");
    setLoading(true);

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: sessionId,
          message: userMsg.content,
          history,
          department: department || null,
        }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Request blocked" }));
        setMessages((prev) => [...prev.slice(0, -1), { role: "error", content: err.detail }]);
        return;
      }

      const reader = res.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n\n");
        buffer = lines.pop() || "";
        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          const payload = JSON.parse(line.slice(6));
          if (payload.token) {
            setMessages((prev) => {
              const updated = [...prev];
              updated[updated.length - 1] = {
                ...updated[updated.length - 1],
                content: updated[updated.length - 1].content + payload.token,
              };
              return updated;
            });
          }
        }
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-dot" />
          Health Advisory RAG
        </div>

        <label className="dropzone">
          <input type="file" accept=".pdf,.md,.txt" onChange={handleUpload} />
          <div className="dropzone-title">Upload Document</div>
          <div className="dropzone-sub">.pdf, .md, .txt (max 25 MB)</div>
        </label>

        {uploadStatus && (
          <div className={`pill ${uploadStatus.ok ? "ok" : "err"}`}>{uploadStatus.text}</div>
        )}

        <div>
          <label className="field-label" htmlFor="dept-select">Department Scope</label>
          <select id="dept-select" value={department} onChange={(e) => setDepartment(e.target.value)}>
            <option value="">All Departments</option>
            <option value="clinical">Clinical</option>
            <option value="public-health">Public Health</option>
          </select>
        </div>

        <div className="sidebar-footer">
          <button
            type="button"
            className="btn-secondary"
            onClick={() => {
              setMessages([]);
              setSessionId(crypto.randomUUID());
            }}
          >
            + New Chat Session
          </button>
          <span>Session: {sessionId.slice(0, 8)}</span>
        </div>
      </aside>

      <main className="chat-area">
        <header className="chat-header">
          <span className="chat-header-title">Clinical Knowledge Assistant</span>
          <span className="badge">Hybrid RRF + FlashRank + LLM Guard</span>
        </header>

        <div className="messages">
          {messages.length === 0 ? (
            <div className="empty-state">
              <h3>Ask about Dengue or Malaria</h3>
              <p>Answers are grounded in your uploaded documents with inline citations and PII protection.</p>
              <div className="suggestions">
                {SUGGESTIONS.map((q) => (
                  <button key={q} type="button" className="suggestion-btn" onClick={() => sendMessage(q)}>
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m, i) => (
              <div key={i} className={`msg ${m.role}`}>
                {m.content || (loading && i === messages.length - 1 ? "Thinking..." : "")}
                {m.role === "assistant" && m.content && !loading && (
                  <div className="feedback">
                    {m.rated ? (
                      <span className="feedback-thanks">Thanks for your feedback!</span>
                    ) : (
                      <>
                        <button type="button" onClick={() => sendFeedback(i, 1)}>👍 Helpful</button>
                        <button type="button" onClick={() => sendFeedback(i, -1)}>👎 Not helpful</button>
                      </>
                    )}
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        <form
          className="input-bar"
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question about your documents..."
          />
          <button type="submit" className="btn-primary" disabled={loading}>
            {loading ? "Streaming..." : "Send"}
          </button>
        </form>
      </main>
    </div>
  );
}
