import type { Metadata } from "next";
import "./globals.css";
import Shell from "@/components/Shell";

export const metadata: Metadata = { title: "ACUD Brain", description: "ACUD Brain – In-house AI operating system" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi">
      <body><Shell>{children}</Shell></body>
    </html>
  );
}
