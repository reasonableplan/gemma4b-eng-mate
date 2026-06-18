import { useEffect, useRef, useState } from "react";
import { api } from "./lib/api";
import type { HealthResponse, Source } from "./types";

interface Message {
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
}

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => setHealth(null));
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function send() {
    const text = input.trim();
    if (!text || loading) return;
    setError(null);
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setLoading(true);
    try {
      const res = await api.sendMessage(text);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: res.answer, sources: res.sources },
      ]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setLoading(false);
    }
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  }

  return (
    <div className="app">
      <header className="header">
        <h1 className="title">English Study</h1>
        <HealthBadge health={health} />
      </header>

      <main className="chat">
        {messages.length === 0 && !loading ? (
          <EmptyState />
        ) : (
          messages.map((m, i) => <Bubble key={i} message={m} />)
        )}
        {loading && <div className="thinking">Thinking…</div>}
        {error && <div className="error">⚠ {error}</div>}
        <div ref={endRef} />
      </main>

      <footer className="composer">
        <textarea
          className="input"
          rows={2}
          value={input}
          placeholder="Ask in English or Korean — I always answer in English."
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
        />
        <button className="send" onClick={send} disabled={loading || !input.trim()}>
          Send
        </button>
      </footer>
    </div>
  );
}

function HealthBadge({ health }: { health: HealthResponse | null }) {
  if (!health) return <span className="badge badge-off">offline</span>;
  const ready = health.ollama_ok && health.chat_model_ready;
  return (
    <span className={`badge ${ready ? "badge-on" : "badge-warn"}`}>
      {health.chat_model} · {health.indexed_chunks} chunks
    </span>
  );
}

function EmptyState() {
  return (
    <div className="empty">
      <p className="empty-title">Immersion mode</p>
      <p className="empty-body">
        Ask about a business word or a grammar point. Try: “How do I use the word
        leverage?”
      </p>
    </div>
  );
}

function Bubble({ message }: { message: Message }) {
  return (
    <div className={`bubble bubble-${message.role}`}>
      <div className="bubble-text">{message.content}</div>
      {message.sources && message.sources.length > 0 && (
        <details className="sources">
          <summary>references ({message.sources.length})</summary>
          {message.sources.map((s, i) => (
            <div className="source" key={i}>
              <span className="source-score">{s.score.toFixed(2)}</span>
              <span className="source-text">{s.text}</span>
            </div>
          ))}
        </details>
      )}
    </div>
  );
}
