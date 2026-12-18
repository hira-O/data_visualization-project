import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "The Price of Connection · OrbitX",
  description: "A dark mission control dashboard in six screens: global satellites, internet through cables or satellites, Pakistan, orbital crowding, the atmosphere and the future.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        {/* apply the saved theme before the page paints, so light mode does not flash dark first */}
        <script dangerouslySetInnerHTML={{ __html: "try{if(localStorage.getItem('poc-theme')==='light')document.documentElement.dataset.theme='light'}catch(e){}" }} />
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400..700&family=Inter:wght@400;500;600&display=swap" />
      </head>
      <body>{children}</body>
    </html>
  );
}
