import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AnalytIQ — Autonomous Data Investigation & Analytical Workbench",
  description:
    "Deterministic DuckDB analytics, unsupervised ML anomaly and clustering studio, and evidence-verified AI investigation.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="antialiased bg-[#070709] text-[#F4F4F6] font-sans min-h-screen selection:bg-indigo-500/30 selection:text-white">
        {children}
      </body>
    </html>
  );
}
