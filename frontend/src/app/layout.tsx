import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "The Ghost in the Machine",
  description: "Upload a photo of your room and watch AI agents haunt it.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#0b0d14" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">
          Skip to content
        </a>
        {children}
      </body>
    </html>
  );
}
