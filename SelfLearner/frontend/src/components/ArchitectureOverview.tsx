import React from "react";
import { Brain, Database, Wrench, DownloadCloud, Sparkles, TerminalSquare, ArrowRight } from "lucide-react";

interface ModuleCardProps {
  title: string;
  path: string;
  description: string;
  icon: React.ReactNode;
  tags: string[];
}

function ModuleCard({ title, path, description, icon, tags }: ModuleCardProps) {
  return (
    <div className="group relative bg-slate-900/50 hover:bg-slate-900/80 border border-slate-800 hover:border-indigo-500/40 transition-all duration-200 rounded-xl p-5 flex flex-col justify-between">
      <div>
        <div className="flex items-center justify-between mb-3">
          <div className="p-2.5 rounded-lg bg-indigo-500/10 text-indigo-400 group-hover:scale-105 transition-transform duration-200">
            {icon}
          </div>
          <span className="text-[11px] font-mono text-slate-500 bg-slate-950 px-2 py-0.5 rounded border border-slate-800">
            {path}
          </span>
        </div>
        <h3 className="text-base font-semibold text-white group-hover:text-indigo-300 transition-colors">
          {title}
        </h3>
        <p className="text-xs text-slate-400 mt-1.5 leading-relaxed">
          {description}
        </p>
      </div>

      <div className="mt-4 pt-3 border-t border-slate-800/60 flex flex-wrap gap-1.5">
        {tags.map((tag) => (
          <span
            key={tag}
            className="text-[10px] font-medium bg-slate-800/60 text-slate-300 px-2 py-0.5 rounded-md"
          >
            {tag}
          </span>
        ))}
      </div>
    </div>
  );
}

export function ArchitectureOverview() {
  const modules: ModuleCardProps[] = [
    {
      title: "Agent Core",
      path: "/backend/agent",
      description: "Autonomous reasoning loops, goal decomposition, step dispatching, and agent state transitions.",
      icon: <Brain className="w-5 h-5" />,
      tags: ["Planning", "Reasoning", "State Machine"],
    },
    {
      title: "Memory System",
      path: "/backend/memory",
      description: "Multi-tiered memory architecture managing working memory, episodic traces, and semantic stores.",
      icon: <Database className="w-5 h-5" />,
      tags: ["Working Memory", "Episodic Traces", "Vector Embeddings"],
    },
    {
      title: "Skills Registry",
      path: "/backend/skills",
      description: "Registry for pre-built tools and dynamically synthesized skills learned from successful trials.",
      icon: <Wrench className="w-5 h-5" />,
      tags: ["Dynamic Tools", "Skill Synthesis", "Execution"],
    },
    {
      title: "Knowledge Ingestion",
      path: "/backend/ingestion",
      description: "ETL pipelines for external documentation, git repositories, codebases, and interaction history.",
      icon: <DownloadCloud className="w-5 h-5" />,
      tags: ["Extractors", "Chunking", "Vector Ingest"],
    },
    {
      title: "Evaluation & Critic",
      path: "/backend/evaluation",
      description: "Autonomous critic grading outputs, generating self-reflection signals, and driving continuous improvement.",
      icon: <Sparkles className="w-5 h-5" />,
      tags: ["Self-Critique", "Performance Delta", "Curriculum"],
    },
    {
      title: "Isolated Sandbox",
      path: "/sandbox",
      description: "Containerized, unprivileged runtime for secure code execution, testing, and bash tool validation.",
      icon: <TerminalSquare className="w-5 h-5" />,
      tags: ["Zero-Trust", "Docker Runner", "Process Limits"],
    },
  ];

  return (
    <div className="mt-8">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-lg font-semibold text-white">System Architecture & Scaffolding</h2>
          <p className="text-xs text-slate-400">Core foundational modules ready for self-learning agent expansion</p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {modules.map((m) => (
          <ModuleCard key={m.path} {...m} />
        ))}
      </div>
    </div>
  );
}
