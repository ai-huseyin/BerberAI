"use client";

import { useState } from "react";
import {
  Ban,
  CheckCircle2,
  Flag,
  MapPin,
  Store,
  XCircle,
} from "lucide-react";
import {
  Badge,
  EmptyState,
  PageHeader,
  SectionCard,
  StatusBanner,
} from "../../components/ui";

type ApprovalDecision = "approved" | "rejected" | "suspended";
type ReportDecision = "resolved_action_taken" | "dismissed";

export interface AdminShopReportItem {
  id: string;
  shop_id: string;
  reason: string;
  details: string | null;
  status: "open" | "under_review" | "resolved_action_taken" | "dismissed";
  resolution_note: string | null;
}

export interface PendingShopItem {
  id: string;
  name: string;
  city: string;
  district: string;
  approval_status: string;
  location_source: string;
}

const INITIAL_PENDING_SHOPS: PendingShopItem[] = [];
const INITIAL_REPORTS: AdminShopReportItem[] = [];

const STATUS_LABEL_TR: Record<string, string> = {
  approved: "Onaylandı",
  rejected: "Reddedildi",
  suspended: "Askıya Alındı",
  pending: "Beklemede",
  open: "Açık",
  under_review: "İncelemede",
  resolved_action_taken: "İşlem Yapıldı",
  dismissed: "Kapatıldı",
};

export default function AdminShopsModerationPage() {
  const [shops, setShops] = useState<PendingShopItem[]>(INITIAL_PENDING_SHOPS);
  const [reports, setReports] = useState<AdminShopReportItem[]>(INITIAL_REPORTS);
  const [statusMessage, setStatusMessage] = useState<string>("");

  async function handleShopApproval(
    shopId: string,
    decision: ApprovalDecision,
  ) {
    setStatusMessage(
      `${shopId} işletmesi güncelleniyor → ${STATUS_LABEL_TR[decision] ?? decision}...`,
    );
    setShops((prev) =>
      prev.map((s) =>
        s.id === shopId ? { ...s, approval_status: decision } : s,
      ),
    );
  }

  async function handleResolveReport(
    reportId: string,
    decision: ReportDecision,
    suspendShop: boolean,
  ) {
    setStatusMessage(
      `${reportId} ihbarı sonuçlandırılıyor → ${STATUS_LABEL_TR[decision] ?? decision} (işletme askıya alma: ${suspendShop ? "Evet" : "Hayır"})`,
    );
    setReports((prev) =>
      prev.map((r) => (r.id === reportId ? { ...r, status: decision } : r)),
    );
  }

  return (
    <div>
      <PageHeader
        title="İşletme Onayı ve İhbar Moderasyonu"
        description="Platform Yöneticisi (MFA Zorunlu) işletme onay, askıya alma ve profil ihbar konsolu."
        icon={Store}
        badge="Faz 04"
      />

      <StatusBanner message={statusMessage} variant="info" />

      <div className="space-y-6">
        <SectionCard
          title="Onay Bekleyen ve Aktif İşletmeler"
          subtitle="Yeni berber salonu başvurularını inceleyin ve yayın durumunu yönetin"
          icon={Store}
        >
          {shops.length === 0 ? (
            <EmptyState
              icon={Store}
              title="İnceleme bekleyen işletme bulunmuyor"
              description="Canlı kayıtları yüklemek için /api/v1/admin/shops uç noktasına bağlanın."
            />
          ) : (
            <div className="space-y-3">
              {shops.map((shop) => (
                <div
                  key={shop.id}
                  className="flex flex-col justify-between gap-4 rounded-xl border border-slate-800 bg-slate-950/50 p-4 sm:flex-row sm:items-center"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-white">
                        {shop.name}
                      </span>
                      <Badge
                        accent={
                          shop.approval_status === "approved"
                            ? "emerald"
                            : shop.approval_status === "suspended"
                              ? "rose"
                              : "amber"
                        }
                      >
                        {STATUS_LABEL_TR[shop.approval_status] ??
                          shop.approval_status}
                      </Badge>
                    </div>
                    <div className="mt-1.5 flex items-center gap-2 text-xs text-slate-400">
                      <MapPin className="h-3.5 w-3.5 text-slate-500" />
                      <span>
                        {shop.city} / {shop.district}
                      </span>
                      <span>•</span>
                      <span>Konum kaynağı: {shop.location_source}</span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleShopApproval(shop.id, "approved")}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600/20 px-3 py-1.5 text-xs font-medium text-emerald-300 ring-1 ring-emerald-500/30 transition-colors hover:bg-emerald-600/30"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      <span>Onayla</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleShopApproval(shop.id, "rejected")}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600/20 px-3 py-1.5 text-xs font-medium text-rose-300 ring-1 ring-rose-500/30 transition-colors hover:bg-rose-600/30"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      <span>Reddet</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleShopApproval(shop.id, "suspended")}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600/20 px-3 py-1.5 text-xs font-medium text-amber-300 ring-1 ring-amber-500/30 transition-colors hover:bg-amber-600/30"
                    >
                      <Ban className="h-3.5 w-3.5" />
                      <span>Askıya Al</span>
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard
          title="İşletme Profil İhbarları"
          subtitle="/api/v1/admin/shop-reports üzerinden gelen kullanıcı bildirimleri"
          icon={Flag}
        >
          {reports.length === 0 ? (
            <EmptyState
              icon={Flag}
              title="Açık işletme ihbarı yok"
              description="Şu anda incelenmeyi bekleyen bir işletme profili ihbarı bulunmuyor."
            />
          ) : (
            <div className="space-y-3">
              {reports.map((report) => (
                <div
                  key={report.id}
                  className="rounded-xl border border-slate-800 bg-slate-950/50 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="text-sm font-semibold text-white">
                        {report.reason}
                      </span>
                      <span className="ml-2 text-xs text-slate-400">
                        İşletme: {report.shop_id}
                      </span>
                    </div>
                    <Badge accent={report.status === "open" ? "amber" : "slate"}>
                      {STATUS_LABEL_TR[report.status] ?? report.status}
                    </Badge>
                  </div>
                  {report.details ? (
                    <p className="mt-2 text-xs text-slate-300">
                      {report.details}
                    </p>
                  ) : null}
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        handleResolveReport(
                          report.id,
                          "resolved_action_taken",
                          true,
                        )
                      }
                      className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600/20 px-3 py-1.5 text-xs font-medium text-rose-300 ring-1 ring-rose-500/30 transition-colors hover:bg-rose-600/30"
                    >
                      <Ban className="h-3.5 w-3.5" />
                      <span>İşletmeyi Askıya Al ve Çöz</span>
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        handleResolveReport(report.id, "dismissed", false)
                      }
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:bg-slate-700"
                    >
                      <span>Kapat / Reddet</span>
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      </div>
    </div>
  );
}
