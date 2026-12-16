"use client";

import { useState } from "react";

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

export default function AdminShopsModerationPage() {
  const [shops, setShops] = useState<PendingShopItem[]>(INITIAL_PENDING_SHOPS);
  const [reports, setReports] = useState<AdminShopReportItem[]>(INITIAL_REPORTS);
  const [statusMessage, setStatusMessage] = useState<string>("");

  async function handleShopApproval(shopId: string, decision: ApprovalDecision) {
    setStatusMessage(`Updating shop ${shopId} -> ${decision}...`);
    setShops((prev) =>
      prev.map((s) => (s.id === shopId ? { ...s, approval_status: decision } : s)),
    );
  }

  async function handleResolveReport(
    reportId: string,
    decision: ReportDecision,
    suspendShop: boolean,
  ) {
    setStatusMessage(
      `Resolving report ${reportId} -> ${decision} (suspendShop=${String(suspendShop)})`,
    );
    setReports((prev) =>
      prev.map((r) => (r.id === reportId ? { ...r, status: decision } : r)),
    );
  }

  return (
    <main style={{ padding: "2rem", fontFamily: "system-ui, sans-serif", maxWidth: 960 }}>
      <h1>Shop Approval &amp; Report Moderation</h1>
      <p>Phase 04 — Platform Admin (MFA Required) moderation console.</p>
      {statusMessage ? <p role="status">{statusMessage}</p> : null}

      <section style={{ marginTop: "2rem" }}>
        <h2>Pending &amp; Active Shops</h2>
        {shops.length === 0 ? (
          <p>No shops queued for review. Connect to /api/v1/admin/shops to load live items.</p>
        ) : (
          <ul>
            {shops.map((shop) => (
              <li key={shop.id} style={{ marginBottom: "1rem" }}>
                <strong>{shop.name}</strong> ({shop.city} / {shop.district}) —{" "}
                <span>{shop.approval_status}</span> [{shop.location_source}]
                <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.5rem" }}>
                  <button type="button" onClick={() => handleShopApproval(shop.id, "approved")}>
                    Approve
                  </button>
                  <button type="button" onClick={() => handleShopApproval(shop.id, "rejected")}>
                    Reject
                  </button>
                  <button type="button" onClick={() => handleShopApproval(shop.id, "suspended")}>
                    Suspend
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section style={{ marginTop: "2rem" }}>
        <h2>Shop Profile Reports (/api/v1/admin/shop-reports)</h2>
        {reports.length === 0 ? (
          <p>No open shop reports.</p>
        ) : (
          <ul>
            {reports.map((report) => (
              <li key={report.id} style={{ marginBottom: "1rem" }}>
                <strong>{report.reason}</strong> — Shop {report.shop_id} ({report.status})
                {report.details ? <p>{report.details}</p> : null}
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  <button
                    type="button"
                    onClick={() =>
                      handleResolveReport(report.id, "resolved_action_taken", true)
                    }
                  >
                    Suspend Shop &amp; Resolve
                  </button>
                  <button
                    type="button"
                    onClick={() => handleResolveReport(report.id, "dismissed", false)}
                  >
                    Dismiss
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
