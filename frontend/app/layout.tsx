import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Ghana Royalty Tracker",
  description:
    "Airplay & royalty tracking for Ghanaian music — radio + streaming, matching, and GHAMRO-ready statements.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
