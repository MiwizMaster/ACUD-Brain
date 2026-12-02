import type { Metadata } from "next";
import "./globals.css";
import Shell from "@/components/Shell";

export const metadata: Metadata = { title: "ACUD Brain", description: "Hệ thống AI doanh nghiệp ACUD – Urban Intelligence" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi">
      <body><Shell>{children}</Shell></body>
    </html>
  );
}
