import Link from "next/link";

export default function HomePage() {
  return (
    <main style={{ padding: "2rem", fontFamily: "system-ui, sans-serif", maxWidth: 960 }}>
      <h1>Barber Platform Admin</h1>
      <p>
        Super Admin, Finance, Moderation, Support &amp; Shop Analytics Console
        (MFA + Short Session + Least-Privilege RBAC).
      </p>
      <nav
        style={{
          marginTop: "1.5rem",
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
          gap: "1rem",
        }}
      >
        <Link href="/analytics" style={{ padding: "1rem", border: "1px solid #ddd", borderRadius: 8 }}>
          <strong>Analytics &amp; Dashboards</strong>
          <p style={{ margin: "0.25rem 0 0", fontSize: "0.9rem" }}>
            Platform overview, shop metrics, staff performance &amp; loyalty.
          </p>
        </Link>
        <Link href="/finance" style={{ padding: "1rem", border: "1px solid #ddd", borderRadius: 8 }}>
          <strong>Finance &amp; Reconciliation</strong>
          <p style={{ margin: "0.25rem 0 0", fontSize: "0.9rem" }}>
            Versioned commission plans, PSP &amp; internal ledger reconciliation.
          </p>
        </Link>
        <Link href="/governance" style={{ padding: "1rem", border: "1px solid #ddd", borderRadius: 8 }}>
          <strong>Governance, Audit &amp; Exports</strong>
          <p style={{ margin: "0.25rem 0 0", fontSize: "0.9rem" }}>
            Support tickets, abuse queue, audit logs &amp; masked CSV exports.
          </p>
        </Link>
        <Link href="/shops" style={{ padding: "1rem", border: "1px solid #ddd", borderRadius: 8 }}>
          <strong>Shop Moderation</strong>
          <p style={{ margin: "0.25rem 0 0", fontSize: "0.9rem" }}>
            Shop approval, suspension &amp; profile reports.
          </p>
        </Link>
        <Link href="/reviews" style={{ padding: "1rem", border: "1px solid #ddd", borderRadius: 8 }}>
          <strong>Review Moderation</strong>
          <p style={{ margin: "0.25rem 0 0", fontSize: "0.9rem" }}>
            NLP moderation queue, review reports &amp; user appeals.
          </p>
        </Link>
      </nav>
    </main>
  );
}
