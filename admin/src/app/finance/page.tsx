"use client";

import { useState } from "react";
import {
  FileSpreadsheet,
  GitCompareArrows,
  Layers,
  RefreshCw,
  Wallet,
} from "lucide-react";
import { useAdminToken } from "../../components/AdminTokenContext";
import {
  Badge,
  EmptyState,
  PageHeader,
  SectionCard,
  StatusBanner,
} from "../../components/ui";
import { adminFetch, PlanVersion, ReconciliationRun } from "../../lib/api";

export default function AdminFinancePage() {
  const { token } = useAdminToken();
  const [plans, setPlans] = useState<PlanVersion[]>([]);
  const [runs, setRuns] = useState<ReconciliationRun[]>([]);
  const [statusMessage, setStatusMessage] = useState("");
  const [statusVariant, setStatusVariant] = useState<"info" | "success" | "error">("info");
  const [loadingPlans, setLoadingPlans] = useState(false);
  const [loadingRuns, setLoadingRuns] = useState(false);

  async function loadPlans() {
    setLoadingPlans(true);
    setStatusVariant("info");
    setStatusMessage("Sürümlü komisyon planları yükleniyor...");
    try {
      const data = await adminFetch<PlanVersion[]>(
        "/api/v1/admin/finance/plans",
        token,
      );
      setPlans(data);
      setStatusVariant("success");
      setStatusMessage(`${data.length} adet plan sürümü yüklendi.`);
    } catch (err) {
      setStatusVariant("error");
      setStatusMessage(
        err instanceof Error ? err.message : "Planlar yüklenemedi",
      );
    } finally {
      setLoadingPlans(false);
    }
  }

  async function loadReconciliationRuns() {
    setLoadingRuns(true);
    setStatusVariant("info");
    setStatusMessage("PSP ve dahili defter mutabakat koşuları yükleniyor...");
    try {
      const data = await adminFetch<ReconciliationRun[]>(
        "/api/v1/admin/finance/reconciliation/runs",
        token,
      );
      setRuns(data);
      setStatusVariant("success");
      setStatusMessage(`${data.length} adet mutabakat koşusu yüklendi.`);
    } catch (err) {
      setStatusVariant("error");
      setStatusMessage(
        err instanceof Error ? err.message : "Mutabakat koşuları yüklenemedi",
      );
    } finally {
      setLoadingRuns(false);
    }
  }

  return (
    <div>
      <PageHeader
        title="Finans, Planlar ve Mutabakat"
        description="Finans / Platform Sahibi (MFA + Step-Up) sürümlü komisyon planları ile PSP ve dahili defter uyuşmazlık raporları."
        icon={Wallet}
        badge="Faz 12"
        actions={
          <>
            <button
              type="button"
              onClick={loadPlans}
              disabled={loadingPlans}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-indigo-500 disabled:opacity-50"
            >
              <RefreshCw
                className={`h-4 w-4 ${loadingPlans ? "animate-spin" : ""}`}
              />
              <span>Sürümlü Planları Yükle</span>
            </button>
            <button
              type="button"
              onClick={loadReconciliationRuns}
              disabled={loadingRuns}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-800 px-4 py-2 text-sm font-medium text-slate-100 transition-colors hover:border-emerald-500/50 hover:bg-slate-700 disabled:opacity-50"
            >
              <GitCompareArrows className="h-4 w-4" />
              <span>Mutabakat Koşularını Yükle</span>
            </button>
          </>
        }
      />

      <StatusBanner message={statusMessage} variant={statusVariant} />

      <div className="space-y-6">
        <SectionCard
          title="Sürümlü Komisyon ve Abonelik Planları"
          subtitle="Geçmişe dönük denetlenebilir komisyon oranları ve aylık abonelik ücretleri"
          icon={Layers}
        >
          {plans.length === 0 ? (
            <EmptyState
              icon={Layers}
              title="Yüklü plan sürümü yok"
              description="Komisyon ve abonelik planlarını görüntülemek için 'Sürümlü Planları Yükle' butonunu kullanın."
            />
          ) : (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {plans.map((p) => (
                <div
                  key={p.id}
                  className="rounded-xl border border-slate-800 bg-slate-950/50 p-4 transition-colors hover:border-slate-700"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold text-white">
                          {p.plan_code}
                        </span>
                        <span className="rounded bg-slate-800 px-1.5 py-0.5 text-xs font-mono text-slate-300">
                          v{p.version}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-400">
                        {p.change_reason}
                      </p>
                    </div>
                    <Badge accent={p.is_active ? "emerald" : "slate"}>
                      {p.is_active ? "Aktif" : "Geçmiş"}
                    </Badge>
                  </div>
                  <div className="mt-4 grid grid-cols-2 gap-3 border-t border-slate-800/80 pt-3 text-xs">
                    <div>
                      <span className="block text-slate-500">Komisyon Oranı</span>
                      <span className="mt-0.5 block font-semibold text-slate-200">
                        {p.commission_rate}
                      </span>
                    </div>
                    <div>
                      <span className="block text-slate-500">Aylık Ücret</span>
                      <span className="mt-0.5 block font-semibold text-slate-200">
                        {p.monthly_subscription_fee} {p.currency}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard
          title="PSP ve Dahili Defter Mutabakat Koşuları"
          subtitle="Ödeme sağlayıcı (PSP) toplamları ile dahili muhasebe defteri karşılaştırmaları"
          icon={FileSpreadsheet}
        >
          {runs.length === 0 ? (
            <EmptyState
              icon={GitCompareArrows}
              title="Yüklü mutabakat koşusu yok"
              description="Mutabakat özetlerini ve uyuşmazlık sayılarını görmek için 'Mutabakat Koşularını Yükle' butonuna tıklayın."
            />
          ) : (
            <div className="space-y-3">
              {runs.map((r) => {
                const hasDiscrepancy =
                  r.psp_discrepancy_count > 0 || r.ledger_discrepancy_count > 0;
                return (
                  <div
                    key={r.id}
                    className="rounded-xl border border-slate-800 bg-slate-950/50 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <span className="text-sm font-semibold text-white">
                          {r.psp_provider}
                        </span>
                        <Badge accent={hasDiscrepancy ? "amber" : "emerald"}>
                          {r.status}
                        </Badge>
                      </div>
                      <span className="text-xs text-slate-400">
                        {r.period_start} — {r.period_end}
                      </span>
                    </div>

                    <div className="mt-3 grid grid-cols-2 gap-3 border-t border-slate-800/80 pt-3 text-xs sm:grid-cols-5">
                      <div>
                        <span className="block text-slate-500">PSP Brüt</span>
                        <span className="mt-0.5 block font-semibold text-slate-200">
                          {r.psp_total_gross}
                        </span>
                      </div>
                      <div>
                        <span className="block text-slate-500">Ödeme Brüt</span>
                        <span className="mt-0.5 block font-semibold text-slate-200">
                          {r.internal_payment_total_gross}
                        </span>
                      </div>
                      <div>
                        <span className="block text-slate-500">Defter Net</span>
                        <span className="mt-0.5 block font-semibold text-slate-200">
                          {r.internal_ledger_net_total}
                        </span>
                      </div>
                      <div>
                        <span className="block text-slate-500">PSP Uyuşmazlığı</span>
                        <span
                          className={`mt-0.5 block font-semibold ${
                            r.psp_discrepancy_count > 0
                              ? "text-amber-400"
                              : "text-emerald-400"
                          }`}
                        >
                          {r.psp_discrepancy_count}
                        </span>
                      </div>
                      <div>
                        <span className="block text-slate-500">
                          Defter Uyuşmazlığı
                        </span>
                        <span
                          className={`mt-0.5 block font-semibold ${
                            r.ledger_discrepancy_count > 0
                              ? "text-rose-400"
                              : "text-emerald-400"
                          }`}
                        >
                          {r.ledger_discrepancy_count}
                        </span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </SectionCard>
      </div>
    </div>
  );
}
