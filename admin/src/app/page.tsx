import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  LayoutDashboard,
  MessageSquareWarning,
  ShieldAlert,
  ShieldCheck,
  Store,
  Wallet,
} from "lucide-react";
import { PageHeader, StatCard } from "../components/ui";

const MODULES = [
  {
    href: "/analytics",
    title: "Analitik ve Raporlar",
    description:
      "Platform geneli özet metrikler, işletme performans panelleri, popüler hizmetler ve yoğun saat analizleri.",
    icon: BarChart3,
    badge: "Faz 12",
    accent: "text-indigo-400 bg-indigo-500/15 ring-indigo-500/30",
  },
  {
    href: "/finance",
    title: "Finans ve Mutabakat",
    description:
      "Sürümlü komisyon ve abonelik planları, PSP ve dahili muhasebe defteri uyuşmazlık raporları.",
    icon: Wallet,
    badge: "Faz 12",
    accent: "text-emerald-400 bg-emerald-500/15 ring-emerald-500/30",
  },
  {
    href: "/governance",
    title: "Yönetişim, Denetim ve Dışa Aktarım",
    description:
      "Destek talepleri, suistimal ve şüpheli işlem kuyruğu, denetim logları ve maskelenmiş CSV dışa aktarımları.",
    icon: ShieldCheck,
    badge: "Faz 12",
    accent: "text-sky-400 bg-sky-500/15 ring-sky-500/30",
  },
  {
    href: "/shops",
    title: "İşletme Moderasyonu",
    description:
      "Yeni berber salonu başvurularının onaylanması, askıya alma işlemleri ve işletme profili ihbarları.",
    icon: Store,
    badge: "Faz 04",
    accent: "text-amber-400 bg-amber-500/15 ring-amber-500/30",
  },
  {
    href: "/reviews",
    title: "Yorum Moderasyonu",
    description:
      "Katmanlı NLP moderasyon kuyruğu, kullanıcı yorumu ihbarları ve işletme itiraz değerlendirmeleri.",
    icon: MessageSquareWarning,
    badge: "Faz 08",
    accent: "text-rose-400 bg-rose-500/15 ring-rose-500/30",
  },
] as const;

export default function HomePage() {
  return (
    <div>
      <PageHeader
        title="Yönetim Paneli Genel Bakış"
        description="Süper Yönetici, Finans, Moderasyon, Destek ve İşletme Analitiği Konsolu"
        icon={LayoutDashboard}
        badge="MFA + RBAC"
      />

      <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Aktif Modüller"
          value="5 Modül"
          subtext="Analitik, Finans, Yönetişim, Moderasyon"
          icon={LayoutDashboard}
          accent="indigo"
        />
        <StatCard
          label="Kimlik Doğrulama"
          value="MFA Zorunlu"
          subtext="Kısa ömürlü Bearer oturumu"
          icon={ShieldCheck}
          accent="emerald"
        />
        <StatCard
          label="Yetki Modeli"
          value="En Az Yetki"
          subtext="Rol tabanlı erişim kontrolü (RBAC)"
          icon={ShieldAlert}
          accent="amber"
        />
        <StatCard
          label="Denetim İzi"
          value="Aktif"
          subtext="Maskelenmiş dışa aktarım ve loglama"
          icon={Wallet}
          accent="sky"
        />
      </div>

      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
          Yönetim Modülleri
        </h2>
        <span className="text-xs text-slate-500">
          Üst çubuktan MFA Token girerek tüm modüllerde veri çekebilirsiniz
        </span>
      </div>

      <nav className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {MODULES.map((mod) => {
          const Icon = mod.icon;
          return (
            <Link
              key={mod.href}
              href={mod.href}
              className="group flex flex-col justify-between rounded-2xl border border-slate-800/90 bg-slate-900/65 p-5 transition-all hover:-translate-y-0.5 hover:border-indigo-500/40 hover:bg-slate-900 hover:shadow-lg hover:shadow-indigo-950/30"
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div
                    className={`flex h-10 w-10 items-center justify-center rounded-xl ring-1 ${mod.accent}`}
                  >
                    <Icon className="h-5 w-5" />
                  </div>
                  <span className="rounded-full border border-slate-800 bg-slate-950/70 px-2.5 py-0.5 text-[11px] font-medium text-slate-400">
                    {mod.badge}
                  </span>
                </div>
                <h3 className="mt-4 text-base font-semibold text-slate-100 group-hover:text-white">
                  {mod.title}
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-400">
                  {mod.description}
                </p>
              </div>
              <div className="mt-5 flex items-center gap-1.5 text-xs font-medium text-indigo-400 group-hover:text-indigo-300">
                <span>Modüle Git</span>
                <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-1" />
              </div>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
