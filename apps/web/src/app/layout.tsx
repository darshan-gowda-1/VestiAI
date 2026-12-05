import type { Metadata } from "next";
import "./globals.css";
import { ThemeProvider } from "@/components/ThemeProvider";
import { StoreProvider } from "@/components/StoreProvider";
import { CartDrawer } from "@/components/CartDrawer";
import { TryOnAnywhereModal } from "@/components/TryOnAnywhereModal";

export const metadata: Metadata = {
  title: "VestiAI — Obsidian Atelier · Luxury Fashion Commerce & Try-On-Anywhere",
  description:
    "Obsidian Atelier luxury fashion storefront in Warm Ivory & Deep Charcoal with Try On Anywhere, interactive Three.js 3D showcase, franciszzj/Leffa synthesis, and live video transitions.",
  keywords: [
    "virtual try-on",
    "AI fashion e-commerce",
    "Leffa",
    "image to video fashion",
    "Three.js 3D clothing",
  ],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      data-theme="light"
      className="h-full antialiased"
    >
      <body className="min-h-full flex flex-col bg-background text-foreground selection:bg-accent selection:text-accent-foreground">
        <ThemeProvider>
          <StoreProvider>
            {children}
            <CartDrawer />
            <TryOnAnywhereModal />
          </StoreProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
