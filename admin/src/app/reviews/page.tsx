"use client";

import { useState } from "react";
import {
  CheckCircle2,
  EyeOff,
  Flag,
  MessageSquareWarning,
  Scale,
  Star,
  XCircle,
} from "lucide-react";
import {
  Badge,
  EmptyState,
  PageHeader,
  SectionCard,
  StatusBanner,
} from "../../components/ui";

type ReviewModerationDecision = "approved" | "rejected" | "hidden";
type ReportDecision = "resolved_action_taken" | "dismissed";
type AppealDecision = "upheld" | "rejected";

export interface QueuedReviewItem {
  id: string;
  shop_id: string;
  booking_id: string;
  rating: number;
  comment_text: string | null;
  author_pseudonym: string;
  status: string;
  latest_reason_code: string | null;
  latest_nlp_score: string | null;
  created_at: string;
}

export interface AdminReviewReportItem {
  id: string;
  shop_id: string;
  review_id: string;
  reason: string;
  details: string | null;
  status: "open" | "under_review" | "resolved_action_taken" | "dismissed";
  resolution_note: string | null;
}

export interface AdminReviewAppealItem {
  id: string;
  shop_id: string;
  review_id: string;
  reason: string;
  status: "open" | "under_review" | "upheld" | "rejected";
  resolution_note: string | null;
}

const DECISION_LABEL_TR: Record<string, string> = {
  approved: "Onaylandı",
  published: "Yayında",
  rejected: "Reddedildi",
  hidden: "Gizlendi",
  upheld: "Kabul Edildi",
  open: "Açık",
  under_review: "İncelemede",
  resolved_action_taken: "İşlem Yapıldı",
  dismissed: "Kapatıldı",
};

