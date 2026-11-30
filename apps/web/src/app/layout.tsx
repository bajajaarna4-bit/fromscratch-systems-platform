import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FromScratch — Interactive Systems Engineering Platform",
  description:
    "Master multi-agent debate systems, LLMs, AI assistants, agentic IDEs, Git engines, and edge cloud runtimes by building them from scratch with interactive diagrams and code playgrounds.",
  icons: {
    icon: "/favicon.ico"
  }
};

export default function RootLayout({
  children
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-background text-foreground antialiased selection:bg-cyan-500/20 selection:text-cyan-400 min-h-screen flex flex-col font-sans">
        {children}
      </body>
    </html>
  );
}
