"use client";

import { useState } from "react";
import { adminFetch, PlatformOverview, ShopDashboard } from "../../lib/api";

export default function AdminAnalyticsPage() {
  const [token, setToken] = useState("");
  const [shopId, setShopId] = useState("");
  const [overview, setOverview] = useState<PlatformOverview | null>(null);
  const [shopDashboard, setShopDashboard] = useState<ShopDashboard | null>(null);
  const [statusMessage, setStatusMessage] = useState("");

  async function loadOverview() {
    setStatusMessage("Loading platform overview...");
    try {
      const data = await adminFetch<PlatformOverview>("/api/v1/admin/analytics/overview", token);
      setOverview(data);
      setStatusMessage("Platform overview loaded.");
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load overview");
    }
  }

  async function loadShopDashboard() {
    if (!shopId) {
      setStatusMessage("Enter a Shop ID.");
      return;
    }
    setStatusMessage(`Loading dashboard for shop ${shopId}...`);
    try {
      const data = await adminFetch<ShopDashboard>(
        `/api/v1/shops/${shopId}/analytics/dashboard`,
        token,
      );
      setShopDashboard(data);
      setStatusMessage("Shop dashboard loaded.");
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load shop dashboard");
    }
  }

  return (
    <main style={{ padding: "2rem", fontFamily: "system-ui, sans-serif", maxWidth: 960 }}>
      <h1>Platform &amp; Shop Analytics</h1>
      <p>Phase 12 — Non-locking aggregated dashboards, popular services/models &amp; peak hours.</p>
      {statusMessage ? <p role="status">{statusMessage}</p> : null}

      <div style={{ display: "flex", gap: "0.5rem", marginTop: "1rem", flexWrap: "wrap" }}>
        <input
          type="password"
          placeholder="MFA-verified Bearer Token"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          style={{ padding: "0.5rem", minWidth: 260 }}
        />
        <button type="button" onClick={loadOverview}>
          Load Platform Overview
        </button>
      </div>

      {overview ? (
        <section style={{ marginTop: "1.5rem" }}>
          <h2>Platform Overview</h2>
          <ul>
            <li>Shops: {overview.total_shops} (Approved: {overview.approved_shops}, Suspended: {overview.suspended_shops})</li>
            <li>Completed Bookings: {overview.completed_bookings} | Cancelled: {overview.cancelled_bookings} | No-Show: {overview.no_show_bookings}</li>
            <li>Gross Payment Volume: {overview.gross_payment_volume} TRY</li>
            <li>Open Support Tickets: {overview.open_support_tickets} | Open Abuse Cases: {overview.open_abuse_cases}</li>
          </ul>
        </section>
      ) : null}

      <section style={{ marginTop: "2rem" }}>
        <h2>Tenant-Scoped Shop Dashboard</h2>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <input
            type="text"
            placeholder="Shop UUID"
            value={shopId}
            onChange={(e) => setShopId(e.target.value)}
            style={{ padding: "0.5rem", minWidth: 280 }}
          />
          <button type="button" onClick={loadShopDashboard}>
            Load Shop Dashboard
          </button>
        </div>
        {shopDashboard ? (
          <div style={{ marginTop: "1rem" }}>
            <p>
              Completed: {shopDashboard.completed_bookings} | Cancelled: {shopDashboard.cancelled_bookings} | No-Show: {shopDashboard.no_show_bookings}
            </p>
            <p>
              Gross Revenue: {shopDashboard.gross_revenue} {shopDashboard.currency} (Ledger Verified: {shopDashboard.ledger_verified_revenue} {shopDashboard.currency})
            </p>
          </div>
        ) : null}
      </section>
    </main>
  );
}
