import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AnalytIQ — Receipts for Every Number",
  description:
    "Fast SQL, outlier hunting, and AI checks that actually show their math.",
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
