"use client";
import { useState, useRef, useEffect } from "react";

interface Message {
  role: "user" | "assistant";
  content: string;
  timestamp: Date;
}

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [sessionId, setSessionId] = useState("");
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setSessionId(crypto.randomUUID());
    setMounted(true);
  }, []);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const scrollToBottom = () => messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  useEffect(scrollToBottom, [messages]);

  const sendMessage = async () => {
    if (!input.trim() || isLoading) return;
    const userMessage = input.trim();
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: userMessage, timestamp: new Date() }]);
    setIsLoading(true);

    try {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 120000); // 2 min timeout

      const res = await fetch("http://localhost:8001/langgraph/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: userMessage, session_id: sessionId }),
        signal: controller.signal,
      });

      clearTimeout(timeout);

      if (!res.ok) {
        const errText = await res.text();
        throw new Error(`HTTP ${res.status}: ${errText}`);
      }

      const data = await res.json();

      let content = data.final_output || "No response generated.";

      // Show reflection info if available
      if (data.reflection_rounds > 0) {
        content += `\n\n---\n*Reflection rounds: ${data.reflection_rounds}`;
        if (data.reflection_score?.overall) {
          content += ` | Quality score: ${(data.reflection_score.overall * 100).toFixed(0)}%`;
        }
        if (data.critic_verdict) {
          content += ` | Critic: ${data.critic_verdict}`;
        }
        content += "*";
      }

      if (data.error) {
        content = `Error: ${data.error}`;
      }

      setMessages((prev) => [...prev, { role: "assistant", content, timestamp: new Date() }]);
    } catch (err: any) {
      const errorMsg = err.name === "AbortError"
        ? "Request timed out (2 min). The model may be loading — try again."
        : `Error: ${err.message}`;
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: errorMsg, timestamp: new Date() },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  };

  return (
    <div className="flex flex-col h-screen max-w-4xl mx-auto">
      {/* Header */}
      <header className="flex items-center justify-between p-4 border-b border-gray-800">
        <div>
          <h1 className="text-xl font-bold text-blue-400">Multi-Agent AI</h1>
          <p className="text-xs text-gray-500">LangGraph + Ollama (Llama 3) — Local</p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs text-gray-600" suppressHydrationWarning>
            {mounted && sessionId ? `Session: ${sessionId.slice(0, 8)}` : ""}
          </span>
          <button
            onClick={() => setMessages([])}
            className="px-3 py-1 rounded text-sm bg-gray-800 text-gray-400 hover:bg-gray-700"
          >
            Clear
          </button>
        </div>
      </header>

      {/* Messages */}
      <main className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 && (
          <div className="flex items-center justify-center h-full text-gray-500">
            <div className="text-center">
              <p className="text-4xl mb-4">🤖</p>
              <p className="text-lg font-medium">Multi-Agent AI System</p>
              <p className="text-sm mt-2 max-w-md">
                Powered by LangGraph + Ollama (Llama 3). Ask anything — 
                the system routes through Planner, Research, Reasoning, 
                Writer, Reflection, and Critic agents automatically.
              </p>
              <div className="mt-6 flex flex-wrap justify-center gap-2">
                {[
                  "What are microservices?",
                  "Explain transformer architecture",
                  "Compare SQL vs NoSQL databases",
                  "What is RAG in AI?",
                ].map((q) => (
                  <button
                    key={q}
                    onClick={() => { setInput(q); }}
                    className="px-3 py-1.5 text-xs bg-gray-800 text-gray-400 rounded-full hover:bg-gray-700 hover:text-gray-200"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}
        {messages.map((msg, i) => (
          <div key={i} className={msg.role === "user" ? "message-user" : "message-assistant"}>
            <div className="text-xs text-gray-500 mb-1">
              {msg.role === "user" ? "You" : "AI"}
            </div>
            <div className="whitespace-pre-wrap text-sm leading-relaxed">{msg.content}</div>
          </div>
        ))}
        {isLoading && (
          <div className="message-assistant">
            <div className="text-xs text-gray-500 mb-1">AI</div>
            <div className="flex items-center gap-2 text-gray-400 text-sm">
              <div className="typing-indicator"><span>●</span> <span>●</span> <span>●</span></div>
              <span>Thinking...</span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </main>

      {/* Input */}
      <footer className="p-4 border-t border-gray-800">
        <div className="flex gap-2">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Type your message..."
            rows={1}
            disabled={isLoading}
            suppressHydrationWarning
            className="flex-1 bg-gray-800 border border-gray-700 rounded-lg px-4 py-2 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:opacity-50"
          />
          <button
            onClick={sendMessage}
            suppressHydrationWarning
            disabled={isLoading || !input.trim()}
            className="px-4 py-2 bg-blue-600 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isLoading ? "..." : "Send"}
          </button>
        </div>
      </footer>
    </div>
  );
}
