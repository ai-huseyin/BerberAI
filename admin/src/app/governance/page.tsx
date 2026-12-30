"use client";

import { useState } from "react";
import {
  AlertTriangle,
  Download,
  FileText,
  LifeBuoy,
  ScrollText,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { useAdminToken } from "../../components/AdminTokenContext";
import {
  Badge,
  EmptyState,
  PageHeader,
  SectionCard,
  StatusBanner,
} from "../../components/ui";
import {
  AbuseCaseItem,
  adminFetch,
  AuditLogItem,
  ExportJobItem,
  SupportTicketItem,
} from "../../lib/api";

export default function AdminGovernancePage() {
  const { token } = useAdminToken();
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [tickets, setTickets] = useState<SupportTicketItem[]>([]);
  const [abuseCases, setAbuseCases] = useState<AbuseCaseItem[]>([]);
  const [lastExport, setLastExport] = useState<ExportJobItem | null>(null);
  const [statusMessage, setStatusMessage] = useState("");
  const [statusVariant, setStatusVariant] = useState<"info" | "success" | "error">("info");

  async function loadAuditLogs() {
    setStatusVariant("info");
    setStatusMessage("Denetim logları yükleniyor...");
    try {
      const data = await adminFetch<AuditLogItem[]>(
        "/api/v1/admin/audit-logs",
        token,
      );
      setAuditLogs(data);
      setStatusVariant("success");
      setStatusMessage(`${data.length} adet denetim logu yüklendi.`);
    } catch (err) {
      setStatusVariant("error");
      setStatusMessage(
        err instanceof Error ? err.message : "Denetim logları yüklenemedi",
      );
    }
  }

  async function loadTickets() {
    setStatusVariant("info");
    setStatusMessage("Destek talepleri yükleniyor...");
    try {
      const data = await adminFetch<SupportTicketItem[]>(
        "/api/v1/admin/support/tickets",
        token,
      );
      setTickets(data);
      setStatusVariant("success");
      setStatusMessage(`${data.length} adet destek talebi yüklendi.`);
    } catch (err) {
      setStatusVariant("error");
      setStatusMessage(
        err instanceof Error ? err.message : "Destek talepleri yüklenemedi",
      );
    }
  }

  async function loadAbuseQueue() {
    setStatusVariant("info");
    setStatusMessage("Suistimal kuyruğu taranıyor...");
    try {
      const data = await adminFetch<AbuseCaseItem[]>(
        "/api/v1/admin/abuse-queue",
        token,
      );
      setAbuseCases(data);
      setStatusVariant("success");
      setStatusMessage(`${data.length} adet suistimal vakası yüklendi.`);
    } catch (err) {
      setStatusVariant("error");
      setStatusMessage(
        err instanceof Error ? err.message : "Suistimal kuyruğu yüklenemedi",
      );
    }
  }

  async function createMaskedExport() {
    setStatusVariant("info");
    setStatusMessage("Maskelenmiş CSV dışa aktarımı oluşturuluyor...");
    try {
      const data = await adminFetch<ExportJobItem>(
        "/api/v1/admin/exports",
        token,
        {
          method: "POST",
          body: JSON.stringify({
            export_type: "audit_logs",
            reason: "Admin governance console export",
          }),
        },
      );
      setLastExport(data);
      setStatusVariant("success");
      setStatusMessage(`Dışa aktarım oluşturuldu (${data.row_count} satır).`);
    } catch (err) {
      setStatusVariant("error");
      setStatusMessage(
        err instanceof Error ? err.message : "Dışa aktarım başarısız oldu",
      );
    }
  }

  return (
    <div>
      <PageHeader
        title="Yönetişim, Destek ve Denetim"
        description="Denetlenebilir, kişisel veri maskelemeli ve hız sınırlamalı operasyon konsolu."
        icon={ShieldCheck}
        badge="Faz 12"
        actions={
          <>
            <button
              type="button"
              onClick={loadAuditLogs}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-medium text-slate-100 transition-colors hover:border-indigo-500/50 hover:bg-slate-700"
            >
              <ScrollText className="h-3.5 w-3.5" />
              <span>Denetim Logları</span>
            </button>
            <button
              type="button"
              onClick={loadTickets}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-medium text-slate-100 transition-colors hover:border-indigo-500/50 hover:bg-slate-700"
            >
              <LifeBuoy className="h-3.5 w-3.5" />
              <span>Destek Talepleri</span>
            </button>
            <button
              type="button"
              onClick={loadAbuseQueue}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-medium text-slate-100 transition-colors hover:border-amber-500/50 hover:bg-slate-700"
            >
              <ShieldAlert className="h-3.5 w-3.5" />
              <span>Suistimal Kuyruğu</span>
            </button>
            <button
              type="button"
              onClick={createMaskedExport}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white transition-colors hover:bg-indigo-500"
            >
              <Download className="h-3.5 w-3.5" />
              <span>Maskelenmiş CSV Aktar</span>
            </button>
          </>
        }
      />

      <StatusBanner message={statusMessage} variant={statusVariant} />

      {lastExport ? (
        <div className="mb-6 rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm text-emerald-200">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-semibold">
              <FileText className="h-4 w-4 text-emerald-400" />
              <span>Dışa Aktarım Hazır: {lastExport.export_type}</span>
            </div>
            <span className="text-xs text-emerald-300/80">
              {lastExport.row_count} satır • Son geçerlilik:{" "}
              {lastExport.expires_at}
            </span>
          </div>
          <code className="mt-2 block break-all rounded-lg bg-slate-950/70 px-3 py-2 text-xs text-emerald-300">
            {lastExport.download_url}
          </code>
        </div>
      ) : null}

      <div className="space-y-6">
        <SectionCard
          title="Suistimal ve Şüpheli Aktivite Kuyruğu"
          subtitle="Otomatik sinyallerle tespit edilen olağandışı işlem ve hesap vakaları"
          icon={AlertTriangle}
        >
          {abuseCases.length === 0 ? (
            <EmptyState
              icon={ShieldAlert}
              title="Yüklü suistimal vakası yok"
              description="Kuyruğu taramak için yukarıdaki 'Suistimal Kuyruğu' butonuna tıklayın."
            />
          ) : (
            <div className="space-y-2.5">
              {abuseCases.map((c) => (
                <div
                  key={c.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/50 px-4 py-3 text-sm"
                >
                  <div className="flex flex-wrap items-center gap-2.5">
                    <Badge
                      accent={
                        c.severity === "high" || c.severity === "critical"
                          ? "rose"
                          : "amber"
                      }
                    >
                      {c.severity}
                    </Badge>
                    <span className="font-medium text-slate-100">
                      {c.subject_type} • {c.subject_id}
                    </span>
                    <span className="text-xs text-slate-400">
                      ({c.signal_type})
                    </span>
                  </div>
                  <Badge accent="slate">{c.status}</Badge>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard
          title="Destek Talepleri"
          subtitle="İşletme ve müşteri kaynaklı açık destek bildirimleri"
          icon={LifeBuoy}
        >
          {tickets.length === 0 ? (
            <EmptyState
              icon={LifeBuoy}
              title="Yüklü destek talebi yok"
              description="Güncel talepleri görüntülemek için 'Destek Talepleri' butonuna tıklayın."
            />
          ) : (
            <div className="space-y-2.5">
              {tickets.map((t) => (
                <div
                  key={t.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/50 px-4 py-3 text-sm"
                >
                  <div>
                    <p className="font-medium text-slate-100">{t.subject}</p>
                    <p className="mt-0.5 text-xs text-slate-400">
                      Kategori: {t.category}
                    </p>
                  </div>
                  <Badge accent={t.status === "open" ? "amber" : "emerald"}>
                    {t.status}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard
          title="Denetim Logları"
          subtitle="Tüm kritik yönetici eylemlerinin değişmez iz kayıtları"
          icon={ScrollText}
        >
          {auditLogs.length === 0 ? (
            <EmptyState
              icon={ScrollText}
              title="Yüklü denetim logu yok"
              description="Son yönetici işlemlerini listelemek için 'Denetim Logları' butonuna tıklayın."
            />
          ) : (
            <div className="space-y-2">
              {auditLogs.map((log) => (
                <div
                  key={log.id}
                  className="rounded-xl border border-slate-800 bg-slate-950/50 px-4 py-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <code className="rounded bg-indigo-500/15 px-2 py-0.5 font-mono text-indigo-300">
                        {log.action}
                      </code>
                      <span className="text-slate-300">
                        {log.entity_type}:{log.entity_id}
                      </span>
                    </div>
                    <span className="font-mono text-slate-500">
                      corr: {log.correlation_id}
                    </span>
                  </div>
                  {log.reason ? (
                    <p className="mt-1.5 text-slate-400">
                      Gerekçe: &ldquo;{log.reason}&rdquo;
                    </p>
                  ) : null}
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      </div>
    </div>
  );
}
