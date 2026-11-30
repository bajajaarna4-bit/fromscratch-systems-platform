# FromScratch: Interactive Systems Engineering Platform

<p align="center">
  <strong>Master Major Software Systems by Building Them From Zero</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Next.js-14_App_Router-black?style=for-the-badge&logo=next.js" alt="Next.js" />
  <img src="https://img.shields.io/badge/TypeScript-5.4-blue?style=for-the-badge&logo=typescript" alt="TypeScript" />
  <img src="https://img.shields.io/badge/TailwindCSS-3.4-38bdf8?style=for-the-badge&logo=tailwind-css" alt="Tailwind" />
  <img src="https://img.shields.io/badge/Three.js-3D_Hero-white?style=for-the-badge&logo=three.js" alt="Three.js" />
  <img src="https://img.shields.io/badge/Security-OWASP_ASVS_L2-emerald?style=for-the-badge&logo=shield" alt="OWASP" />
  <img src="https://img.shields.io/badge/Deploy-Vercel-black?style=for-the-badge&logo=vercel" alt="Vercel" />
</p>

---

## ⚡ Overview

**FromScratch** is a production-grade, interactive learning platform where software engineers and systems architects master complex technologies by implementing them from the ground up.

Rather than passive video tutorials, every track provides:
1. **Interactive Step-Through Architecture Diagrams**: Play, pause, scrub, and speed controls visualizing live data packets, tensor transformations, and agent speech turns.
2. **In-Browser Sandboxed Code Playgrounds**: Monaco editor with multi-file tabs, test runner, latency/memory telemetry, and instant pass/fail validation.
3. **Live Multi-Agent Debate Arena**: Real-time clash between Proponent, Opponent, Moderator, and Judge agents with dynamic scoring rubrics and convergence detection.
4. **Interactive AI Systems Tutor**: In-context assistant with prompt-injection defense and token budgeting.
5. **Per-Lesson Quizzes & Capstones**: Instant verification with grading rubrics and persistent progress tracking.

---

## 🏛️ The Six Core Tracks

| Track | Core Concepts | Interactive Simulation |
|---|---|---|
| **1. Multi-Agent Debate Systems** | Debaters, judge, moderator, rounds, argument scoring, consensus, failure modes. | Real-time SSE turn stream with argument scoring radar and consensus synthesis. |
| **2. LLMs From Scratch** | BPE tokenizer, embeddings, scaled dot-product attention, transformer block, training loop, sampling. | Tensor pipeline: Text $\rightarrow$ BPE IDs $\rightarrow$ Attention Heatmaps $\rightarrow$ Softmax Probabilities. |
| **3. Claude From Scratch** | System prompts, sliding-window memory, tool definitions, agent loop, constitutional safety layers. | Autonomous agent execution loop with sandboxed tool execution and safety guardrails. |
| **4. Antigravity From Scratch** | Agentic IDE, coordinator & subagent fleet, terminal/browser tools, plans, artifacts, permission gates. | IDE coordinator $\leftrightarrow$ subagents $\leftrightarrow$ human-in-the-loop permission gate. |
| **5. GitHub From Scratch** | Git object model (blobs, trees, commits), content addressing, refs, mini-git CLI, 3-way merges, diffs. | Git Object Directed Acyclic Graph (DAG) with commit ancestry traversal. |
| **6. Vercel From Scratch** | Build pipelines, ephemeral containers, preview URLs, edge routing & rewrites, CDN stale-while-revalidate, ISR. | Deployment lifecycle: Git Push $\rightarrow$ Build Sandbox $\rightarrow$ Static CDN $\rightarrow$ Serverless Lambda. |

---

## 🛠️ System Architecture

```mermaid
flowchart TD
    User([Developer / Learner]) --> Web[Next.js App Router Frontend]
    
    subgraph UI_Layer ["Interactive Client Layer"]
        Web --> Canvas[3D Particle Constellation Engine]
        Web --> Diagrams[Step-Through Architecture Simulator]
        Web --> Monaco[Monaco Code Playground]
        Web --> Arena[Live Multi-Agent Debate Arena]
        Web --> Tutor[AI Systems Tutor Dock]
    end

    subgraph Edge_API ["Vercel Edge / Serverless API"]
        Web --> API_Tracks["/api/tracks (Curriculum)"]
        Web --> API_Debate["/api/debates (Agent Turns)"]
        Web --> API_Sandbox["/api/sandbox/run (Code Exec)"]
        Web --> API_Tutor["/api/tutor/chat (Injection Guard)"]
    end

    subgraph Security_Perimeter ["OWASP ASVS L2 Defense"]
        API_Tutor --> InjectionFilter[Prompt Injection Scanner]
        API_Sandbox --> SandboxJail[Resource & System Jail]
    end
```

---

## 🚀 Quickstart

### Local Development

1. **Clone the repository**:
   ```bash
   git clone <repo-url>
   cd fromscratch-systems-platform
   ```

2. **Install dependencies**:
   ```bash
   npm --prefix apps/web install
   ```

3. **Start the development server**:
   ```bash
   npm run dev
   ```
   Open [http://localhost:3000](http://localhost:3000) in your browser.

4. **Run Production Build Verification**:
   ```bash
   npm run build
   ```

---

## ☁️ 1-Click Vercel Deployment

This project is configured for **zero-config instant deployment** on Vercel:

1. Import the repository into your Vercel Dashboard.
2. If deploying from root:
   - Framework Preset: **Next.js**
   - Root Directory: `apps/web` (or leave root with the included `vercel.json`)
3. Click **Deploy**. All pages, static assets, dynamic routes, and API endpoints build and serve out of the box!

---

## 🛡️ Security & Zero-Trust Model

- **OWASP ASVS Level 2** baseline compliance.
- Strict Content Security Policy (CSP), HSTS, and frame-ancestors 'none'.
- Server-side Zod validation on every input.
- Sandboxed execution isolation with hard timeouts (5s) and memory caps.
- Threat Model documented in [`/docs/security.md`](docs/security.md).

---

## 📄 License
MIT © 2026 FromScratch Systems Platform.
