import Link from "next/link";
import TryOnStudio from "@/components/TryOnStudio";

export const metadata = {
  title: "Virtual Try-On Studio — VestiAI",
  description: "Upload your photo and try on any garment with Decart Lucy Image 2.",
};

export default function StudioPage() {
  return (
    <div className="min-h-screen bg-background">
      {/* Navigation */}
      <header className="sticky top-0 z-50 w-full border-b border-border bg-background/80 backdrop-blur-lg">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="text-2xl font-bold tracking-tight">
            Vesti<span className="text-brand">AI</span>
          </Link>
          <nav className="flex items-center gap-6">
            <Link
              href="/products"
              className="text-sm font-medium text-muted-foreground transition-colors hover:text-foreground"
            >
              Catalogue
            </Link>
            <Link
              href="/login"
              className="text-sm font-medium text-muted-foreground transition-colors hover:text-foreground"
            >
              Sign In
            </Link>
          </nav>
        </div>
      </header>

      {/* Main Studio View */}
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="mb-8 text-center">
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
            Virtual Try-On Studio
          </h1>
          <p className="mt-2 text-sm text-muted-foreground">
            Experience next-generation virtual fitting powered by Decart Lucy Image 2.
          </p>
        </div>

        <TryOnStudio />
      </main>
    </div>
  );
}
