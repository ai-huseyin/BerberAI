"use client";

import { useState } from "react";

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

export default function AdminReviewsModerationPage() {
  const [queue, setQueue] = useState<QueuedReviewItem[]>([]);
  const [reports, setReports] = useState<AdminReviewReportItem[]>([]);
  const [appeals, setAppeals] = useState<AdminReviewAppealItem[]>([]);
  const [statusMessage, setStatusMessage] = useState<string>("");

  async function handleModerateReview(
    reviewId: string,
    decision: ReviewModerationDecision,
  ) {
    setStatusMessage(`Moderating review ${reviewId} -> ${decision}`);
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
      `Resolving review report ${reportId} -> ${decision} (hideReview=${String(hideReview)})`,
    );
    setReports((prev) =>
      prev.map((r) => (r.id === reportId ? { ...r, status: decision } : r)),
    );
  }

  async function handleDecideAppeal(appealId: string, decision: AppealDecision) {
    setStatusMessage(`Deciding review appeal ${appealId} -> ${decision}`);
    setAppeals((prev) =>
      prev.map((a) => (a.id === appealId ? { ...a, status: decision } : a)),
    );
  }

  return (
    <main style={{ padding: "2rem", fontFamily: "system-ui, sans-serif", maxWidth: 960 }}>
      <h1>Review Moderation, Reports &amp; Appeals</h1>
      <p>
        Phase 08 — Platform Admin (MFA Required) layered NLP moderation queue,
        abuse reports, and user appeals.
      </p>
      {statusMessage ? <p role="status">{statusMessage}</p> : null}

      <section style={{ marginTop: "2rem" }}>
        <h2>Moderation Queue (/api/v1/admin/reviews/moderation-queue)</h2>
        {queue.length === 0 ? (
          <p>
            No flagged reviews in queue. Connect with MFA-verified admin token
            to load live items.
          </p>
        ) : (
          <ul>
            {queue.map((item) => (
              <li key={item.id} style={{ marginBottom: "1rem" }}>
                <strong>
                  {item.author_pseudonym} ({item.rating}★)
                </strong>{" "}
                — status: <code>{item.status}</code>{" "}
                {item.latest_reason_code ? `(${item.latest_reason_code})` : ""}
                {item.comment_text ? <p>{item.comment_text}</p> : null}
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <button
                    type="button"
                    onClick={() => handleModerateReview(item.id, "approved")}
                  >
                    Approve &amp; Publish
                  </button>
                  <button
                    type="button"
                    onClick={() => handleModerateReview(item.id, "rejected")}
                  >
                    Reject
                  </button>
                  <button
                    type="button"
                    onClick={() => handleModerateReview(item.id, "hidden")}
                  >
                    Hide
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section style={{ marginTop: "2rem" }}>
        <h2>Review Reports (/api/v1/admin/review-reports)</h2>
        {reports.length === 0 ? (
          <p>No open review reports.</p>
        ) : (
          <ul>
            {reports.map((report) => (
              <li key={report.id} style={{ marginBottom: "1rem" }}>
                <strong>{report.reason}</strong> — Review {report.review_id} (
                {report.status})
                {report.details ? <p>{report.details}</p> : null}
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <button
                    type="button"
                    onClick={() =>
                      handleResolveReport(
                        report.id,
                        "resolved_action_taken",
                        true,
                      )
                    }
                  >
                    Hide Review &amp; Resolve
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      handleResolveReport(report.id, "dismissed", false)
                    }
                  >
                    Dismiss
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section style={{ marginTop: "2rem" }}>
        <h2>Review Appeals (/api/v1/admin/review-appeals)</h2>
        {appeals.length === 0 ? (
          <p>No open review appeals.</p>
        ) : (
          <ul>
            {appeals.map((appeal) => (
              <li key={appeal.id} style={{ marginBottom: "1rem" }}>
                Review {appeal.review_id} — <strong>{appeal.status}</strong>
                <p>{appeal.reason}</p>
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <button
                    type="button"
                    onClick={() => handleDecideAppeal(appeal.id, "upheld")}
                  >
                    Uphold &amp; Publish
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDecideAppeal(appeal.id, "rejected")}
                  >
                    Reject Appeal
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
