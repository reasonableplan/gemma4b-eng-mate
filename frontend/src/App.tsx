import { useEffect, useRef, useState } from "react";
import { api } from "./lib/api";
import type { ChatTurn, HealthResponse, Mode } from "./types";

interface Message {
  role: "user" | "assistant";
  content: string;
}

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [modes, setModes] = useState<Mode[]>([]);
  const [mode, setMode] = useState("everyday");
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => setHealth(null));
    api
      .getModes()
      .then((m) => {
        setModes(m);
        if (m.length > 0) setMode(m[0].id);
      })
      .catch(() => setModes([]));
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function send() {
    const text = input.trim();
    if (!text || loading) return;
    setError(null);
    setInput("");

    const history: ChatTurn[] = messages
      .filter((m) => m.content !== "")
      .map((m) => ({ role: m.role, content: m.content }));

    // Add the user message plus an empty assistant bubble we fill as tokens
    // stream in. The loading guard keeps the assistant bubble the last message.
    setMessages((prev) => [
      ...prev,
      { role: "user", content: text },
      { role: "assistant", content: "" },
    ]);
    setLoading(true);

    const patchLast = (fn: (m: Message) => Message) =>
      setMessages((prev) => prev.map((m, i) => (i === prev.length - 1 ? fn(m) : m)));

    try {
      await api.streamChat(text, mode, history, {
        onToken: (t) => patchLast((m) => ({ ...m, content: m.content + t })),
        onDone: () => {},
        onError: (detail) => setError(detail),
      });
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

  const lastEmpty = (messages[messages.length - 1]?.content ?? "") === "";

  return (
    <div className="app">
      <header className="header">
        <h1 className="title">English Buddy</h1>
        <HealthBadge health={health} />
      </header>

      {modes.length > 0 && (
        <nav className="modes">
          {modes.map((m) => (
            <button
              key={m.id}
              className={`mode-btn ${m.id === mode ? "mode-active" : ""}`}
              onClick={() => setMode(m.id)}
            >
              {m.label}
            </button>
          ))}
        </nav>
      )}

      <main className="chat">
        {messages.length === 0 && !loading ? (
          <EmptyState />
        ) : (
          messages.map((m, i) =>
            m.role === "assistant" && m.content === "" ? null : (
              <Bubble key={i} message={m} />
            )
          )
        )}
        {loading && lastEmpty && <div className="thinking">Thinking…</div>}
        {error && <div className="error">⚠ {error}</div>}
        <div ref={endRef} />
      </main>

      <footer className="composer">
        <textarea
          className="input"
          rows={2}
          value={input}
          placeholder="Say anything in English — I'll reply and fix your mistakes."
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
    <span className={`badge ${ready ? "badge-on" : "badge-warn"}`}>{health.chat_model}</span>
  );
}

function EmptyState() {
  return (
    <div className="empty">
      <p className="empty-title">Let's chat</p>
      <p className="empty-body">
        Talk to me in English. I reply like a friend and correct every mistake (❌ → ✅)
        as we go. Try saying hello or telling me about your day.
      </p>
    </div>
  );
}

// Lightweight, dependency-free inline markdown: the model emits **bold**, *italic*,
// and `code` (and ❌/✅ correction lines). Rendering React text/elements (never
// dangerouslySetInnerHTML) keeps it XSS-safe. Newlines are preserved by
// `white-space: pre-wrap` on .bubble-text.
const INLINE_MD = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;

function renderInline(text: string): React.ReactNode[] {
  return text.split(INLINE_MD).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("`") && part.endsWith("`")) return <code key={i}>{part.slice(1, -1)}</code>;
    if (part.startsWith("*") && part.endsWith("*")) return <em key={i}>{part.slice(1, -1)}</em>;
    return part;
  });
}

function Bubble({ message }: { message: Message }) {
  return (
    <div className={`bubble bubble-${message.role}`}>
      <div className="bubble-text">{renderInline(message.content)}</div>
    </div>
  );
}
