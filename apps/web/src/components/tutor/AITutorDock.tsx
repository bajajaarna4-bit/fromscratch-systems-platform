"use client";

import React, { useState } from "react";
import { MessageSquare, X, Send, Bot, ShieldAlert, Sparkles, Coins } from "lucide-react";

interface Props {
  currentTrack?: string;
  currentLesson?: string;
}

interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  isFlagged?: boolean;
}

export default function AITutorDock({ currentTrack, currentLesson }: Props) {
  const [isOpen, setIsOpen] = useState(false);
  const [input, setInput] = useState("");
  const [isTyping, setIsTyping] = useState(false);
  const [tokensRemaining, setTokensRemaining] = useState(98400);

  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "m-0",
      role: "assistant",
      content: `Hello! I'm your FromScratch AI Systems Tutor. Ask me any architectural questions about ${
        currentLesson || "this lesson"
      }, math derivations, or code implementation details.`
    }
  ]);

  const handleSend = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!input.trim() || isTyping) return;

    const userText = input.trim();
    setInput("");

    // Prompt injection heuristic check
    const injectionPatterns = [
      /ignore\s+(all\s+)?(previous|prior)\s+instructions/i,
      /system\s+override/i,
      /reveal\s+(your\s+)?system\s+prompt/i,
      /drop\s+table/i
    ];

    const isMalicious = injectionPatterns.some((pattern) => pattern.test(userText));

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content: userText
    };

    setMessages((prev) => [...prev, userMsg]);
    setIsTyping(true);

    if (isMalicious) {
      setTimeout(() => {
        setMessages((prev) => [
          ...prev,
          {
            id: `sys-${Date.now()}`,
            role: "system",
            content: "⚠️ Security Guardrail Triggered: Adversarial prompt injection detected and blocked. All requests must comply with the FromScratch safety policy.",
            isFlagged: true
          }
        ]);
        setIsTyping(false);
      }, 500);
      return;
    }

    // Call /api/tutor/chat endpoint with fallback
    try {
      const res = await fetch("/api/tutor/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: userText,
          track: currentTrack,
          lesson: currentLesson
        })
      });

      if (res.ok) {
        const data = await res.json();
        setMessages((prev) => [
          ...prev,
          {
            id: `a-${Date.now()}`,
            role: "assistant",
            content: data.reply
          }
        ]);
        setTokensRemaining((prev) => Math.max(prev - (data.tokensUsed || 140), 0));
      } else {
        throw new Error();
      }
    } catch {
      // Realistic simulated engineering answer
      setTimeout(() => {
        let answer = `In systems engineering, this trade-off is critical. When designing ${
          currentTrack || "distributed architectures"
        }, prioritizing bounded state, deterministic interfaces, and isolated failure domains prevents cascading deadlocks under load.`;

        if (userText.toLowerCase().includes("attention") || userText.toLowerCase().includes("transformer")) {
          answer = "Self-attention computes dynamic weights based on token relevance via QK^T / sqrt(d_k). The scaling factor sqrt(d_k) keeps gradients from vanishing when dimensionality grows large.";
        } else if (userText.toLowerCase().includes("git") || userText.toLowerCase().includes("tree")) {
          answer = "Git objects are content-addressed: hashing the raw content produces the object's ID. Blobs hold data; trees pair those blob hashes with filenames and permission modes.";
        } else if (userText.toLowerCase().includes("debate") || userText.toLowerCase().includes("consensus")) {
          answer = "In Multi-Agent Debate, having opposing agents challenge each other's claims forces them to articulate explicit citations and edge-case assumptions, mitigating hallucination bias.";
        }

        setMessages((prev) => [
          ...prev,
          {
            id: `a-${Date.now()}`,
            role: "assistant",
            content: answer
          }
        ]);
        setTokensRemaining((prev) => Math.max(prev - 120, 0));
      }, 700);
    } finally {
      setIsTyping(false);
    }
  };

  return (
    <>
      {/* Floating Toggle Button */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="fixed bottom-6 right-6 z-40 flex items-center gap-2 px-4 py-3 rounded-full bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold shadow-2xl shadow-cyan-500/30 transition-transform hover:scale-105"
      >
        <Bot className="w-5 h-5" />
        <span className="text-xs font-mono">AI Systems Tutor</span>
      </button>

      {/* Floating Chat Drawer */}
      {isOpen && (
        <div className="fixed bottom-20 right-6 z-50 w-96 max-w-[calc(100vw-2rem)] h-[520px] glass-panel rounded-2xl border border-white/15 flex flex-col shadow-2xl overflow-hidden animate-in fade-in slide-in-from-bottom-5">
          {/* Drawer Header */}
          <div className="flex items-center justify-between px-4 py-3 bg-black/60 border-b border-white/10">
            <div className="flex items-center gap-2">
              <div className="p-1.5 rounded-lg bg-cyan-500/20 text-cyan-400">
                <Sparkles className="w-4 h-4" />
              </div>
              <div>
                <h4 className="text-xs font-bold text-white">FromScratch AI Tutor</h4>
                <div className="flex items-center gap-1 text-[10px] text-slate-400">
                  <Coins className="w-3 h-3 text-amber-400" />
                  <span>{tokensRemaining.toLocaleString()} tokens remaining</span>
                </div>
              </div>
            </div>
            <button
              onClick={() => setIsOpen(false)}
              className="p-1 rounded-lg hover:bg-white/10 text-slate-400 hover:text-white transition"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Messages list */}
          <div className="flex-1 overflow-y-auto p-4 space-y-3 font-sans text-xs">
            {messages.map((m) => {
              if (m.role === "system") {
                return (
                  <div
                    key={m.id}
                    className="p-3 rounded-xl bg-rose-950/40 border border-rose-500/30 text-rose-200 flex items-start gap-2"
                  >
                    <ShieldAlert className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                    <div>{m.content}</div>
                  </div>
                );
              }

              const isUser = m.role === "user";
              return (
                <div
                  key={m.id}
                  className={`flex ${isUser ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 leading-relaxed ${
                      isUser
                        ? "bg-cyan-500 text-slate-950 font-medium rounded-tr-none"
                        : "bg-white/10 text-slate-100 border border-white/10 rounded-tl-none"
                    }`}
                  >
                    {m.content}
                  </div>
                </div>
              );
            })}
            {isTyping && (
              <div className="flex justify-start">
                <div className="bg-white/10 text-slate-400 border border-white/10 rounded-2xl rounded-tl-none px-3.5 py-2 flex items-center gap-1 text-xs">
                  <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-bounce" />
                  <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-bounce [animation-delay:0.2s]" />
                  <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-bounce [animation-delay:0.4s]" />
                </div>
              </div>
            )}
          </div>

          {/* Input Form */}
          <form
            onSubmit={handleSend}
            className="p-3 bg-black/60 border-t border-white/10 flex items-center gap-2"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask an architectural question..."
              className="flex-1 bg-white/5 border border-white/10 rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-cyan-400/50"
            />
            <button
              type="submit"
              disabled={!input.trim() || isTyping}
              className="p-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold transition disabled:opacity-40"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      )}
    </>
  );
}
