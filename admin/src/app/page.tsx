import Link from "next/link";

export default function HomePage() {
  return (
    <main style={{ padding: "2rem", fontFamily: "system-ui, sans-serif" }}>
      <h1>Barber Platform Admin</h1>
      <p>Moderation and operations console.</p>
      <nav style={{ marginTop: "1rem", display: "flex", gap: "1rem" }}>
        <Link href="/shops">Shop Approval &amp; Report Moderation</Link>
        <Link href="/reviews">Review Moderation, Reports &amp; Appeals</Link>
      </nav>
    </main>
  );
}
