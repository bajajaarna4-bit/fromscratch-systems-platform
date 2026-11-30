import { NextResponse } from "next/server";
import { TRACKS } from "@/lib/tracks-data";

export async function GET() {
  return NextResponse.json({
    tracks: TRACKS.map((t) => ({
      id: t.id,
      slug: t.slug,
      title: t.title,
      tagline: t.tagline,
      description: t.description,
      accentColor: t.accentColor,
      difficulty: t.difficulty,
      estimatedHours: t.estimatedHours,
      totalLessons: t.totalLessons,
      capstoneTitle: t.capstone.title
    }))
  });
}
