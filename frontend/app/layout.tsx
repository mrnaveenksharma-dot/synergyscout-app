import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import Providers from "./providers";
import { AuthGate } from "@/components/auth-gate";
import { Sidebar } from "@/components/sidebar";
import { Topbar } from "@/components/topbar";
import { CommandPalette } from "@/components/command-palette";
import { CandidateDrawer } from "@/components/candidate-drawer";
import { NewJobDialog } from "@/components/new-job-dialog";
import { Toaster } from "@/components/toast";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Synergy Scout — AI Recruitment Sourcing",
  description:
    "AI-powered candidate sourcing terminal for modern recruiting teams.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.variable} font-sans antialiased`}>
        <Providers>
          <AuthGate>
            <div className="flex h-screen overflow-hidden bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
              <Sidebar />
              <div className="flex min-w-0 flex-1 flex-col">
                <Topbar />
                <main className="flex-1 overflow-y-auto">{children}</main>
              </div>
            </div>
            <CommandPalette />
            <CandidateDrawer />
            <NewJobDialog />
          </AuthGate>
          <Toaster />
        </Providers>
      </body>
    </html>
  );
}
