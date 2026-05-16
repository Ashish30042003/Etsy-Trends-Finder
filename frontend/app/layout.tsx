import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-inter",
});

export const metadata: Metadata = {
  title: "Etsy Trend Finder — Discover Trending Products & Market Opportunities",
  description:
    "Analyze Etsy product trends with AI-powered insights. Find trending niches, score market opportunities, and discover winning products with real-time trend data.",
  keywords: [
    "etsy trends",
    "etsy product finder",
    "etsy market analysis",
    "trending products",
    "etsy seller tools",
    "niche finder",
  ],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={`${inter.variable} dark`} suppressHydrationWarning>
      <body className="font-sans antialiased bg-slate-950 text-white min-h-screen">
        {/* Background ambient glow */}
        <div className="fixed inset-0 -z-10 overflow-hidden">
          <div className="absolute top-[-20%] left-[-10%] w-[600px] h-[600px] bg-violet-600/8 rounded-full blur-[120px]" />
          <div className="absolute bottom-[-20%] right-[-10%] w-[500px] h-[500px] bg-fuchsia-600/6 rounded-full blur-[120px]" />
          <div className="absolute top-[40%] right-[20%] w-[300px] h-[300px] bg-orange-500/5 rounded-full blur-[100px]" />
        </div>
        {children}
      </body>
    </html>
  );
}
