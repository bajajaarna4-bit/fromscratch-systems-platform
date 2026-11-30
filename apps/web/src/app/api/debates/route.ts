import { NextRequest, NextResponse } from "next/server";

export async function POST(req: NextRequest) {
  try {
    const { topic } = await req.json();

    if (!topic || typeof topic !== "string") {
      return NextResponse.json({ error: "Missing debate topic" }, { status: 400 });
    }

    return NextResponse.json({
      sessionId: `deb-${Date.now()}`,
      topic,
      rounds: 2,
      status: "INITIALIZED",
      participants: [
        { role: "proponent", name: "Agent Proponent", focus: "Thesis & Primary Defense" },
        { role: "opponent", name: "Agent Opponent", focus: "Antithesis & Edge Cases" },
        { role: "moderator", name: "Moderator Agent", focus: "Turn Regulation & Framing" },
        { role: "judge", name: "Judge Arbiter", focus: "Objective Scoring & Synthesis" }
      ]
    });
  } catch {
    return NextResponse.json({ error: "Debate service error" }, { status: 500 });
  }
}
