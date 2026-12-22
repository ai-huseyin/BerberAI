"use client";

import { useState } from "react";
import {
  AbuseCaseItem,
  adminFetch,
  AuditLogItem,
  ExportJobItem,
  SupportTicketItem,
} from "../../lib/api";

export default function AdminGovernancePage() {
  const [token, setToken] = useState("");
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [tickets, setTickets] = useState<SupportTicketItem[]>([]);
  const [abuseCases, setAbuseCases] = useState<AbuseCaseItem[]>([]);
  const [lastExport, setLastExport] = useState<ExportJobItem | null>(null);
  const [statusMessage, setStatusMessage] = useState("");

  async function loadAuditLogs() {
    setStatusMessage("Loading audit logs...");
    try {
      const data = await adminFetch<AuditLogItem[]>("/api/v1/admin/audit-logs", token);
      setAuditLogs(data);
      setStatusMessage(`Loaded ${data.length} audit log entries.`);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load audit logs");
    }
  }

  async function loadTickets() {
    setStatusMessage("Loading support tickets...");
    try {
      const data = await adminFetch<SupportTicketItem[]>("/api/v1/admin/support/tickets", token);
      setTickets(data);
      setStatusMessage(`Loaded ${data.length} support tickets.`);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load tickets");
    }
  }

  async function loadAbuseQueue() {
    setStatusMessage("Scanning abuse queue...");
    try {
      const data = await adminFetch<AbuseCaseItem[]>("/api/v1/admin/abuse-queue", token);
      setAbuseCases(data);
      setStatusMessage(`Loaded ${data.length} abuse cases.`);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Failed to load abuse queue");
    }
  }

  async function createMaskedExport() {
    setStatusMessage("Creating masked CSV export...");
    try {
      const data = await adminFetch<ExportJobItem>("/api/v1/admin/exports", token, {
        method: "POST",
        body: JSON.stringify({
          export_type: "audit_logs",
          reason: "Admin governance console export",
        }),
      });
      setLastExport(data);
      setStatusMessage(`Export created (${data.row_count} rows).`);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Export failed");
    }
  }

  return (
    <main style={{ padding: "2rem", fontFamily: "system-ui, sans-serif", maxWidth: 960 }}>
      <h1>Governance, Support, Abuse Queue &amp; Audit Logs</h1>
      <p>Phase 12 — Audited, masked, rate-limited operations console.</p>
      {statusMessage ? <p role="status">{statusMessage}</p> : null}

      <div style={{ display: "flex", gap: "0.5rem", marginTop: "1rem", flexWrap: "wrap" }}>
        <input
          type="password"
          placeholder="MFA-verified Bearer Token"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          style={{ padding: "0.5rem", minWidth: 260 }}
        />
        <button type="button" onClick={loadAuditLogs}>
          Load Audit Logs
        </button>
        <button type="button" onClick={loadTickets}>
          Load Support Tickets
        </button>
        <button type="button" onClick={loadAbuseQueue}>
          Load Abuse Queue
        </button>
        <button type="button" onClick={createMaskedExport}>
          Create Masked CSV Export
        </button>
      </div>

      {lastExport ? (
        <section style={{ marginTop: "1rem", padding: "0.75rem", border: "1px solid #ccc" }}>
          <strong>Export Ready:</strong> {lastExport.export_type} ({lastExport.row_count} rows,
          expires {lastExport.expires_at}) — <code>{lastExport.download_url}</code>
        </section>
      ) : null}

      <section style={{ marginTop: "2rem" }}>
        <h2>Abuse &amp; Suspicious Activity Queue</h2>
        {abuseCases.length === 0 ? (
          <p>No abuse cases loaded.</p>
        ) : (
          <ul>
            {abuseCases.map((c) => (
              <li key={c.id}>
                [{c.severity}] {c.subject_type} {c.subject_id} — {c.signal_type} ({c.status})
              </li>
            ))}
          </ul>
        )}
      </section>

      <section style={{ marginTop: "2rem" }}>
        <h2>Support Tickets</h2>
        {tickets.length === 0 ? (
          <p>No support tickets loaded.</p>
        ) : (
          <ul>
            {tickets.map((t) => (
              <li key={t.id}>
                <strong>{t.subject}</strong> [{t.category}] — {t.status}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section style={{ marginTop: "2rem" }}>
        <h2>Audit Logs</h2>
        {auditLogs.length === 0 ? (
          <p>No audit logs loaded.</p>
        ) : (
          <ul>
            {auditLogs.map((log) => (
              <li key={log.id}>
                <code>{log.action}</code> on {log.entity_type}:{log.entity_id} (corr:{" "}
                {log.correlation_id}) {log.reason ? `— "${log.reason}"` : ""}
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
