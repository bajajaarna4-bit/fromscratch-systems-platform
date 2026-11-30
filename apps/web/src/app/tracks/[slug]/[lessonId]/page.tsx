"use client";

import React, { useState } from "react";
import Link from "next/link";
import { notFound } from "next/navigation";
import Header from "@/components/navigation/Header";
import Footer from "@/components/navigation/Footer";
import AITutorDock from "@/components/tutor/AITutorDock";
import ArchitectureDiagram from "@/components/diagrams/ArchitectureDiagram";
import CodePlayground from "@/components/playground/CodePlayground";
import LessonQuiz from "@/components/quiz/LessonQuiz";
import { getLessonBySlug } from "@/lib/tracks-data";
import {
  ArrowLeft,
  ArrowRight,
  Clock,
  BookOpen,
  Terminal,
  HelpCircle,
  Activity,
  CheckCircle2
} from "lucide-react";

export default function LessonDetailPage({
  params
}: {
  params: { slug: string; lessonId: string };
}) {
  const result = getLessonBySlug(params.slug, params.lessonId);

  if (!result) {
    return notFound();
  }

  const { track, lesson } = result;

  // Flatten lessons to calculate next and prev
  const allLessons = track.modules.flatMap((m) => m.lessons);
  const currentIndex = allLessons.findIndex((l) => l.id === lesson.id || l.slug === lesson.slug);
  const prevLesson = currentIndex > 0 ? allLessons[currentIndex - 1] : null;
  const nextLesson = currentIndex < allLessons.length - 1 ? allLessons[currentIndex + 1] : null;

  const [activeTab, setActiveTab] = useState<"theory" | "playground" | "quiz">("theory");
  const [isCompleted, setIsCompleted] = useState(false);

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col">
      <Header />

      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 py-6 w-full space-y-6">
        {/* Breadcrumb Navigation & Progress Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-white/10 pb-4">
          <div className="flex items-center gap-2 text-xs font-mono text-slate-400">
            <Link href="/tracks" className="hover:text-cyan-400">
              Curriculum
            </Link>
            <span>/</span>
            <Link href={`/tracks/${track.slug}`} className="hover:text-cyan-400">
              {track.title}
            </Link>
            <span>/</span>
            <span className="text-white truncate max-w-[200px]">{lesson.title}</span>
          </div>

          <div className="flex items-center gap-2 text-xs font-mono">
            <span className="flex items-center gap-1 text-slate-400">
              <Clock className="w-3.5 h-3.5 text-amber-400" />
              {lesson.durationMins}m read & build
            </span>
            {isCompleted && (
              <span className="flex items-center gap-1 text-emerald-400 font-semibold px-2 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/20">
                <CheckCircle2 className="w-3.5 h-3.5" />
                Completed
              </span>
            )}
          </div>
        </div>

        {/* Lesson Title Banner */}
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <span
              className="px-2.5 py-0.5 rounded text-[11px] font-mono font-bold uppercase tracking-wider"
              style={{ backgroundColor: track.accentBg, color: track.accentColor }}
            >
              Lesson {lesson.orderIndex} of {track.totalLessons}
            </span>
          </div>
          <h1 className="text-2xl sm:text-4xl font-extrabold text-white tracking-tight">
            {lesson.title}
          </h1>
          <p className="text-sm text-slate-300 max-w-3xl leading-relaxed">{lesson.summary}</p>
        </div>

        {/* Lesson View Mode Tabs */}
        <div className="flex items-center gap-2 border-b border-white/10">
          <button
            onClick={() => setActiveTab("theory")}
            className={`flex items-center gap-2 px-4 py-3 text-xs font-semibold border-b-2 transition ${
              activeTab === "theory"
                ? "border-cyan-400 text-cyan-400"
                : "border-transparent text-slate-400 hover:text-white"
            }`}
          >
            <BookOpen className="w-4 h-4" />
            <span>1. Architecture & Theory</span>
          </button>

          {lesson.starterCode && (
            <button
              onClick={() => setActiveTab("playground")}
              className={`flex items-center gap-2 px-4 py-3 text-xs font-semibold border-b-2 transition ${
                activeTab === "playground"
                  ? "border-cyan-400 text-cyan-400"
                  : "border-transparent text-slate-400 hover:text-white"
              }`}
            >
              <Terminal className="w-4 h-4" />
              <span>2. Code Playground</span>
            </button>
          )}

          {lesson.quiz && (
            <button
              onClick={() => setActiveTab("quiz")}
              className={`flex items-center gap-2 px-4 py-3 text-xs font-semibold border-b-2 transition ${
                activeTab === "quiz"
                  ? "border-cyan-400 text-cyan-400"
                  : "border-transparent text-slate-400 hover:text-white"
              }`}
            >
              <HelpCircle className="w-4 h-4" />
              <span>3. Verification Quiz</span>
            </button>
          )}
        </div>

        {/* Tab 1: Theory & Diagrams */}
        {activeTab === "theory" && (
          <div className="space-y-8 animate-in fade-in">
            {/* Embedded Interactive Diagram if present */}
            {lesson.diagram && (
              <div className="space-y-2">
                <div className="flex items-center gap-2 text-xs font-mono font-bold uppercase tracking-wider text-cyan-400">
                  <Activity className="w-4 h-4" />
                  <span>Step-Through System Flow</span>
                </div>
                <ArchitectureDiagram diagram={lesson.diagram} accentColor={track.accentColor} />
              </div>
            )}

            {/* Markdown Theory Content */}
            <div className="glass-panel rounded-2xl p-6 sm:p-8 border border-white/10 prose prose-invert max-w-none text-slate-300 text-sm leading-relaxed space-y-4">
              <div
                dangerouslySetInnerHTML={{
                  __html: lesson.contentMarkdown
                    .replace(/^## (.*$)/gim, '<h2 class="text-xl font-bold text-white mt-6 mb-3">$1</h2>')
                    .replace(/^### (.*$)/gim, '<h3 class="text-base font-semibold text-cyan-300 mt-4 mb-2">$1</h3>')
                    .replace(/\*\*(.*?)\*\*/gim, '<strong class="text-white font-semibold">$1</strong>')
                    .replace(/`([^`]+)`/gim, '<code class="bg-black/50 text-cyan-300 px-1.5 py-0.5 rounded font-mono text-xs border border-white/5">$1</code>')
                    .replace(/```typescript([\s\S]*?)```/gim, '<pre class="bg-black/70 p-4 rounded-xl border border-white/10 overflow-x-auto font-mono text-xs text-slate-200"><code>$1</code></pre>')
                    .replace(/```json([\s\S]*?)```/gim, '<pre class="bg-black/70 p-4 rounded-xl border border-white/10 overflow-x-auto font-mono text-xs text-amber-300"><code>$1</code></pre>')
                    .replace(/\n\n/gim, '<p class="my-3 text-slate-300 leading-relaxed"></p>')
                }}
              />
            </div>

            {/* Quick Advance to Code button */}
            {lesson.starterCode && (
              <div className="flex justify-end">
                <button
                  onClick={() => setActiveTab("playground")}
                  className="px-5 py-2.5 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs transition flex items-center gap-2 shadow-lg shadow-cyan-500/20"
                >
                  <span>Proceed to Code Playground</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
          </div>
        )}

        {/* Tab 2: Code Playground */}
        {activeTab === "playground" && lesson.starterCode && (
          <div className="space-y-4 animate-in fade-in">
            <div className="text-xs text-slate-400">
              Implement your solution below. Use the tests tab to inspect edge cases, and run tests in the isolated sandbox.
            </div>
            <CodePlayground
              initialCode={lesson.starterCode}
              solutionCode={lesson.solutionCode}
              testCode={lesson.testCode}
              language={lesson.language || "typescript"}
              lessonTitle={lesson.title}
            />

            {lesson.quiz && (
              <div className="flex justify-end pt-2">
                <button
                  onClick={() => setActiveTab("quiz")}
                  className="px-5 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs transition flex items-center gap-2 shadow-lg shadow-amber-500/20"
                >
                  <span>Proceed to Verification Quiz</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
          </div>
        )}

        {/* Tab 3: Verification Quiz */}
        {activeTab === "quiz" && lesson.quiz && (
          <div className="space-y-4 animate-in fade-in">
            <LessonQuiz
              questions={lesson.quiz}
              lessonId={lesson.id}
              onComplete={() => setIsCompleted(true)}
            />
          </div>
        )}

        {/* Lesson Bottom Navigation Bar */}
        <div className="pt-8 border-t border-white/10 flex items-center justify-between gap-4">
          {prevLesson ? (
            <Link
              href={`/tracks/${track.slug}/${prevLesson.slug}`}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-semibold text-slate-300 hover:text-white transition"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>
                Prev: {prevLesson.title.length > 28 ? prevLesson.title.slice(0, 25) + "…" : prevLesson.title}
              </span>
            </Link>
          ) : (
            <div />
          )}

          {nextLesson ? (
            <Link
              href={`/tracks/${track.slug}/${nextLesson.slug}`}
              className="flex items-center gap-2 px-5 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 text-xs font-bold transition shadow-lg shadow-cyan-500/20"
            >
              <span>
                Next: {nextLesson.title.length > 28 ? nextLesson.title.slice(0, 25) + "…" : nextLesson.title}
              </span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          ) : (
            <Link
              href={`/tracks/${track.slug}`}
              className="flex items-center gap-2 px-5 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-bold transition"
            >
              <span>Track Complete — View Capstone</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          )}
        </div>
      </main>

      <AITutorDock currentTrack={track.title} currentLesson={lesson.title} />
      <Footer />
    </div>
  );
}
