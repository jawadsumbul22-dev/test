import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000"),
  title: "GlobalCommerce Enterprise Platform",
  description: "Cross-border marketplace operations, intelligent inventory, logistics visibility, and executive commerce analytics.",
  openGraph: {
    title: "GlobalCommerce Enterprise Platform",
    description: "One operating picture for every order.",
    images: [{ url: "/og.png", width: 1792, height: 939, alt: "GlobalCommerce cross-border operations network" }],
  },
  twitter: {
    card: "summary_large_image",
    title: "GlobalCommerce Enterprise Platform",
    description: "One operating picture for every order.",
    images: ["/og.png"],
  },
  icons: {
    icon: "/favicon.svg",
    shortcut: "/favicon.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased`}
      >
        {children}
      </body>
    </html>
  );
}
