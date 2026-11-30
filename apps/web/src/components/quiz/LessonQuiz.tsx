"use client";

import React, { useState } from "react";
import confetti from "canvas-confetti";
import { HelpCircle, CheckCircle, XCircle, RotateCcw, Award } from "lucide-react";
import { QuizQuestion } from "@/lib/tracks-data";

interface Props {
  questions: QuizQuestion[];
  lessonId: string;
  onComplete?: () => void;
}

export default function LessonQuiz({ questions, lessonId, onComplete }: Props) {
  const [selectedAnswers, setSelectedAnswers] = useState<Record<number, number>>({});
  const [submitted, setSubmitted] = useState(false);
  const [score, setScore] = useState<number | null>(null);

  const handleSelect = (qIdx: number, oIdx: number) => {
    if (submitted) return;
    setSelectedAnswers((prev) => ({ ...prev, [qIdx]: oIdx }));
  };

  const handleSubmit = () => {
    let correctCount = 0;
    questions.forEach((q, idx) => {
      if (selectedAnswers[idx] === q.correctIndex) {
        correctCount++;
      }
    });

    const percent = Math.round((correctCount / questions.length) * 100);
    setScore(percent);
    setSubmitted(true);

    if (percent >= 80) {
      // Fire confetti
      try {
        confetti({
          particleCount: 80,
          spread: 70,
          origin: { y: 0.6 }
        });
      } catch {
        // Fallback if canvas-confetti unsupported
      }

      // Save progress to localStorage
      try {
        const stored = JSON.parse(localStorage.getItem("fromscratch_progress") || "{}");
        stored[lessonId] = { completed: true, score: percent, date: new Date().toISOString() };
        localStorage.setItem("fromscratch_progress", JSON.stringify(stored));
      } catch {}

      if (onComplete) onComplete();
    }
  };

  const handleRetry = () => {
    setSelectedAnswers({});
    setSubmitted(false);
    setScore(null);
  };

  const allAnswered = Object.keys(selectedAnswers).length === questions.length;

  return (
    <div className="w-full glass-panel rounded-xl p-6 border border-white/10 my-6 shadow-2xl">
      <div className="flex items-center justify-between border-b border-white/10 pb-4 mb-6">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-lg bg-amber-500/10 border border-amber-500/20 text-amber-400">
            <HelpCircle className="w-5 h-5" />
          </div>
          <div>
            <h4 className="text-base font-semibold text-white">Lesson Verification Quiz</h4>
            <p className="text-xs text-slate-400">Test your architectural comprehension before advancing</p>
          </div>
        </div>

        {submitted && score !== null && (
          <div className="flex items-center gap-2">
            <div
              className={`flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold ${
                score >= 80
                  ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30"
                  : "bg-rose-500/20 text-rose-400 border border-rose-500/30"
              }`}
            >
              <Award className="w-4 h-4" />
              Score: {score}%
            </div>
          </div>
        )}
      </div>

      {/* Questions list */}
      <div className="space-y-6">
        {questions.map((q, qIdx) => {
          const selected = selectedAnswers[qIdx];
          const isCorrect = submitted && selected === q.correctIndex;
          const isWrong = submitted && selected !== undefined && selected !== q.correctIndex;

          return (
            <div key={q.id} className="p-4 rounded-xl bg-white/[0.02] border border-white/5 space-y-3">
              <h5 className="text-sm font-medium text-slate-200">
                <span className="text-cyan-400 font-mono mr-2">Q{qIdx + 1}.</span>
                {q.question}
              </h5>

              <div className="space-y-2">
                {q.options.map((opt, oIdx) => {
                  let optStyle = "bg-white/[0.03] border-white/10 text-slate-300 hover:bg-white/10 hover:border-white/20";

                  if (selected === oIdx) {
                    optStyle = "bg-cyan-500/20 border-cyan-500/50 text-cyan-200";
                  }

                  if (submitted) {
                    if (oIdx === q.correctIndex) {
                      optStyle = "bg-emerald-500/20 border-emerald-500/50 text-emerald-300 font-medium";
                    } else if (selected === oIdx) {
                      optStyle = "bg-rose-500/20 border-rose-500/50 text-rose-300";
                    } else {
                      optStyle = "opacity-40 border-white/5 text-slate-500";
                    }
                  }

                  return (
                    <button
                      key={oIdx}
                      disabled={submitted}
                      onClick={() => handleSelect(qIdx, oIdx)}
                      className={`w-full text-left px-4 py-2.5 rounded-lg border text-xs transition flex items-center justify-between ${optStyle}`}
                    >
                      <span>{opt}</span>
                      {submitted && oIdx === q.correctIndex && (
                        <CheckCircle className="w-4 h-4 text-emerald-400 shrink-0 ml-2" />
                      )}
                      {submitted && selected === oIdx && oIdx !== q.correctIndex && (
                        <XCircle className="w-4 h-4 text-rose-400 shrink-0 ml-2" />
                      )}
                    </button>
                  );
                })}
              </div>

              {/* Explanation after submission */}
              {submitted && (
                <div
                  className={`p-3 rounded-lg text-xs leading-relaxed border ${
                    isCorrect
                      ? "bg-emerald-950/40 border-emerald-500/20 text-emerald-200"
                      : "bg-rose-950/40 border-rose-500/20 text-rose-200"
                  }`}
                >
                  <span className="font-semibold">{isCorrect ? "Correct: " : "Insight: "}</span>
                  {q.explanation}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Footer controls */}
      <div className="mt-6 pt-4 border-t border-white/10 flex items-center justify-between">
        {!submitted ? (
          <button
            onClick={handleSubmit}
            disabled={!allAnswered}
            className="px-5 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-xs transition disabled:opacity-40 shadow-lg shadow-cyan-500/20 ml-auto"
          >
            Submit Answers ({Object.keys(selectedAnswers).length}/{questions.length})
          </button>
        ) : (
          <button
            onClick={handleRetry}
            className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-white/10 hover:bg-white/20 text-white font-medium text-xs transition ml-auto"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Retake Quiz
          </button>
        )}
      </div>
    </div>
  );
}
