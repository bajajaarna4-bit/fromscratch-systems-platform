"use client";

import React, { useState } from "react";
import Link from "next/link";
import Header from "@/components/navigation/Header";
import Footer from "@/components/navigation/Footer";
import Hero3DCanvas from "@/components/hero/Hero3DCanvas";
import AITutorDock from "@/components/tutor/AITutorDock";
import ArchitectureDiagram from "@/components/diagrams/ArchitectureDiagram";
import { TRACKS } from "@/lib/tracks-data";
import {
  ArrowRight,
  Sparkles,
  Layers,
  Terminal,
  Users,
  Shield,
  Cpu,
  Bot,
  GitPullRequest,
  Globe,
  Play,
  CheckCircle2,
  Code2,
  Activity
} from "lucide-react";

const ICON_MAP: Record<string, React.ReactNode> = {
  Users: <Users className="w-5 h-5" />,
  Cpu: <Cpu className="w-5 h-5" />,
  Bot: <Bot className="w-5 h-5" />,
  Terminal: <Terminal className="w-5 h-5" />,
  GitPullRequest: <GitPullRequest className="w-5 h-5" />,
  Globe: <Globe className="w-5 h-5" />
};

export default function LandingPage() {
  const [selectedStoryTrack, setSelectedStoryTrack] = useState(0);
  const activeTrack = TRACKS[selectedStoryTrack] || TRACKS[0];
  const activeDiagram = activeTrack.modules[0]?.lessons.find((l) => l.diagram)?.diagram;

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col relative selection:bg-cyan-500/20 selection:text-cyan-400">
      <Header />

      {/* HERO SECTION */}
      <section className="relative min-h-[90vh] flex items-center justify-center overflow-hidden px-4 sm:px-6">
        {/* 3D Particle Constellation Canvas */}
        <Hero3DCanvas />

        {/* Ambient Radial Mesh Glows */}
        <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[350px] bg-gradient-to-tr from-cyan-500/15 via-indigo-500/15 to-rose-500/10 blur-[130px] rounded-full pointer-events-none" />

        <div className="max-w-4xl mx-auto text-center space-y-6 relative z-10 py-16">
          {/* Top Pill */}
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/5 border border-white/10 backdrop-blur-md text-xs font-mono text-cyan-300 shadow-xl shadow-cyan-500/10">
            <Sparkles className="w-3.5 h-3.5 text-cyan-400" />
            <span>Interactive Systems Engineering Platform</span>
          </div>

          {/* Staggered Headline */}
          <h1 className="text-4xl sm:text-6xl md:text-7xl font-extrabold text-white tracking-tight leading-[1.08]">
            Build Industry-Defining Systems{" "}
            <span className="bg-gradient-to-r from-cyan-400 via-indigo-300 to-rose-400 bg-clip-text text-transparent">
              From Scratch
            </span>
          </h1>

          {/* Subtitle */}
          <p className="text-base sm:text-lg md:text-xl text-slate-300 max-w-2xl mx-auto font-normal leading-relaxed">
            Master the deep mechanics of multi-agent debate systems, raw LLMs, AI assistants, agentic IDEs, git engines, and edge cloud runtimes by implementing every layer from zero.
          </p>

          {/* Primary CTAs */}
          <div className="flex flex-wrap items-center justify-center gap-4 pt-4">
            <Link
              href="/tracks"
              className="px-8 py-3.5 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-sm transition shadow-2xl shadow-cyan-500/30 flex items-center gap-2 hover:scale-[1.02]"
            >
              <span>Explore All 6 Tracks</span>
              <ArrowRight className="w-4 h-4" />
            </Link>

            <Link
              href="/debate"
              className="px-7 py-3.5 rounded-xl bg-white/10 hover:bg-white/15 text-white font-semibold text-sm transition border border-white/15 backdrop-blur-md flex items-center gap-2 hover:border-white/30"
            >
              <Users className="w-4 h-4 text-indigo-400" />
              <span>Launch Live Multi-Agent Arena</span>
            </Link>
          </div>

          {/* Platform Trust Highlights */}
          <div className="pt-10 flex flex-wrap items-center justify-center gap-6 sm:gap-10 text-xs font-mono text-slate-400">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              <span>Runnable Monaco Sandboxes</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-cyan-400" />
              <span>Step-Through Diagrams</span>
            </div>
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-indigo-400" />
              <span>OWASP ASVS L2 Certified</span>
            </div>
          </div>
        </div>
      </section>

      {/* SCROLL STORYTELLING: INTERACTIVE TRACK STORY SHOWCASE */}
      <section className="py-20 px-4 sm:px-6 max-w-7xl mx-auto w-full space-y-12">
        <div className="text-center max-w-3xl mx-auto space-y-3">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 text-xs font-mono">
            <Activity className="w-3.5 h-3.5" />
            <span>Interactive Architecture Storytelling</span>
          </div>
          <h2 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
            See the Core Mechanics in Motion
          </h2>
          <p className="text-sm text-slate-300">
            Select a system below to inspect its data flow, internal state transitions, and step-through execution.
          </p>
        </div>

        {/* Track selector tabs */}
        <div className="flex flex-wrap items-center justify-center gap-2">
          {TRACKS.map((t, idx) => (
            <button
              key={t.id}
              onClick={() => setSelectedStoryTrack(idx)}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-mono transition border ${
                selectedStoryTrack === idx
                  ? "bg-white/15 text-white border-cyan-400/60 font-bold shadow-lg"
                  : "bg-white/[0.03] text-slate-400 border-white/5 hover:bg-white/10 hover:text-white"
              }`}
            >
              <span style={{ color: t.accentColor }}>{ICON_MAP[t.iconName]}</span>
              <span>{t.title}</span>
            </button>
          ))}
        </div>

        {/* Selected Track Story Card & Interactive Diagram */}
        <div className="glass-panel rounded-3xl p-6 sm:p-8 border border-white/10 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span
                  className="px-2.5 py-0.5 rounded text-[10px] font-mono font-bold uppercase"
                  style={{ backgroundColor: activeTrack.accentBg, color: activeTrack.accentColor }}
                >
                  Track {activeTrack.id.replace("track-", "#")}
                </span>
                <span className="text-xs text-slate-400 font-mono">
                  {activeTrack.difficulty} • {activeTrack.totalLessons} Lessons
                </span>
              </div>
              <h3 className="text-2xl font-bold text-white">{activeTrack.title}</h3>
              <p className="text-xs text-slate-300 max-w-2xl">{activeTrack.description}</p>
            </div>

            <Link
              href={`/tracks/${activeTrack.slug}`}
              className="px-5 py-2.5 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs transition flex items-center gap-2 shrink-0 self-start sm:self-auto"
            >
              <span>Open Track Syllabus</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {/* Embedded Diagram */}
          {activeDiagram && (
            <ArchitectureDiagram diagram={activeDiagram} accentColor={activeTrack.accentColor} />
          )}
        </div>
      </section>

      {/* THE 6 TRACKS CURRICULUM GRID */}
      <section className="py-20 px-4 sm:px-6 max-w-7xl mx-auto w-full space-y-12">
        <div className="text-center max-w-2xl mx-auto space-y-3">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/20 text-cyan-400 text-xs font-mono">
            <Layers className="w-3.5 h-3.5" />
            <span>Comprehensive Syllabus</span>
          </div>
          <h2 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
            The Six Core Systems
          </h2>
          <p className="text-sm text-slate-300">
            From foundational transformer attention mathematics to distributed cloud routing and git packfiles.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {TRACKS.map((track) => (
            <Link
              key={track.id}
              href={`/tracks/${track.slug}`}
              className="glass-panel glass-panel-hover rounded-2xl p-6 border border-white/10 flex flex-col justify-between group relative overflow-hidden"
            >
              <div
                className="absolute -top-12 -right-12 w-32 h-32 rounded-full blur-2xl pointer-events-none opacity-20 group-hover:opacity-40 transition-opacity"
                style={{ backgroundColor: track.accentColor }}
              />

              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <div
                    className="p-3 rounded-xl border flex items-center justify-center transition-transform group-hover:scale-110"
                    style={{
                      backgroundColor: track.accentBg,
                      borderColor: `${track.accentColor}40`,
                      color: track.accentColor
                    }}
                  >
                    {ICON_MAP[track.iconName] || <Layers className="w-5 h-5" />}
                  </div>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded-full border border-white/10 bg-white/5 text-slate-300">
                    {track.difficulty}
                  </span>
                </div>

                <div>
                  <h3 className="text-lg font-bold text-white group-hover:text-cyan-300 transition-colors">
                    {track.title}
                  </h3>
                  <p className="text-xs text-slate-400 mt-1 line-clamp-2 leading-relaxed">
                    {track.tagline}
                  </p>
                </div>

                <div className="flex items-center gap-4 text-xs font-mono text-slate-400 pt-2 border-t border-white/5">
                  <span>{track.totalLessons} Lessons</span>
                  <span>~{track.estimatedHours}h Total</span>
                </div>
              </div>

              <div className="pt-4 mt-4 border-t border-white/10 flex items-center justify-between text-xs font-semibold text-cyan-400 group-hover:translate-x-1 transition-transform">
                <span>Start Track</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* LIVE DEBATE TEASER BANNER */}
      <section className="py-16 px-4 sm:px-6 max-w-7xl mx-auto w-full">
        <div className="glass-panel rounded-3xl p-8 sm:p-12 border border-indigo-500/30 bg-indigo-950/20 relative overflow-hidden flex flex-col md:flex-row items-center justify-between gap-8 shadow-2xl">
          <div className="space-y-3 max-w-xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/20 text-indigo-300 text-xs font-mono">
              <Users className="w-3.5 h-3.5" />
              <span>Interactive Demonstration</span>
            </div>
            <h2 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
              Experience the Multi-Agent Debate Arena
            </h2>
            <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
              Watch autonomous LLM agents challenge trade-offs in real time. Proponents, opponents, and judges debate software engineering propositions with real-time scoring.
            </p>
          </div>

          <Link
            href="/debate"
            className="px-8 py-4 rounded-xl bg-gradient-to-r from-indigo-500 to-cyan-500 hover:from-indigo-400 hover:to-cyan-400 text-slate-950 font-bold text-sm transition shadow-2xl shadow-indigo-500/30 flex items-center gap-2 shrink-0 hover:scale-105"
          >
            <Play className="w-4 h-4 fill-current" />
            <span>Launch Debate Arena</span>
          </Link>
        </div>
      </section>

      <AITutorDock currentTrack="Platform Overview" currentLesson="Landing Page" />
      <Footer />
    </div>
  );
}
