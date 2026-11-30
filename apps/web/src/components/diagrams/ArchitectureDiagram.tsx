"use client";

import React, { useState, useEffect, useRef } from "react";
import { Play, Pause, SkipBack, SkipForward, RotateCcw, Activity } from "lucide-react";
import { DiagramConfig } from "@/lib/tracks-data";

interface Props {
  diagram: DiagramConfig;
  accentColor?: string;
}

export default function ArchitectureDiagram({ diagram, accentColor = "#38bdf8" }: Props) {
  const [currentStepIndex, setCurrentStepIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState<number>(1); // 0.5, 1, 2
  const timerRef = useRef<NodeJS.Timeout | null>(null);

  const steps = diagram.steps;
  const currentStep = steps[currentStepIndex] || steps[0];

  useEffect(() => {
    if (isPlaying) {
      const intervalMs = 2500 / speed;
      timerRef.current = setInterval(() => {
        setCurrentStepIndex((prev) => {
          if (prev >= steps.length - 1) {
            setIsPlaying(false);
            return prev;
          }
          return prev + 1;
        });
      }, intervalMs);
    } else if (timerRef.current) {
      clearInterval(timerRef.current);
    }
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [isPlaying, speed, steps.length]);

  const handleNext = () => {
    setIsPlaying(false);
    setCurrentStepIndex((prev) => Math.min(prev + 1, steps.length - 1));
  };

  const handlePrev = () => {
    setIsPlaying(false);
    setCurrentStepIndex((prev) => Math.max(prev - 1, 0));
  };

  const handleReset = () => {
    setIsPlaying(false);
    setCurrentStepIndex(0);
  };

  return (
    <div className="w-full glass-panel rounded-xl p-5 border border-white/10 shadow-2xl relative overflow-hidden my-6">
      {/* Header bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-4 mb-5">
        <div className="flex items-center gap-2">
          <div className="p-2 rounded-lg bg-white/5 border border-white/10">
            <Activity className="w-5 h-5" style={{ color: accentColor }} />
          </div>
          <div>
            <h4 className="text-sm font-semibold text-white tracking-wide">{diagram.title}</h4>
            <p className="text-xs text-slate-400">
              Interactive System Simulation — Step {currentStepIndex + 1} of {steps.length}
            </p>
          </div>
        </div>

        {/* Playback Controls */}
        <div className="flex items-center gap-1.5 bg-black/40 p-1 rounded-lg border border-white/10">
          <button
            onClick={handlePrev}
            disabled={currentStepIndex === 0}
            className="p-1.5 rounded hover:bg-white/10 disabled:opacity-30 transition text-slate-300"
            title="Step Back"
          >
            <SkipBack className="w-4 h-4" />
          </button>
          <button
            onClick={() => setIsPlaying(!isPlaying)}
            className="px-3 py-1.5 rounded bg-white/10 hover:bg-white/20 transition text-white flex items-center gap-1 text-xs font-medium"
          >
            {isPlaying ? <Pause className="w-3.5 h-3.5 fill-current" /> : <Play className="w-3.5 h-3.5 fill-current" />}
            {isPlaying ? "Pause" : "Play"}
          </button>
          <button
            onClick={handleNext}
            disabled={currentStepIndex === steps.length - 1}
            className="p-1.5 rounded hover:bg-white/10 disabled:opacity-30 transition text-slate-300"
            title="Step Forward"
          >
            <SkipForward className="w-4 h-4" />
          </button>
          <button
            onClick={handleReset}
            className="p-1.5 rounded hover:bg-white/10 transition text-slate-400"
            title="Reset"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>

          {/* Speed Selector */}
          <div className="flex items-center gap-1 border-l border-white/10 pl-2 ml-1">
            {[0.5, 1, 2].map((s) => (
              <button
                key={s}
                onClick={() => setSpeed(s)}
                className={`px-1.5 py-0.5 text-[10px] font-mono rounded transition ${
                  speed === s ? "bg-white/20 text-white font-bold" : "text-slate-400 hover:text-white"
                }`}
              >
                {s}x
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Scrub Slider */}
      <div className="mb-5 px-1">
        <input
          type="range"
          min={0}
          max={steps.length - 1}
          value={currentStepIndex}
          onChange={(e) => {
            setIsPlaying(false);
            setCurrentStepIndex(Number(e.target.value));
          }}
          className="w-full accent-cyan-400 bg-white/10 h-1.5 rounded-lg cursor-pointer"
        />
        <div className="flex justify-between text-[11px] font-mono text-slate-400 mt-1">
          {steps.map((s, idx) => (
            <span
              key={idx}
              className={`cursor-pointer transition ${idx === currentStepIndex ? "text-cyan-400 font-bold" : "hover:text-slate-200"}`}
              onClick={() => {
                setIsPlaying(false);
                setCurrentStepIndex(idx);
              }}
            >
              Step {s.step}
            </span>
          ))}
        </div>
      </div>

      {/* SVG Canvas Stage */}
      <div className="w-full bg-black/50 rounded-xl border border-white/10 p-4 relative overflow-x-auto min-h-[300px] flex items-center justify-center">
        <svg
          viewBox="0 0 900 460"
          className="w-full max-w-[860px] h-auto select-none"
          style={{ minWidth: "600px" }}
        >
          {/* Defs for gradients and glow */}
          <defs>
            <filter id="nodeGlow" x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="6" result="blur" />
              <feComposite in="SourceGraphic" in2="blur" operator="over" />
            </filter>
            <linearGradient id="edgeGradient" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.8" />
              <stop offset="100%" stopColor="#818cf8" stopOpacity="0.8" />
            </linearGradient>
          </defs>

          {/* Render Connections / Edges */}
          {diagram.edges.map((edge) => {
            const fromNode = diagram.nodes.find((n) => n.id === edge.from);
            const toNode = diagram.nodes.find((n) => n.id === edge.to);
            if (!fromNode || !toNode) return null;

            const isActive = (currentStep.activeEdges || []).includes(edge.id);

            // Compute bezier curve
            const dx = toNode.x - fromNode.x;
            const dy = toNode.y - fromNode.y;
            const cx1 = fromNode.x + dx * 0.5;
            const cy1 = fromNode.y;
            const cx2 = fromNode.x + dx * 0.5;
            const cy2 = toNode.y;
            const pathD = `M ${fromNode.x} ${fromNode.y} C ${cx1} ${cy1}, ${cx2} ${cy2}, ${toNode.x} ${toNode.y}`;

            return (
              <g key={edge.id}>
                {/* Background static line */}
                <path
                  d={pathD}
                  fill="none"
                  stroke={isActive ? "rgba(255, 255, 255, 0.4)" : "rgba(255, 255, 255, 0.12)"}
                  strokeWidth={isActive ? 2.5 : 1.5}
                  strokeDasharray={isActive ? "none" : "4 4"}
                  className="transition-all duration-300"
                />

                {/* Animated traveling data packet when active */}
                {isActive && (
                  <path
                    d={pathD}
                    fill="none"
                    stroke={accentColor}
                    strokeWidth={3}
                    className="diagram-packet"
                  />
                )}

                {/* Edge Label if present */}
                {edge.label && (
                  <text
                    x={(fromNode.x + toNode.x) / 2}
                    y={(fromNode.y + toNode.y) / 2 - 8}
                    fill="#94a3b8"
                    fontSize="10"
                    textAnchor="middle"
                    className="font-mono select-none"
                  >
                    {edge.label}
                  </text>
                )}
              </g>
            );
          })}

          {/* Render Nodes */}
          {diagram.nodes.map((node) => {
            const isActive = currentStep.activeNodes.includes(node.id);
            const nodeColor = node.color || accentColor;

            return (
              <g
                key={node.id}
                transform={`translate(${node.x}, ${node.y})`}
                className="cursor-pointer transition-transform duration-300"
              >
                {/* Pulsing ring when active */}
                {isActive && (
                  <circle
                    r={32}
                    fill="none"
                    stroke={nodeColor}
                    strokeWidth={2}
                    opacity={0.6}
                    className="animate-ping"
                  />
                )}

                {/* Node Base Circle / Capsule */}
                <rect
                  x="-75"
                  y="-26"
                  width="150"
                  height="52"
                  rx="10"
                  fill={isActive ? "rgba(15, 23, 42, 0.95)" : "rgba(15, 23, 42, 0.65)"}
                  stroke={isActive ? nodeColor : "rgba(255, 255, 255, 0.15)"}
                  strokeWidth={isActive ? 2.5 : 1}
                  filter={isActive ? "url(#nodeGlow)" : undefined}
                  className="transition-all duration-300"
                />

                {/* Active Indicator dot */}
                <circle
                  cx="-58"
                  cy="0"
                  r={4}
                  fill={isActive ? nodeColor : "#64748b"}
                  className="transition-colors duration-300"
                />

                {/* Node Label */}
                <text
                  x="-46"
                  y="-4"
                  fill="#ffffff"
                  fontSize="11"
                  fontWeight="600"
                  alignmentBaseline="middle"
                  className="select-none font-sans"
                >
                  {node.label.length > 17 ? node.label.slice(0, 16) + "…" : node.label}
                </text>

                {/* Node Role / Subtitle */}
                {node.role && (
                  <text
                    x="-46"
                    y="12"
                    fill={isActive ? nodeColor : "#94a3b8"}
                    fontSize="9"
                    alignmentBaseline="middle"
                    className="select-none font-mono"
                  >
                    {node.role.length > 20 ? node.role.slice(0, 19) + "…" : node.role}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>

      {/* Step Description & Live Metrics Card */}
      <div className="mt-4 p-4 rounded-xl bg-white/[0.03] border border-white/10 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span
              className="px-2 py-0.5 rounded text-[10px] font-mono font-bold tracking-wider uppercase"
              style={{ backgroundColor: `${accentColor}25`, color: accentColor }}
            >
              Active Stage {currentStep.step}
            </span>
            <h5 className="text-sm font-semibold text-white">{currentStep.title}</h5>
          </div>
          <p className="text-xs text-slate-300 max-w-2xl leading-relaxed">{currentStep.description}</p>
          {currentStep.dataPayload && (
            <div className="mt-2 text-[11px] font-mono text-cyan-300 bg-black/40 px-3 py-1.5 rounded border border-white/5 inline-block">
              {currentStep.dataPayload}
            </div>
          )}
        </div>

        {/* Dynamic Telemetry / Metrics */}
        {currentStep.metrics && (
          <div className="flex flex-wrap md:flex-col gap-2 border-t md:border-t-0 md:border-l border-white/10 pt-3 md:pt-0 md:pl-4 text-xs font-mono">
            {Object.entries(currentStep.metrics).map(([key, value]) => (
              <div key={key} className="flex items-center gap-2">
                <span className="text-slate-400">{key}:</span>
                <span className="text-white font-semibold">{value}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
