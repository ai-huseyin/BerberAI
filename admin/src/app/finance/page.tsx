"use client";

import { useState } from "react";
import { adminFetch, PlanVersion, ReconciliationRun } from "../../lib/api";

export default function AdminFinancePage() {
  const [token, setToken] = useState("");
  const [plans, setPlans] = useState<PlanVersion[]>([]);
  const [runs, setRuns] = useState<ReconciliationRun[]>([]);
  const [statusMessage, setStatusMessage] = useState("");

  async function loadPlans() {
    setStatusMessage("Loading versioned commission plans...");
    try {
      const data = await adminFetch<PlanVersion[]>("/api/v1/admin/finance/plans", token);
      setPlans(data);
      setStatusMessage(`Loaded ${data.length} plan versions.`);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load plans");
    }
  }

  async function loadReconciliationRuns() {
    setStatusMessage("Loading PSP & internal ledger reconciliation runs...");
    try {
      const data = await adminFetch<ReconciliationRun[]>(
        "/api/v1/admin/finance/reconciliation/runs",
        token,
      );
      setRuns(data);
      setStatusMessage(`Loaded ${data.length} reconciliation runs.`);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load runs");
    }
  }

  return (
    <main style={{ padding: "2rem", fontFamily: "system-ui, sans-serif", maxWidth: 960 }}>
      <h1>Finance, Plans &amp; Reconciliation</h1>
      <p>
        Phase 12 — Finance / Platform Owner (MFA + Step-Up) versioned commission plans and
        separated PSP vs. internal ledger discrepancy reporting.
      </p>
      {statusMessage ? <p role="status">{statusMessage}</p> : null}

      <div style={{ display: "flex", gap: "0.5rem", marginTop: "1rem", flexWrap: "wrap" }}>
        <input
          type="password"
          placeholder="MFA-verified Finance Bearer Token"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          style={{ padding: "0.5rem", minWidth: 260 }}
        />
        <button type="button" onClick={loadPlans}>
          Load Versioned Plans
        </button>
        <button type="button" onClick={loadReconciliationRuns}>
          Load Reconciliation Runs
        </button>
      </div>

      <section style={{ marginTop: "2rem" }}>
        <h2>Versioned Commission &amp; Subscription Plans</h2>
        {plans.length === 0 ? (
          <p>No plan versions loaded.</p>
        ) : (
          <ul>
            {plans.map((p) => (
              <li key={p.id}>
                <strong>{p.plan_code}</strong> v{p.version} — Commission: {p.commission_rate}, Fee:{" "}
                {p.monthly_subscription_fee} {p.currency} ({p.is_active ? "Active" : "Historical"}) —{" "}
                <em>{p.change_reason}</em>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section style={{ marginTop: "2rem" }}>
        <h2>PSP &amp; Ledger Reconciliation Runs</h2>
        {runs.length === 0 ? (
          <p>No reconciliation runs loaded.</p>
        ) : (
          <ul>
            {runs.map((r) => (
              <li key={r.id}>
                <strong>{r.psp_provider}</strong> ({r.status}) — PSP: {r.psp_total_gross} | Payments:{" "}
                {r.internal_payment_total_gross} | Ledger: {r.internal_ledger_net_total} | PSP
                Discrepancies: {r.psp_discrepancy_count} | Ledger Discrepancies:{" "}
                {r.ledger_discrepancy_count}
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
