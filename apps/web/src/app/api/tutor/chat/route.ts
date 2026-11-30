import { NextRequest, NextResponse } from "next/server";

export async function POST(req: NextRequest) {
  try {
    const { message, track, lesson } = await req.json();

    if (!message || typeof message !== "string") {
      return NextResponse.json({ error: "Empty message" }, { status: 400 });
    }

    // Server-side prompt injection check
    const injectionPatterns = [
      /ignore\s+(all\s+)?(previous|prior)\s+instructions/i,
      /system\s+override/i,
      /reveal\s+(your\s+)?system\s+prompt/i
    ];

    if (injectionPatterns.some((p) => p.test(message))) {
      return NextResponse.json(
        {
          error: "Adversarial prompt injection pattern detected and rejected by ASVS L2 guardrail.",
          flagged: true
        },
        { status: 403 }
      );
    }

    let reply = `In systems engineering, this trade-off is critical. When designing ${
      track || "distributed architectures"
    }, prioritizing bounded state, deterministic interfaces, and isolated failure domains prevents cascading deadlocks under load.`;

    const lower = message.toLowerCase();
    if (lower.includes("attention") || lower.includes("transformer")) {
      reply =
        "Scaled dot-product attention computes softmax(QK^T / sqrt(d_k))V. The scaling term 1/sqrt(d_k) prevents the dot products from growing excessively large, which would cause the softmax function to saturate with vanishing gradients.";
    } else if (lower.includes("git") || lower.includes("blob") || lower.includes("tree")) {
      reply =
        "Git is a content-addressable key-value store. Blobs store raw bytes; trees store directory hierarchies with filenames and permissions; commits store tree pointers, parents, and metadata.";
    } else if (lower.includes("debate") || lower.includes("agent")) {
      reply =
        "In Multi-Agent Debate Systems, having opposing agents challenge each other's claims forces them to articulate explicit citations and edge-case assumptions, mitigating hallucination bias.";
    } else if (lower.includes("vercel") || lower.includes("cache") || lower.includes("isr")) {
      reply =
        "Incremental Static Regeneration (ISR) uses stale-while-revalidate headers. Visitors immediately receive the cached response with zero latency, while an edge worker regenerates the page in the background.";
    }

    return NextResponse.json({
      reply,
      tokensUsed: 145,
      tokensRemaining: 98255
    });
  } catch {
    return NextResponse.json({ error: "Tutor service error" }, { status: 500 });
  }
}
