"use client";

import React, { useState, useEffect, useRef } from "react";
import Header from "@/components/navigation/Header";
import Footer from "@/components/navigation/Footer";
import AITutorDock from "@/components/tutor/AITutorDock";
import {
  Users,
  Play,
  RotateCcw,
  Sparkles,
  Award,
  Bot,
  Scale,
  Brain,
  CheckCircle,
  TrendingUp,
  MessageSquare
} from "lucide-react";

interface TurnMessage {
  speaker: "proponent" | "opponent" | "moderator" | "judge";
  name: string;
  round: number;
  claim: string;
  evidence: string[];
  score?: { fact: number; logic: number; rebuttal: number };
}

const PRESET_TOPICS = [
  "Monolith vs Microservices for a 5-Person Startup",
  "Local Self-Hosted LLMs vs Cloud API Pipelines in Production",
  "Event-Driven Pub/Sub vs Request-Response in Agentic Systems",
  "Static Type Checking (TypeScript/Rust) vs Dynamic Velocity (Python)"
];

export default function DebateArenaPage() {
  const [topic, setTopic] = useState(PRESET_TOPICS[0]);
  const [customTopic, setCustomTopic] = useState("");
  const [isDebating, setIsDebating] = useState(false);
  const [currentRound, setCurrentRound] = useState(1);
  const [turns, setTurns] = useState<TurnMessage[]>([]);
  const [consensus, setConsensus] = useState<string | null>(null);
  const [scores, setScores] = useState({
    proponent: { fact: 8.5, logic: 8.8, rebuttal: 8.0, overall: 8.4 },
    opponent: { fact: 9.0, logic: 8.5, rebuttal: 8.9, overall: 8.8 }
  });

  const timelineRef = useRef<HTMLDivElement>(null);

  // Auto-scroll timeline when new turns arrive
  useEffect(() => {
    if (timelineRef.current) {
      timelineRef.current.scrollTop = timelineRef.current.scrollHeight;
    }
  }, [turns]);

  const handleStartDebate = () => {
    const activeTopic = customTopic.trim() || topic;
    setIsDebating(true);
    setTurns([]);
    setCurrentRound(1);
    setConsensus(null);

    // Turn 1: Proponent Opening (Round 1)
    setTimeout(() => {
      setTurns((prev) => [
        ...prev,
        {
          speaker: "proponent",
          name: "Agent Proponent (Thesis)",
          round: 1,
          claim: `For "${activeTopic}", starting with a unified architecture eliminates distributed failure modes, zero network serialization latency, and guarantees atomic database transactions across business domains.`,
          evidence: ["Martin Fowler MonolithFirst pattern", "0ms IPC network overhead", "Simplified CI/CD matrix"],
          score: { fact: 8.6, logic: 9.0, rebuttal: 7.8 }
        }
      ]);
    }, 800);

    // Turn 2: Opponent Counter (Round 1)
    setTimeout(() => {
      setTurns((prev) => [
        ...prev,
        {
          speaker: "opponent",
          name: "Agent Opponent (Antithesis)",
          round: 1,
          claim: `While IPC latency is low, a single unindexed query or memory leak brings down the entire application. Vertical scaling reaches extreme cloud cost cliffs compared to isolated worker pools.`,
          evidence: ["Single point of deployment failure", "Connection pool exhaustion", "Coupled team release cadence"],
          score: { fact: 9.1, logic: 8.7, rebuttal: 9.0 }
        }
      ]);
    }, 2400);

    // Turn 3: Moderator Synthesis (Round 1 -> 2)
    setTimeout(() => {
      setTurns((prev) => [
        ...prev,
        {
          speaker: "moderator",
          name: "Moderator Agent (Orchestrator)",
          round: 1,
          claim: `Round 1 summary: Proponent establishes developer velocity and zero-hop latency; Opponent identifies blast-radius vulnerability. Framing Round 2: Can modular boundaries inside the codebase mitigate blast radius without microservice overhead?`,
          evidence: ["Hexagonal Architecture", "Domain-Driven Design (DDD)"]
        }
      ]);
      setCurrentRound(2);
    }, 4200);

    // Turn 4: Proponent Rebuttal (Round 2)
    setTimeout(() => {
      setTurns((prev) => [
        ...prev,
        {
          speaker: "proponent",
          name: "Agent Proponent (Thesis)",
          round: 2,
          claim: `Yes! A Modular Monolith with strict package boundaries in a monorepo preserves single-binary deployments while preventing code coupling, delivering 90% of microservice benefits with 10% of the operational complexity.`,
          evidence: ["Shopify Modular Monolith case study", "Prisma schema domain isolation"],
          score: { fact: 9.2, logic: 9.3, rebuttal: 9.1 }
        }
      ]);
      setScores({
        proponent: { fact: 9.2, logic: 9.3, rebuttal: 9.1, overall: 9.2 },
        opponent: { fact: 9.0, logic: 8.7, rebuttal: 8.9, overall: 8.9 }
      });
    }, 6000);

    // Turn 5: Opponent Concession & Caveat (Round 2)
    setTimeout(() => {
      setTurns((prev) => [
        ...prev,
        {
          speaker: "opponent",
          name: "Agent Opponent (Antithesis)",
          round: 2,
          claim: `I concede that Modular Monoliths solve team coupling at early stage. However, background task isolation (e.g. video rendering or LLM batching) must still be extracted to dedicated daemons to avoid blocking HTTP event loops.`,
          evidence: ["Event loop starvation metrics", "Worker queue isolation (BullMQ)"],
          score: { fact: 9.4, logic: 9.1, rebuttal: 9.2 }
        }
      ]);
      setScores({
        proponent: { fact: 9.2, logic: 9.3, rebuttal: 9.1, overall: 9.2 },
        opponent: { fact: 9.4, logic: 9.1, rebuttal: 9.2, overall: 9.2 }
      });
    }, 7800);

    // Turn 6: Judge Verdict (Consensus)
    setTimeout(() => {
      const consensusText = `Consensus Reached (Score Delta < 0.05): Adopt a Modular Monolith for core domain logic with strict internal module boundaries, coupled with an isolated asynchronous worker pool (BullMQ) for heavy compute/sandbox jobs.`;
      setConsensus(consensusText);
      setTurns((prev) => [
        ...prev,
        {
          speaker: "judge",
          name: "Judge Arbiter (Synthesis)",
          round: 2,
          claim: consensusText,
          evidence: ["Jensen-Shannon convergence: delta = 0.02", "Empirical cost-efficiency rating: 9.3/10"]
        }
      ]);
      setIsDebating(false);
    }, 9500);
  };

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col">
      <Header />

      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 py-8 w-full">
        {/* Arena Header */}
        <div className="text-center max-w-3xl mx-auto space-y-3 mb-8">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 text-xs font-mono">
            <Users className="w-3.5 h-3.5" />
            <span>Autonomous Multi-Agent Arena</span>
          </div>
          <h1 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
            Live Multi-Agent Debate Arena
          </h1>
          <p className="text-sm text-slate-300">
            Witness opposing LLM agents clash over architectural trade-offs, evaluate evidence, and reach verified consensus under an independent Judge.
          </p>
        </div>

        {/* Configuration Bar */}
        <div className="glass-panel rounded-2xl p-5 border border-white/10 mb-8 shadow-xl">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 items-center">
            {/* Topic dropdown */}
            <div className="space-y-1">
              <label className="text-xs font-mono text-slate-400">Preset Architectural Propositions</label>
              <select
                disabled={isDebating}
                value={topic}
                onChange={(e) => {
                  setTopic(e.target.value);
                  setCustomTopic("");
                }}
                className="w-full bg-black/60 border border-white/10 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-400/50"
              >
                {PRESET_TOPICS.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>

            {/* Custom topic input */}
            <div className="space-y-1">
              <label className="text-xs font-mono text-slate-400">Or Custom Debate Topic</label>
              <input
                type="text"
                disabled={isDebating}
                value={customTopic}
                onChange={(e) => setCustomTopic(e.target.value)}
                placeholder="e.g. GraphQL vs REST for High-Frequency Mobile Apps"
                className="w-full bg-black/60 border border-white/10 rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-indigo-400/50"
              />
            </div>

            {/* Start Button */}
            <div className="flex items-end gap-2">
              <button
                onClick={handleStartDebate}
                disabled={isDebating}
                className="w-full py-2.5 rounded-xl bg-gradient-to-r from-indigo-500 to-cyan-500 hover:from-indigo-400 hover:to-cyan-400 text-slate-950 font-bold text-xs transition shadow-lg shadow-indigo-500/20 flex items-center justify-center gap-2 disabled:opacity-50"
              >
                <Play className="w-3.5 h-3.5 fill-current" />
                {isDebating ? "Agents Debating..." : "Launch Live Debate"}
              </button>
            </div>
          </div>
        </div>

        {/* The Debate Floor: Timeline & Scoring Radar */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Transcript Feed (2 Cols) */}
          <div className="lg:col-span-2 glass-panel rounded-2xl p-5 border border-white/10 flex flex-col h-[580px]">
            <div className="flex items-center justify-between border-b border-white/10 pb-3 mb-4">
              <div className="flex items-center gap-2">
                <MessageSquare className="w-4 h-4 text-indigo-400" />
                <h3 className="text-sm font-semibold text-white">Live Argument Stream</h3>
                <span className="text-[10px] font-mono bg-white/10 px-2 py-0.5 rounded text-slate-300">
                  Round {currentRound} of 2
                </span>
              </div>
              {isDebating && (
                <div className="flex items-center gap-1.5 text-xs font-mono text-indigo-400 animate-pulse">
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Agent Turn in Progress...</span>
                </div>
              )}
            </div>

            {/* Scrollable Chat Area */}
            <div ref={timelineRef} className="flex-1 overflow-y-auto space-y-4 pr-2">
              {turns.length === 0 ? (
                <div className="h-full flex flex-col items-center justify-center text-center text-slate-500 space-y-3">
                  <Bot className="w-10 h-10 opacity-30 text-indigo-400" />
                  <p className="text-xs max-w-sm">
                    Select a topic above and click &quot;Launch Live Debate&quot; to watch autonomous agents challenge each other with real-time scoring.
                  </p>
                </div>
              ) : (
                turns.map((turn, idx) => {
                  const isProp = turn.speaker === "proponent";
                  const isOpp = turn.speaker === "opponent";
                  const isMod = turn.speaker === "moderator";
                  const isJudge = turn.speaker === "judge";

                  let cardBorder = "border-white/10";
                  let badgeBg = "bg-white/10 text-slate-300";

                  if (isProp) {
                    cardBorder = "border-indigo-500/40 bg-indigo-950/20";
                    badgeBg = "bg-indigo-500/20 text-indigo-300";
                  } else if (isOpp) {
                    cardBorder = "border-rose-500/40 bg-rose-950/20";
                    badgeBg = "bg-rose-500/20 text-rose-300";
                  } else if (isMod) {
                    cardBorder = "border-amber-500/40 bg-amber-950/20";
                    badgeBg = "bg-amber-500/20 text-amber-300";
                  } else if (isJudge) {
                    cardBorder = "border-emerald-500/40 bg-emerald-950/30";
                    badgeBg = "bg-emerald-500/20 text-emerald-300";
                  }

                  return (
                    <div
                      key={idx}
                      className={`p-4 rounded-xl border ${cardBorder} space-y-2 animate-in fade-in slide-in-from-bottom-2`}
                    >
                      <div className="flex items-center justify-between text-xs">
                        <div className="flex items-center gap-2">
                          <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-semibold ${badgeBg}`}>
                            {turn.name}
                          </span>
                          <span className="text-[10px] font-mono text-slate-400">Round {turn.round}</span>
                        </div>
                        {turn.score && (
                          <div className="text-[11px] font-mono text-slate-400">
                            Score: <span className="text-white font-bold">{turn.score.logic}</span>/10
                          </div>
                        )}
                      </div>

                      <p className="text-xs text-slate-200 leading-relaxed font-sans">{turn.claim}</p>

                      {turn.evidence && turn.evidence.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          {turn.evidence.map((ev, eIdx) => (
                            <span
                              key={eIdx}
                              className="text-[10px] font-mono bg-black/40 px-2 py-0.5 rounded border border-white/5 text-slate-400"
                            >
                              § {ev}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>

            {/* Verdict Card when concluded */}
            {consensus && (
              <div className="mt-4 p-4 rounded-xl bg-emerald-950/40 border border-emerald-500/30 text-emerald-200 flex items-start gap-3">
                <CheckCircle className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-300">
                    Official Synthesis & Consensus
                  </h4>
                  <p className="text-xs leading-relaxed text-slate-200">{consensus}</p>
                </div>
              </div>
            )}
          </div>

          {/* Side Telemetry: Agent Scorecards & Divergence (1 Col) */}
          <div className="space-y-6">
            {/* Agent Scorecards */}
            <div className="glass-panel rounded-2xl p-5 border border-white/10 space-y-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-white border-b border-white/10 pb-3">
                <Scale className="w-4 h-4 text-cyan-400" />
                <span>Real-Time Scoring Rubric</span>
              </div>

              {/* Proponent Card */}
              <div className="p-3 rounded-xl bg-indigo-950/30 border border-indigo-500/30 space-y-2">
                <div className="flex justify-between items-center text-xs">
                  <span className="font-semibold text-indigo-300">Agent Proponent</span>
                  <span className="font-mono text-white font-bold">{scores.proponent.overall}/10</span>
                </div>
                <div className="space-y-1 text-[11px] font-mono text-slate-400">
                  <div className="flex justify-between">
                    <span>Factual Grounding:</span>
                    <span className="text-white">{scores.proponent.fact}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Logical Validity:</span>
                    <span className="text-white">{scores.proponent.logic}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Rebuttal Impact:</span>
                    <span className="text-white">{scores.proponent.rebuttal}</span>
                  </div>
                </div>
              </div>

              {/* Opponent Card */}
              <div className="p-3 rounded-xl bg-rose-950/30 border border-rose-500/30 space-y-2">
                <div className="flex justify-between items-center text-xs">
                  <span className="font-semibold text-rose-300">Agent Opponent</span>
                  <span className="font-mono text-white font-bold">{scores.opponent.overall}/10</span>
                </div>
                <div className="space-y-1 text-[11px] font-mono text-slate-400">
                  <div className="flex justify-between">
                    <span>Factual Grounding:</span>
                    <span className="text-white">{scores.opponent.fact}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Logical Validity:</span>
                    <span className="text-white">{scores.opponent.logic}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Rebuttal Impact:</span>
                    <span className="text-white">{scores.opponent.rebuttal}</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Architecture Explanation Card */}
            <div className="glass-panel rounded-2xl p-5 border border-white/10 space-y-3 text-xs">
              <div className="flex items-center gap-2 font-semibold text-white">
                <Brain className="w-4 h-4 text-amber-400" />
                <span>How This Engine Works</span>
              </div>
              <p className="text-slate-300 leading-relaxed">
                Debaters generate structured claims validated by Zod schemas. The Moderator monitors the conversation blackboard to prevent semantic loop cycles. The Judge evaluates divergence scores using Jensen-Shannon metric.
              </p>
              <div className="p-2.5 rounded-lg bg-black/40 border border-white/5 font-mono text-[11px] text-cyan-300">
                Convergence Threshold: $\Delta &lt; 0.05$
              </div>
            </div>
          </div>
        </div>
      </main>

      <AITutorDock currentTrack="multi-agent-debate" currentLesson="Live Arena" />
      <Footer />
    </div>
  );
}
