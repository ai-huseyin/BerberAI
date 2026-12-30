"use client";

import { useState } from "react";
import {
  Activity,
  BarChart3,
  Building2,
  CalendarCheck,
  Clock,
  CreditCard,
  RefreshCw,
  Scissors,
  Search,
  Sparkles,
  TicketCheck,
} from "lucide-react";
import { useAdminToken } from "../../components/AdminTokenContext";
import {
  EmptyState,
  PageHeader,
  SectionCard,
  StatCard,
  StatusBanner,
} from "../../components/ui";
import { adminFetch, PlatformOverview, ShopDashboard } from "../../lib/api";

export default function AdminAnalyticsPage() {
  const { token } = useAdminToken();
  const [shopId, setShopId] = useState("");
  const [overview, setOverview] = useState<PlatformOverview | null>(null);
  const [shopDashboard, setShopDashboard] = useState<ShopDashboard | null>(null);
  const [statusMessage, setStatusMessage] = useState("");
  const [statusVariant, setStatusVariant] = useState<"info" | "success" | "error">("info");
  const [loadingOverview, setLoadingOverview] = useState(false);
  const [loadingShop, setLoadingShop] = useState(false);

  async function loadOverview() {
    setLoadingOverview(true);
    setStatusVariant("info");
    setStatusMessage("Platform genel bakışı yükleniyor...");
    try {
      const data = await adminFetch<PlatformOverview>(
        "/api/v1/admin/analytics/overview",
        token,
      );
      setOverview(data);
      setStatusVariant("success");
      setStatusMessage("Platform genel bakışı başarıyla yüklendi.");
    } catch (err) {
      setStatusVariant("error");
      setStatusMessage(
        err instanceof Error ? err.message : "Platform genel bakışı yüklenemedi",
      );
    } finally {
      setLoadingOverview(false);
    }
  }

  async function loadShopDashboard() {
    if (!shopId.trim()) {
      setStatusVariant("error");
      setStatusMessage("Lütfen geçerli bir İşletme UUID değeri girin.");
      return;
    }
    setLoadingShop(true);
    setStatusVariant("info");
    setStatusMessage(`${shopId} işletmesi için panel yükleniyor...`);
    try {
      const data = await adminFetch<ShopDashboard>(
        `/api/v1/shops/${shopId.trim()}/analytics/dashboard`,
        token,
      );
      setShopDashboard(data);
      setStatusVariant("success");
      setStatusMessage("İşletme analitik paneli yüklendi.");
    } catch (err) {
      setStatusVariant("error");
      setStatusMessage(
        err instanceof Error ? err.message : "İşletme paneli yüklenemedi",
      );
    } finally {
      setLoadingShop(false);
    }
  }

  return (
    <div>
      <PageHeader
        title="Platform ve İşletme Analitiği"
        description="Kilitsiz toplu gösterge panelleri, popüler hizmetler, saç modelleri ve yoğun saat analizleri."
        icon={BarChart3}
        badge="Faz 12"
        actions={
          <button
            type="button"
            onClick={loadOverview}
            disabled={loadingOverview}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-indigo-500 disabled:opacity-50"
          >
            <RefreshCw
              className={`h-4 w-4 ${loadingOverview ? "animate-spin" : ""}`}
            />
            <span>Platform Özetini Yükle</span>
          </button>
        }
      />

      <StatusBanner message={statusMessage} variant={statusVariant} />

      <div className="space-y-6">
        <SectionCard
          title="Platform Genel Bakışı"
          subtitle="Tüm onaylı ve askıdaki işletmeler üzerinden anlık özet metrikler"
          icon={Activity}
        >
          {overview ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Toplam İşletme"
                value={overview.total_shops}
                subtext={`Onaylı: ${overview.approved_shops} • Askıda: ${overview.suspended_shops}`}
                icon={Building2}
                accent="indigo"
              />
              <StatCard
                label="Tamamlanan Randevu"
                value={overview.completed_bookings}
                subtext={`İptal: ${overview.cancelled_bookings} • Gelmedi: ${overview.no_show_bookings}`}
                icon={CalendarCheck}
                accent="emerald"
              />
              <StatCard
                label="Brüt Ödeme Hacmi"
                value={`${overview.gross_payment_volume} TRY`}
                subtext="Platform geneli tahsilat toplamı"
                icon={CreditCard}
                accent="sky"
              />
              <StatCard
                label="Açık Kayıtlar"
                value={overview.open_support_tickets + overview.open_abuse_cases}
                subtext={`Destek: ${overview.open_support_tickets} • Suistimal: ${overview.open_abuse_cases}`}
                icon={TicketCheck}
                accent="amber"
              />
            </div>
          ) : (
            <EmptyState
              icon={BarChart3}
              title="Henüz platform verisi yüklenmedi"
              description="Üst çubuğa MFA Bearer Token girdikten sonra 'Platform Özetini Yükle' butonuna tıklayın."
            />
          )}
        </SectionCard>

        <SectionCard
          title="İşletme Bazlı Analitik Paneli"
          subtitle="Belirli bir berber salonunun gelir, randevu ve hizmet dağılımını inceleyin"
          icon={Building2}
        >
          <div className="mb-5 flex flex-col gap-3 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-500" />
              <input
                type="text"
                placeholder="İşletme UUID (ör. 550e8400-e29b-41d4-a716-446655440000)"
                value={shopId}
                onChange={(e) => setShopId(e.target.value)}
                className="w-full rounded-xl border border-slate-800 bg-slate-950/70 py-2.5 pr-4 pl-10 text-sm text-slate-100 placeholder-slate-500 outline-none focus:border-indigo-500/70 focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>
            <button
              type="button"
              onClick={loadShopDashboard}
              disabled={loadingShop}
              className="inline-flex items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-800 px-4 py-2.5 text-sm font-medium text-slate-100 transition-colors hover:border-indigo-500/50 hover:bg-slate-700 disabled:opacity-50"
            >
              <Search className="h-4 w-4" />
              <span>{loadingShop ? "Yükleniyor..." : "İşletme Panelini Yükle"}</span>
            </button>
          </div>

          {shopDashboard ? (
            <div className="space-y-5">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <StatCard
                  label="Tamamlanan Randevu"
                  value={shopDashboard.completed_bookings}
                  subtext={`İptal: ${shopDashboard.cancelled_bookings} • Gelmedi: ${shopDashboard.no_show_bookings}`}
                  icon={CalendarCheck}
                  accent="emerald"
                />
                <StatCard
                  label="Brüt Gelir"
                  value={`${shopDashboard.gross_revenue} ${shopDashboard.currency}`}
                  subtext={`${shopDashboard.period_start} — ${shopDashboard.period_end}`}
                  icon={CreditCard}
                  accent="indigo"
                />
                <StatCard
                  label="Defter Onaylı Gelir"
                  value={`${shopDashboard.ledger_verified_revenue} ${shopDashboard.currency}`}
                  subtext="Muhasebe defteri ile doğrulanan"
                  icon={TicketCheck}
                  accent="sky"
                />
              </div>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4">
                  <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-200">
                    <Scissors className="h-4 w-4 text-indigo-400" />
                    <span>Popüler Hizmetler</span>
                  </div>
                  {shopDashboard.popular_services.length === 0 ? (
                    <p className="text-xs text-slate-500">Kayıt bulunamadı.</p>
                  ) : (
                    <ul className="space-y-2 text-xs">
                      {shopDashboard.popular_services.map((svc) => (
                        <li
                          key={svc.service_id}
                          className="flex items-center justify-between rounded-lg bg-slate-900/70 px-3 py-2"
                        >
                          <span className="font-medium text-slate-200">
                            {svc.service_name}
                          </span>
                          <span className="text-slate-400">
                            {svc.booking_count} randevu • {svc.revenue}{" "}
                            {shopDashboard.currency}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4">
                  <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-200">
                    <Sparkles className="h-4 w-4 text-amber-400" />
                    <span>Popüler Saç Modelleri</span>
                  </div>
                  {shopDashboard.popular_hair_models.length === 0 ? (
                    <p className="text-xs text-slate-500">Kayıt bulunamadı.</p>
                  ) : (
                    <ul className="space-y-2 text-xs">
                      {shopDashboard.popular_hair_models.map((m) => (
                        <li
                          key={m.model_name}
                          className="flex items-center justify-between rounded-lg bg-slate-900/70 px-3 py-2"
                        >
                          <span className="font-medium text-slate-200">
                            {m.model_name}
                          </span>
                          <span className="text-slate-400">
                            {m.booking_count} tercih
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4">
                  <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-200">
                    <Clock className="h-4 w-4 text-emerald-400" />
                    <span>Yoğun Saatler</span>
                  </div>
                  {shopDashboard.peak_hours.length === 0 ? (
                    <p className="text-xs text-slate-500">Kayıt bulunamadı.</p>
                  ) : (
                    <ul className="space-y-2 text-xs">
                      {shopDashboard.peak_hours.map((h) => (
                        <li
                          key={h.hour_of_day}
                          className="flex items-center justify-between rounded-lg bg-slate-900/70 px-3 py-2"
                        >
                          <span className="font-medium text-slate-200">
                            {String(h.hour_of_day).padStart(2, "0")}:00
                          </span>
                          <span className="text-slate-400">
                            {h.booking_count} randevu
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <EmptyState
              icon={Building2}
              title="İşletme paneli seçilmedi"
              description="Detaylı randevu, gelir ve yoğunluk metriklerini görmek için yukarıya bir İşletme UUID girin."
            />
          )}
        </SectionCard>
      </div>
    </div>
  );
}
