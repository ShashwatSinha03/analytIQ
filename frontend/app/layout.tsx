import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AnalytIQ — AI-Powered Data Investigation Platform",
  description:
    "Evidence-backed data investigation, automated statistical reasoning, and analytical workflows.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="antialiased bg-neutral-950 text-neutral-100 min-h-screen">
        {children}
      </body>
    </html>
  );
}
