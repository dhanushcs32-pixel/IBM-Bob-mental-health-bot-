"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { sendMessage } from "@/lib/api";
import type { AgentResponse, ChatMessage, HelplineEntry, RiskLevel } from "@/types";

// Simple uuid without dependency
function newUuid(): string {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
  });
}

const SESSION_ID = newUuid();

const RISK_BANNER: Record<RiskLevel, { bg: string; text: string; label: string } | null> = {
  LOW: null,
  MODERATE: null,
  ELEVATED: {
    bg: "bg-amber-50 border-amber-300",
    text: "text-amber-800",
    label: "It sounds like things are really difficult right now. Support is available.",
  },
  CRITICAL: {
    bg: "bg-red-50 border-red-300",
    text: "text-red-800",
    label: "You are not alone. Please reach out to a crisis line — trained humans are ready to listen right now.",
  },
};

function RiskBanner({ level }: { level: RiskLevel }): React.JSX.Element | null {
  const config = RISK_BANNER[level];
  if (!config) return null;
  return (
    <div
      className={`rounded-lg border px-4 py-3 text-sm font-medium ${config.bg} ${config.text} mb-3`}
      role="alert"
    >
      {config.label}
    </div>
  );
}

function CrisisCard({ helplines }: { helplines: HelplineEntry[] }): React.JSX.Element {
  return (
    <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-3">
      <p className="text-xs font-semibold text-red-700 mb-2 uppercase tracking-wide">
        Crisis Support Available Now
      </p>
      <div className="space-y-2">
        {helplines.map((h) => (
          <div key={h.name} className="bg-white rounded border border-red-100 p-2.5">
            <p className="text-sm font-medium text-text">{h.name}</p>
            <p className="text-xs text-muted">{h.available}</p>
            <div className="flex flex-wrap gap-3 mt-1.5">
              {h.phone && (
                <a href={`tel:${h.phone}`} className="text-xs font-semibold text-crisis hover:underline">
                  📞 {h.phone}
                </a>
              )}
              {h.chat_url && (
                <a href={h.chat_url} target="_blank" rel="noopener noreferrer" className="text-xs text-accent hover:underline">
                  🌐 Chat online
                </a>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function CitationDrawer({ citations }: { citations: AgentResponse["citations"] }): React.JSX.Element | null {
  const [open, setOpen] = useState(false);
  if (!citations || citations.length === 0) return null;
  return (
    <div className="mt-2">
      <button
        onClick={() => setOpen((v) => !v)}
        className="text-xs text-muted hover:text-accent flex items-center gap-1"
        aria-expanded={open}
      >
        <span>{open ? "▾" : "▸"}</span> Why this was suggested ({citations.length} source{citations.length > 1 ? "s" : ""})
      </button>
      {open && (
        <div className="mt-1.5 space-y-1">
          {citations.map((c) => (
            <div key={c.source_id} className="text-xs text-muted bg-surface border border-border rounded px-2 py-1 flex items-center justify-between gap-2">
              <span>📄 {c.title}</span>
              <span className="text-xs text-muted opacity-60">{(c.relevance_score * 100).toFixed(0)}%</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function GroundingChips({ resources }: { resources: string[] }): React.JSX.Element | null {
  if (!resources || resources.length === 0) return null;
  return (
    <div className="flex flex-wrap gap-1.5 mt-2">
      {resources.map((r) => (
        <span key={r} className="text-xs bg-accent/10 text-accent px-2 py-0.5 rounded-full border border-accent/20">
          {r}
        </span>
      ))}
    </div>
  );
}

function MessageBubble({ msg }: { msg: ChatMessage }): React.JSX.Element {
  const isUser = msg.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"} mb-4`}>
      <div className={`max-w-[85%] ${isUser ? "order-2" : "order-1"}`}>
        {!isUser && msg.risk_level && <RiskBanner level={msg.risk_level} />}
        <div
          className={`rounded-2xl px-4 py-3 text-sm leading-relaxed ${
            isUser
              ? "bg-accent text-white rounded-br-sm"
              : "bg-white border border-border text-text rounded-bl-sm shadow-sm"
          }`}
        >
          {msg.text}
        </div>
        {!isUser && (
          <>
            {msg.coping_resources && msg.coping_resources.length > 0 && (
              <GroundingChips resources={msg.coping_resources} />
            )}
            {msg.citations && <CitationDrawer citations={msg.citations} />}
            {msg.crisis_card && msg.crisis_card.length > 0 && (
              <CrisisCard helplines={msg.crisis_card} />
            )}
          </>
        )}
        <p className="text-[10px] text-muted mt-1 px-1">
          {new Date(msg.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
        </p>
      </div>
    </div>
  );
}

export default function ChatInterface(): React.JSX.Element {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: newUuid(),
      role: "assistant",
      text: "Hello. I'm here to listen and support you. How are you feeling today?",
      timestamp: new Date().toISOString(),
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [region, setRegion] = useState("IN");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = useCallback(async () => {
    const text = input.trim();
    if (!text || loading) return;

    const userMsg: ChatMessage = {
      id: newUuid(),
      role: "user",
      text,
      timestamp: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const response: AgentResponse = await sendMessage(SESSION_ID, text, region);
      const assistantMsg: ChatMessage = {
        id: newUuid(),
        role: "assistant",
        text: response.text,
        risk_level: response.risk_level,
        citations: response.citations,
        coping_resources: response.coping_resources,
        crisis_card: response.crisis_card,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: newUuid(),
          role: "assistant",
          text: "I'm having trouble connecting right now. Please try again, or use the Get Immediate Help button if you need support now.",
          timestamp: new Date().toISOString(),
        },
      ]);
    } finally {
      setLoading(false);
    }
  }, [input, loading, region]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void handleSend();
    }
  };

  return (
    <div className="flex flex-col h-[calc(100vh-180px)] min-h-[500px]">
      {/* Region selector */}
      <div className="flex items-center gap-2 mb-3">
        <label htmlFor="region" className="text-xs text-muted">Your region:</label>
        <select
          id="region"
          value={region}
          onChange={(e) => setRegion(e.target.value)}
          className="text-xs border border-border rounded px-2 py-1 bg-white text-text"
        >
          <option value="IN">India</option>
          <option value="US">United States</option>
          <option value="GB">United Kingdom</option>
          <option value="AU">Australia</option>
          <option value="INTL">International</option>
        </select>
      </div>

      {/* Message list */}
      <div className="flex-1 overflow-y-auto pr-1" aria-live="polite" aria-label="Conversation">
        {messages.map((msg) => (
          <MessageBubble key={msg.id} msg={msg} />
        ))}
        {loading && (
          <div className="flex justify-start mb-4">
            <div className="bg-white border border-border rounded-2xl rounded-bl-sm px-4 py-3 text-sm text-muted shadow-sm">
              <span className="animate-pulse">Listening…</span>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Disclaimer */}
      <p className="text-[10px] text-muted text-center mt-2 mb-2">
        This is supportive conversation, not professional therapy. For clinical help, please consult a qualified provider.
      </p>

      {/* Input area */}
      <div className="flex gap-2 items-end">
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Share what's on your mind… (Enter to send, Shift+Enter for new line)"
          rows={2}
          className="flex-1 resize-none border border-border rounded-xl px-3 py-2.5 text-sm text-text bg-white focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent/30 placeholder:text-muted"
          aria-label="Message input"
          disabled={loading}
        />
        <button
          onClick={() => void handleSend()}
          disabled={loading || !input.trim()}
          className="bg-accent text-white rounded-xl px-4 py-2.5 text-sm font-medium hover:bg-blue-600 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          aria-label="Send message"
        >
          Send
        </button>
      </div>
    </div>
  );
}
