"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";
import {
  BarChart3,
  Eye,
  EyeOff,
  KeyRound,
  LayoutDashboard,
  Lock,
  Menu,
  MessageSquareWarning,
  Scissors,
  ShieldCheck,
  Store,
  Trash2,
  Wallet,
  X,
} from "lucide-react";
import { useAdminToken } from "./AdminTokenContext";

const NAV_ITEMS = [
  {
    href: "/",
    label: "Genel Bakış",
    icon: LayoutDashboard,
    description: "Ana yönetim paneli",
  },
  {
    href: "/analytics",
    label: "Analitik ve Raporlar",
    icon: BarChart3,
    description: "Platform ve işletme metrikleri",
  },
  {
    href: "/finance",
    label: "Finans ve Mutabakat",
    icon: Wallet,
    description: "Komisyon planları ve PSP",
  },
  {
    href: "/governance",
    label: "Yönetişim ve Denetim",
    icon: ShieldCheck,
    description: "Destek, suistimal ve loglar",
  },
  {
    href: "/shops",
    label: "İşletme Moderasyonu",
    icon: Store,
    description: "Onay, askıya alma ve ihbarlar",
  },
  {
    href: "/reviews",
    label: "Yorum Moderasyonu",
    icon: MessageSquareWarning,
    description: "NLP kuyruğu ve itirazlar",
  },
] as const;

export function AdminShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { token, setToken, clearToken } = useAdminToken();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [showToken, setShowToken] = useState(false);

  const hasToken = token.trim().length > 0;

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-[#0b1120] text-slate-200">
      <div>
        <div className="flex h-16 items-center justify-between border-b border-slate-800/80 px-5">
          <Link
            href="/"
            onClick={() => setMobileOpen(false)}
            className="flex items-center gap-3"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-lg shadow-indigo-500/25">
              <Scissors className="h-4.5 w-4.5" />
            </div>
            <div>
              <span className="block text-sm font-bold tracking-tight text-white">
                Barber Platform
              </span>
              <span className="block text-[11px] font-medium text-indigo-400">
                Yönetim Konsolu
              </span>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
            aria-label="Menüyü kapat"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="px-3 py-4">
          <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Modüller
          </p>
          <nav className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);

              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                    isActive
                      ? "bg-indigo-500/15 text-indigo-300 ring-1 ring-indigo-500/30"
                      : "text-slate-400 hover:bg-slate-800/70 hover:text-slate-100"
                  }`}
                >
                  <Icon
                    className={`h-4.5 w-4.5 shrink-0 ${
                      isActive
                        ? "text-indigo-400"
                        : "text-slate-500 group-hover:text-slate-300"
                    }`}
                  />
                  <div className="min-w-0">
                    <span className="block truncate">{item.label}</span>
                    <span className="block truncate text-[11px] font-normal text-slate-500">
                      {item.description}
                    </span>
                  </div>
                </Link>
              );
            })}
          </nav>
        </div>
      </div>

      <div className="border-t border-slate-800/80 p-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-3.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-200">
            <Lock className="h-3.5 w-3.5 text-emerald-400" />
            <span>Güvenli Yönetim Oturumu</span>
          </div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-slate-400">
            MFA doğrulamalı kısa oturum ve en az yetki (RBAC) politikası
            aktiftir.
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#090d16] text-slate-100">
      {/* Masaüstü Kenar Çubuğu */}
      <aside className="hidden w-68 shrink-0 border-r border-slate-800/80 lg:block">
        <div className="sticky top-0 h-screen overflow-y-auto">
          {sidebarContent}
        </div>
      </aside>

      {/* Mobil Çekmece Menü */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 w-72 max-w-[85vw] border-r border-slate-800">
            {sidebarContent}
          </div>
        </div>
      ) : null}

      {/* Sağ Ana İçerik Alanı */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-slate-800/80 bg-[#0b1120]/85 px-4 backdrop-blur-md sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-slate-800 bg-slate-900 p-2 text-slate-300 hover:bg-slate-800 hover:text-white lg:hidden"
              aria-label="Menüyü aç"
            >
              <Menu className="h-4.5 w-4.5" />
            </button>
            <div className="hidden items-center gap-2 sm:flex">
              <span
                className={`h-2 w-2 rounded-full ${
                  hasToken ? "bg-emerald-400 shadow-[0_0_8px_#34d399]" : "bg-amber-400"
                }`}
              />
              <span className="text-xs font-medium text-slate-400">
                {hasToken ? "MFA Token Hazır" : "MFA Token Bekleniyor"}
              </span>
            </div>
          </div>

          <div className="flex flex-1 items-center justify-end gap-2 sm:max-w-md">
            <div className="relative flex-1">
              <KeyRound className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-500" />
              <input
                type={showToken ? "text" : "password"}
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="MFA Doğrulamalı Bearer Token..."
                aria-label="MFA Doğrulamalı Bearer Token"
                className="w-full rounded-xl border border-slate-800 bg-slate-900/90 py-2 pr-9 pl-9 text-xs text-slate-100 placeholder-slate-500 outline-none transition-colors focus:border-indigo-500/70 focus:ring-2 focus:ring-indigo-500/20"
              />
              <button
                type="button"
                onClick={() => setShowToken((prev) => !prev)}
                className="absolute top-1/2 right-2.5 -translate-y-1/2 text-slate-500 hover:text-slate-300"
                aria-label={showToken ? "Tokeni gizle" : "Tokeni göster"}
              >
                {showToken ? (
                  <EyeOff className="h-3.5 w-3.5" />
                ) : (
                  <Eye className="h-3.5 w-3.5" />
                )}
              </button>
            </div>
            {hasToken ? (
              <button
                type="button"
                onClick={clearToken}
                title="Tokeni temizle"
                className="inline-flex items-center gap-1 rounded-xl border border-slate-800 bg-slate-900 px-2.5 py-2 text-xs font-medium text-slate-400 transition-colors hover:border-rose-500/40 hover:bg-rose-500/10 hover:text-rose-300"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Temizle</span>
              </button>
            ) : null}
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
