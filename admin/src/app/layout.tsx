import type { ReactNode } from "react";
import "./globals.css";
import { AdminShell } from "../components/AdminShell";
import { AdminTokenProvider } from "../components/AdminTokenContext";

export const metadata = {
  title: "Barber Platform Yönetim Paneli",
  description: "Operasyon, finans, moderasyon ve analitik yönetim konsolu",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="tr" className="dark">
      <body className="min-h-screen bg-[#090d16] text-slate-100 antialiased">
        <AdminTokenProvider>
          <AdminShell>{children}</AdminShell>
        </AdminTokenProvider>
      </body>
    </html>
  );
}