export default function AdminReviewsModerationPage() {
  const [queue, setQueue] = useState<QueuedReviewItem[]>([]);
  const [reports, setReports] = useState<AdminReviewReportItem[]>([]);
  const [appeals, setAppeals] = useState<AdminReviewAppealItem[]>([]);
  const [statusMessage, setStatusMessage] = useState<string>("");

  async function handleModerateReview(
    reviewId: string,
    decision: ReviewModerationDecision,
  ) {
    setStatusMessage(
      `${reviewId} yorumu güncelleniyor → ${DECISION_LABEL_TR[decision] ?? decision}`,
    );
    setQueue((prev) =>
      prev.map((item) =>
        item.id === reviewId
          ? {
              ...item,
              status: decision === "approved" ? "published" : decision,
            }
          : item,
      ),
    );
  }

  async function handleResolveReport(
    reportId: string,
    decision: ReportDecision,
    hideReview: boolean,
  ) {
    setStatusMessage(
      `${reportId} yorum ihbarı sonuçlandırılıyor → ${DECISION_LABEL_TR[decision] ?? decision} (yorumu gizle: ${hideReview ? "Evet" : "Hayır"})`,
    );
    setReports((prev) =>
      prev.map((r) => (r.id === reportId ? { ...r, status: decision } : r)),
    );
  }

  async function handleDecideAppeal(
    appealId: string,
    decision: AppealDecision,
  ) {
    setStatusMessage(
      `${appealId} yorum itirazı karara bağlandı → ${DECISION_LABEL_TR[decision] ?? decision}`,
    );
    setAppeals((prev) =>
      prev.map((a) => (a.id === appealId ? { ...a, status: decision } : a)),
    );
  }

  return (
    <div>
      <PageHeader
        title="Yorum Moderasyonu, İhbarlar ve İtirazlar"
        description="Platform Yöneticisi (MFA Zorunlu) katmanlı NLP moderasyon kuyruğu, suistimal ihbarları ve kullanıcı itirazları."
        icon={MessageSquareWarning}
        badge="Faz 08"
      />

      <StatusBanner message={statusMessage} variant="info" />

      <div className="space-y-6">
        <SectionCard
          title="NLP Moderasyon Kuyruğu"
          subtitle="/api/v1/admin/reviews/moderation-queue üzerinden işaretlenen yorumlar"
          icon={MessageSquareWarning}
        >
          {queue.length === 0 ? (
            <EmptyState
              icon={MessageSquareWarning}
              title="Kuyrukta işaretli yorum bulunmuyor"
              description="Canlı öğeleri yüklemek için MFA doğrulamalı yönetici tokeni ile bağlanın."
            />
          ) : (
            <div className="space-y-3">
              {queue.map((item) => (
                <div
                  key={item.id}
                  className="rounded-xl border border-slate-800 bg-slate-950/50 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-white">
                        {item.author_pseudonym}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2 py-0.5 text-xs font-medium text-amber-300">
                        <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
                        {item.rating}
                      </span>
                      {item.latest_reason_code ? (
                        <span className="text-xs text-slate-400">
                          ({item.latest_reason_code})
                        </span>
                      ) : null}
                    </div>
                    <Badge accent="indigo">
                      {DECISION_LABEL_TR[item.status] ?? item.status}
                    </Badge>
                  </div>

                  {item.comment_text ? (
                    <p className="mt-2 rounded-lg bg-slate-900/70 p-3 text-xs text-slate-300">
                      {item.comment_text}
                    </p>
                  ) : null}

                  <div className="mt-3 flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => handleModerateReview(item.id, "approved")}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600/20 px-3 py-1.5 text-xs font-medium text-emerald-300 ring-1 ring-emerald-500/30 transition-colors hover:bg-emerald-600/30"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      <span>Onayla ve Yayınla</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleModerateReview(item.id, "rejected")}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600/20 px-3 py-1.5 text-xs font-medium text-rose-300 ring-1 ring-rose-500/30 transition-colors hover:bg-rose-600/30"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      <span>Reddet</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleModerateReview(item.id, "hidden")}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600/20 px-3 py-1.5 text-xs font-medium text-amber-300 ring-1 ring-amber-500/30 transition-colors hover:bg-amber-600/30"
                    >
                      <EyeOff className="h-3.5 w-3.5" />
                      <span>Gizle</span>
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard
          title="Yorum İhbarları"
          subtitle="/api/v1/admin/review-reports üzerinden gelen şikayetler"
          icon={Flag}
        >
          {reports.length === 0 ? (
            <EmptyState
              icon={Flag}
              title="Açık yorum ihbarı yok"
              description="Şu anda incelenmeyi bekleyen bir yorum ihbarı bulunmuyor."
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
                        Yorum: {report.review_id}
                      </span>
                    </div>
                    <Badge accent="amber">
                      {DECISION_LABEL_TR[report.status] ?? report.status}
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
                      <EyeOff className="h-3.5 w-3.5" />
                      <span>Yorumu Gizle ve Çöz</span>
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        handleResolveReport(report.id, "dismissed", false)
                      }
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:bg-slate-700"
                    >
                      <span>Kapat</span>
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard
          title="Yorum İtirazları"
          subtitle="/api/v1/admin/review-appeals üzerinden gelen itiraz başvuruları"
          icon={Scale}
        >
          {appeals.length === 0 ? (
            <EmptyState
              icon={Scale}
              title="Açık yorum itirazı yok"
              description="Şu anda karara bağlanmayı bekleyen bir yorum itirazı bulunmuyor."
            />
          ) : (
            <div className="space-y-3">
              {appeals.map((appeal) => (
                <div
                  key={appeal.id}
                  className="rounded-xl border border-slate-800 bg-slate-950/50 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-white">
                      Yorum: {appeal.review_id}
                    </span>
                    <Badge accent="sky">
                      {DECISION_LABEL_TR[appeal.status] ?? appeal.status}
                    </Badge>
                  </div>
                  <p className="mt-2 text-xs text-slate-300">{appeal.reason}</p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => handleDecideAppeal(appeal.id, "upheld")}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600/20 px-3 py-1.5 text-xs font-medium text-emerald-300 ring-1 ring-emerald-500/30 transition-colors hover:bg-emerald-600/30"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      <span>Kabul Et ve Yayınla</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDecideAppeal(appeal.id, "rejected")}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600/20 px-3 py-1.5 text-xs font-medium text-rose-300 ring-1 ring-rose-500/30 transition-colors hover:bg-rose-600/30"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      <span>İtirazı Reddet</span>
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
