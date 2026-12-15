import type { ReactNode } from "react";

export const metadata = {
  title: "Barber Platform Admin",
  description: "Operations and super-admin console",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="tr">
      <body>{children}</body>
    </html>
  );
}
