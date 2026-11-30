import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Aster | Guardrails Lab",
  description:
    "An interactive AI security lab for exploring access control, retrieval, and configurable guardrails.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
