import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "I.K.E.",
  description: "Ask your books",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="h-screen w-screen">{children}</body>
    </html>
  );
}
