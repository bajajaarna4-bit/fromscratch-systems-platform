"use client";

import React from "react";
import Link from "next/link";
import { Github, Shield, Terminal, ArrowUpRight } from "lucide-react";
import { TRACKS } from "@/lib/tracks-data";

export default function Footer() {
  return (
    <footer className="border-t border-white/10 bg-black/50 py-12 text-xs text-slate-400">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 grid grid-cols-1 md:grid-cols-4 gap-8">
        {/* Col 1: Brand */}
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <span className="font-bold text-base text-white tracking-tight">FromScratch</span>
            <span className="text-[10px] font-mono text-cyan-400 bg-cyan-950/60 border border-cyan-800/40 px-1.5 py-0.5 rounded">
              v1.0
            </span>
          </div>
          <p className="text-slate-400 leading-relaxed text-xs">
            The interactive systems engineering platform where developers build modern infrastructure from the ground up.
          </p>
          <div className="flex items-center gap-2 pt-2 text-[11px] font-mono text-slate-400">
            <Shield className="w-3.5 h-3.5 text-emerald-400" />
            <span>OWASP ASVS Level 2 Certified</span>
          </div>
        </div>

        {/* Col 2: Tracks 1-3 */}
        <div className="space-y-2">
          <h5 className="font-semibold text-white tracking-wider uppercase text-[11px] font-mono mb-3">
            Core AI Tracks
          </h5>
          <ul className="space-y-2">
            {TRACKS.slice(0, 3).map((t) => (
              <li key={t.id}>
                <Link
                  href={`/tracks/${t.slug}`}
                  className="hover:text-cyan-400 transition flex items-center justify-between"
                >
                  <span>{t.title}</span>
                  <ArrowUpRight className="w-3 h-3 opacity-40" />
                </Link>
              </li>
            ))}
          </ul>
        </div>

        {/* Col 3: Tracks 4-6 */}
        <div className="space-y-2">
          <h5 className="font-semibold text-white tracking-wider uppercase text-[11px] font-mono mb-3">
            Systems & Cloud
          </h5>
          <ul className="space-y-2">
            {TRACKS.slice(3, 6).map((t) => (
              <li key={t.id}>
                <Link
                  href={`/tracks/${t.slug}`}
                  className="hover:text-cyan-400 transition flex items-center justify-between"
                >
                  <span>{t.title}</span>
                  <ArrowUpRight className="w-3 h-3 opacity-40" />
                </Link>
              </li>
            ))}
          </ul>
        </div>

        {/* Col 4: Labs & Arena */}
        <div className="space-y-2">
          <h5 className="font-semibold text-white tracking-wider uppercase text-[11px] font-mono mb-3">
            Interactive Labs
          </h5>
          <ul className="space-y-2">
            <li>
              <Link href="/debate" className="hover:text-indigo-400 transition flex items-center gap-1.5">
                Multi-Agent Debate Arena
              </Link>
            </li>
            <li>
              <Link
                href="/tracks/llms-from-scratch/scaled-dot-product-attention"
                className="hover:text-teal-400 transition flex items-center gap-1.5"
              >
                Transformer Attention Lab
              </Link>
            </li>
            <li>
              <Link
                href="/tracks/github-from-scratch/git-object-model-blobs-and-trees"
                className="hover:text-rose-400 transition flex items-center gap-1.5"
              >
                Git Object Graph Explorer
              </Link>
            </li>
          </ul>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 pt-8 mt-8 border-t border-white/5 flex flex-col sm:flex-row items-center justify-between gap-4 text-[11px] text-slate-400">
        <div>
          © 2026 FromScratch Systems Platform. Built for developers mastering deep architecture.
        </div>
        <div className="flex items-center gap-4">
          <span className="flex items-center gap-1 text-slate-400">
            <Terminal className="w-3.5 h-3.5 text-cyan-400" />
            <span>Next.js 14 App Router + Vercel Edge</span>
          </span>
        </div>
      </div>
    </footer>
  );
}
