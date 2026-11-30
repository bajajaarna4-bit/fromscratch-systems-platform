"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Layers, Users, Terminal, Moon, Sun, Menu, X, ArrowRight } from "lucide-react";
import { TRACKS } from "@/lib/tracks-data";

export default function Header() {
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isDark, setIsDark] = useState(true);

  const toggleTheme = () => {
    setIsDark(!isDark);
    if (typeof document !== "undefined") {
      document.documentElement.classList.toggle("dark");
      document.documentElement.classList.toggle("light");
    }
  };

  return (
    <header className="sticky top-0 z-50 w-full border-b border-white/10 bg-background/80 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
        {/* Brand Logo */}
        <Link href="/" className="flex items-center gap-2.5 group">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-cyan-400 via-indigo-500 to-rose-500 p-0.5 shadow-lg shadow-cyan-500/20 group-hover:scale-105 transition-transform">
            <div className="w-full h-full bg-background rounded-[10px] flex items-center justify-center">
              <span className="font-mono font-bold text-sm bg-gradient-to-r from-cyan-400 to-indigo-400 bg-clip-text text-transparent">
                FS
              </span>
            </div>
          </div>
          <div>
            <span className="font-bold text-base tracking-tight text-white flex items-center gap-1">
              FromScratch
              <span className="text-[10px] font-mono font-normal text-cyan-400 bg-cyan-950/60 border border-cyan-800/40 px-1.5 py-0.2 rounded">
                v1.0
              </span>
            </span>
          </div>
        </Link>

        {/* Desktop Nav Items */}
        <nav className="hidden md:flex items-center gap-6 text-xs font-medium text-slate-300">
          <Link
            href="/tracks"
            className="hover:text-cyan-400 transition flex items-center gap-1.5"
          >
            <Layers className="w-4 h-4 text-cyan-400" />
            Curriculum (6 Tracks)
          </Link>
          <Link
            href="/debate"
            className="hover:text-indigo-400 transition flex items-center gap-1.5"
          >
            <Users className="w-4 h-4 text-indigo-400" />
            Live Multi-Agent Arena
          </Link>
          <Link
            href="/tracks/antigravity-from-scratch/agentic-ide-architecture"
            className="hover:text-amber-400 transition flex items-center gap-1.5"
          >
            <Terminal className="w-4 h-4 text-amber-400" />
            Code Sandboxes
          </Link>
        </nav>

        {/* Right Controls */}
        <div className="flex items-center gap-3">
          <button
            onClick={toggleTheme}
            className="p-2 rounded-xl bg-white/5 hover:bg-white/10 text-slate-300 hover:text-white transition border border-white/10"
            title={isDark ? "Switch to light theme" : "Switch to dark theme"}
          >
            {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>

          <Link
            href="/tracks"
            className="hidden sm:flex items-center gap-1 px-4 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-xs transition shadow-lg shadow-cyan-500/20"
          >
            Start Learning
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>

          {/* Mobile hamburger */}
          <button
            onClick={() => setIsMenuOpen(!isMenuOpen)}
            className="md:hidden p-2 rounded-lg text-slate-300 hover:text-white"
          >
            {isMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {isMenuOpen && (
        <div className="md:hidden border-b border-white/10 bg-background/95 backdrop-blur-xl px-4 py-4 space-y-3 font-medium text-xs text-slate-200">
          <Link
            href="/tracks"
            onClick={() => setIsMenuOpen(false)}
            className="block py-2 hover:text-cyan-400"
          >
            All Tracks (6 Systems)
          </Link>
          <Link
            href="/debate"
            onClick={() => setIsMenuOpen(false)}
            className="block py-2 hover:text-indigo-400"
          >
            Live Multi-Agent Debate Arena
          </Link>
          <div className="pt-2 border-t border-white/10 flex flex-col gap-2">
            <span className="text-[10px] uppercase font-mono text-slate-400 tracking-wider">
              Direct Track Access:
            </span>
            {TRACKS.map((t) => (
              <Link
                key={t.id}
                href={`/tracks/${t.slug}`}
                onClick={() => setIsMenuOpen(false)}
                className="py-1 hover:text-white flex items-center justify-between"
              >
                <span>{t.title}</span>
                <span className="text-[10px] font-mono text-slate-500">{t.difficulty}</span>
              </Link>
            ))}
          </div>
        </div>
      )}
    </header>
  );
}
