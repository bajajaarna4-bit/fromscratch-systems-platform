"use client";

import React from "react";
import Link from "next/link";
import { notFound } from "next/navigation";
import Header from "@/components/navigation/Header";
import Footer from "@/components/navigation/Footer";
import AITutorDock from "@/components/tutor/AITutorDock";
import ArchitectureDiagram from "@/components/diagrams/ArchitectureDiagram";
import { getTrackBySlug } from "@/lib/tracks-data";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Clock,
  Award,
  CheckCircle,
  PlayCircle,
  Terminal,
  Activity
} from "lucide-react";

export default function TrackOverviewPage({ params }: { params: { slug: string } }) {
  const track = getTrackBySlug(params.slug);

  if (!track) {
    return notFound();
  }

  // Find first full lesson for quick start
  const firstLesson = track.modules[0]?.lessons[0];
  const sampleDiagram = track.modules[0]?.lessons.find((l) => l.diagram)?.diagram;

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col">
      <Header />

      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 py-8 w-full space-y-10">
        {/* Breadcrumb Navigation */}
        <div className="flex items-center gap-2 text-xs font-mono text-slate-400">
          <Link href="/tracks" className="hover:text-cyan-400 flex items-center gap-1">
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Curriculum</span>
          </Link>
          <span>/</span>
          <span className="text-white">{track.title}</span>
        </div>

        {/* Track Hero Banner */}
        <div className="glass-panel rounded-3xl p-6 sm:p-10 border border-white/10 relative overflow-hidden shadow-2xl">
          <div
            className="absolute top-0 right-0 w-96 h-96 rounded-full blur-3xl pointer-events-none opacity-20"
            style={{ backgroundColor: track.accentColor }}
          />

          <div className="max-w-3xl space-y-4">
            <div className="flex flex-wrap items-center gap-2.5">
              <span
                className="px-3 py-1 rounded-full text-xs font-mono font-bold uppercase tracking-wider"
                style={{ backgroundColor: track.accentBg, color: track.accentColor }}
              >
                Track {track.id.replace("track-", "#")}
              </span>
              <span className="px-3 py-1 rounded-full text-xs font-mono bg-white/5 border border-white/10 text-slate-300">
                {track.difficulty}
              </span>
              <span className="px-3 py-1 rounded-full text-xs font-mono bg-white/5 border border-white/10 text-slate-300 flex items-center gap-1">
                <Clock className="w-3 h-3 text-amber-400" />
                ~{track.estimatedHours} Hours
              </span>
              <span className="px-3 py-1 rounded-full text-xs font-mono bg-white/5 border border-white/10 text-slate-300 flex items-center gap-1">
                <BookOpen className="w-3 h-3 text-cyan-400" />
                {track.totalLessons} Lessons
              </span>
            </div>

            <h1 className="text-3xl sm:text-5xl font-extrabold text-white tracking-tight leading-tight">
              {track.title}
            </h1>

            <p className="text-base sm:text-lg text-slate-300 font-medium leading-relaxed">
              {track.tagline}
            </p>

            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed max-w-2xl">
              {track.description}
            </p>

            {firstLesson && (
              <div className="pt-4 flex flex-wrap items-center gap-3">
                <Link
                  href={`/tracks/${track.slug}/${firstLesson.slug}`}
                  className="px-6 py-3 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs transition shadow-xl shadow-cyan-500/20 flex items-center gap-2"
                >
                  <PlayCircle className="w-4 h-4 fill-current" />
                  <span>Start Lesson 1: {firstLesson.title}</span>
                </Link>
                {track.slug === "multi-agent-debate" && (
                  <Link
                    href="/debate"
                    className="px-5 py-3 rounded-xl bg-indigo-500/20 hover:bg-indigo-500/30 text-indigo-300 border border-indigo-500/40 font-semibold text-xs transition flex items-center gap-2"
                  >
                    <span>Launch Live Arena</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Interactive Architecture Simulation Section */}
        {sampleDiagram && (
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <Activity className="w-5 h-5 text-cyan-400" />
              <h2 className="text-xl font-bold text-white tracking-tight">
                Interactive System Architecture Simulator
              </h2>
            </div>
            <p className="text-xs text-slate-400">
              Scrub or step through the canonical architecture flow below to build an intuitive mental model.
            </p>
            <ArchitectureDiagram diagram={sampleDiagram} accentColor={track.accentColor} />
          </div>
        )}

        {/* Modules & Syllabus List */}
        <div className="space-y-6">
          <div className="flex items-center gap-2">
            <BookOpen className="w-5 h-5 text-cyan-400" />
            <h2 className="text-xl font-bold text-white tracking-tight">Complete Track Syllabus</h2>
          </div>

          <div className="space-y-6">
            {track.modules.map((mod, mIdx) => (
              <div
                key={mod.id}
                className="glass-panel rounded-2xl p-6 border border-white/10 space-y-4"
              >
                <div>
                  <h3 className="text-base font-bold text-white flex items-center gap-2">
                    <span className="text-xs font-mono text-cyan-400">Module {mIdx + 1}:</span>
                    {mod.title}
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">{mod.description}</p>
                </div>

                <div className="space-y-3 pt-2">
                  {mod.lessons.map((lesson) => (
                    <div
                      key={lesson.id}
                      className="p-4 rounded-xl bg-white/[0.02] border border-white/5 hover:border-white/15 transition flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 group"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-white/5 text-slate-400">
                            Lesson {lesson.orderIndex}
                          </span>
                          {lesson.isFullLesson ? (
                            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 font-semibold">
                              FULL LESSON + PLAYGROUND + QUIZ
                            </span>
                          ) : (
                            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-white/5 text-slate-500">
                              OUTLINE
                            </span>
                          )}
                          <span className="text-xs text-slate-400 flex items-center gap-1 font-mono">
                            <Clock className="w-3 h-3" />
                            {lesson.durationMins}m
                          </span>
                        </div>
                        <h4 className="text-sm font-semibold text-white group-hover:text-cyan-300 transition-colors">
                          {lesson.title}
                        </h4>
                        <p className="text-xs text-slate-400 max-w-2xl leading-relaxed">
                          {lesson.summary}
                        </p>
                      </div>

                      {lesson.isFullLesson ? (
                        <Link
                          href={`/tracks/${track.slug}/${lesson.slug}`}
                          className="px-4 py-2 rounded-lg bg-cyan-500/20 hover:bg-cyan-500 text-cyan-300 hover:text-slate-950 font-semibold text-xs border border-cyan-500/30 transition flex items-center gap-1.5 shrink-0"
                        >
                          <span>Open Lesson</span>
                          <ArrowRight className="w-3.5 h-3.5" />
                        </Link>
                      ) : (
                        <span className="text-[11px] font-mono text-slate-500 italic shrink-0">
                          Course Blueprint
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Capstone Project Brief */}
        <div className="glass-panel rounded-3xl p-6 sm:p-8 border border-amber-500/30 bg-amber-950/10 space-y-4">
          <div className="flex items-center gap-2 text-amber-400">
            <Award className="w-6 h-6" />
            <h3 className="text-lg font-bold">Track Capstone Project</h3>
          </div>

          <div className="space-y-2">
            <h4 className="text-base font-semibold text-white">{track.capstone.title}</h4>
            <p className="text-xs text-slate-300 leading-relaxed">{track.capstone.brief}</p>
          </div>

          {/* Functional Requirements */}
          <div className="space-y-2 pt-2">
            <h5 className="text-xs font-mono font-bold uppercase tracking-wider text-slate-300">
              Core Requirements
            </h5>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs">
              {track.capstone.requirements.map((req, rIdx) => (
                <div
                  key={rIdx}
                  className="flex items-start gap-2 p-2.5 rounded-lg bg-black/40 border border-white/5 text-slate-300"
                >
                  <CheckCircle className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                  <span>{req}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Evaluation Rubric */}
          <div className="space-y-2 pt-2">
            <h5 className="text-xs font-mono font-bold uppercase tracking-wider text-slate-300">
              Evaluation Rubric
            </h5>
            <div className="space-y-2 text-xs">
              {track.capstone.evaluationRubric.map((rubric, idx) => (
                <div
                  key={idx}
                  className="p-3 rounded-lg bg-black/40 border border-white/5 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                >
                  <div className="space-y-0.5">
                    <span className="font-semibold text-white">{rubric.criteria}: </span>
                    <span className="text-slate-400">{rubric.description}</span>
                  </div>
                  <span className="font-mono text-xs px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 font-bold shrink-0 self-start sm:self-auto">
                    {rubric.weight}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </main>

      <AITutorDock currentTrack={track.title} currentLesson="Syllabus Overview" />
      <Footer />
    </div>
  );
}
