"use client";

import React, { useState } from "react";
import Link from "next/link";
import Header from "@/components/navigation/Header";
import Footer from "@/components/navigation/Footer";
import AITutorDock from "@/components/tutor/AITutorDock";
import { TRACKS } from "@/lib/tracks-data";
import {
  Layers,
  ArrowRight,
  Clock,
  BookOpen,
  Award,
  Search,
  Filter,
  Users,
  Cpu,
  Bot,
  Terminal,
  GitPullRequest,
  Globe
} from "lucide-react";

const ICON_MAP: Record<string, React.ReactNode> = {
  Users: <Users className="w-5 h-5" />,
  Cpu: <Cpu className="w-5 h-5" />,
  Bot: <Bot className="w-5 h-5" />,
  Terminal: <Terminal className="w-5 h-5" />,
  GitPullRequest: <GitPullRequest className="w-5 h-5" />,
  Globe: <Globe className="w-5 h-5" />
};

export default function TracksDirectoryPage() {
  const [filter, setFilter] = useState<string>("all");
  const [query, setQuery] = useState<string>("");

  const filteredTracks = TRACKS.filter((t) => {
    const matchesDifficulty =
      filter === "all" || t.difficulty.toLowerCase() === filter.toLowerCase();
    const matchesSearch =
      t.title.toLowerCase().includes(query.toLowerCase()) ||
      t.tagline.toLowerCase().includes(query.toLowerCase()) ||
      t.description.toLowerCase().includes(query.toLowerCase());
    return matchesDifficulty && matchesSearch;
  });

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col">
      <Header />

      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 py-12 w-full">
        {/* Page Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4 mb-12">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/20 text-cyan-400 text-xs font-mono">
            <Layers className="w-3.5 h-3.5" />
            <span>Complete Engineering Curriculum</span>
          </div>
          <h1 className="text-3xl sm:text-5xl font-extrabold text-white tracking-tight">
            Build Major Systems From Scratch
          </h1>
          <p className="text-base text-slate-300 leading-relaxed">
            Six comprehensive, production-grade tracks. Every track features deep foundational theory, runnable Monaco code playgrounds, step-through interactive architecture diagrams, quizzes, and a final capstone project.
          </p>
        </div>

        {/* Filter and Search Bar */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-4 mb-8 glass-panel p-4 rounded-2xl border border-white/10">
          <div className="relative w-full sm:w-80">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search tracks, concepts, algorithms..."
              className="w-full bg-black/40 border border-white/10 rounded-xl pl-9 pr-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-cyan-400/50"
            />
          </div>

          <div className="flex items-center gap-2 w-full sm:w-auto overflow-x-auto">
            <Filter className="w-3.5 h-3.5 text-slate-400 shrink-0" />
            {["all", "intermediate", "advanced"].map((lvl) => (
              <button
                key={lvl}
                onClick={() => setFilter(lvl)}
                className={`px-3 py-1.5 rounded-lg text-xs font-mono capitalize transition ${
                  filter === lvl
                    ? "bg-cyan-500 text-slate-950 font-bold"
                    : "text-slate-400 hover:text-white hover:bg-white/5"
                }`}
              >
                {lvl}
              </button>
            ))}
          </div>
        </div>

        {/* 6 Tracks Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredTracks.map((track) => (
            <div
              key={track.id}
              className="glass-panel glass-panel-hover rounded-2xl p-6 border border-white/10 flex flex-col justify-between relative overflow-hidden group"
            >
              {/* Background ambient accent glow */}
              <div
                className="absolute -top-16 -right-16 w-36 h-36 rounded-full blur-3xl pointer-events-none transition-opacity opacity-20 group-hover:opacity-40"
                style={{ backgroundColor: track.accentColor }}
              />

              <div className="space-y-4">
                {/* Header row: Icon & Difficulty */}
                <div className="flex items-center justify-between">
                  <div
                    className="p-3 rounded-xl border flex items-center justify-center transition-transform group-hover:scale-105"
                    style={{
                      backgroundColor: track.accentBg,
                      borderColor: `${track.accentColor}40`,
                      color: track.accentColor
                    }}
                  >
                    {ICON_MAP[track.iconName] || <Layers className="w-5 h-5" />}
                  </div>

                  <span className="text-[11px] font-mono px-2.5 py-0.5 rounded-full border border-white/10 bg-white/5 text-slate-300">
                    {track.difficulty}
                  </span>
                </div>

                {/* Track Title & Tagline */}
                <div>
                  <h3 className="text-xl font-bold text-white group-hover:text-cyan-300 transition-colors">
                    {track.title}
                  </h3>
                  <p className="text-xs text-slate-400 mt-1 line-clamp-2 leading-relaxed">
                    {track.tagline}
                  </p>
                </div>

                {/* Meta badges: Lessons & Duration */}
                <div className="flex items-center gap-4 text-xs font-mono text-slate-400 pt-1 border-t border-white/5">
                  <span className="flex items-center gap-1.5">
                    <BookOpen className="w-3.5 h-3.5 text-cyan-400" />
                    {track.totalLessons} Lessons
                  </span>
                  <span className="flex items-center gap-1.5">
                    <Clock className="w-3.5 h-3.5 text-amber-400" />
                    ~{track.estimatedHours}h Total
                  </span>
                </div>

                {/* Capstone Preview */}
                <div className="p-3 rounded-xl bg-black/40 border border-white/5 space-y-1">
                  <div className="flex items-center gap-1 text-[10px] font-mono text-amber-400 uppercase tracking-wider">
                    <Award className="w-3 h-3" />
                    <span>Capstone Project</span>
                  </div>
                  <div className="text-xs font-semibold text-slate-200">
                    {track.capstone.title}
                  </div>
                </div>
              </div>

              {/* Bottom CTA */}
              <div className="pt-6 mt-6 border-t border-white/10 flex items-center justify-between">
                <Link
                  href={`/tracks/${track.slug}`}
                  className="w-full py-2.5 px-4 rounded-xl text-xs font-semibold text-center flex items-center justify-center gap-1.5 transition text-white border border-white/15 hover:border-white/30 hover:bg-white/5"
                >
                  <span>Explore Syllabus</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>
          ))}
        </div>
      </main>

      <AITutorDock currentTrack="All Tracks" currentLesson="Curriculum Directory" />
      <Footer />
    </div>
  );
}
